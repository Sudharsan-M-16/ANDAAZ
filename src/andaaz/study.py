"""Frozen reference identity, isolated controls, and public run metadata."""

import asyncio
import json
from importlib.metadata import version
from pathlib import Path
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.alignment import MAX_RESPONSE_BYTES, TIMEOUT_SECONDS, unique_fields
from andaaz.cache import fingerprint
from andaaz.contracts import Asr, Digest, ProviderInfo, Record, ShortText, Source, Utterance, Visual
from andaaz.evidence import MAX_CUES, Result
from andaaz.inputs import ASR_FILES, ASR_REVISION, digest
from andaaz.media import Media
from andaaz.proof import sha, verify_provider
from andaaz.scoring import Claims, Identity, Sheet, claims
from andaaz.strands_local import TEXT_SYSTEM, StrandsLocal, TextAnswer, Turn

FROZEN_FILES = (
    "src/andaaz/alignment.py",
    "src/andaaz/cache.py",
    "src/andaaz/contracts.py",
    "src/andaaz/evidence.py",
    "src/andaaz/inputs.py",
    "src/andaaz/media.py",
    "src/andaaz/pipeline.py",
    "src/andaaz/proof.py",
    "src/andaaz/scoring.py",
    "src/andaaz/speech.py",
    "src/andaaz/strands_local.py",
    "src/andaaz/study.py",
    "data/sources/jollof.json",
    "data/measure-patterns.json",
    "data/visual-observations.json",
    "docs/evaluation/protocol.md",
    "scripts/benchmark.py",
    "scripts/worksheet.html",
    "pyproject.toml",
    "uv.lock",
)


class Freeze(Record):
    schema_version: Literal["1.0"]
    code_commit: str = Field(pattern=r"^[a-f0-9]{40}$")
    recorded_at: ShortText
    manifest: Identity
    origin: Literal["provisional-ai", "human"]
    labels_sha256: Digest
    references: int = Field(ge=1, le=100)
    files: dict[str, Digest]
    media: Media
    asr_revision: ShortText
    asr_weights: dict[str, Digest]
    provider: ProviderInfo
    text_config_sha256: Digest
    sdk_versions: dict[str, ShortText]


def freeze(
    source: Source,
    media: Media,
    info: ProviderInfo,
    labels: Path,
    code_commit: str,
    recorded_at: str,
) -> Freeze:
    verify_provider(info)
    if source.role != "evaluation" or media.source_sha256 != source.sha256:
        raise ValueError("wrong evaluation inputs")
    sheet = Sheet.model_validate_json(labels.read_bytes())
    identity = Identity(
        source=source.sha256, video=media.video_sha256, start=source.start_ms, end=source.end_ms
    )
    if sheet.manifest != identity:
        raise ValueError("labels refer to another excerpt")
    return Freeze(
        schema_version="1.0",
        code_commit=code_commit,
        recorded_at=recorded_at,
        manifest=identity,
        origin=sheet.origin,
        labels_sha256=digest(labels),
        references=len(sheet.rows),
        files={name: digest(Path(name)) for name in FROZEN_FILES},
        media=media,
        asr_revision=ASR_REVISION,
        asr_weights=ASR_FILES,
        provider=info,
        text_config_sha256=fingerprint(
            TEXT_SYSTEM, TextAnswer.model_json_schema(), info.config_sha256
        ),
        sdk_versions={
            name: version(name)
            for name in ("strands-agents", "ollama", "faster-whisper", "ctranslate2", "pydantic")
        },
    )


class Control(Record):
    status: Literal["valid", "invalid", "timeout", "error"]
    measures: Claims | None

    @model_validator(mode="after")
    def check(self) -> Self:
        if (self.status == "valid") != (self.measures is not None):
            raise ValueError("a failed control cannot supply measures")
        return self


async def text_control(provider: StrandsLocal, line: Utterance, private_file: Path) -> Control:
    """One isolated text-only call. Keep raw, untrusted answers out of public outputs."""
    try:
        async with asyncio.timeout(TIMEOUT_SECONDS):
            raw = await provider.text_only(line)
    except TimeoutError:
        return Control(status="timeout", measures=None)
    except OSError:
        return Control(status="error", measures=None)
    except ValueError:
        return Control(status="invalid", measures=None)
    with private_file.open("x") as handle:
        handle.write(raw)
    try:
        if len(raw.encode()) > MAX_RESPONSE_BYTES:
            raise ValueError("oversize response")
        # Preserve strict tuple handling while rejecting duplicate keys.
        json.loads(raw, object_pairs_hook=unique_fields)
        answer = TextAnswer.model_validate_json(raw)
    except (ValueError, RecursionError):
        return Control(status="invalid", measures=None)
    return Control(status="valid", measures=claims(line.text, answer.measures))


class Trial(Record):
    utterance_index: int = Field(ge=0, lt=200)
    key: Digest
    vision: tuple[Turn, ...] = Field(min_length=1, max_length=2)
    text: Turn
    control: Control


class Run(Record):
    schema_version: Literal["1.0"]
    freeze_sha256: Digest
    commit: str = Field(pattern=r"^[a-f0-9]{40}$")
    started: ShortText
    snapshot_sha256: Digest
    media: Literal["verified-cache"]
    asr: Literal["fresh"]
    stages_ms: dict[str, int]
    peak_rss_kib: int = Field(gt=0)
    process_cpu_ms: int = Field(ge=0)
    calls: tuple[Trial, ...] = Field(max_length=MAX_CUES)
    metered_cost_usd: Literal[0]


def verify_run(run: Run, result: Result, fixed: Freeze, freeze_sha: str, snapshot_sha: str) -> None:
    verify_provider(result.provider)
    asr = result.transcript.provenance
    if (
        run.freeze_sha256 != freeze_sha
        or run.snapshot_sha256 != snapshot_sha
        or result.source.role != "evaluation"
        or result.provider != fixed.provider
        or not isinstance(asr, Asr)
        or asr.audio_sha256 != fixed.media.audio_sha256
        or asr.revision != fixed.asr_revision
        or result.video_sha256 != fixed.manifest.video
        or result.source.sha256 != fixed.manifest.source
        or (result.source.start_ms, result.source.end_ms)
        != (fixed.manifest.start, fixed.manifest.end)
        or any(v < 0 for v in run.stages_ms.values())
    ):
        raise ValueError("study inputs, execution or results do not match freeze")
    for moment, trial in zip(result.moments, run.calls, strict=True):
        line = result.transcript.utterances[moment.utterance_index]
        key = fingerprint(
            result.provider.model_dump(),
            line.model_dump(),
            [s.model_dump() for s in moment.candidates],
        )
        if trial.key != key or trial.utterance_index != moment.utterance_index:
            raise ValueError("wrong request key")
        for turn in (*trial.vision, trial.text):
            if (
                turn.quote_sha256 != sha(line.text)
                or turn.agent != "strands.agent.agent.Agent"
                or turn.adapter != "strands.models.ollama.OllamaModel"
                or turn.image_sha256
                != (() if turn is trial.text else tuple(s.sha256 for s in moment.candidates))
                or (
                    turn.stop == "end_turn"
                    and (
                        turn.cycles != 1
                        or turn.raw_sha256 is None
                        or not turn.input_tokens
                        or not turn.output_tokens
                    )
                )
            ):
                raise ValueError("mismatched turn or missing SDK metrics")
        if (
            (isinstance(moment.alignment, Visual) or moment.alignment.kind == "abstain")
            and trial.vision[-1].stop != "end_turn"
        ) or (trial.control.status == "valid" and trial.text.stop != "end_turn"):
            raise ValueError("missing completed model turn")
