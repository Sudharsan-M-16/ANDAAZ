"""Ground a bounded cue inventory in an unchanged v1 transcript. No vision or network."""

import unicodedata
from dataclasses import dataclass, replace
from uuid import UUID

from andaaz.dictation import Receipt, Response
from andaaz.library import Chapter
from andaaz.quantities import LINE_END, normalize, stated
from andaaz.v1 import (
    VISUAL,
    Amount,
    Candidates,
    Category,
    CueCandidate,
    Segment,
    Transcript,
    Word,
    offsets,
)

VERSION = "local-statements-1"
PHRASES: dict[Category, str] = {
    "DEICTIC_QUANTITY": "this much|that much|a little|a pinch|handful|some|இந்த அளவு|இவ்வளவு|கொஞ்சம்|konjam|indha alavu|ivvalavu|ivalo|koncham|इतना|इतनी|थोड़ा सा|थोड़ी सी|अंदाज़ से|itna|itni|thoda sa|thodi si|andaz se",
    "DEICTIC_STATE": "like this|this colour|this color|this consistency|like that|இப்படி|இந்த மாதிரி|இது மாதிரி|ippadi|ipdi|indha maari|idhu maari|idhu mathiri|ऐसे|ऐसा|इस तरह|ऐसा रंग|aise|aisa|is tarah|aisa rang",
    "STATE": "thicken|thickens|thick|golden brown|colour changes|color changes|leaves the sides|ghee separates|bubbles|simmer|கெட்டியாக|நிறம் மாறும்|நெய் பிரியும்|பொங்கி வரும்|kettiya|gettiya|niram maarum|nei piriyum|pongi varum|गाढ़ा|रंग बदलना|घी अलग|घी छोड़ने लगे|gaadha|gadha|rang badle|ghee alag|ghee chhodne lage",
    "EXPLICIT_QUANTITY": "",
    "TIMING": "minute|minutes|second|seconds|hour|hours|whistle|whistles|நிமிடம்|வினாடி|விசில்|nimidam|nimisham|visil|मिनट|सेकंड|सीटी|seeti|siti",
    "SOUND_SMELL": "splutter|sizzle|aroma|smell|வாசனை|கடுகு வெடிக்கும்|vaasanai|kadugu vedikkum|खुशबू|महक|चटकना|khushboo|mehak|chatakna",
}
PRIORITY = tuple(PHRASES)
LEXICON: dict[tuple[str, ...], Category] = {
    tuple(normalize(p).split()): category
    for category, phrases in PHRASES.items()
    for p in phrases.split("|")
    if p
}
LONGEST = max(map(len, LEXICON))


@dataclass(frozen=True)
class Match:
    category: Category
    segment: Segment
    spans: tuple[tuple[int, int], ...]
    start: int
    stop: int
    timed: bool
    low: bool
    amount: Amount | None

    @property
    def priority(self) -> int:
        return PRIORITY.index(self.category)


def tokens(text: str) -> list[tuple[str, int, int]]:
    # Indic combining marks are part of words. Match on NFC only after finding
    # original boundaries so that contractions never shift the recorded offsets.
    result: list[tuple[str, int, int]] = []
    start = None
    for i, c in enumerate(text + " "):
        if c in "\u200c\u200d" or unicodedata.category(c)[0] in "LMN":
            if start is None:
                start = i
        elif start is not None:
            token = normalize(text[start:i])
            if token:
                result.append((token, start, i))
            start = None
    return result


def _hit(
    s: Segment, kind: Category, a: int, b: int, low: bool, amount: Amount | None = None
) -> Match:
    words = [w for w in s.words if w.char_start < b and w.char_end > a]
    start, stop = s.start_ms, s.end_ms
    if words:
        at = a
        for w in words:
            if tokens(s.text[at : w.char_start]):
                break
            at = w.char_end
        else:
            if not tokens(s.text[at:b]):
                return Match(
                    kind, s, ((a, b),), words[0].start_ms, words[-1].end_ms, True, low, amount
                )
    return Match(kind, s, ((a, b),), start, stop, False, low, amount)


def _matches(s: Segment, low: bool, allow: bool) -> list[Match]:
    found: list[Match] = []
    words = tokens(s.text)
    keys = [t[0] for t in words]
    timing = False
    i = 0
    while i < len(words):
        for n in range(min(LONGEST, len(words) - i), 0, -1):
            category = LEXICON.get(tuple(keys[i : i + n]))
            if category is not None:
                if category == "TIMING":
                    # Quote the full line once, including qualifiers and alternatives.
                    if not timing:
                        found.append(_hit(s, category, 0, len(s.text), low))
                        timing = True
                else:
                    found.append(_hit(s, category, words[i][1], words[i + n - 1][2], low))
                i += n
                break
        else:
            i += 1
    if allow and not low:
        for a in stated(s):
            if a.source_span_id is None:
                raise ValueError("missing original measurement")
            _, begin, end = offsets(a.source_span_id)
            found.append(_hit(s, "EXPLICIT_QUANTITY", begin, end, False, a))
    return found


def _merge(matches: list[Match]) -> list[Match]:
    result: list[Match] = []
    for visual in (True, False):
        last: Match | None = None
        for item in matches:
            if (item.category in VISUAL) != visual:
                continue
            if (
                last
                and item.start - last.stop <= 1000
                and not (item.amount and last.amount)
                and last.spans[-1][1] <= item.spans[0][0]
            ):
                last = replace(
                    last if last.priority <= item.priority else item,
                    spans=last.spans + item.spans,
                    start=min(last.start, item.start),
                    stop=max(last.stop, item.stop),
                    timed=last.timed and item.timed,
                    amount=last.amount or item.amount,
                )
                result[-1] = last
            else:
                result.append(item)
                last = item
    return result


def _candidate(m: Match, n: int, duration: int) -> CueCandidate:
    start = max(0, m.start - 3000)
    stop = min(duration, m.stop + 5000)
    if stop - start > 12000:
        start = max(0, min(duration - 12000, (m.start + m.stop) // 2 - 6000))
        stop = start + 12000
    return CueCandidate(
        cue_id=f"c{n:02d}",
        order=n,
        category=m.category,
        needs_visual=m.category in VISUAL,
        original_quote=m.segment.text[m.spans[0][0] : m.spans[-1][1]],
        span_ids=tuple(f"{m.segment.segment_id}:{a}-{b}" for a, b in m.spans),
        start_ms=m.start,
        end_ms=m.stop,
        window_start_ms=start,
        window_end_ms=stop,
        time_precision="WORD" if m.timed else "SEGMENT",
        asr_low_confidence=m.low,
        explicit_amounts=(m.amount,) if m.amount else (),
        candidate_frames=(),
        detector_version=VERSION,
    )


def detected(doc: Transcript, *, draft: bool) -> tuple[list[Match], int]:
    matches: list[Match] = []
    for i, s in enumerate(doc.segments):
        low = doc.source == "ASR" and s.uncertain()
        # An adjacent fragment could negate, condition or qualify the line.
        complete = (i == 0 or LINE_END.search(doc.segments[i - 1].text) is not None) and (
            i + 1 == len(doc.segments) or LINE_END.search(s.text) is not None
        )
        matches.extend(_merge(_matches(s, low, complete and not draft)))
    best = sorted(matches, key=lambda m: (m.priority, m.start, m.spans[0][0]))[:12]
    best.sort(key=lambda m: (m.start, m.spans[0][0]))
    return best, len(matches) - len(best)


def derive(doc: Transcript, job: str, run: UUID, *, draft: bool = False) -> Candidates:
    best, omitted = detected(doc, draft=draft)
    return Candidates(
        schema_version="1.0",
        job_id=job,
        run_id=run,
        proxy_sha256=doc.proxy_sha256,
        truncated_cues=omitted,
        cues=tuple(_candidate(m, i, doc.duration_ms) for i, m in enumerate(best, 1)),
    )


def verify(
    doc: Transcript, candidates: Candidates, job: str, run: UUID, *, draft: bool = False
) -> None:
    """Bind decoded cues to an independently supplied transcript and expected run."""
    if derive(doc, job, run, draft=draft) != candidates:
        raise ValueError("speech evidence does not match the source")


def transcribed(
    book: Chapter, row: Receipt | None = None, *, english_ms: int | None = None
) -> Transcript:
    """Convert the exact verified wording and surviving word clocks to transcript v1."""
    origin = book.origin
    draft: Response | None = None
    model = engine = compute = None
    elapsed = 0
    if english_ms is not None:
        if (
            origin.kind != "ASR"
            or origin.engine != "Systran/faster-whisper-small.en"
            or row is not None
        ):
            raise ValueError("wrong English provenance")
        model = origin.engine
        engine = origin.revision
        compute = "int8"
        elapsed = english_ms
    elif row is not None:
        if origin.kind != "DRAFT" or not isinstance(row.result, Response):
            raise ValueError("wrong draft provenance")
        draft = row.result
        if len(draft.retained()) != len(book.quotes):
            raise ValueError("wrong segment count")
        model = row.request.model
        engine = row.request.revision
        compute = "float32" if row.request.variant == "indic" else "int8"
        elapsed = draft.elapsed_ms
    elif origin.kind != "HUMAN" or origin.engine is not None:
        raise ValueError("explicit timed transcription required")
    segments: list[Segment] = []
    retained = draft.retained() if draft else ()
    for index, quote in enumerate(book.quotes):
        source = retained[index] if draft else None
        text = source.text if source else quote.line.text
        shift = len(text) - len(text.lstrip()) if source else 0
        segments.append(
            Segment(
                segment_id=f"s{index + 1:04d}",
                start_ms=quote.line.start_ms,
                end_ms=quote.line.end_ms,
                text=text,
                avg_logprob=source.logprob if source else None,
                no_speech_prob=source.no_speech if source else None,
                words=tuple(
                    Word(
                        text=text[shift + w.begin : shift + w.finish],
                        char_start=shift + w.begin,
                        char_end=shift + w.finish,
                        start_ms=w.at_ms,
                        end_ms=w.end_ms,
                    )
                    for w in quote.words
                ),
            )
        )
    speech = Transcript(
        schema_version="1.0",
        source="ASR" if model else "HUMAN",
        language=origin.language,
        proxy_sha256=origin.proxy,
        duration_ms=origin.length_ms,
        model_id=model,
        model_revision=engine,
        compute_type=compute,
        runtime_ms=elapsed,
        segments=tuple(segments),
    )
    return speech


def human_amounts(chapter: Chapter) -> list[dict[str, object]]:
    """Send only statements backed by the same reviewed transcript as this chapter."""
    if chapter.origin.kind != "HUMAN":
        return []
    speech = transcribed(chapter)
    detected_rows, _ = detected(speech, draft=False)
    return [
        {
            "speech": chapter.speech,
            "quote": speech.span(m.amount.source_span_id),
            "amount": m.amount.model_dump(mode="json"),
        }
        for m in detected_rows
        if m.amount and m.amount.source_span_id
    ]
