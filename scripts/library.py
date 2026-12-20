"""Build a local, standalone collection. Input choices never discover arbitrary files."""

import argparse
import base64
import json
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
from typing import Literal, Self

from pydantic import Field, model_validator
from scripts import ingest

from andaaz.activity import Activity
from andaaz.alignment import unique_fields
from andaaz.card_review import Review
from andaaz.contracts import Asr, Record
from andaaz.dictation import Choice
from andaaz.library import Chapter, Origin, Shelf, assemble
from andaaz.local import LocalLesson, Permit, check_partition
from andaaz.media import VIDEO
from andaaz.motion import scan
from andaaz.private_media import decoded_times
from andaaz.review import Journal
from andaaz.session import checked_bytes, checked_file, lock_job, private_directory
from andaaz.statements import human_amounts
from andaaz.subprocesses import bounded
from andaaz.vault import MAX_INDEX, MAX_PACK, MAX_TOTAL, movies

MAX_READER_BYTES = 180_000_000
HOME = Path("data/jobs")
OUTPUT = HOME / "books"
DEV_DIR = Path("artifacts/ultimate/books")


class Selection(Record):
    permit: Permit
    reviews: bool
    edition: Literal["original", "amended", "manual", "draft"] = "original"
    draft: Choice | None = None

    @model_validator(mode="after")
    def compatible(self) -> Self:
        if (self.draft is not None) != (self.edition == "draft"):
            raise ValueError("unbound draft selection")
        if self.reviews and self.edition in {"manual", "draft"}:
            raise ValueError("unbound review selection")
        return self


class Collection(Record):
    version: Literal["private-collection-1"]
    include: tuple[Selection, ...] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def distinct(self) -> Self:
        if len({item.permit.sha256 for item in self.include}) != len(self.include):
            raise ValueError("duplicate permission")
        return self

    @classmethod
    def read(cls) -> Self:
        return cls.model_validate_json(checked_file(HOME / "collection.json", 65536))

    def confirm(self) -> None:
        for item in self.include:
            check_partition(item.permit.sha256)
        if self != self.read():
            raise ValueError("selection changed")


@dataclass(frozen=True)
class Book:
    chapter: Chapter
    video: Path


def private(permit: Permit, reviews: bool) -> Book:
    folder = ingest.verified_job(permit)
    result_bytes = checked_file(folder / "result.json")
    result = LocalLesson.model_validate_json(result_bytes)
    transcript = result.transcript
    asr = transcript.provenance
    if not isinstance(asr, Asr) or result.source.sha256 != permit.sha256:
        raise ValueError("unbound private transcript")
    clocks = (
        ingest.CLOCKS.validate_json(checked_file(folder / "clocks.json"))
        if (folder / "clocks.json").exists()
        else tuple(() for _ in transcript.utterances)
    )
    src = result.source
    decisions = ()
    if reviews:
        snap = Journal(result, HOME / "reviews").snapshot()
        if (
            snap.result_sha256 != sha256(result_bytes).hexdigest()
            or snap.source_sha256 != src.sha256
        ):
            raise ValueError("review mismatch")
        decisions = snap.decisions
    origin = Origin(
        title=src.dish,
        credit=src.credit,
        source=src.sha256,
        proxy=result.video_sha256,
        offset_ms=0,
        length_ms=src.end_ms,
        language="en",
        kind="ASR",
        engine=asr.model,
        revision=asr.revision,
    )
    ticks = tuple(range(0, src.end_ms, 125))
    if not set(ticks) <= decoded_times(folder / VIDEO, src.end_ms):
        raise ValueError("unplayable grid")
    return Book(assemble(origin, transcript.utterances, clocks, ticks, decisions), folder / VIDEO)


def development() -> Iterator[Book]:
    """Reviewed development clips only. No model calls or access to evaluation labels."""
    from scripts.product.navigation import CLOCKS, DEVELOPMENT, SNAPSHOT, check
    from scripts.rc2.media import BASE, DEV, DOCS, clip, fixed
    from scripts.rc2.profile import recording

    from andaaz.cache import fingerprint
    from andaaz.contracts import Utterance
    from andaaz.locate import Word

    check(CLOCKS, SNAPSHOT)
    check(DOCS / "development.json", DEVELOPMENT)
    locked = json.loads(CLOCKS.read_bytes())["recordings"]
    for name in DEV:
        source = clip(name)
        meta = fixed(name).identity
        video = BASE / name / VIDEO
        check(video, meta.video)
        raw = recording(name)
        asr = raw.provenance
        receipt = locked[name]
        ticks = tuple(range(0, raw.length_ms, 125))
        if (meta.source, meta.video, raw.length_ms, fingerprint(ticks)) != (
            receipt["source"],
            receipt["proxy"],
            receipt["length_ms"],
            receipt["ticks_digest"],
        ) or raw.source_sha256 != source.sha256:
            raise ValueError("unverified recording grid")
        origin = Origin(
            title={
                "pasta": "Pasta sauce",
                "eggplant": "Maldivian eggplant curry",
                "noodles": "Shirataki noodles",
            }[name],
            credit=(
                f"{source.title} · {source.creator} · {source.original} · {source.license_url} · "
                f"Excerpt {source.start} to {source.end} ms, transcoded, resized and transcribed."
            ),
            source=source.sha256,
            proxy=meta.video,
            offset_ms=source.start,
            length_ms=source.length,
            language="en",
            kind="ASR",
            engine=asr.model,
            revision=asr.revision,
        )
        lines = tuple(
            Utterance(
                start_ms=round(s.start * 1000), end_ms=round(s.end * 1000), text=s.text.strip()
            )
            for s in raw.segments
        )
        clocks = tuple(
            tuple(Word.model_validate(w.model_dump()) for w in s.words) for s in raw.segments
        )
        yield Book(assemble(origin, lines, clocks, ticks), video)


def selected(mode: str) -> Iterator[Book]:
    if mode == "development":
        yield from development()
    elif mode == "collection":
        for item in Collection.read().include:
            if item.edition == "original":
                yield private(item.permit, item.reviews)
            else:
                from scripts.editions import project

                yield project(
                    item.permit,
                    manual=item.edition == "manual",
                    reviews=item.reviews,
                    draft=item.draft,
                ).book()
    elif mode in {"current", "reviewed"}:
        _, permit = ingest.request()
        yield private(permit, mode == "reviewed")
    else:
        raise ValueError("unknown source selection")


def b64(data: bytes) -> str:
    return base64.b64encode(data).decode("ascii")


def reader(*, cards: bool = False) -> tuple[str, str]:
    raw, _ = bounded(
        ["node", "scripts/library.mjs", *(["cards"] if cards else [])],
        timeout=60,
        output_limit=2_000_000,
    )
    try:
        bundle: dict[str, object] = json.loads(raw, object_pairs_hook=unique_fields)
    except RecursionError:
        raise ValueError("nested reader output") from None
    if type(bundle) is not dict or bundle.keys() != {"code", "css"}:
        raise ValueError("unexpected reader output")
    code, css = bundle["code"], bundle["css"]
    if (
        not isinstance(code, str)
        or not isinstance(css, str)
        or not code
        or not css
        or "</script" in code.lower()
        or "</style" in css.lower()
    ):
        raise ValueError("unsafe reader")
    return code, css


def inspect_books(books: tuple[Book, ...]) -> tuple[Book, ...]:
    """Optional playback metadata only. Process the approved, digest-verified local proxy."""
    output: list[Book] = []
    for b in books:
        c = b.chapter
        if c.navigation.items and c.activity is None:
            check_partition(c.origin.source)
            views = scan(b.video, c.origin.proxy, c.origin.length_ms)
            activity = Activity.create(
                views, c.navigation, tuple(q.line for q in c.quotes), c.speech, c.origin.length_ms
            )
            c = c.model_copy(update={"activity": activity})
        output.append(Book(c, b.video))
    return tuple(output)


def catalog(books: tuple[Book, ...]) -> Shelf:
    chapters = tuple(b.chapter for b in books)
    return Shelf(
        version=Shelf.format_for(chapters),
        chapters=chapters,
    )


def encoded(books: tuple[Book, ...], code: str, css: str) -> Iterator[bytes]:
    shelf = catalog(books)
    yield from render(shelf, films(books), code, css)


def films(books: tuple[Book, ...]) -> Iterator[bytes]:
    remaining = MAX_TOTAL
    for book in books:
        data = checked_bytes(book.video, min(100_000_000, remaining))
        remaining -= len(data)
        yield data


def render(
    shelf: Shelf, clips: Iterator[bytes], code: str, css: str, *, proof: Review | None = None
) -> Iterator[bytes]:
    for chapter in shelf.chapters:
        check_partition(chapter.origin.source)
        check_partition(chapter.origin.proxy)
    payload = shelf.model_dump_json().encode()
    if len(payload) > MAX_INDEX:
        raise ValueError("oversized index")
    if proof:
        if shelf.chapters != (proof.chapter,):
            raise ValueError("reader and evidence differ")
        label, kind, data = "Cue review", "proof", proof.index
    else:
        label, kind = "Private library", "amounts"
        data = json.dumps(
            [human_amounts(ch) for ch in shelf.chapters], ensure_ascii=False, separators=(",", ":")
        ).encode()
    if len(data) > MAX_INDEX:
        raise ValueError("oversized reader index")
    script = b64(sha256(code.encode()).digest())
    style = b64(sha256(css.encode()).digest())
    policy = (
        f"default-src 'none'; script-src 'sha256-{script}'; style-src 'sha256-{style}'; "
        "font-src data:; img-src blob:; media-src blob:; base-uri 'none'; form-action 'none'; object-src 'none'"
    )
    yield (
        f'<!doctype html><html lang="en"><meta charset="utf-8"><meta http-equiv="Content-Security-Policy" content="{policy}">'
        f'<meta name="viewport" content="width=device-width,initial-scale=1"><title>ANDAAZ · {label}</title>'
        f'<style>{css}</style><body><div id="root" data-seal="{sha256(payload).hexdigest()}" data-{kind}="{sha256(data).hexdigest()}">Checking this library…</div>'
        f'<script type="application/octet-stream" id="books">{b64(payload)}</script>'
        f'<script type="application/octet-stream" id="{kind}">{b64(data)}</script>'
    ).encode()
    if proof:
        for i, row in enumerate(proof.rows, 1):
            if row is not None:
                yield f'<script type="application/octet-stream" id="proof-{i}">{b64(row)}</script>'.encode()
    for i, raw in enumerate(movies(shelf, clips)):
        yield f'<script type="application/octet-stream" id="film-{i}">'.encode()
        yield base64.b64encode(raw)
        yield b"</script>"
    yield f"<script>{code}</script></body></html>".encode()


def publish_local(
    dest: Path,
    parts: Iterator[bytes],
    *,
    backup: bool = False,
    confirm: Callable[[], None] | None = None,
) -> Path:
    """Atomically create an owner-only, content-addressed copy. Never overwrite one."""
    from uuid import uuid4

    with private_directory(dest, create=True) as home:
        temp = ".writing-" + uuid4().hex
        whole = sha256()
        fd = os.open(temp, os.O_CREAT | os.O_WRONLY | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=home)
        try:
            with os.fdopen(fd, "wb") as writer:
                space = MAX_PACK if backup else MAX_READER_BYTES
                for part in parts:
                    space -= len(part)
                    if space < 0:
                        raise ValueError("oversized offline copy")
                    writer.write(part)
                    whole.update(part)
                writer.flush()
                os.fsync(writer.fileno())
            final = f"library-{whole.hexdigest()}." + ("andaaz" if backup else "html")
            path = dest / final
            # Serialization and fsync can span a change of permission or edition.
            # Verify before linking, even if we expect an identical file to exist.
            if confirm is not None:
                confirm()
            try:
                os.link(temp, final, src_dir_fd=home, dst_dir_fd=home, follow_symlinks=False)
            except FileExistsError:
                if (
                    path.stat(follow_symlinks=False).st_mode & 0o077
                    or sha256(checked_bytes(path, MAX_READER_BYTES)).digest() != whole.digest()
                ):
                    raise ValueError("existing library damaged") from None
            return path
        finally:
            os.unlink(temp, dir_fd=home)
            os.fsync(home)


def guard(mode: str, originals: tuple[Book, ...], doc: Collection | None) -> None:
    if doc is not None:
        doc.confirm()
    if originals != tuple(selected(mode)):
        raise ValueError("changed recording or edition")
    if doc is not None:
        doc.confirm()


def create(mode: str) -> Path:
    start = perf_counter_ns()
    code, css = reader()
    dest = DEV_DIR if mode == "development" else OUTPUT
    with private_directory(dest, create=True):
        pass
    with lock_job(dest):
        doc = Collection.read() if mode == "collection" else None
        originals = tuple(selected(mode))
        if doc:
            doc.confirm()
        books = inspect_books(originals)
        result = publish_local(
            dest,
            encoded(books, code, css),
            confirm=None if mode == "development" else lambda: guard(mode, originals, doc),
        )
        print(
            "Private library · recordings",
            len(books),
            "lines",
            sum(len(b.chapter.quotes) for b in books),
            "actions",
            sum(len(b.chapter.navigation.items) for b in books),
        )
        if mode != "development":
            print(
                f"This session · library build and checks {(perf_counter_ns() - start) // 1_000_000} ms · no model calls"
            )
        return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("development", "current", "collection", "reviewed"))
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        path = create(args.mode)
        if args.check:
            report, _ = bounded(
                ["node", "scripts/library-check.mjs", str(path), args.mode],
                timeout=125,
                output_limit=64_000,
            )
            sys.stdout.write(report.decode())
        else:
            print("Private file · keep offline", path)
    except (ValueError, OSError, subprocess.SubprocessError, KeyError):
        print(
            "Library stopped. Verify authorization, checksums, space and the reader build.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    from andaaz.privacy import owner_command

    raise SystemExit(owner_command(main))
