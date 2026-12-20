"""Compact evidence for the private reader. Only the verified speech path is supported."""

import hashlib
import json
import re
from dataclasses import dataclass

from andaaz.card_file import CardFile, assemble
from andaaz.library import Chapter
from andaaz.v1 import Candidates, CueCandidate, Transcript, offsets
from andaaz.v1_cards import CueCard


@dataclass(frozen=True)
class Review:
    chapter: Chapter
    index: bytes
    rows: tuple[bytes | None, ...]


def _encode(**fields: object) -> bytes:
    return json.dumps(fields, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def _line_shifts(chapter: Chapter, doc: Transcript) -> list[int]:
    origin = chapter.origin
    if origin.kind == "DRAFT" and doc.model_id is not None:
        # The intake verifies the full receipt. Its chapter has a display label.
        same_model = (
            re.fullmatch(
                re.escape(doc.model_id) + r" · local draft \((?:auto|ta|hi|en)\) · [a-f0-9]{64}",
                origin.engine or "",
            )
            is not None
        )
    else:
        same_model = origin.kind != "DRAFT" and origin.engine == doc.model_id
    if (
        origin.kind not in ("DRAFT", "HUMAN", "ASR")
        or (origin.kind == "HUMAN") != (doc.source == "HUMAN")
        or origin.proxy != doc.proxy_sha256
        or origin.length_ms != doc.duration_ms
        or origin.offset_ms
        or origin.language != doc.language
        or not same_model
        or (doc.source == "ASR" and origin.revision != doc.model_revision)
    ):
        raise ValueError("different recording or speech source")
    shifts: list[int] = []
    for i, (segment, quote) in enumerate(zip(doc.segments, chapter.quotes, strict=True), 1):
        text = segment.text
        shift = len(text) - len(text.lstrip()) if origin.kind == "DRAFT" else 0
        expected = text.strip() if origin.kind == "DRAFT" else text
        if (
            segment.segment_id != f"s{i:04d}"
            or expected != quote.line.text
            or (segment.start_ms, segment.end_ms) != (quote.line.start_ms, quote.line.end_ms)
            or [
                (w.char_start - shift, w.char_end - shift, w.start_ms, w.end_ms)
                for w in segment.words
            ]
            != [(w.begin, w.finish, w.at_ms, w.end_ms) for w in quote.words]
        ):
            raise ValueError("unmatched source line")
        shifts.append(shift)
    return shifts


def _row(ch: Chapter, cue: CueCandidate, card: CueCard, shifts: list[int], run: str) -> bytes:
    sid, a, _ = offsets(cue.span_ids[0])
    _, _, b = offsets(cue.span_ids[-1])
    line = int(sid[1:]) - 1
    shift = shifts[line]
    if (
        any(offsets(k)[0] != sid for k in cue.span_ids)
        or ch.quotes[line].line.text[a - shift : b - shift] != card.original_quote
    ):
        raise ValueError("unbound card span")
    return _encode(
        run=run,
        speech=ch.speech,
        id=card.cue_id,
        category=card.category,
        spans=cue.span_ids,
        line=line,
        shift=shift,
        begin=a - shift,
        end=b - shift,
        quote=card.original_quote,
        kind=card.transcript_source,
        start=card.start_ms,
        stop=card.end_ms,
        precision=cue.time_precision,
        support=card.support,
        unknowns=[u.reason for u in card.unknowns],
        amount=card.explicit_amounts[0].model_dump(mode="json") if card.explicit_amounts else None,
        window=[cue.window_start_ms, cue.window_end_ms],
        frames=[
            dict(id=f.frame_id, at=f.timestamp_ms, quality=f.visibility_hint)
            for f in cue.candidate_frames
        ],
    )


def review(chapter: Chapter, doc: Transcript, verified: Candidates, report: CardFile) -> Review:
    """Recheck the authorized reader source and the survivors before serialization."""
    shifts = _line_shifts(chapter, doc)
    expected = assemble(chapter.origin.source, doc, verified)
    excluded = {"cue_cards", "ingredients_mentioned", "rejections"}
    if expected.model_dump(exclude=excluded) != report.model_dump(exclude=excluded):
        raise ValueError("unbound card report")
    removed = [r.cue_id for r in report.rejections]
    missing = [card.cue_id for card in expected.cue_cards if card.cue_id in removed]
    survivors = tuple(card for card in expected.cue_cards if card.cue_id not in removed)
    if removed != missing or survivors != report.cue_cards:
        raise ValueError("incorrect survivors")
    run = str(verified.run_id)
    rows = tuple(
        None if card.cue_id in removed else _row(chapter, cue, card, shifts, run)
        for cue, card in zip(verified.cues, expected.cue_cards, strict=True)
    )
    index = _encode(
        version=1,
        source=chapter.origin.source,
        proxy=chapter.origin.proxy,
        speech=chapter.speech,
        run=run,
        omitted=verified.truncated_cues,
        rows=[hashlib.sha256(r).hexdigest() if r is not None else None for r in rows],
    )
    return Review(chapter, index, rows)
