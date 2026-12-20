"""Exercise the proposal ablation with only synthetic v1 speech and word times."""

import sys
from pathlib import Path

import pytest

from andaaz.v1 import Segment, Transcript, Word

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.proposal_trial import compare, index_words
    from scripts.rc2.profile import TimedSegment
    from scripts.rc2.profile import Word as RawWord


def example(*terms: str, skip_first: bool = False) -> tuple[Transcript, TimedSegment]:
    data = " ".join(terms)
    raw: list[RawWord] = []
    words: list[Word] = []
    start = 0
    for i, term in enumerate(terms):
        at = i * 100 + 100
        invalid = i == 0 and skip_first
        raw.append(RawWord(text=" " + term, start_ms=0 if invalid else at, end_ms=at + 80))
        if not invalid:
            words.append(
                Word(
                    text=term,
                    start_ms=at,
                    end_ms=at + 80,
                    char_start=start,
                    char_end=start + len(term),
                )
            )
        start += len(term) + 1
    part = Segment(
        segment_id="s0001",
        start_ms=100,
        end_ms=3000,
        text=data,
        words=tuple(words),
        avg_logprob=None,
        no_speech_prob=None,
    )
    doc = Transcript(
        schema_version="1.0",
        source="ASR",
        language="en",
        proxy_sha256="1" * 64,
        duration_ms=3500,
        model_id="synthetic",
        model_revision="v1",
        compute_type="int8",
        runtime_ms=1,
        segments=(part,),
    )
    return doc, TimedSegment(start=0.1, end=3.0, text=" " + data, words=tuple(raw))


def test_original_word_numbers_survive_bad_clock_and_repeated_text() -> None:
    doc, raw = example("🍳", "சேர்", "சேர்", "add.", skip_first=True)
    words = index_words(doc, (raw,))
    assert tuple(words) == (1, 2, 3)
    assert words[2].proposal.quote(doc) == "சேர்"
    assert words[2].proposal.char_start == len("🍳 சேர் ")
    assert words[3].proposal.quote(doc) == "add."
    assert words[2].start == 300 and words[2].end == 380
    with pytest.raises(ValueError):
        compare(doc, words, (0,), [], ())


@pytest.mark.parametrize("edit", ["text", "start", "word", "missing", "extra"])
def test_changed_word_or_clock_refused(edit: str) -> None:
    doc, raw = example("add", "salt")
    if edit == "text":
        raw = raw.model_copy(update={"text": "add pepper"})
    elif edit == "word":
        raw = raw.model_copy(update={"words": raw.words[::-1]})
    elif edit == "start":
        raw = raw.model_copy(update={"start": 0.11})
    elif edit == "missing":
        raw = raw.model_copy(update={"words": raw.words[:1]})
    elif edit == "extra":
        raw = raw.model_copy(update={"words": raw.words + raw.words})
    with pytest.raises(ValueError):
        index_words(doc, (raw,))


def test_rule_overlap_duplicates_false_additions_and_time_misses() -> None:
    doc, raw = example("simmer", "stir", "mix", "again", "pause", "serve")
    words = index_words(doc, (raw,))
    result = compare(
        doc, words, tuple(range(6)), [[0, 1], [2, 3], [5]], ((100, 300), (250, 500), (680, 850))
    )
    assert result["rule_references"] == [0]
    assert result["covered"] == [0, 1]
    assert result["missed"] == [2]
    assert [p["decision"] for p in result["pointers"]] == [
        "overlap",
        "duplicate",
        "new",
        "duplicate",
        "unmatched",
        "unmatched",
    ]
    assert result["counts"]["false"] == 4
    assert result["counts"]["added"] == 5
    assert result["counts"]["overlap"] == 1


def test_overlap_and_two_caps_counted_separately() -> None:
    doc, raw = example("simmer", *["add"] * 13)
    words = index_words(doc, (raw,))
    result = compare(doc, words, tuple(range(14)), [], ())
    assert result["counts"]["rules"] == 1
    assert result["counts"]["added"] == 11
    assert result["counts"]["wire_limit"] == 2
    assert result["counts"]["pool_limit"] == 0
    another = compare(doc, words, tuple(range(1, 14)), [], ())
    assert another["counts"]["wire_limit"] == 1
    assert another["counts"]["pool_limit"] == 1
    assert another["counts"]["added"] == 11


def test_empty_turn_keeps_speech_and_ambiguous_indices_fail() -> None:
    doc, raw = example("stir", "simmer", "2", "tablespoons", "ghee")
    words = index_words(doc, (raw,))
    empty = compare(doc, words, (), [[0]], ((100, 180),))
    assert empty["counts"]["rules"] == 1
    assert empty["counts"]["added"] == 0
    assert empty["missed"] == [0]
    for bad in ((1, 1), (1, 0), (0, 6), (True,)):
        with pytest.raises(ValueError):
            compare(doc, words, bad, [], ())
    with pytest.raises(ValueError):
        compare(doc, words, (0,), [[0], [0]], ((100, 200), (100, 200)))


def test_all_slots_reserved_by_rules_and_truncation_stays_visible() -> None:
    segments: list[Segment] = []
    streams: list[TimedSegment] = []
    for i in range(13):
        at = i * 2000
        segments.append(
            Segment(
                segment_id=f"s{i:04d}",
                start_ms=at,
                end_ms=at + 1000,
                text="add simmer",
                avg_logprob=None,
                no_speech_prob=None,
                words=(
                    Word(text="add", start_ms=at, end_ms=at + 100, char_start=0, char_end=3),
                    Word(
                        text="simmer", start_ms=at + 100, end_ms=at + 500, char_start=4, char_end=10
                    ),
                ),
            )
        )
        streams.append(
            TimedSegment(
                start=at / 1000,
                end=at / 1000 + 1,
                text=" add simmer",
                words=(
                    RawWord(text=" add", start_ms=at, end_ms=at + 100),
                    RawWord(text=" simmer", start_ms=at + 100, end_ms=at + 500),
                ),
            )
        )
    doc = Transcript(
        schema_version="1.0",
        source="ASR",
        language="en",
        proxy_sha256="2" * 64,
        duration_ms=26000,
        model_id="synthetic",
        model_revision="v1",
        compute_type="int8",
        runtime_ms=1,
        segments=tuple(segments),
    )
    words = index_words(doc, tuple(streams))
    counts = compare(doc, words, tuple(range(26)), [], ())["counts"]
    assert counts["rules"] == 12 and counts["rules_truncated"] == 1
    assert counts["overlap"] == 12 and counts["blocked"] == 6
    assert counts["pool_limit"] == 6 and counts["wire_limit"] == 14
    assert not counts["added"] and not counts["false"]


def test_invalid_interval_is_not_an_unmatched_suggestion() -> None:
    doc, raw = example("add", "salt")
    words = index_words(doc, (raw,))
    for interval in ((400, 400), (500, 200), (-2, 100), (100, 4000)):
        with pytest.raises(ValueError):
            compare(doc, words, (0,), [[0]], (interval,))
