"""Recheck an entire local batch against ASR, frames, provider traces and locked labels."""

import json
from collections.abc import Sequence
from pathlib import Path
from typing import Literal, NamedTuple

from pydantic import TypeAdapter

from andaaz.cache import fingerprint
from andaaz.contracts import Spoken, Visual
from andaaz.evidence import amounts
from andaaz.inputs import digest
from andaaz.media import VIDEO, decoded_times
from andaaz.proof import sha
from andaaz.scoring import Annotation, Prediction, Scores, claims, error_ms, match, score
from andaaz.study import Control

from .live import Batch, Pair, Request, provider_info, rc1_requests, sample, validate
from .media import BASE, DEV, DOCS, fixed, once, references
from .trial import trial_requests


class Review(NamedTuple):
    at: int | None
    relevant: bool | None
    supported: bool | None
    reason: str


def saved(name: str, requests: Sequence[Request], *, baseline: bool) -> Batch:
    dev = fixed(name)
    folder = BASE / name
    identity = dev.identity
    expected = provider_info()
    key = fingerprint(
        identity.model_dump(), expected.model_dump(), [r.model_dump() for r in requests]
    )
    path = folder / f"batch-{key}.json"
    lockfile = "rc1-lock.json" if baseline else "trial-lock.json"
    lock = TypeAdapter(dict[str, dict[str, str]]).validate_json((DOCS / lockfile).read_bytes())[
        name
    ]
    if (
        key != lock["inputs"]
        or path.is_symlink()
        or digest(path) != lock["batch"]
        or digest(folder / "word-timings.json") != lock["decode"]
    ):
        raise ValueError("locked input or SDK batch changed")
    batch = Batch.model_validate_json(path.read_bytes())
    if (
        batch.requests_sha256 != key
        or batch.video != identity.video
        or batch.source != identity.source
        or batch.provider != expected
        or digest(folder / VIDEO) != batch.video
    ):
        raise ValueError("wrong media or configuration")
    grid = decoded_times(folder / VIDEO, identity.end - identity.start)
    for i, (pair, req) in enumerate(zip(batch.pairs, requests, strict=True)):
        if (
            pair.index != i
            or sha(req.line.text) != pair.quote_sha256
            or sample(req, folder, batch.source, grid) != pair.samples
        ):
            raise ValueError("invalid reference")
        validate(pair.vision, batch.provider, batch.source, req.line, pair.samples, folder)
        validate(pair.text, batch.provider, batch.source, req.line, (), folder)
    return batch


def prediction(pair: Pair, request: Request) -> Prediction:
    answer = pair.vision.answer
    control = pair.text.answer
    if isinstance(answer, Control) or not isinstance(control, Control):
        raise ValueError("mismatched systems")
    at = None
    if isinstance(answer, Visual):
        at = next(f.at_ms for f in pair.samples if f.frame_id == answer.frame_id)
    text = request.line.text
    return Prediction(
        start=request.line.start_ms,
        end=request.line.end_ms,
        candidates=request.times,
        selected=at,
        outcome=answer.kind,
        measured=claims(text, tuple(m.quote for m in amounts(text) if isinstance(m, Spoken))),
        text=control.measures,
    )


def reviewed(path: Path, name: str, outputs: tuple[Prediction, ...]) -> list[Review]:
    raw = json.loads(path.read_bytes())
    if raw["origin"] != "provisional-ai":
        raise ValueError("unreviewed origin")
    reviews = TypeAdapter(list[Review]).validate_python(raw[name])
    for row, p in zip(reviews, outputs, strict=True):
        if (
            p.selected != row.at
            or (row.at is None) != (row.relevant is None)
            or (row.at is None) != (row.supported is None)
            or not row.reason.strip()
        ):
            raise ValueError("selection and grade disagree")
    return reviews


def cases(rows: tuple[Annotation, ...], outputs: tuple[Prediction, ...]) -> list[dict[str, object]]:
    hits = match(rows, outputs)
    ordered = [(i, hits.get(i)) for i in range(len(rows))]
    all_rows: list[tuple[int | None, int | None]] = list(ordered)
    all_rows.extend((None, j) for j in range(len(outputs)) if j not in hits.values())
    result: list[dict[str, object]] = []
    for i, j in all_rows:
        item: dict[str, object] = {"reference": i, "prediction": j}
        if i is not None:
            r = rows[i]
            item.update(
                speech_ms=[r.start, r.end],
                target_ms=r.targets,
                visibility=r.visible,
                measures=len(r.measures),
                unknown=r.unknown,
            )
        if j is not None:
            p = outputs[j]
            item.update(
                asr_ms=[p.start, p.end],
                candidates_ms=p.candidates,
                selected_ms=p.selected,
                nearest_ms=p.nearest,
                outcome=p.outcome,
                spoken_measures=p.measured.count,
                text_measures=p.text.count if p.text else None,
            )
            if i is not None and rows[i].targets:
                item.update(
                    candidate_error_ms=min(error_ms(t, rows[i]) for t in p.candidates),
                    nearest_error_ms=error_ms(p.nearest, rows[i]),
                    selected_error_ms=error_ms(p.selected, rows[i])
                    if p.selected is not None
                    else None,
                )
        result.append(item)
    return result


def compact(s: Scores) -> str:
    def count(value: object) -> str:
        from andaaz.scoring import Fraction

        return f"{value.count}/{value.total}" if isinstance(value, Fraction) else "N/A"

    return (
        f"matched {count(s.cue_precision)} predictions, {count(s.cue_recall)} references · "
        f"candidates {count(s.candidate_recall)} · nearest {count(s.nearest.timing_hits)} · "
        f"vision {count(s.andaaz.timing_hits)} · within 2s {count(s.andaaz.within_2s)}"
    )


def report(
    batch: Batch,
    rows: tuple[Annotation, ...],
    outputs: tuple[Prediction, ...],
    assessments: Sequence[Review],
) -> dict[str, object]:
    vision = [t for p in batch.pairs for t in p.vision.turns]
    text = [t for p in batch.pairs for t in p.text.turns]
    measured = score(rows, outputs)
    selected = sum(p.selected is not None for p in outputs)
    supported = sum(r.supported is True for r in assessments)
    relevant = sum(r.relevant is True for r in assessments)
    print(
        f"{compact(measured)} · provisional relevance {relevant}/{selected} · supported descriptions {supported}/{selected}"
    )
    return dict(
        scores=measured.model_dump(),
        visible=sum(bool(r.targets) for r in rows),
        semantic={
            "origin": "provisional-ai",
            "selected": selected,
            "relevant": relevant,
            "supported": supported,
        },
        resources=dict(
            elapsed_ms=batch.elapsed_ms,
            python_cpu_ms=batch.cpu_ms,
            peak_python_rss_kib=batch.peak_rss_kib,
            vision_turns=len(vision),
            text_turns=len(text),
            cached_vision=sum(p.cached_vision for p in batch.pairs),
            cached_text=sum(p.cached_text for p in batch.pairs),
            vision_sdk_ms=sum(t.elapsed_ms for t in vision),
            text_sdk_ms=sum(t.elapsed_ms for t in text),
            tokens_in=sum(t.input_tokens or 0 for t in vision + text),
            tokens_out=sum(t.output_tokens or 0 for t in vision + text),
            metered_usd=batch.metered_usd,
        ),
        verified_frames=sum(len(p.samples) for p in batch.pairs),
        requests_sha256=batch.requests_sha256,
        cases=cases(rows, outputs),
    )


def compare(system: Literal["rc1", "trial"]) -> None:
    data: dict[str, object] = {}
    for name in DEV:
        requests = rc1_requests(name) if system == "rc1" else trial_requests(name)
        batch = saved(name, requests, baseline=system == "rc1")
        outputs = tuple(prediction(p, r) for p, r in zip(batch.pairs, requests, strict=True))
        grades = reviewed(DOCS / f"{system}-review.json", name, outputs)
        print(name, end=" · ")
        data[name] = report(batch, references(name).rows, outputs, grades)
    once(DOCS / f"{system}-results.json", json.dumps(data, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    compare("rc1")
