"""An owner may inspect a sound window. A class score never becomes a lesson claim."""

import os
import wave
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from itertools import islice
from pathlib import Path
from time import monotonic_ns
from typing import Literal, Self

import numpy as np
from pydantic import Field, model_validator

from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Record
from andaaz.local import Permit, check_partition
from andaaz.session import checked_bytes, checked_file, lock_job, private_directory, save_new
from andaaz.sound import RATE, RUNTIME, YAMNET, Profile

SOUNDS = ("Chopping", "Frying", "Boiling")
MAX_NOTES = 200
type State = Literal["heard", "not_heard", "uncertain", "withdrawn"]


class Subject(Record):
    source: Digest
    permission: Digest
    proxy: Digest
    audio: Digest
    duration_ms: int = Field(ge=30_000, le=180_000)
    pcm: Digest
    samples: int = Field(gt=0, le=180 * RATE)

    @model_validator(mode="after")
    def timing(self) -> Self:
        if not 0 <= self.duration_ms * 16 - self.samples <= 800:
            raise ValueError("missing audio or unaligned sample clock")
        return self

    @property
    def key(self) -> str:
        return fingerprint("listen-1", YAMNET, RUNTIME, self.model_dump())


@dataclass(frozen=True)
class Audio:
    subject: Subject
    pcm: bytes

    def check(self) -> None:
        if (
            sha256(self.pcm).hexdigest() != self.subject.pcm
            or len(self.pcm) != self.subject.samples * 2
        ):
            raise ValueError("different audio samples")
        check_partition(self.subject.source)
        check_partition(self.subject.proxy)


def decode(permit: Permit, proxy: str, digest: str, duration_ms: int, data: bytes) -> Audio:
    if sha256(data).hexdigest() != digest:
        raise ValueError("audio hash mismatch")
    try:
        with wave.open(BytesIO(data)) as wav:
            count = wav.getnframes()
            if (
                (wav.getnchannels(), wav.getframerate(), wav.getsampwidth()) != (1, RATE, 2)
                or wav.getcomptype() != "NONE"
                or abs(16 * duration_ms - count) > 800
            ):
                raise ValueError("expected aligned normalized PCM")
            raw = wav.readframes(count + 1)
    except (EOFError, wave.Error) as exc:
        raise ValueError("invalid audio container") from exc
    if len(raw) != count * 2:
        raise ValueError("incomplete audio samples")
    pcm = raw[: duration_ms * 32]
    if not pcm or np.mean((np.frombuffer(pcm, "<i2").astype(np.float32) / 32768) ** 2) < 1e-8:
        raise ValueError("silent audio")
    subject = Subject(
        source=permit.sha256,
        permission=fingerprint(permit.model_dump()),
        proxy=proxy,
        audio=digest,
        duration_ms=duration_ms,
        pcm=sha256(pcm).hexdigest(),
        samples=len(pcm) // 2,
    )
    audio = Audio(subject, pcm)
    audio.check()
    return audio


class Trial(Record):
    subject: Subject
    slot: int = Field(ge=1, le=2)
    runtime: str
    model: Digest
    elapsed_us: int = Field(ge=0)
    profile: Profile
    checksum: Digest

    @model_validator(mode="after")
    def check(self) -> Self:
        if (
            self.model != YAMNET
            or self.runtime != RUNTIME
            or self.profile.pcm != self.subject.pcm
            or self.profile.samples != self.subject.samples
            or self.checksum
            != fingerprint(self.subject.key, self.slot, self.elapsed_us, self.profile.model_dump())
        ):
            raise ValueError("unsound recording or model binding")
        return self


class Note(Record):
    revision: int = Field(ge=1, le=MAX_NOTES)
    previous: Digest
    index: int = Field(ge=0, lt=len(SOUNDS))
    state: State
    checksum: Digest

    @model_validator(mode="after")
    def check(self) -> Self:
        if self.checksum != fingerprint(self.previous, self.revision, self.index, self.state):
            raise ValueError("changed listening note")
        return self


def current(notes: tuple[Note, ...], index: int) -> State | None:
    return next((n.state for n in reversed(notes) if n.index == index), None)


def change(notes: tuple[Note, ...], trial: Trial, index: int, state: State) -> Note:
    old = current(notes, index)
    if old == state or (state == "withdrawn" and old is None):
        raise ValueError("no note change")
    previous = notes[-1].checksum if notes else trial.checksum
    revision = len(notes) + 1
    return Note(
        previous=previous,
        revision=revision,
        index=index,
        state=state,
        checksum=fingerprint(previous, revision, index, state),
    )


@dataclass(frozen=True)
class Bookmarks:
    """A failed reservation needs an explicit retry. Review never invokes a model."""

    folder: Path
    audio: Audio
    recheck: Callable[[], None]

    def _read(self, fd: int) -> tuple[int, Trial | None, tuple[Note, ...]]:
        with os.scandir(fd) as entries:
            names = set(islice((entry.name for entry in entries), MAX_NOTES + 8))
        names.discard(".lock")
        trial: Trial | None = None
        slots = 0
        for slot in (1, 2):
            marker = f"reserved-{slot}"
            if marker not in names:
                break
            slots = slot
            if checked_bytes(self.folder / marker, 64) != self.audio.subject.key.encode():
                raise ValueError("changed audio reservation")
            names.remove(marker)
            result = f"response-{slot}.json"
            if result in names:
                trial = Trial.model_validate_json(checked_file(self.folder / result, 150_000))
                if trial.subject != self.audio.subject or trial.slot != slot:
                    raise ValueError("different sound request")
                names.remove(result)
                break
        notes: tuple[Note, ...] = ()
        if trial:
            names.discard(f"listen-{trial.checksum}.html")
            names.discard(f"listen-{trial.checksum}-v2.html")
            for i in range(1, MAX_NOTES + 1):
                name = f"note-{i:03}.json"
                if name not in names:
                    break
                row = Note.model_validate_json(checked_file(self.folder / name, 2048))
                if row != change(notes, trial, row.index, row.state):
                    raise ValueError("broken note history")
                notes += (row,)
                names.remove(name)
        if names:
            raise ValueError("unbound private sound files")
        return slots, trial, notes

    def run(
        self, prepare: Callable[[], Callable[[bytes], Profile]], *, retry: bool = False
    ) -> tuple[Trial, bool]:
        self.audio.check()
        with private_directory(self.folder, create=True) as fd, lock_job(self.folder):
            slots, row, _ = self._read(fd)
            if row:
                self.recheck()
                return row, False
            if slots != int(retry):
                raise ValueError("explicit retry only after one interrupted attempt")
            invoke = prepare()
            self.recheck()
            slot, subject = slots + 1, self.audio.subject
            save_new(self.folder, f"reserved-{slot}", subject.key.encode())
            start = monotonic_ns()
            profile = invoke(self.audio.pcm)
            elapsed = (monotonic_ns() - start) // 1000
            row = Trial(
                subject=subject,
                slot=slot,
                runtime=RUNTIME,
                model=YAMNET,
                elapsed_us=elapsed,
                profile=profile,
                checksum=fingerprint(subject.key, slot, elapsed, profile.model_dump()),
            )
            self.recheck()
            save_new(self.folder, f"response-{slot}.json", row.model_dump_json().encode())
            return row, True

    def review(self, edit: Note | None = None) -> tuple[Trial, tuple[Note, ...]]:
        self.audio.check()
        with private_directory(self.folder) as fd, lock_job(self.folder):
            _, trial, notes = self._read(fd)
            if not trial:
                raise ValueError("no completed listening pass")
            self.recheck()
            if edit is not None and (not notes or notes[-1] != edit):
                if edit != change(notes, trial, edit.index, edit.state):
                    raise ValueError("stale or unrelated note")
                save_new(
                    self.folder, f"note-{edit.revision:03}.json", edit.model_dump_json().encode()
                )
                notes += (edit,)
            return trial, notes
