"""Export one redacted record per distinct development decision from verified local calls."""

import json
from typing import Literal

from pydantic import TypeAdapter

from andaaz.contracts import Visual
from andaaz.inputs import digest
from andaaz.proof import sha
from andaaz.strands_local import MAX_TOKENS, Turn
from andaaz.study import Control

from .live import Batch, identifier, provider_info, validate
from .media import BASE, DEV, DOCS, fixed, once
from .trial import trial_requests


def verify_turn(turn: Turn, quote: str, images: tuple[str, ...]) -> None:
    if (
        turn.agent != "strands.agent.agent.Agent"
        or turn.adapter != "strands.models.ollama.OllamaModel"
        or turn.stop != "end_turn"
        or turn.cycles != 1
        or not turn.input_tokens
        or not turn.output_tokens
        or turn.output_tokens > MAX_TOKENS
        or not turn.elapsed_ms
        or turn.quote_sha256 != quote
        or turn.image_sha256 != images
        or turn.raw_sha256 is None
    ):
        raise ValueError("incomplete or displaced execution trace")


def captured(name: str, endpoint: Literal["rc1", "trial"]) -> Batch:
    identity = fixed(name).identity
    locks = TypeAdapter(dict[str, dict[str, str]]).validate_json(
        (DOCS / f"{endpoint}-lock.json").read_bytes()
    )
    key = locks[name]["inputs"]
    path = BASE / name / f"batch-{key}.json"
    if path.is_symlink() or digest(path) != locks[name]["batch"]:
        raise ValueError("private SDK batch changed")
    batch = Batch.model_validate_json(path.read_bytes())
    if (
        batch.requests_sha256 != key
        or batch.provider != provider_info()
        or batch.source != identity.source
        or batch.video != identity.video
    ):
        raise ValueError("source or model changed")
    return batch


def trace() -> None:
    records: list[dict[str, object]] = []
    started: set[str] = set()
    shared = 0
    for name in DEV:
        baseline = captured(name, "rc1")
        trial = captured(name, "trial")
        earlier = {p.vision.key: p for p in baseline.pairs}
        if len(earlier) != len(baseline.pairs) or any(
            p.cached_vision or p.cached_text for p in baseline.pairs
        ):
            raise ValueError("baseline did not contain distinct fresh turns")
        for i, (pair, request) in enumerate(zip(trial.pairs, trial_requests(name), strict=True)):
            prior = earlier.pop(pair.vision.key, None)
            if (
                pair.index != i
                or pair.cached_text != (prior is not None)
                or pair.cached_vision != (prior is not None)
                or (
                    prior
                    and (prior.samples, prior.vision, prior.text)
                    != (pair.samples, pair.vision, pair.text)
                )
            ):
                raise ValueError("cache record mismatch")
            shared += int(prior is not None)
            choice = pair.vision.answer
            if isinstance(choice, Control) or not isinstance(pair.text.answer, Control):
                raise ValueError("mismatched modalities")
            if tuple(s.at_ms for s in pair.samples) != request.times:
                raise ValueError("stale sample times")
            for turn_record, images in ((pair.vision, pair.samples), (pair.text, ())):
                if len(turn_record.turns) != 1:
                    raise ValueError("expected one turn per observation in this locked trial")
                turn = turn_record.turns[0]
                if turn.started in started or turn_record.key != identifier(
                    trial.provider, trial.source, request.line, images
                ):
                    raise ValueError("unbound or duplicate invocation")
                started.add(turn.started)
                verify_turn(turn, sha(request.line.text), tuple(s.sha256 for s in images))
                validate(
                    turn_record, trial.provider, trial.source, request.line, images, BASE / name
                )
            records.append(
                dict(
                    recording=name,
                    rc1_index=prior.index if prior else None,
                    trial_index=i,
                    trial_reuse=pair.cached_vision,
                    candidates_ms=request.times,
                    outcome=choice.kind,
                    selected_id=choice.frame_id if isinstance(choice, Visual) else None,
                    vision_key=pair.vision.key,
                    vision=pair.vision.turns[0].model_dump(),
                    text_key=pair.text.key,
                    text=pair.text.turns[0].model_dump(),
                )
            )
        if earlier:
            raise ValueError("baseline evidence was lost")
    payload = dict(
        provider=provider_info().model_dump(),
        modality="three labelled JPEGs and original quote",
        paired_control="quote only",
        time_unit="ms",
        records=records,
    )
    once(DOCS / "sdk-trace.json", json.dumps(payload, indent=2, allow_nan=False) + "\n")
    print(
        f"{len(records)} unique visual turns and {len(records)} text controls · {shared} reused pairs · {len(started)} validated uncached SDK calls · {digest(DOCS / 'sdk-trace.json')}"
    )


if __name__ == "__main__":
    trace()
