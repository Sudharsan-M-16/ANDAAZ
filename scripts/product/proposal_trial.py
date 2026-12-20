"""Can stored model word selections improve the capped v1 review pool? Development only."""

import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns
from uuid import UUID

from scripts.library import development
from scripts.rc2.media import DEV, references
from scripts.rc2.profile import Decode, TimedSegment, recording

from andaaz.allowance import identity
from andaaz.inputs import digest
from andaaz.proof import sha
from andaaz.statements import derive, transcribed
from andaaz.strands_local import MODEL
from andaaz.v1 import Transcript, offsets, parse
from andaaz.v1_arrays import Proposal, Proposals

from . import anchor_contract, anchors, vision
from .adapter import LARGE_MODEL
from .events import Row, write
from .navigation import ANCHORS, check
from .ordering import read


@dataclass(frozen=True)
class Pointer:
    proposal: Proposal
    start: int
    end: int


def index_words(doc: Transcript, streams: tuple[TimedSegment, ...]) -> dict[int, Pointer]:
    """Walk all raw IDs. A bad clock leaves a gap even when the same word repeats."""
    result: dict[int, Pointer] = {}
    i = 0
    for s, stream in zip(doc.segments, streams, strict=True):
        raw = "".join(w.text for w in stream.words)
        if (
            s.text != raw.strip()
            or s.text != stream.text.strip()
            or s.start_ms != round(stream.start * 1000)
            or s.end_ms != round(stream.end * 1000)
        ):
            raise ValueError("transcript differs from the registered segment")
        pos = len(raw.lstrip()) - len(raw)
        recorded = iter(s.words)
        for word in stream.words:
            wi = i
            i += 1
            left = pos + len(word.text) - len(word.text.lstrip())
            pos += len(word.text)
            right = pos - len(word.text) + len(word.text.rstrip())
            if not (s.start_ms <= word.start_ms < word.end_ms <= s.end_ms and word.text.strip()):
                continue
            checked = next(recorded, None)
            if checked is None or (left, right, word.start_ms, word.end_ms, word.text.strip()) != (
                checked.char_start,
                checked.char_end,
                checked.start_ms,
                checked.end_ms,
                checked.text,
            ):
                raise ValueError("word differs from the current v1 transcript")
            proposal = Proposal(
                segment_id=s.segment_id, char_start=left, char_end=right, category="STATE"
            )
            if proposal.quote(doc) != checked.text:
                raise ValueError("word offset mismatch")
            result[wi] = Pointer(proposal, word.start_ms, word.end_ms)
        if next(recorded, None) is not None:
            raise ValueError("extra word")
    return result


def compare(
    doc: Transcript,
    words: dict[int, Pointer],
    ids: tuple[int, ...],
    groups: list[list[int]],
    intervals: tuple[tuple[int, int], ...],
) -> Row:
    if any(type(w) is not int or w not in words for w in ids) or tuple(sorted(set(ids))) != ids:
        raise ValueError("unavailable or ambiguous proposal")
    owners = {w: j for j, g in enumerate(groups) for w in g}
    if len(owners) != sum(map(len, groups)) or len(intervals) != len(groups):
        raise ValueError("ambiguous reference")
    if any(
        type(a) is not int or type(b) is not int or not 0 <= a < b <= doc.duration_ms
        for a, b in intervals
    ):
        raise ValueError("invalid reference time")
    # Derive a stable test identity from the input. No owner job or run is created.
    key = sha(doc.model_dump_json())
    job = identity(["v1-proposal-comparison", key])
    run = UUID(hex=key[:32], version=4)
    rules = derive(doc, job, run, draft=True)
    raw = Proposals(root=tuple(words[w].proposal for w in ids[:12]))
    parsed = parse("cue_proposal", raw.model_dump_json().encode())
    if not isinstance(parsed, Proposals):
        raise ValueError("wrong proposal shape")
    union = parsed.merge(doc, job, run)
    if (
        union.rules != rules
        or len(rules.cues) + len(union.extra) > 12
        or any(c.explicit_amounts for c in rules.cues)
    ):
        raise ValueError("rule changed or amount invented")
    spans = [offsets(span) for c in rules.cues for span in c.span_ids]
    overlap = {
        i
        for i, w in words.items()
        if any(
            w.proposal.segment_id == s and a < w.proposal.char_end and b > w.proposal.char_start
            for s, a, b in spans
        )
    }
    valid = {
        i: j
        for i, j in owners.items()
        if i in words and words[i].start < intervals[j][1] and words[i].end > intervals[j][0]
    }
    baseline = {valid[i] for i in overlap if i in valid}
    covered = baseline.copy()
    accepted: list[Proposal] = []
    rows: list[Row] = []
    counts = dict(
        references=len(groups),
        rules=len(rules.cues),
        rules_truncated=rules.truncated_cues,
        baseline=len(baseline),
        proposed=len(ids),
        overlap=len(set(ids) & overlap),
        wire_limit=0,
        pool_limit=0,
        blocked=0,
        new=0,
        duplicate=0,
        unmatched=0,
    )
    for n, i in enumerate(ids):
        item = words[i]
        prop = item.proposal
        ref = valid.get(i)
        if n >= 12:
            decision = "wire_limit"
        elif i in overlap:
            decision = "blocked"
        elif len(rules.cues) + len(accepted) == 12:
            decision = "pool_limit"
        else:
            accepted.append(prop)
            if ref is None:
                decision = "unmatched"
            elif ref in covered:
                decision = "duplicate"
            else:
                decision = "new"
                covered.add(ref)
        counts[decision] += 1
        rows.append(
            dict(
                word=i,
                span=[prop.segment_id, prop.char_start, prop.char_end],
                clock=[item.start, item.end],
                reference=ref,
                overlap=i in overlap,
                decision="overlap" if decision == "blocked" else decision,
            )
        )
    if tuple(accepted) != union.extra or counts["blocked"] + counts["pool_limit"] != union.omitted:
        raise ValueError("proposal decisions disagree with merge")
    counts.update(
        covered=len(covered), added=len(accepted), false=counts["duplicate"] + counts["unmatched"]
    )
    return dict(
        counts=counts,
        rule_spans=spans,
        rule_references=sorted(baseline),
        covered=sorted(covered),
        missed=sorted(set(range(len(groups))) - covered),
        pointers=rows,
    )


PUBLIC = vision.PUBLIC
RESULTS = "e2c51affbb0fea1d1496a93dcf46fbb9c15ba0059ef082768d2a615e4975d3a8"
PROTOCOL = "17b54a10b7fe36ec6183f97b962bc9a6b8f8c19646cdff46496beccad04065a8"
ENROLL = PUBLIC / "proposals-inputs.json"
SCORES = PUBLIC / "proposals-scores.json"
ARMS: dict[str, tuple[str | None, anchors.Mode]] = {
    "lexical": (None, "lexicon"),
    "4b-lexical": (MODEL, "lexicon"),
    "4b-open": (MODEL, "all"),
    "8b-lexical": (LARGE_MODEL, "lexicon"),
    "8b-open": (LARGE_MODEL, "all"),
}


@dataclass(frozen=True)
class Trial:
    doc: Transcript
    words: dict[int, Pointer]
    groups: list[list[int]]
    intervals: tuple[tuple[int, int], ...]
    cases: dict[str, Row]


def original(
    name: str,
    raw: Decode,
    groups: list[list[int]],
    model: str | None,
    mode: anchors.Mode,
    example: Row,
    prior: Row,
) -> Row:
    prompt, eligible = anchors.encode(raw, mode)
    if example != {"prompt": sha(prompt), "eligible": list(eligible)}:
        raise ValueError("wrong prompt or word set")
    trace = None
    ids = tuple(eligible)
    status = "ok"
    if model is not None:
        key = vision.key_for(model, "anchors", prompt, ())
        path = vision.PRIVATE / (key + ".json")
        lock = vision.PRIVATE / ("reserved-" + key)
        if (
            any(p.is_symlink() for p in (lock, *path.parents))
            or not lock.is_file()
            or lock.read_text() != key
        ):
            raise ValueError("unverified historical reservation")
        turn = vision.record_file(path)
        vision.verify(turn, model, "anchors", prompt, ())
        status = turn.status
        trace = {**turn.model_dump(mode="json", exclude={"raw"}), "receipt_sha256": digest(path)}
        ids = anchor_contract.parse(turn.raw) if status == "ok" and turn.raw is not None else ()
    outcome = anchors.evaluate(name, groups, eligible, ids)
    if prior != dict(outcome, status=status, trace=trace, rejected=[]):
        raise ValueError("changed prior choice or grade")
    return prior


def enroll(freeze: bool) -> dict[str, Trial]:
    check(anchors.INPUTS, ANCHORS)
    check(anchors.OUTPUT, RESULTS)
    check(PUBLIC / "proposals-protocol.md", PROTOCOL)
    inputs = read(anchors.INPUTS)
    saved = read(anchors.OUTPUT)
    labels = anchors.frozen()
    if (
        inputs["grades"] != anchors.GRADES
        or inputs["config"] != vision.config("anchors")
        or saved["manifest"] != ANCHORS
        or tuple(inputs["clips"]) != DEV
    ):
        raise ValueError("incorrect anchor bindings")
    clips: dict[str, Trial] = {}
    manifest: Row = {}
    totals = {k: Counter[str]() for k in ARMS}
    for i, (name, book) in enumerate(zip(DEV, development(), strict=True)):
        raw = recording(name)
        doc = transcribed(book.chapter, english_ms=raw.elapsed_ms)
        words = index_words(doc, raw.segments)
        groups = labels[name]
        intervals = tuple((r.start, r.end) for r in references(name).rows)
        info: Row = inputs["clips"][name]
        if (
            raw.source_sha256 != info["source"]
            or sum(len(s.words) for s in raw.segments) != info["words"]
            or any(w not in words for w in info["modes"]["all"]["eligible"])
        ):
            raise ValueError("wrong development speech")
        cases: dict[str, Row] = {}
        for (arm, (model, mode)), prior in zip(ARMS.items(), saved["trials"], strict=True):
            if (prior["model"], prior["mode"]) != (model, mode) or len(prior["cases"]) != len(DEV):
                raise ValueError("missing original arm")
            case = original(name, raw, groups, model, mode, info["modes"][mode], prior["cases"][i])
            totals[arm].update(case["counts"])
            totals[arm]["failures"] += int(case["status"] != "ok")
            cases[arm] = case
        clips[name] = Trial(doc, words, groups, intervals, cases)
        manifest[name] = dict(
            source=raw.source_sha256,
            proxy=doc.proxy_sha256,
            transcript=sha(doc.model_dump_json()),
            raw_words=info["words"],
            indexed=len(words),
            references=len(groups),
            unavailable=[i for g in groups for i in g if i not in words],
        )
    for counts, prior in zip(totals.values(), saved["trials"], strict=True):
        if counts != Counter(prior["counts"]) or counts["references"] != 41:
            raise ValueError("prior totals changed")
    files = (
        Path(__file__),
        Path("src/andaaz/v1_arrays.py"),
        Path("src/andaaz/v1.py"),
        Path("src/andaaz/statements.py"),
    )
    expected = dict(
        methods={p.name: digest(p) for p in files},
        protocol=PROTOCOL,
        inputs=ANCHORS,
        grades=anchors.GRADES,
        results=RESULTS,
        recordings=manifest,
    )
    if freeze:
        write(ENROLL, expected)
    if ENROLL.is_symlink() or read(ENROLL) != expected:
        raise ValueError("experiment drift")
    print(
        "All 15 previous cases reproduced across 41 development references. Twelve cached calls. No new inference."
    )
    return clips


def score(clips: dict[str, Trial]) -> Row:
    results: Row = {}
    control: set[tuple[str, int]] = set()
    for arm in ("rules", *ARMS):
        totals: Counter[str] = Counter()
        outcomes: Row = {}
        covered: set[tuple[str, int]] = set()
        for name, clip in clips.items():
            case = clip.cases.get(arm)
            ids = tuple(case["selected"]) if case else ()
            result = compare(clip.doc, clip.words, ids, clip.groups, clip.intervals)
            totals.update(result["counts"])
            trace = case["trace"] if case else None
            totals["failures"] += int(bool(case and case["status"] != "ok"))
            totals["prior_ms"] += trace["turn"]["elapsed_ms"] if trace else 0
            covered.update((name, j) for j in result["covered"])
            outcomes[name] = dict(
                status=case["status"] if case else "ok",
                receipt=trace["receipt_sha256"] if trace else None,
                **result,
            )
        if arm == "lexical":
            control = covered
        change = None
        if arm not in ("rules", "lexical"):
            change = dict(
                gained=sorted(covered - control),
                lost=sorted(control - covered),
                eligible=covered > control and not totals["failures"] and not totals["false"],
            )
        results[arm] = dict(totals=totals, recordings=outcomes, against_lexical=change)
        print(
            arm,
            "rules",
            totals["rules"],
            "added",
            totals["added"],
            "new",
            totals["new"],
            "false",
            totals["false"],
            "covered",
            totals["covered"],
            "of",
            totals["references"],
            "failed",
            totals["failures"],
        )
    return dict(registration=digest(ENROLL), arms=results)


def main(mode: str) -> None:
    if mode not in ("freeze", "score", "replay"):
        raise ValueError("expected freeze, score or replay")
    started = perf_counter_ns()
    clips = enroll(mode == "freeze")
    if mode != "freeze":
        if mode == "replay" and not SCORES.is_file():
            raise ValueError("missing score file")
        write(SCORES, score(clips))
    print("local validation and computation ms", (perf_counter_ns() - started) // 1_000_000)


if __name__ == "__main__":
    main(sys.argv[1])
