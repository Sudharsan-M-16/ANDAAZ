"""Find verbatim count spans to highlight. Never infer an ingredient amount."""

import json
import re
from collections import Counter
from itertools import pairwise

from andaaz.contracts import Utterance
from andaaz.scoring import claims, match, phrase_id

from .ablate import nearest
from .media import DEV, DOCS, once, references
from .profile import Word, recording
from .segments import blocked, choose, grouping, literals, origin
from .trial import trial_requests

_PACKAGE = r"(?:jar|packet|bag|can|tin|carton|bottle|clove|slice|sprig|stick|piece)"
_COUNT = re.compile(
    r"\b(?P<phrase>(?:(?:about|roughly|approximately) )?"
    rf"(?:(?:a|one|1) (?:whole )?{_PACKAGE}|"
    rf"(?:two|three|four|five|six|seven|eight|nine|ten|[2-9]|[1-9][0-9]) (?:whole )?{_PACKAGE}s))"
    r" of (?P<noun>[a-z]{2,})\b",
    re.IGNORECASE | re.ASCII,
)
_INTRO = re.compile(r"\b(?:use|open|add|take|peel|chop|put|cut|pour|mix in|stir in) $", re.I)
_ALTERNATIVE = re.compile(
    r"\b(?:or|between|plus|minus|maximum|minimum|up to|at least|at most|"
    r"less than|more than|instead|optional|possibly|perhaps|alternative|rather than|"
    r"half|quarter|third|except|only|either|another|substitute)\b|[+/\d][./\d]*[\u2013\u2014-]",
    re.I,
)


def highlights(line: Utterance) -> tuple[tuple[int, int], ...]:
    """Return only phrase offsets. An operation or a repeated noun must anchor each."""
    text = line.text
    if blocked(line) or _ALTERNATIVE.search(text):
        return ()
    spans: list[tuple[int, int]] = []
    for hit in _COUNT.finditer(text):
        prefix = text[: hit.start()]
        noun = hit["noun"]
        if noun.lower() in {
            "a",
            "an",
            "the",
            "any",
            "it",
            "this",
            "those",
            "that",
            "these",
            "them",
            "either",
        }:
            continue
        if _INTRO.search(prefix) or re.search(r"\b" + re.escape(noun) + r", $", prefix, re.I):
            spans.append(hit.span("phrase"))
    return tuple(spans) if len(spans) == 1 else ()


def locate(
    parent: Utterance, words: tuple[Word, ...], left: int, right: int
) -> tuple[int, int] | None:
    """Reject incomplete alignments. Never estimate the clip time of a substring."""
    joined = "".join(w.text for w in words)
    if (
        not words
        or joined.strip() != parent.text
        or not 0 <= left < right <= len(parent.text)
        or any(not parent.start_ms <= w.start_ms < w.end_ms <= parent.end_ms for w in words)
        or any(a.end_ms > b.start_ms for a, b in pairwise(words))
    ):
        return None
    offset = -(len(joined) - len(joined.lstrip()))
    start = None
    for w in words:
        cursor = offset + len(w.text) - len(w.text.lstrip())
        offset += len(w.text)
        if cursor == left:
            start = w.start_ms
        if offset == right and start is not None:
            return start, w.end_ms
    return None


def check() -> None:
    """Compare to the same matched rows. Keep the frozen RC1 grammar score separate."""
    totals = Counter[str]()
    cases: list[dict[str, object]] = []
    for name in DEV:
        raw = recording(name)
        requests = trial_requests(name)
        parents = raw.baseline()
        words = tuple(grouping(raw, parents))
        parts, _ = choose(raw, "protected")
        labels = references(name).rows
        timing = tuple(
            nearest(r.line.text, r.line.start_ms, r.line.end_ms, r.times) for r in requests
        )
        matched = {j: i for i, j in match(labels, timing).items()}
        totals["reference_measures"] += sum(len(r.measures) for r in labels)
        for index, (part, req) in enumerate(zip(parts, requests, strict=True)):
            if req.line != part.line:
                raise ValueError("reference order changed")
            old = literals(req.line.text)
            accepted: list[str] = []
            evidence: list[dict[str, object]] = []
            if not old and not blocked(req.line):
                for pos, a, b in origin(part, parents.utterances):
                    parent = parents.utterances[pos]
                    for left, right in highlights(parent):
                        if not a <= left < right <= b:
                            continue
                        time = locate(parent, words[pos], left, right)
                        phrase = parent.text[left:right]
                        if (
                            time
                            and req.line.start_ms <= time[0] < time[1] <= req.line.end_ms
                            and phrase in req.line.text
                        ):
                            accepted.append(phrase)
                            evidence.append(
                                dict(
                                    parent=pos,
                                    left=left,
                                    right=right,
                                    word_ms=time,
                                    phrase_sha256=phrase_id(phrase),
                                )
                            )
            if len(accepted) > 1:
                raise ValueError("more than one possible count")
            ref = matched.get(index)
            expected = Counter(map(phrase_id, labels[ref].measures if ref is not None else ()))
            before = claims(req.line.text, old)
            after = claims(req.line.text, (*old, *accepted))
            hits_before = (expected & Counter(before.phrases)).total()
            hits_after = (expected & Counter(after.phrases)).total()
            totals.update(
                cues=1,
                emitted_v1=len(old),
                reference_hits_v1=hits_before,
                emitted_with_highlights=after.count,
                reference_hits_with_highlights=hits_after,
                unquoted_with_highlights=after.not_quoted,
                outside_frozen_grammar=after.unsupported,
                supported_new_highlights=hits_after - hits_before,
                proposed_highlights=len(accepted),
                unknowns_wrongly_cleared_by_replacement=int(
                    ref is not None
                    and labels[ref].unknown
                    and before.missing_amount
                    and not after.missing_amount
                ),
            )
            cases.append(
                dict(
                    name=name,
                    index=index,
                    reference=ref,
                    original_measure_count=len(old),
                    highlights=evidence,
                    hits_before=hits_before,
                    hits_after=hits_after,
                    keep_original_unknown=before.missing_amount,
                )
            )
    report = {"status": "development diagnostic only", "totals": dict(totals), "cases": cases}
    once(DOCS / "count-results.json", json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps(report["totals"], sort_keys=True))


if __name__ == "__main__":
    check()
