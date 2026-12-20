"""Private multilingual speech drafts. No model loading, account or network here."""

import os
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, model_validator

from andaaz import audibility
from andaaz.cache import fingerprint
from andaaz.contracts import Digest, Millis, Record, Utterance
from andaaz.discovery import validate
from andaaz.inputs import digest
from andaaz.library import Chapter, Origin, assemble
from andaaz.local import NoSpeech, Permit, check_partition
from andaaz.locate import Word
from andaaz.session import checked_bytes, checked_file, lock_job, private_directory
from andaaz.speech import pcm

type Language = Literal["en", "hi", "ta"]
type Hint = Literal["en", "hi", "ta", "auto"]
type Variant = Literal["small", "large-v3", "indic"]
WINDOW_MS = 12_000
MAX_OUTPUT = 4_000_000
REVISIONS = {
    "indic": "16f1697d0631c9bb88e371fca24577efe0aa8617",
    "small": "536b0662742c02347bc0e980a01041f333bce120",
    "large-v3": "edaa852ec7e145841d8ffdb056a99866b5f0a478",
}


class Choice(Record):
    variant: Variant
    hint: Hint

    @model_validator(mode="after")
    def supported(self) -> Self:
        if self.variant == "indic" and self.hint not in ("ta", "hi"):
            raise ValueError("Indic drafts require Tamil or Hindi")
        return self


class Request(Record):
    version: Literal["dictation-1"] = "dictation-1"
    source: Digest
    permission: Digest
    proxy: Digest
    audio: Digest
    length_ms: int = Field(ge=30_000, le=180_000)
    variant: Variant
    revision: str = Field(pattern="^[a-f0-9]{40}$")
    config: Digest
    hint: Hint

    @model_validator(mode="after")
    def supported(self) -> Self:
        Choice(variant=self.variant, hint=self.hint)
        if REVISIONS[self.variant] != self.revision:
            raise ValueError("unknown speech revision")
        return self

    @property
    def key(self) -> Digest:
        return fingerprint(self.version, self.model_dump())

    @property
    def model(self) -> str:
        if self.variant == "indic":
            return f"sulabhkatiyar/indicconformer-120m-onnx/{self.hint}"
        return f"Systran/faster-whisper-{self.variant}"


def voice_windows(
    spans: tuple[tuple[int, int], ...], length_ms: int
) -> tuple[tuple[int, int], ...]:
    """Split long speech evenly. Never bridge a gap or create a tiny trailing fragment."""
    output: list[tuple[int, int]] = []
    previous = 0
    for a, stop in spans:
        b = min(stop, length_ms)
        if not previous <= a < b or stop > length_ms + 50:
            raise ValueError("invalid detected speech")
        n = (b - a + WINDOW_MS - 1) // WINDOW_MS
        for i in range(n):
            output.append((a + (b - a) * i // n, a + (b - a) * (i + 1) // n))
        previous = b
    return tuple(output)


class Segment(Record):
    start: float = Field(ge=0, le=181)
    end: float = Field(gt=0, le=181)
    text: str = Field(min_length=1, max_length=512)
    words: tuple[Word, ...] = Field(max_length=500)
    logprob: float = Field(allow_inf_nan=False)
    no_speech: float = Field(ge=0, le=1)


class IndicSegment(Record):
    """CTC provides neither word alignment nor Whisper confidence fields."""

    start: float = Field(ge=0, le=180)
    end: float = Field(gt=0, le=180)
    text: str = Field(max_length=500, pattern=r"\S")
    words: tuple[()] = ()
    logprob: None = None
    no_speech: None = None


class Response(Record):
    language: Language
    segments: tuple[Segment | IndicSegment, ...] = Field(min_length=1, max_length=200)
    speech: tuple[tuple[Millis, Millis], ...] = Field(min_length=1, max_length=720)
    elapsed_ms: Millis
    # Historical receipts predate the acoustic screen. Their serialization stays exact.
    support: tuple[audibility.Interval, ...] | None = Field(
        default=None, max_length=200, exclude_if=lambda value: value is None
    )

    def decisions(self, samples: audibility.Signal) -> tuple[audibility.Interval, ...]:
        return tuple(
            audibility.interval(samples, round(s.start * 1000), round(s.end * 1000))
            for s in self.segments
        )

    def retained(self) -> tuple[Segment | IndicSegment, ...]:
        if self.support is None:
            return self.segments
        return tuple(
            s
            for s, decision in zip(self.segments, self.support, strict=True)
            if decision.reason != "DIGITAL_SILENCE"
        )

    @model_validator(mode="after")
    def activity(self) -> Self:
        end = 0
        for a, b in self.speech:
            if not end <= a < b:
                raise ValueError("invalid speech spans")
            end = b
        if self.support is not None:
            previous = 0
            for s, d in zip(self.segments, self.support, strict=True):
                if (d.start_ms, d.end_ms) != (
                    round(s.start * 1000),
                    round(s.end * 1000),
                ) or not previous <= d.start_ms < d.end_ms:
                    raise ValueError("misaligned speech support")
                previous = d.end_ms
        return self


class Failure(Record):
    error: Literal["NO_VOICE", "NO_WORDS", "LANGUAGE", "INVALID_OUTPUT", "RUNTIME", "INTERRUPTED"]


class Receipt(Record):
    request: Request
    slot: Annotated[int, Field(ge=1, le=2)]
    result: Response | Failure
    checksum: Digest

    @classmethod
    def sign(cls, request: Request, slot: int, result: Response | Failure) -> Self:
        return cls(
            request=request,
            slot=slot,
            result=result,
            checksum=fingerprint(request.key, slot, result.model_dump()),
        )

    @model_validator(mode="after")
    def bound(self) -> Self:
        if self.checksum != fingerprint(self.request.key, self.slot, self.result.model_dump()):
            raise ValueError("invalid speech checksum")
        if isinstance(self.result, Response):
            indic = self.request.variant == "indic"
            if any(isinstance(line, IndicSegment) != indic for line in self.result.segments):
                raise ValueError("wrong recognition method")
            if indic:
                windows = voice_windows(self.result.speech, self.request.length_ms)
                valid = {(a / 1000, b / 1000) for a, b in windows}
                if self.request.hint != self.result.language:
                    raise ValueError("wrong language")
                last = 0.0
                for segment in self.result.segments:
                    if (segment.start, segment.end) not in valid or segment.start < last:
                        raise ValueError("incorrect voice window")
                    last = segment.end
        return self

    def chapter(self, permit: Permit) -> Chapter:
        q, answer = self.request, self.result
        if isinstance(answer, Failure):
            raise ValueError("unavailable speech")
        if (
            permit.sha256 != q.source
            or fingerprint(permit.model_dump()) != q.permission
            or q.hint not in ("auto", answer.language)
            or answer.speech[-1][1] > q.length_ms + 50
        ):
            raise ValueError("source or language mismatch")
        retained = answer.retained()
        if not retained:
            raise NoSpeech("ALL_SILENT")
        lines = tuple(
            Utterance(
                start_ms=round(s.start * 1000), end_ms=round(s.end * 1000), text=s.text.strip()
            )
            for s in retained
        )
        if any(
            not any(a < line.end_ms and b > line.start_ms for a, b in answer.speech)
            for line in lines
        ):
            raise ValueError("speech outside detected voice")
        clocks = tuple(s.words for s in retained)
        validate(lines, clocks)
        origin = Origin(
            title=permit.dish,
            credit=permit.credit,
            source=q.source,
            proxy=q.proxy,
            offset_ms=0,
            length_ms=q.length_ms,
            language=answer.language,
            kind="DRAFT",
            engine=f"{q.model} · local draft ({q.hint}) · {self.checksum}",
            revision=q.revision,
        )
        return assemble(origin, lines, clocks, tuple(range(0, q.length_ms, 125)))


def _write(directory: int, name: str, payload: bytes) -> None:
    if len(payload) > MAX_OUTPUT:
        raise ValueError("oversized speech record")
    fd = os.open(
        name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory
    )
    with os.fdopen(fd, "wb") as stream:
        stream.write(payload)
        stream.flush()
        os.fsync(stream.fileno())
    os.fsync(directory)


class Drafts:
    """Two durable reservations at most. Explicit second attempt after a failed first."""

    def __init__(self, root: Path, request: Request, *, audio: Path | None = None) -> None:
        self.request = request
        self.home = root / request.key
        self.audio = audio

    def _verify_support(self, row: Receipt) -> None:
        result = row.result
        if isinstance(result, Response) and result.support is not None:
            if (
                self.audio is None
                or self.audio.is_symlink()
                or digest(self.audio) != self.request.audio
            ):
                raise ValueError("wrong draft audio")
            samples = pcm(self.audio, self.request.length_ms)
            if audibility.gate(samples) or result.decisions(samples) != result.support:
                raise ValueError("incorrect draft support")

    def _history(self, fd: int) -> list[Receipt]:
        names = set(os.listdir(fd)) - {".lock"}
        history: list[Receipt] = []
        for slot in (1, 2):
            marker = f"reserved-{slot}"
            receipt = f"response-{slot}.json"
            if marker not in names:
                break
            if history and isinstance(history[-1].result, Response):
                raise ValueError("reservation after success")
            if checked_bytes(self.home / marker, 64) != self.request.key.encode():
                raise ValueError("invalid reservation")
            names.remove(marker)
            if receipt not in names:
                row = Receipt.sign(self.request, slot, Failure(error="INTERRUPTED"))
            else:
                row = Receipt.model_validate_json(checked_file(self.home / receipt, MAX_OUTPUT))
                if row.request != self.request or row.slot != slot:
                    raise ValueError("speech request mismatch")
                self._verify_support(row)
                names.remove(receipt)
            history.append(row)
        if names:
            raise ValueError("unbound speech files")
        return history

    def saved(self) -> Receipt:
        with private_directory(self.home) as fd, lock_job(self.home):
            rows = self._history(fd)
            if not rows:
                raise ValueError("no speech draft")
            return rows[-1]

    def run(
        self, invoke: Callable[[], Response | Failure], *, retry: bool = False
    ) -> tuple[Receipt, bool]:
        check_partition(self.request.source)
        check_partition(self.request.proxy)
        with private_directory(self.home, create=True) as fd, lock_job(self.home):
            rows = self._history(fd)
            if rows and isinstance(rows[-1].result, Response):
                return rows[-1], False
            if len(rows) != int(retry):
                raise ValueError("explicit retry required after one unsuccessful turn")
            slot = len(rows) + 1
            _write(fd, f"reserved-{slot}", self.request.key.encode())
            try:
                result = invoke()
            except ValueError:
                result = Failure(error="INVALID_OUTPUT")
            except (OSError, RuntimeError):
                result = Failure(error="RUNTIME")
            row = Receipt.sign(self.request, slot, result)
            self._verify_support(row)
            _write(fd, f"response-{slot}.json", row.model_dump_json().encode())
            return row, True
