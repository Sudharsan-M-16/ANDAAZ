"""Rebuild cards from verified sources. Changed claims never become a new source of truth."""

import hashlib
import json
from collections.abc import Mapping
from typing import Literal, cast

from pydantic import UUID4, Field

from andaaz.alignment import unique_fields
from andaaz.claims import Answer, IntegrityError, card, unsafe
from andaaz.contracts import Digest, Record
from andaaz.frame_grid import extended_bounds
from andaaz.quantities import INGREDIENTS
from andaaz.statements import derive, tokens
from andaaz.v1 import LIMIT, Amount, Candidates, CueId, Transcript, parse
from andaaz.v1_cards import CueCard, Statement, Violation


class Mention(Record):
    name: Statement
    span_ids: tuple[str, ...] = Field(min_length=1)
    amounts: tuple[Amount, ...]
    amount_status: Literal["NOT_ESTABLISHED", "STATED", "CONFLICTING"]


class Rejection(Record):
    cue_id: CueId | None
    error_codes: tuple[Violation, ...] = Field(min_length=1)
    reason: Statement


class CardFile(Record):
    version: Literal["private-cards-v1"] = "private-cards-v1"
    job_id: str = Field(pattern="^j[0-9a-f]{32}$")
    run_id: UUID4
    source_sha256: Digest
    proxy_sha256: Digest
    transcript_sha256: Digest
    candidates_sha256: Digest
    cue_cards: tuple[CueCard, ...] = Field(max_length=12)
    ingredients_mentioned: tuple[Mention, ...]
    rejections: tuple[Rejection, ...] = Field(max_length=12)


def _mentions(doc: Transcript, cards: tuple[CueCard, ...]) -> tuple[Mention, ...]:
    refs: dict[str, list[str]] = {}
    for s in doc.segments:
        for word, a, b in tokens(s.text):
            if word in INGREDIENTS:
                refs.setdefault(INGREDIENTS[word], []).append(f"{s.segment_id}:{a}-{b}")
    result: list[Mention] = []
    for name, spans in refs.items():
        amounts = tuple(a for c in cards for a in c.explicit_amounts if a.ingredient == name)
        distinct = {(x.value, x.unit) for x in amounts}
        result.append(
            Mention(
                name=name,
                span_ids=tuple(spans),
                amounts=amounts,
                amount_status="NOT_ESTABLISHED"
                if not distinct
                else "STATED"
                if len(distinct) == 1
                else "CONFLICTING",
            )
        )
    return tuple(result)


def _sha(record: Record) -> str:
    return hashlib.sha256(record.model_dump_json().encode()).hexdigest()


def assemble(
    source: Digest,
    doc: Transcript,
    verified: Candidates,
    answers: Mapping[str, Answer] | None = None,
) -> CardFile:
    """Use only candidates already matched to the regenerated JPEG archive."""
    expected = derive(doc, verified.job_id, verified.run_id, draft=doc.source == "ASR")
    if (
        verified.proxy_sha256 != doc.proxy_sha256
        or expected.truncated_cues != verified.truncated_cues
        or len(verified.cues) != len(expected.cues)
        or (answers is not None and not set(answers) <= {c.cue_id for c in verified.cues})
    ):
        raise IntegrityError("V14")
    cards: list[CueCard] = []
    for cue, prior in zip(verified.cues, expected.cues, strict=True):
        base = prior.window_start_ms, prior.window_end_ms
        limits = cue.window_start_ms, cue.window_end_ms
        stripped = cue.model_copy(
            update={"candidate_frames": (), "window_start_ms": base[0], "window_end_ms": base[1]}
        )
        if stripped != prior or (
            limits != base
            and (not cue.needs_visual or limits != extended_bounds(*base, doc.duration_ms))
        ):
            raise IntegrityError("unbound candidate")
        result = card(doc, cue, answers.get(cue.cue_id) if answers is not None else None)
        if parse("cue_card", result.model_dump_json().encode()) != result:
            raise ValueError("invalid generated card")
        cards.append(result)
    return CardFile(
        job_id=verified.job_id,
        run_id=verified.run_id,
        source_sha256=source,
        proxy_sha256=doc.proxy_sha256,
        transcript_sha256=_sha(doc),
        candidates_sha256=_sha(verified),
        cue_cards=tuple(cards),
        ingredients_mentioned=_mentions(doc, tuple(cards)),
        rejections=(),
    )


def _differences(reference: CueCard, received: object) -> tuple[Violation, ...]:
    if not isinstance(received, dict):
        return ("V01",)
    item = cast(dict[str, object], received)
    expected = reference.model_dump(mode="json")
    codes: list[Violation] = []
    for keys, code in FIELDS:
        if any(item.get(k) != expected[k] for k in keys):
            codes.append(code)
    refs = item.get("evidence_refs")
    if isinstance(refs, list):
        entries = cast(list[object], refs)
        if len({json.dumps(x, sort_keys=True) for x in entries}) != len(entries):
            codes.append("V12")
    for key in ("observable_state", "selection_reason"):
        raw = item.get(key)
        if raw != expected[key]:
            failure = unsafe(raw) if isinstance(raw, str) else None
            codes.append(failure or "V10")
    try:
        parsed = parse("cue_card", json.dumps(item, allow_nan=False).encode())
    except (ValueError, RecursionError):
        parsed = None
    if parsed != reference and not codes:
        codes.append("V01")
    return tuple(dict.fromkeys(codes))


FIELDS: tuple[tuple[tuple[str, ...], Violation], ...] = (
    (("cue_id", "order"), "V02"),
    (("selected_frame_id", "candidate_frame_ids"), "V03"),
    (("selected_timestamp_ms",), "V04"),
    (("original_quote", "instruction_text", "evidence_refs", "transcript_source"), "V07"),
    (("explicit_amounts", "review_state"), "V08"),
    (("unknowns",), "V09"),
    (("support", "gesture_shown", "visibility", "provider", "validation"), "V10"),
    (("translation",), "V11"),
    (("start_ms", "end_ms"), "V13"),
)


def quarantine(doc: Transcript, expected: CardFile, saved: bytes) -> CardFile:
    """Check an immutable owner view, returning independently rebuilt survivors only."""
    if _sha(doc) != expected.transcript_sha256 or expected.rejections or len(saved) > LIMIT:
        raise IntegrityError("V14")
    try:
        obj: dict[str, object] = json.loads(saved.decode("utf-8"), object_pairs_hook=unique_fields)
        if type(obj) is not dict:
            raise ValueError("invalid envelope")
        incoming = obj.pop("cue_cards")
        if not isinstance(incoming, list):
            raise ValueError("invalid card collection")
        rows = cast(list[object], incoming)
        # This also rejects nonfinite numbers and a changed ingredient index.
        actual = json.dumps(obj, sort_keys=True, allow_nan=False)
        header = expected.model_dump(mode="json", exclude={"cue_cards"})
        if actual != json.dumps(header, sort_keys=True) or len(rows) != len(expected.cue_cards):
            raise IntegrityError("V14")
        survivors: list[CueCard] = []
        rejections: list[Rejection] = []
        for trusted, row in zip(expected.cue_cards, rows, strict=True):
            if codes := _differences(trusted, row):
                rejections.append(
                    Rejection(
                        cue_id=trusted.cue_id,
                        error_codes=codes,
                        reason="Saved claim differed from verified evidence.",
                    )
                )
            else:
                survivors.append(trusted)
    except (ValueError, KeyError, RecursionError):
        raise IntegrityError("V14") from None
    return expected.model_copy(
        update={
            "cue_cards": tuple(survivors),
            "rejections": tuple(rejections),
            "ingredients_mentioned": _mentions(doc, tuple(survivors)),
        }
    )
