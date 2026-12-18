"""Offline binding of a real Strands turn to recorded text, pictures and decisions."""

import hashlib
from datetime import datetime, timedelta
from importlib.metadata import version
from pathlib import Path
from typing import Literal

from pydantic import Field

from andaaz.alignment import parse_answer
from andaaz.cache import fingerprint
from andaaz.contracts import Digest, ProviderInfo, Record, Sample, Utterance, Visual
from andaaz.evidence import Result
from andaaz.inputs import development_source, digest
from andaaz.pipeline import SNAPSHOT
from andaaz.strands_local import MODEL, PROMPT_VERSION, Turn, vision_config

PROOF = Path("docs/evaluation/strands-proof.json")
ORIGINAL = "22363179c6a7ddfe0f6e664c9ad040d774f1ec3ac3994a37a59985eef44ad9cb"
CAPTURE = "5425ce2ef0f4f27f4e4870da73d94ba1d03d1994a7955a8940696393dd55f0a4"


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def verify_provider(info: ProviderInfo) -> None:
    if (
        info.route != f"strands-agents {version('strands-agents')} / Ollama"
        or info.model != MODEL
        or info.prompt_version != PROMPT_VERSION
        or info.config_sha256 != vision_config()
    ):
        raise ValueError("the installed Strands route does not match the recorded configuration")


def check_turn(turn: Turn, line: Utterance, samples: tuple[Sample, ...], raw: str) -> None:
    if (
        turn.agent != "strands.agent.agent.Agent"
        or turn.adapter != "strands.models.ollama.OllamaModel"
        or turn.quote_sha256 != sha(line.text)
        or turn.image_sha256 != tuple(s.sha256 for s in samples)
        or turn.stop != "end_turn"
        or turn.cycles != 1
        or turn.elapsed_ms <= 0
        or not turn.input_tokens
        or not turn.output_tokens
        or turn.raw_sha256 != sha(raw)
    ):
        raise ValueError("unverified SDK invocation or mismatched request/response")


class Probe(Record):
    turn: Turn
    response: str = Field(min_length=1, max_length=1024)
    selected_ms: int = Field(ge=0)


class Proof(Record):
    schema_version: Literal["1.0"]
    execution: Literal["fresh"]
    commit: str = Field(pattern=r"^[a-f0-9]{40}$")
    snapshot_sha256: Digest
    provider: ProviderInfo
    forward: Probe
    reversed: Probe


def verify_proof(proof: Proof, result: Result, snapshot_sha: str) -> None:
    verify_provider(proof.provider)
    if proof.snapshot_sha256 != snapshot_sha or proof.provider != result.provider:
        raise ValueError("proof belongs to a different lesson or model")
    moment = next(m for m in result.moments if m.cue == "hydrate")
    line = result.transcript.utterances[moment.utterance_index]
    first = datetime.fromisoformat(proof.forward.turn.started)
    second = datetime.fromisoformat(proof.reversed.turn.started)
    if second < first + timedelta(milliseconds=proof.forward.turn.elapsed_ms - 1):
        raise ValueError("invalid or overlapping invocation times")
    for probe, order in (
        (proof.forward, moment.candidates),
        (proof.reversed, moment.candidates[::-1]),
    ):
        check_turn(probe.turn, line, order, probe.response)
        choice = parse_answer(probe.response)
        if not isinstance(choice, Visual):
            raise ValueError("no positive selection on the proof cue")
        selected = order["ABC".index(choice.frame_id)]
        if selected.at_ms != probe.selected_ms:
            raise ValueError("answer does not resolve to the recorded sample")
    if parse_answer(proof.forward.response) != moment.alignment:
        raise ValueError("first selection differs from the archive")


def verify_original(result: Result, snapshot_sha: str, receipt: Path) -> None:
    """Recompute every original cache key and require a real call for each."""
    if digest(receipt) != ORIGINAL or result.source != development_source():
        raise ValueError("unexpected original execution receipt or source")
    logs = receipt.read_text().splitlines()
    if f"vision={result.provider.model_dump_json()}" not in logs or not logs[-1].endswith(
        f"sha256={snapshot_sha}"
    ):
        raise ValueError("original execution did not produce this snapshot")
    for moment in result.moments:
        line = result.transcript.utterances[moment.utterance_index]
        key = fingerprint(
            result.provider.model_dump(),
            line.model_dump(),
            [s.model_dump() for s in moment.candidates],
        )
        expected = f"{moment.cue} key={key} calls=1 {moment.alignment.model_dump_json()}"
        if logs.count(expected) != 1:
            raise ValueError("cue lacks a unique live call in the original receipt")


def verify_archive() -> Proof:
    receipt = Path(f"evidence/{CAPTURE}.txt")
    if digest(receipt) != CAPTURE or not receipt.read_text().rstrip().endswith(
        f"sha256={digest(PROOF)}"
    ):
        raise ValueError("probe is missing its original execution receipt")
    result = Result.model_validate_json(SNAPSHOT.read_bytes())
    proof = Proof.model_validate_json(PROOF.read_bytes())
    snapshot_sha = digest(SNAPSHOT)
    verify_original(result, snapshot_sha, Path(f"evidence/{ORIGINAL}.txt"))
    verify_proof(proof, result, snapshot_sha)
    return proof
