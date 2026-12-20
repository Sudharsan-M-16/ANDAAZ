"""One offline, paired development comparison over the private v1 wire formats."""

import csv
import io
from collections import Counter
from hashlib import sha256
from typing import Literal, Self

from pydantic import Field, model_validator

from andaaz.cache import fingerprint
from andaaz.card_file import assemble
from andaaz.claims import Answer, card
from andaaz.contracts import Digest, Record
from andaaz.frame_grid import selected
from andaaz.inspection import VERSION
from andaaz.local import check_partition
from andaaz.v1 import Candidates, CueCandidate, CueId, Label, Labels, ReferenceAmount, Transcript
from andaaz.v1_arrays import Baseline, Line
from andaaz.v1_cards import AlignmentResult, CueCard, Statement
from andaaz.v1_evaluation import Metric, Summary, System
from andaaz.v1_run import Result

type Arm = Literal["andaaz", "baseline_text", "baseline_nearest"]
type Outcome = Literal["missed", "failed", "text", "no_view", "abstained", "selected"]
ARMS: tuple[Arm, ...] = ("andaaz", "baseline_text", "baseline_nearest")
MISSING = {"NOT_STATED", "AMBIGUOUS_GESTURE", "UNRESOLVED_UNIT", "UNRESOLVED_ASSOCIATION"}


class Design(Record):
    source_sha256: Digest
    git_sha: str = Field(pattern=r"^[a-f0-9]{40}$")
    config_hash: Digest
    prompt_hash: Digest
    model_id: Statement
    model_revision: Statement
    text_model_id: Statement
    labels: Labels
    transcript: Transcript
    candidates: Candidates

    @model_validator(mode="after")
    def bound(self) -> Self:
        self.labels.verify(
            clip=self.transcript.proxy_sha256,
            duration_ms=self.transcript.duration_ms,
            role="DEVELOPMENT",
        )
        check_partition(self.source_sha256)
        check_partition(self.transcript.proxy_sha256)
        assemble(self.source_sha256, self.transcript, self.candidates)
        return self

    def digest(self) -> str:
        return fingerprint("paired-v1", VERSION, self.model_dump(mode="json"))


class Comparison(Record):
    design: Design
    result: Result | None
    baseline_text: Baseline
    text_failures: tuple[CueId, ...] = Field(max_length=12)

    def verify(self, expected: Digest) -> None:
        d = self.design
        if d.digest() != expected:
            raise ValueError("changed evaluation plan")
        ids = tuple(c.cue_id for c in d.candidates.cues)
        failed = set(self.text_failures)
        if len(failed) != len(self.text_failures) or not failed.issubset(ids):
            raise ValueError("incorrect failed controls")
        self.baseline_text.verify(tuple(i for i in ids if i not in failed))
        r = self.result
        if r is None:
            return
        cues = d.candidates
        trace = r.trace
        if (
            r.run_id != cues.run_id
            or r.job_id != cues.job_id
            or r.pipeline_version != VERSION
            or r.source.sha256 != d.source_sha256
            or r.source.proxy_sha256 != d.transcript.proxy_sha256
            or r.source.duration_ms != d.transcript.duration_ms
            or r.source.language != d.transcript.language
            or r.source.transcript_source != d.transcript.source
            or r.stats.truncated_cues != cues.truncated_cues
            or trace.git_sha != d.git_sha
            or trace.config_hash != d.config_hash
            or trace.prompt_hash != d.prompt_hash
            or trace.model_id != d.model_id
            or trace.model_revision != d.model_revision
            or trace.route != "C"
        ):
            raise ValueError("unpaired run")
        _assets(d, r)
        cards = {c.cue_id: c for c in r.recipe.cue_cards}
        rejected = {p.cue_id for p in r.rejections}
        if set(ids) != set(cards) | rejected:
            raise ValueError("unaccounted predictions")
        for cue in cues.cues:
            if cue.cue_id in cards:
                _binding(d.transcript, r, cue, cards[cue.cue_id])


def _assets(d: Design, r: Result) -> None:
    prefix = f"private/{r.job_id}/{r.run_id}/"
    expected = {
        prefix + key: sha256(body.model_dump_json().encode()).hexdigest()
        for key, body in (("candidates.json", d.candidates), ("transcript.json", d.transcript))
    }
    for cue in d.candidates.cues:
        for f in cue.candidate_frames:
            if (
                f.storage_key != prefix + f"model/{f.frame_id}.jpg"
                or f.display_asset_id != f.frame_id
            ):
                raise ValueError("wrong image location")
            expected[f.storage_key] = f.model_sha256
            expected[prefix + f"display/{f.frame_id}.jpg"] = f.sha256
    if {a.key: a.sha256 for a in r.assets} != expected:
        raise ValueError("changed study material")


def _binding(doc: Transcript, result: Result, cue: CueCandidate, item: CueCard) -> None:
    """Rebuild the statement and any accepted decision from the frozen source."""
    attempts = [c for c in result.trace.calls if c.cue_id == cue.cue_id]
    ready = selected(cue)[0] == "READY"
    if ready != bool(attempts):
        raise ValueError("missing call or unexpected visual inference")
    provider = item.provider
    if not attempts:
        if item != card(doc, cue):
            raise ValueError("changed nonvisual card")
        return
    call = attempts[-1]
    if (
        not provider
        or provider.tokens_in != call.input_tokens
        or provider.tokens_out != call.output_tokens
        or provider.latency_ms != call.latency_ms
    ):
        raise ValueError("changed usage")
    if call.status in ("FAILED", "UNKNOWN_TIMEOUT"):
        base = card(doc, cue)
        if (
            item.selected_frame_id
            or item.visibility is not None
            or item.explicit_amounts != base.explicit_amounts
            or item.original_quote != base.original_quote
            or item.candidate_frame_ids != base.candidate_frame_ids
            or not any(u.reason in ("ALIGNMENT_FAILED", "VALIDATION_FAILED") for u in item.unknowns)
        ):
            raise ValueError("failed reply cannot support a decision")
        return
    if not item.visibility or not item.gesture_shown or not item.selection_reason:
        raise ValueError("missing validated decision")
    choice = AlignmentResult(
        cue_id=item.cue_id,
        selected_frame_id=item.selected_frame_id,
        observable_state=item.observable_state,
        visibility=item.visibility,
        gesture_shown=item.gesture_shown,
        reason=item.selection_reason,
    )
    if not item.validation.passed or item != card(
        doc, cue, Answer(choice.model_dump_json().encode(), provider)
    ):
        raise ValueError("different or unbound response")


def match(labels: tuple[Label, ...], cues: tuple[CueCandidate, ...]) -> dict[int, int]:
    """Same ordering as the original speech match, supporting expanded image windows."""
    edges: list[tuple[int, int, int, int]] = []
    for i, label in enumerate(labels):
        for j, cue in enumerate(cues):
            distance = abs(label.quote_start_ms - cue.start_ms)
            overlap = max(
                0, min(label.quote_end_ms, cue.end_ms) - max(label.quote_start_ms, cue.start_ms)
            )
            if overlap or distance <= 2000:
                edges.append((distance, -overlap, i, j))
    used: dict[int, int] = {}
    for _, _, i, j in sorted(edges):
        if i not in used and j not in used.values():
            used[i] = j
    return used


class Case(Record):
    system: Arm
    label_index: int | None
    cue_index: int | None
    outcome: Outcome
    category_match: bool | None
    visible: bool
    hidden: bool
    candidate_ms_error: int | None
    selected_ms: int | None
    distance_ms: int | None
    required_amounts: int
    returned_amounts: int
    matched_amounts: int
    unknown_required: bool
    unknown_recovered: bool


def _distance(t: int, label: Label) -> int:
    # Discrete, half-open target intervals.
    return min(max(a - t, t - b + 1, 0) for a, b in label.target_intervals)


def _quantity(a: ReferenceAmount) -> tuple[str, str, str]:
    return a.ingredient, a.value, a.unit


def _decision(
    arm: Arm, cue: CueCandidate, points: tuple[int, ...], item: CueCard | None, line: Line | None
) -> tuple[Outcome, int | None, tuple[ReferenceAmount, ...]]:
    if arm == "baseline_text":
        return ("text", None, line.amounts) if line else ("failed", None, ())
    if arm == "baseline_nearest":
        if not points:
            return "no_view", None, cue.explicit_amounts
        at = min(points, key=lambda t: (abs(2 * t - cue.start_ms - cue.end_ms), t))
        return "selected", at, cue.explicit_amounts
    if (
        item is None
        or not item.validation.passed
        or any(u.reason in ("ALIGNMENT_FAILED", "VALIDATION_FAILED") for u in item.unknowns)
    ):
        return "failed", None, ()
    if item.selected_timestamp_ms is not None:
        return "selected", item.selected_timestamp_ms, item.explicit_amounts
    return ("abstained" if item.visibility == "UNCLEAR" else "no_view"), None, item.explicit_amounts


def _case(trial: Comparison, arm: Arm, i: int | None, j: int | None) -> Case:
    ref = trial.design.labels.labels[i] if i is not None else None
    cue = trial.design.candidates.cues[j] if j is not None else None
    points: tuple[int, ...] = ()
    outcome: Outcome = "missed"
    at: int | None = None
    amounts: tuple[ReferenceAmount, ...] = ()
    if cue:
        ids = selected(cue)[1]
        points = tuple(f.timestamp_ms for f in cue.candidate_frames if f.frame_id in ids)
        cards = trial.result.recipe.cue_cards if trial.result else ()
        item = next((c for c in cards if c.cue_id == cue.cue_id), None)
        line = next((v for v in trial.baseline_text.root if v.cue_id == cue.cue_id), None)
        outcome, at, amounts = _decision(arm, cue, points, item, line)
    given = Counter(map(_quantity, amounts))
    expected = Counter(map(_quantity, ref.explicit_amounts if ref else ()))
    unknown = bool(ref and MISSING.intersection(ref.expected_unknown))
    return Case(
        system=arm,
        label_index=i + 1 if i is not None else None,
        cue_index=j + 1 if j is not None else None,
        outcome=outcome,
        category_match=cue.category == ref.category if ref and cue else None,
        visible=bool(ref and ref.alignable),
        hidden=bool(ref and ref.needs_visual and not ref.alignable),
        candidate_ms_error=min((_distance(t, ref) for t in points), default=None)
        if ref and ref.alignable and arm != "baseline_text"
        else None,
        selected_ms=at,
        distance_ms=_distance(at, ref) if at is not None and ref and ref.alignable else None,
        required_amounts=expected.total(),
        returned_amounts=given.total(),
        matched_amounts=(given & expected).total(),
        unknown_required=unknown,
        unknown_recovered=unknown and outcome not in ("missed", "failed") and not amounts,
    )


def cases_csv(rows: tuple[Case, ...]) -> str:
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=list(Case.model_fields), lineterminator="\n")
    writer.writeheader()
    for case in rows:
        writer.writerow(case.model_dump())
    return output.getvalue()


def _ratio(name: str, n: int, d: int, *, applicable: bool = True) -> Metric:
    return Metric(
        name=name,
        unit="ratio",
        numerator=n if applicable else None,
        denominator=d if applicable else None,
        value=n / d if applicable and d else None,
        notes="" if applicable else "Not applicable to text",
    )


def _count(name: str, n: int) -> Metric:
    return Metric(name=name, unit="count", numerator=None, denominator=None, value=n, notes="")


def _system(trial: Comparison, arm: Arm, rows: tuple[Case, ...]) -> System:
    design = trial.design
    images = arm != "baseline_text"
    selected_count = sum(c.selected_ms is not None for c in rows)
    matched = sum(c.category_match is not None for c in rows)
    labels = len(design.labels.labels)
    predictions = len(design.candidates.cues)
    visible = sum(c.visible for c in rows)
    hits = sum(c.distance_ms == 0 for c in rows)
    correct = sum(c.matched_amounts for c in rows)
    expected = sum(c.required_amounts for c in rows)
    returned = sum(c.returned_amounts for c in rows)
    metrics = (
        _ratio("cue_precision", matched, predictions),
        _ratio("cue_recall", matched, labels),
        _ratio("cue_f1", 2 * matched, labels + predictions),
        _ratio("category_accuracy", sum(c.category_match is True for c in rows), matched),
        _count("missed", labels - matched),
        _count("extra", predictions - matched),
        _count("truncated", design.candidates.truncated_cues),
        _count("failures", sum(c.outcome == "failed" for c in rows)),
        _ratio("amount_precision", correct, returned),
        _ratio("amount_recall", correct, expected),
        _count("unmatched_amounts", returned - correct),
        _ratio(
            "unknown_recall",
            sum(c.unknown_recovered for c in rows),
            sum(c.unknown_required for c in rows),
        ),
        _ratio(
            "candidate_coverage",
            sum(c.candidate_ms_error == 0 for c in rows),
            visible,
            applicable=images,
        ),
        _ratio("on_time", hits, visible, applicable=images),
        _ratio(
            "within_2s",
            sum(c.distance_ms is not None and c.distance_ms <= 2000 for c in rows),
            visible,
            applicable=images,
        ),
        _ratio("selected_precision", hits, selected_count, applicable=images),
        _ratio(
            "hidden_abstention",
            sum(c.hidden and c.outcome == "abstained" for c in rows),
            sum(c.hidden for c in rows),
            applicable=images,
        ),
    )
    if images:
        metrics += (
            _count("hidden_selected", sum(c.hidden and c.selected_ms is not None for c in rows)),
            _count("missed_hidden", sum(c.hidden and c.outcome == "missed" for c in rows)),
            _count(
                "visible_without_view",
                sum(c.visible and c.candidate_ms_error is None for c in rows),
            ),
            _count(
                "selected_extra",
                sum(c.label_index is None and c.selected_ms is not None for c in rows),
            ),
        )
    model = {
        "andaaz": design.model_id,
        "baseline_text": design.text_model_id,
        "baseline_nearest": None,
    }[arm]
    return System(
        system=arm,
        model_id=fingerprint(model) if model else None,
        run_ids=(design.candidates.run_id,),
        metrics=metrics,
    )


def assess(trial: Comparison, expected: Digest) -> tuple[Summary, tuple[Case, ...]]:
    trial.verify(expected)
    d = trial.design
    labels, cues = d.labels.labels, d.candidates.cues
    pairs = match(labels, cues)
    cases: list[Case] = []
    systems: list[System] = []
    for arm in ARMS:
        rows = tuple(_case(trial, arm, i, pairs.get(i)) for i in range(len(labels))) + tuple(
            _case(trial, arm, None, j) for j in range(len(cues)) if j not in pairs.values()
        )
        systems.append(_system(trial, arm, rows))
        cases.extend(rows)
    summary = Summary(
        schema_version="1.0",
        freeze_hash=expected,
        dataset_version="development-" + expected[:16],
        git_sha=d.git_sha,
        config_hash=d.config_hash,
        systems=tuple(systems),
        limitations=(
            "Development only. One recording with a shared detector and no independent accuracy claim.",
            "Times use half-open intervals. A time hit alone cannot establish visual relevance.",
            "Amounts are exact ingredient, canonical value and unit triples. Generated prose is not assessed.",
            "Model names are digests. The run ID identifies the shared candidate set.",
        ),
    )
    return summary, tuple(cases)
