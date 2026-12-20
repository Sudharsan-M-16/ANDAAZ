"""Owner-only transcription fallback and replay notes beside an immutable recording."""

import argparse
import os
import subprocess
import sys
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from uuid import uuid4

from pydantic import Field
from scripts import ingest
from scripts.library import (
    HOME,
    OUTPUT,
    Book,
    encoded,
    inspect_books,
    private,
    publish_local,
    reader,
)

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.dictation import Choice
from andaaz.editions import (
    MAX_RECORD,
    Binding,
    Edit,
    Editions,
    Entry,
    Position,
    Withdraw,
    active,
    apply_editions,
)
from andaaz.inputs import digest
from andaaz.library import Chapter
from andaaz.local import LocalSource, Permit, authorize, check_partition, inspect_tracks, normalize
from andaaz.media import AUDIO, VIDEO
from andaaz.observations import FrameNote, Observation, subject
from andaaz.private_media import decoded_times
from andaaz.proxy_clock import PROXY, Clock, prepare_proxy
from andaaz.review import Note
from andaaz.sequence import FACTS
from andaaz.session import checked_file, inventory, lock_job, private_directory
from andaaz.speech import pcm

MANUAL = HOME / "captions"
HISTORY = HOME / "editions"
CHANGES = ingest.INBOX / "edition.json"


class Media(Record):
    permit: Permit
    end_ms: int
    video: Digest
    audio: Digest | None
    gaps: Digest | None
    audible: bool
    clock: Clock | None = Field(default=None, exclude_if=lambda value: value is None)
    preparation_ms: int | None = Field(default=None, ge=0, exclude_if=lambda value: value is None)
    preparation_digest: Digest | None = Field(default=None, exclude_if=lambda value: value is None)

    def time_key(self) -> str:
        return fingerprint(
            "media-preparation-v1", self.model_dump(mode="json", exclude={"preparation_digest"})
        )


def prepare(path: Path, permit: Permit, *, canonical: bool = False) -> Media:
    authorize(path, permit)
    with private_directory(MANUAL, create=True):
        pass
    folder = MANUAL / permit.sha256
    with lock_job(MANUAL):
        if folder.is_symlink():
            raise ValueError("linked recording")
        if not folder.exists():
            with TemporaryDirectory(dir=MANUAL) as temp:
                stage = Path(temp)
                print("Checking recording timeline without model calls.", flush=True)
                started = perf_counter_ns()
                clock = None
                if canonical:
                    clock = prepare_proxy(path, stage, permit.sha256)
                    end, audio = clock.bounds.playback_ms, True
                else:
                    end, audio = inspect_tracks(path, allow_picture_only=True)
                    source = LocalSource(
                        dish=permit.dish, credit=permit.credit, sha256=permit.sha256, end_ms=end
                    )
                    normalize(path, stage, source, picture_only=not audio)
                audible = audio and float((pcm(stage / AUDIO, end) ** 2).mean()) >= 1e-8
                record = Media(
                    permit=permit,
                    end_ms=end,
                    video=digest(stage / VIDEO),
                    audio=digest(stage / AUDIO) if audio else None,
                    gaps=digest(stage / "audio-gaps.json")
                    if (stage / "audio-gaps.json").exists()
                    else None,
                    audible=audible,
                    clock=clock,
                    preparation_ms=(perf_counter_ns() - started) // 1_000_000,
                )
                record = record.model_copy(update={"preparation_digest": record.time_key()})
                (stage / "media.json").write_bytes(record.model_dump_json().encode())
                if ingest.request() != (path, permit):
                    raise ValueError("authorization changed")
                stage.rename(folder)
        result = recorded(permit)
        if canonical and result.clock is None:
            raise ValueError("an existing manual recording cannot be converted in place")
        return result


def recorded(permit: Permit) -> Media:
    check_partition(permit.sha256)
    folder = MANUAL / permit.sha256
    meta = Media.model_validate_json(checked_file(folder / "media.json", 32768))
    if meta.preparation_digest != (meta.time_key() if meta.preparation_ms is not None else None):
        raise ValueError("changed media preparation receipt")
    check_partition(meta.video)
    expected = {VIDEO: meta.video, "media.json": digest(folder / "media.json")}
    if meta.audio is not None:
        expected[AUDIO] = meta.audio
    if meta.gaps:
        expected["audio-gaps.json"] = meta.gaps
    if meta.clock:
        check_partition(meta.clock.proxy)
        expected[PROXY] = meta.clock.proxy
        if (
            meta.clock.source != permit.sha256
            or meta.end_ms != meta.clock.bounds.playback_ms
            or meta.audio is None
        ):
            raise ValueError("changed proxy identity or timeline")
    if (
        meta.permit != permit
        or not 30000 <= meta.end_ms <= 180000
        or inventory(folder) != expected
        or (meta.audible and meta.audio is None)
    ):
        raise ValueError("mismatched normalized media")
    return meta


@dataclass(frozen=True)
class Project:
    permit: Permit
    video: Path
    base: Chapter | None
    binding: Binding

    @property
    def edits(self) -> Editions:
        return Editions(
            HISTORY,
            self.binding,
            len(self.base.quotes) if self.base else 0,
            source=(self.permit, self.base),
        )

    def book(self) -> Book:
        ticks = tuple(range(0, self.binding.length_ms, 125))
        return Book(
            apply_editions(self.permit, self.binding, self.base, self.edits.read(), ticks),
            self.video,
        )


def project(
    permit: Permit,
    *,
    manual: bool = False,
    prepare_path: Path | None = None,
    reviews: bool = False,
    draft: Choice | None = None,
) -> Project:
    base = None
    if manual and draft:
        raise ValueError("conflicting transcript sources")
    if manual or draft:
        if reviews:
            raise ValueError("unbound review")
        meta = (
            prepare(prepare_path, permit)
            if manual and prepare_path is not None
            else recorded(permit)
        )
        if draft:
            from scripts.dictate import plan

            base = plan(meta, draft).saved().chapter(permit)
        proxy = meta.video
        path = MANUAL / permit.sha256 / VIDEO
        length = meta.end_ms
        audio = meta.audible
        if not set(range(0, length, 125)) <= decoded_times(path, length):
            raise ValueError("incomplete timeline")
    else:
        result = private(permit, reviews)
        base = result.chapter
        proxy = base.origin.proxy
        path = result.video
        length = base.origin.length_ms
        audio = True
    return Project(
        permit,
        path,
        base,
        Binding(
            source=permit.sha256,
            proxy=proxy,
            permission=fingerprint(permit.model_dump()),
            length_ms=length,
            audio=audio,
            base=base.speech if base else None,
        ),
    )


def display(p: Project, rows: tuple[Entry, ...]) -> None:
    print(f"Binding {p.binding.key} · revision {len(rows)} · length {p.binding.length_ms} ms")
    print("Speech or notes" if p.binding.audio else "Owner notes only")
    for row in rows:
        print(row.revision, row.edit.action.operation, row.recorded, row.digest)
    stack = active(rows)
    if stack:
        print("Last active", stack[-1].revision)
    if not stack and not p.base:
        return
    book = p.book()
    for i, q in enumerate(book.chapter.quotes, 1):
        print(f"{i}. {q.line.start_ms} to {q.line.end_ms} ms · {q.line.text!a}")


def observe(ch: Chapter) -> Observation:
    items = ch.navigation.items
    if not items:
        raise ValueError("no verified action candidates")
    for i, op in enumerate(items, 1):
        print(f"Action {i} · line {op.event.line + 1} · {op.event.term!a} · {op.event.at_ms} ms")
    i = int(input("Action number from this reader > "))
    if not 1 <= i <= len(items):
        raise ValueError("no such action")
    op = items[i - 1]
    print("Check the By time pictures from left to right in the current reader.")
    for n, at in enumerate(op.window.times, 1):
        print(f"{n} · {at} ms")
    answer = input(
        "Enter picture numbers in order (earlier focus [later]) or off_camera, occluded, inconclusive > "
    ).strip()
    frames: list[FrameNote] = []
    missing = None
    if answer in ("off_camera", "occluded", "inconclusive"):
        missing = answer
    else:
        parts = answer.split()
        if len(parts) not in (2, 3):
            raise ValueError("expected two or three selections")
        numbers = [int(raw) for raw in parts]
        if numbers != sorted(set(numbers)) or not 1 <= numbers[0] < numbers[-1] <= len(
            op.window.times
        ):
            raise ValueError("invalid picture numbers")
        for name, words in FACTS.items():
            print(name, "·", words)
        for number in numbers:
            at = op.window.times[number - 1]
            detail = input(f"Visible detail at {at} ms, or unknown > ").strip()
            frames.append(FrameNote.model_validate({"at_ms": at, "detail": detail}))
    return Observation(
        operation="OBSERVE",
        line=op.event.line + 1,
        word=op.event.word,
        subject=subject(ch.origin.proxy, ch.speech, op),
        frames=tuple(frames),
        missing=missing,
    )


def interactive(p: Project, mode: str) -> Edit:
    rows = p.edits.read()
    display(p, rows)
    action: Observation | Position | Withdraw
    if mode == "observe":
        action = observe(p.book().chapter)
    elif mode == "replay":
        number = int(input("Line number > "))
        at = int(input("Preferred replay moment (ms, multiple of 125) > "))
        action = Position(operation="REPLAY", line=number, at_ms=at)
    else:
        stack = active(rows)
        if not stack:
            raise ValueError("no active edits")
        action = Withdraw(operation="WITHDRAW", revision=stack[-1].revision)
    comment: Note = input("Private reason > ").strip()
    return Edit(
        binding=p.binding.key,
        expected_revision=len(rows),
        request_id=str(uuid4()),
        reason=comment,
        action=action,
    )


def render(path: Path, p: Project, *, recheck: Callable[[], None] | None = None) -> Path:
    started = perf_counter_ns()
    book = p.book()
    code, css = reader()

    def confirm() -> None:
        if ingest.request() != (path, p.permit) or p.book() != book:
            raise ValueError("authorization or edition changed")
        if recheck is not None:
            recheck()

    confirm()
    result = publish_local(OUTPUT, encoded(inspect_books((book,)), code, css), confirm=confirm)
    print(
        f"This session · reader build and checks {(perf_counter_ns() - started) // 1_000_000} ms · no model calls"
    )
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "mode", choices=("status", "apply", "replay", "observe", "withdraw", "read", "proxy")
    )
    parser.add_argument("--manual", action="store_true")
    parser.add_argument(
        "--draft",
        nargs=2,
        metavar=("MODEL", "HINT"),
        help="read an existing model draft without calling ASR",
    )
    args = parser.parse_args()
    os.umask(0o077)
    try:
        path, permit = ingest.request()
        if args.mode == "proxy":
            if not args.manual or args.draft:
                raise ValueError("expected manual intake")
            clock = prepare(path, permit, canonical=True).clock
            if clock is None:
                raise ValueError("missing interchange proxy")
            print(
                "Private 30 fps proxy and playback checked ·",
                clock.bounds.frames,
                "frames · audio start relative to video",
                clock.bounds.audio_start_ms,
                "ms",
            )
            return 0
        p = project(
            permit,
            manual=args.manual,
            prepare_path=path if args.mode == "status" else None,
            draft=Choice(variant=args.draft[0], hint=args.draft[1]) if args.draft else None,
        )
        if args.mode == "status":
            display(p, p.edits.read())
        elif args.mode == "read":
            print("Private library", render(path, p))
        else:
            raw = (
                checked_file(CHANGES, MAX_RECORD)
                if args.mode == "apply"
                else interactive(p, args.mode).model_dump_json().encode()
            )
            if ingest.request() != (path, permit):
                raise ValueError("authorization changed")
            row = p.edits.apply(raw)
            print("Verified owner revision", row.revision, row.digest)
    except (ValueError, EOFError, OSError, subprocess.SubprocessError, KeyError):
        print(
            "Owner edition stopped. Check the current permit, media, revision, request and clock.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    from andaaz.privacy import owner_command

    raise SystemExit(owner_command(main))
