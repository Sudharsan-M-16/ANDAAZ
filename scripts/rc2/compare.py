"""Development-only pooled comparisons. Match inside each recording, never across tapes."""

import json
from collections import Counter
from dataclasses import dataclass, field
from statistics import median
from typing import Literal

from andaaz.contracts import Transcript, Utterance
from andaaz.evidence import detect
from andaaz.media import VIDEO, decoded_times
from andaaz.scoring import SLACK, Annotation, Prediction, error_ms, match, score

from .ablate import nearest
from .assess import cases, prediction, report, reviewed, saved
from .live import Batch, rc1_requests
from .media import BASE, DEV, DOCS, once, references
from .profile import Decode, recording
from .segments import request
from .trial import trial_requests


def visible_loss(row: Annotation, p: Prediction | None, grid: frozenset[int]) -> str:
    """Attribute each visible target to the first barrier to exact selection."""
    if not row.targets:
        raise ValueError("requires a visible target")
    if p is None:
        return "undetected"
    if not grid.issuperset(p.candidates) or any(at % 125 for at in p.candidates):
        raise ValueError("sample outside the decoded eighth-second grid")
    if not any(left < p.end and p.start < right for left, right in row.targets):
        return "outside_speech"
    possible = [t for t in grid if p.start <= t < p.end and error_ms(t, row) == 0]
    if not possible:
        return "no_decoded_frame"
    if not any(t % 125 == 0 for t in possible):
        return "no_eighth_second"
    if not any(t in possible for t in p.candidates):
        return "not_sampled"
    if p.selected is None:
        return p.outcome
    return "exact" if p.selected in possible else "wrong_selection"


def agreement(choice: Prediction) -> Prediction:
    """An offline policy may withhold a pick but cannot transfer a claim to a different image."""
    if choice.selected is None or choice.selected == choice.nearest:
        return choice
    return Prediction.model_validate(
        {**choice.model_dump(), "selected": None, "outcome": "abstain"}
    )


def unmerged(raw: Decode) -> tuple[Prediction, ...]:
    """Timing diagnostic for private-style ASR boundaries on the exact development decode."""
    t = Transcript(
        provenance=raw.provenance,
        source_sha256=raw.source_sha256,
        utterances=tuple(
            Utterance(
                start_ms=round(s.start * 1000), end_ms=round(s.end * 1000), text=s.text.strip()
            )
            for s in raw.segments
        ),
    )
    out: list[Prediction] = []
    for step in detect(t):
        line = t.utterances[step.utterance_index]
        out.append(nearest(line.text, line.start_ms, line.end_ms, request(line, "rc1").times))
    return tuple(out)


@dataclass
class Totals:
    counts: Counter[str] = field(default_factory=lambda: Counter[str]())
    distances: list[int] = field(default_factory=list[int])

    def collect(
        self,
        rows: tuple[Annotation, ...],
        preds: tuple[Prediction, ...],
        system: Literal["nearest", "andaaz", "text_only"],
    ) -> None:
        paired = match(rows, preds)
        s = score(rows, preds)
        result = {"nearest": s.nearest, "andaaz": s.andaaz, "text_only": s.text_only}[system]
        self.counts.update(
            clips=1,
            matches=len(paired),
            predictions=len(preds),
            references=len(rows),
            hidden=sum(not r.targets for r in rows),
            visible=sum(bool(r.targets) for r in rows),
            known_measures=result.reference_measures.count,
            expected_measures=result.reference_measures.total,
            emitted=result.unsupported_measures.total,
            unsupported=result.unsupported_measures.count,
            unquoted=result.unquoted_measures.count,
            unknowns_found=result.unknown_recovery.count,
            unknowns=result.unknown_recovery.total,
            failures=result.provider_failures,
        )
        if system == "text_only":
            return
        if (
            result.timing_hits is None
            or result.within_2s is None
            or result.correct_abstentions is None
        ):
            raise ValueError("incomplete temporal result")
        self.counts.update(
            matched_visible=result.timing_hits.total,
            candidates=s.candidate_recall.count,
            candidates_2s=s.candidates_within_2s.count,
            exact=result.timing_hits.count,
            within_2s=result.within_2s.count,
            selected=result.selected or 0,
            abstained=result.abstentions or 0,
            correct_abstentions=result.correct_abstentions.count,
        )
        for i, j in paired.items():
            when = preds[j].nearest if system == "nearest" else preds[j].selected
            if when is not None and rows[i].targets:
                self.distances.append(error_ms(when, rows[i]))

    def as_dict(self) -> dict[str, object]:
        c = self.counts
        return {
            **c,
            "f1_numerator": 2 * c["matches"],
            "f1_denominator": c["predictions"] + c["references"],
            "median_ms": median(self.distances) if self.distances else None,
            "median_sample_size": len(self.distances) if "selected" in c else None,
        }


def resources(meter: Counter[str], batch: Batch) -> None:
    fresh = [
        t
        for p in batch.pairs
        for cached, call in ((p.cached_text, p.text), (p.cached_vision, p.vision))
        if not cached
        for t in call.turns
    ]
    meter.update(
        partial_wall_ms=batch.elapsed_ms,
        python_cpu_ms=batch.cpu_ms,
        metered_usd=batch.metered_usd,
        frames_checked=sum(len(p.samples) for p in batch.pairs),
        cached_text=sum(p.cached_text for p in batch.pairs),
        cached_vision=sum(p.cached_vision for p in batch.pairs),
        new_turns=len(fresh),
        new_sdk_ms=sum(t.elapsed_ms for t in fresh),
        new_tokens_in=sum(t.input_tokens or 0 for t in fresh),
        new_tokens_out=sum(t.output_tokens or 0 for t in fresh),
    )
    meter["python_peak_rss_kib"] = max(meter["python_peak_rss_kib"], batch.peak_rss_kib)


def compare() -> None:
    pooled: dict[str, Totals] = {}
    batches: dict[str, Counter[str]] = {}
    extra: dict[str, object] = {}
    losses: dict[str, Counter[str]] = {}
    reasons: list[dict[str, object]] = []
    positions: dict[str, Counter[str]] = {}
    stages = Counter[str]()
    for name in DEV:
        sheet = references(name)
        refs = sheet.rows
        grid = decoded_times(BASE / name / VIDEO, sheet.manifest.end - sheet.manifest.start)
        raw = recording(name)
        stages.update(
            asr_wall_ms=raw.elapsed_ms,
            asr_process_cpu_ms=raw.cpu_ms,
            words=sum(len(s.words) for s in raw.segments),
        )
        stages["peak_rss_kib"] = max(stages["peak_rss_kib"], raw.peak_rss_kib)
        outputs = unmerged(raw)
        pooled.setdefault("unmerged_nearest", Totals()).collect(refs, outputs, "nearest")
        extra[name + "_unmerged_nearest"] = cases(refs, outputs)
        original = None
        for variant in ("rc1", "trial"):
            reqs = rc1_requests(name) if variant == "rc1" else trial_requests(name)
            batch = saved(name, reqs, baseline=variant == "rc1")
            if original is not None:
                common = tuple(
                    (p.samples, p.vision, p.text)
                    for p in batch.pairs
                    if p.cached_vision and p.cached_text
                )
                if common != tuple((p.samples, p.vision, p.text) for p in original.pairs):
                    raise ValueError("changed common evidence")
            else:
                original = batch
            resources(batches.setdefault(variant, Counter()), batch)
            predictions = tuple(prediction(p, r) for p, r in zip(batch.pairs, reqs, strict=True))
            grade = reviewed(DOCS / f"{variant}-review.json", name, predictions)
            expected = json.loads((DOCS / f"{variant}-results.json").read_bytes())[name]
            if json.loads(json.dumps(report(batch, refs, predictions, grade))) != expected:
                raise ValueError("stored comparison differs")
            hits = match(refs, predictions)
            counts = positions.setdefault(variant, Counter())
            counts.update(picks=len(predictions))
            for i, row in enumerate(refs):
                if not row.targets:
                    continue
                j = hits.get(i)
                p = predictions[j] if j is not None else None
                reason = visible_loss(row, p, grid)
                losses.setdefault(variant, Counter())[reason] += 1
                reasons.append(
                    dict(system=variant, clip=name, reference=i, prediction=j, stage=reason)
                )
                if p is not None:
                    counts.update(matched_visible=1)
                    for label, at in zip("ABC", p.candidates, strict=True):
                        distance = error_ms(at, row)
                        counts[label + "_exact"] += int(distance == 0)
                        counts[label + "_within_2s"] += int(distance <= SLACK)
            for method in ("text_only", "nearest", "andaaz"):
                pooled.setdefault(variant + "_" + method, Totals()).collect(
                    refs, predictions, method
                )
            strict = tuple(agreement(p) for p in predictions)
            pooled.setdefault(variant + "_agreement", Totals()).collect(refs, strict, "andaaz")
            extra[name + "_" + variant + "_agreement"] = cases(refs, strict)
    summary = dict(
        partition="provisional-ai development",
        systems={n: t.as_dict() for n, t in pooled.items()},
        asr=dict(stages),
        resources=batches,
    )
    once(DOCS / "comparison.json", json.dumps(summary, indent=2, allow_nan=False) + "\n")
    once(DOCS / "diagnostic-cases.json", json.dumps(extra, indent=2, allow_nan=False) + "\n")
    limits = dict(
        partition="post hoc, provisional-ai development",
        visible=losses,
        fixed_position_controls=positions,
        cases=reasons,
    )
    once(DOCS / "reach.json", json.dumps(limits, indent=2, allow_nan=False) + "\n")
    print("Visible targets", json.dumps(losses, sort_keys=True))
    print("Position controls", json.dumps(positions, sort_keys=True))
    for n, t in pooled.items():
        c = t.counts
        print(
            n,
            f"{c['matches']}/{c['references']} matched",
            f"· {c['exact']}/{c['matched_visible']} exact · {c['within_2s']} with slack · {c['selected']} picks"
            if "selected" in c
            else "· no visual output",
        )
    print(json.dumps(batches, sort_keys=True))


if __name__ == "__main__":
    compare()
