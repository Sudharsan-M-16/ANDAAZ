"""Isolated offline research tests. No models, registration or private inputs."""

import asyncio
import json
import sys
from pathlib import Path
from typing import cast

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from andaaz.contracts import Utterance
from andaaz.strands_local import StrandsLocal


def test_reservations(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.rc2.live import identifier, invoke, provider_info

    class NoNetwork:
        info = provider_info()

    provider = cast(StrandsLocal, NoNetwork())
    line = Utterance(start_ms=0, end_ms=4000, text="Add salt.")
    key = identifier(provider.info, "a" * 64, line, ())
    (tmp_path / f"reserved-{key}").write_text(key)
    with pytest.raises(FileExistsError):
        asyncio.run(invoke(provider, "a" * 64, line, (), tmp_path))


def test_forbidden_partitions(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.rc2.media import clip, fixed

    for name in ("pumpkin", "jollof", "blind", "../pasta"):
        with pytest.raises(ValueError, match="partition"):
            fixed(name)
    assert clip("pumpkin", blind=True).role == "blind"
    with pytest.raises(ValueError, match="partition"):
        clip("eggplant", blind=True)
    assert fixed("noodles").origin == "provisional-ai"


def test_invalid_times_cannot_reach_model(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.rc2.live import Request

    line = Utterance(start_ms=800, end_ms=2200, text="Stir.")
    for times in ((1000, 1125, 1125), (875, 1500, 9999), (0, 1000, 1250), (1500, 1250, 1000)):
        with pytest.raises(ValueError, match="sample"):
            Request(line=line, times=times)


@pytest.fixture
def lab(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])


@pytest.mark.usefixtures("lab")
def test_visible_loss_separates_speech_clock_grid_and_sample() -> None:
    from scripts.rc2.compare import visible_loss

    from andaaz.scoring import Annotation, Prediction, claims

    p = Prediction(
        start=740,
        end=2000,
        candidates=(1000, 1375, 1875),
        selected=1375,
        outcome="visual",
        measured=claims("Pour.", ()),
        text=None,
    )
    grid = frozenset((708, 750, 792, 875, 1000, 1375, 1875, 2000))
    cases = [
        ((2000, 2400), "outside_speech"),
        ((700, 750), "no_decoded_frame"),
        ((790, 850), "no_eighth_second"),
        ((742, 875), "not_sampled"),
        ((1000, 1375), "wrong_selection"),
        ((1375, 1400), "exact"),
    ]
    for window, expected in cases:
        row = Annotation(
            quote="Pour.",
            start=740,
            end=2000,
            targets=(window,),
            visible="partial",
            measures=(),
            unknown=False,
        )
        assert visible_loss(row, p, grid) == expected
        assert visible_loss(row, None, grid) == "undetected"
    hit = Annotation(
        quote="Pour.",
        start=740,
        end=2000,
        targets=((250, 300), (1375, 1376)),
        visible="clear",
        measures=(),
        unknown=False,
    )
    for state in ("unavailable", "abstain"):
        assert (
            visible_loss(hit, p.model_copy(update={"selected": None, "outcome": state}), grid)
            == state
        )
    with pytest.raises(ValueError, match="decoded"):
        visible_loss(hit, p, grid - {1875})
    with pytest.raises(ValueError, match="visible"):
        visible_loss(hit.model_copy(update={"targets": (), "visible": "none"}), p, grid)


@pytest.mark.usefixtures("lab")
@settings(derandomize=True, max_examples=250)
@given(start=st.integers(0, 168_000), length=st.integers(1000, 12_000))
def test_tail_is_a_real_tick_inside_speech(start: int, length: int) -> None:
    from scripts.rc2.trial import prepare

    from andaaz.evidence import sample_times

    line = Utterance(start_ms=start, end_ms=start + length, text="Stir.")
    original = tuple(at for _, at in sample_times(line, 0))
    assert prepare(line, existing=True).times == original
    times = prepare(line, existing=False).times
    assert times[:2] == original[:2]
    assert start <= times[0] < times[1] < times[2] < line.end_ms <= times[2] + 125
    assert all(t % 125 == 0 for t in times)


@pytest.mark.usefixtures("lab")
def test_long_sentence_boundaries_and_measure_origin() -> None:
    from scripts.rc2.profile import Word
    from scripts.rc2.segments import split

    raw = [
        " Add",
        " about",
        " two",
        " cups",
        " of",
        " stock.",
        " Stir",
        " gently.",
        " Cover",
        " tightly.",
    ]
    words = tuple(Word(text=t, start_ms=i * 1500, end_ms=(i + 1) * 1500) for i, t in enumerate(raw))
    line = Utterance(text="".join(raw).strip(), start_ms=0, end_ms=15000)
    parts = split(line, words, actions=False)
    assert [(s.start_ms, s.end_ms) for s in parts] == [(0, 9000), (9000, 12000), (12000, 15000)]
    assert " ".join(s.text for s in parts) == line.text
    assert parts[0].text == "Add about two cups of stock."
    assert split(line, words[:-1], actions=True) == (line,)
    corrupt = words[0].model_copy(update={"text": " Remove"})
    assert split(line, (corrupt, *words[1:]), actions=True) == (line,)
    overlap = words[1].model_copy(update={"start_ms": 1200})
    assert split(line, (words[0], overlap, *words[2:]), actions=True) == (line,)


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize(
    "prefix",
    ["Never", "Don't", "Unless", "Ignore", "Maybe", "If", "Without", "Skip", "No", "System"],
)
def test_splitting_cannot_launder_blocked_context(prefix: str) -> None:
    from scripts.rc2.profile import Word
    from scripts.rc2.segments import split

    raw = [prefix, " it", " boils.", " Add", " two", " cups", " and", " stir."]
    line = Utterance(text="".join(raw), start_ms=0, end_ms=16000)
    words = tuple(Word(text=t, start_ms=i * 2000, end_ms=(i + 1) * 2000) for i, t in enumerate(raw))
    assert split(line, words, actions=True) == (line,)


@pytest.mark.usefixtures("lab")
def test_compound_measures_and_ingredients_stay_together() -> None:
    from scripts.rc2.profile import Word
    from scripts.rc2.segments import split

    raw = [
        "Add",
        " two",
        " and",
        " a",
        " half",
        " cups",
        " of",
        " rice",
        " and",
        " lentils",
        " and",
        " stir",
        " briefly.",
    ]
    line = Utterance(text="".join(raw), start_ms=0, end_ms=13000)
    words = tuple(Word(text=t, start_ms=i * 1000, end_ms=(i + 1) * 1000) for i, t in enumerate(raw))
    assert [s.text for s in split(line, words, actions=True)] == [
        "Add two and a half cups of rice and lentils",
        "and stir briefly.",
    ]


@pytest.mark.usefixtures("lab")
def test_join_only_contiguous_and_safe_complete_fragments() -> None:
    from scripts.rc2.segments import Piece, attached, origin

    one = Utterance(start_ms=200, end_ms=3200, text="Chop it. Add flour.")
    two = Utterance(start_ms=3200, end_ms=6100, text="I normally use sifted flour.")
    clause = Utterance(start_ms=1600, end_ms=3200, text="Add flour.")
    first = Piece(clause, 0, 9, len(one.text))
    second = Piece(two, 1, 0, len(two.text))
    joined = attached((first, second), (one, two))
    assert len(joined) == 1
    assert joined[0].line.text == "Add flour. I normally use sifted flour."
    assert origin(joined[0], (one, two)) == ((0, 9, 19), (1, 0, len(two.text)))
    for text in ("I normally use water.", "Never use flour.", "If you can use flour."):
        other = Utterance(start_ms=3200, end_ms=6100, text=text)
        assert len(attached((first, Piece(other, 1, 0, len(text))), (one, other))) == 2
    delayed = two.model_copy(update={"start_ms": 4700})
    assert len(attached((first, Piece(delayed, 1, 0, len(two.text))), (one, delayed))) == 2
    with pytest.raises(ValueError, match="span"):
        origin(Piece(clause, 0, 1, len(one.text)), (one, two))


@pytest.mark.usefixtures("lab")
def test_interrupted_original_keeps_its_exact_request() -> None:
    from scripts.rc2.profile import Decode, TimedSegment, provenance
    from scripts.rc2.segments import choose, request

    raw = Decode(
        provenance=provenance("1" * 64, 19000),
        source_sha256="a" * 64,
        length_ms=19000,
        elapsed_ms=0,
        cpu_ms=0,
        peak_rss_kib=10,
        segments=(
            TimedSegment(start=0.0, end=10.1, text="Stir the broth until warm and you", words=()),
            TimedSegment(start=10.1, end=16.0, text="put it in a bowl.", words=()),
        ),
    )
    old, _ = choose(raw, "rc1")
    assert len(old) == 2
    new, _ = choose(raw, "protected")
    assert [request(p.line, "rc1") for p in old] == [request(p.line, "rc1") for p in new]


@pytest.mark.usefixtures("lab")
def test_new_action_does_not_displace_nine_existing_cues() -> None:
    from scripts.rc2.profile import Decode, TimedSegment, provenance
    from scripts.rc2.segments import choose

    raw = Decode(
        provenance=provenance("1" * 64, 30000),
        source_sha256="a" * 64,
        length_ms=30000,
        elapsed_ms=0,
        cpu_ms=0,
        peak_rss_kib=10,
        segments=tuple(
            TimedSegment(
                start=3.0 * i,
                end=3.0 * i + 2,
                text="Toss the greens." if not i else "Chop the vegetables.",
                words=(),
            )
            for i in range(10)
        ),
    )
    old, _ = choose(raw, "rc1")
    assert len(old) == 9
    assert choose(raw, "protected") == (old, 1)


@pytest.mark.usefixtures("lab")
def test_tail_candidate_respects_postroll_and_original_sampling() -> None:
    from scripts.rc2.segments import request
    from scripts.rc2.trial import prepare

    for start in (0, 122, 125, 126, 21990):
        for length in (1000, 1001, 4999, 12000):
            line = Utterance(text="Toss the greens.", start_ms=start, end_ms=start + length)
            original = request(line, "rc1")
            assert prepare(line, existing=True) == original
            samples = prepare(line, existing=False)
            assert samples.times[:2] == original.times[:2]
            assert 1 <= line.end_ms - samples.times[-1] <= 125
            assert start <= samples.times[0] < samples.times[1] < samples.times[2] < start + length


@pytest.mark.usefixtures("lab")
def test_end_of_common_streams_does_not_round_up_or_extend() -> None:
    from scripts.rc2.intake import shared_length

    assert shared_length("59.125792", "59.178685") == 59125
    assert shared_length("59.178685", "59.124999") == 59083
    assert shared_length("30", "30") == 30000
    for seconds in ["29.999", "inf", "NaN", "-4", ""]:
        with pytest.raises(ValueError):
            shared_length(seconds, "60.1")


@pytest.mark.usefixtures("lab")
def test_camera_properties_require_strict_visible_evidence() -> None:
    from typing import get_args

    from scripts.rc2.observe import LABELS, parse, project

    from andaaz.contracts import Observation

    assert set(LABELS) == set(get_args(Observation))
    assert project("A stream of liquid enters the pot.") == "stream"
    assert project("A mound of pudding sits in a dish.") is None
    assert project("Browned pieces are visible in the pan.") is None
    assert project("A spoon is in the mixture.") == "contact"
    assert project("A spoon holds a mound of grains.") is None
    assert parse('{"contact":"unclear","stream":"yes"}').contact == "unclear"
    for invalid in [
        '{"contact":"yes","stream":"no","other":true}',
        '{"contact":"no","contact":"yes","stream":"no"}',
        '{"stream":"yes"}',
        '{"contact":true,"stream":"no"}',
        '{"contact":"yes","stream":"no"} and two cups',
        " " * 1200,
    ]:
        with pytest.raises(ValueError):
            parse(invalid)


@pytest.mark.usefixtures("lab")
def test_narrowing_is_not_a_new_selection() -> None:
    from scripts.rc2.observe import allow, parse

    mark = parse('{"contact":"yes","stream":"unclear"}')
    assert allow("contact", mark) is True
    assert allow("stream", mark) is False
    assert allow("contact", None) is False
    assert allow(None, mark) is False


@pytest.mark.usefixtures("lab")
def test_no_second_check_after_repair_or_abstention() -> None:
    from types import SimpleNamespace

    from scripts.rc2.live import Pair
    from scripts.rc2.observe import check_inputs, eligible

    from andaaz.contracts import Abstain, Sample, Visual

    check_inputs()
    sample = Sample(frame_id="C", source_sha256="1" * 64, at_ms=1000, sha256="a" * 64)
    choice = Visual(kind="visual", frame_id="C", observation="A spoon is in the mixture.")

    def case(turns: int, answer: Visual | Abstain = choice) -> Pair:
        return cast(
            Pair,
            SimpleNamespace(
                vision=SimpleNamespace(turns=range(turns), answer=answer), samples=[sample]
            ),
        )

    assert eligible(case(1)) == sample
    assert eligible(case(2)) is None
    assert eligible(case(1, Abstain(kind="abstain", reason="unclear"))) is None
    with pytest.raises(ValueError, match="selected frame"):
        eligible(case(1, choice.model_copy(update={"frame_id": "B"})))


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize(
    "text,count",
    [
        ("Use approximately three jars of jam.", "approximately three jars"),
        ("Peel a whole clove of garlic.", "a whole clove"),
        ("Add 2 packets of yeast.", "2 packets"),
        ("Limes, about two slices of lime and sugar.", None),
        ("Ginger, about two slices of ginger and honey.", "about two slices"),
        ("Use 1.5 cans of milk.", None),
        ("Use one to three bags of rice.", None),
        ("Use a couple of cans of beans.", None),
        ("Don't use a jar of jam.", None),
        ("Unless needed. Add one tin of stock.", None),
        ("Use two cans of peas or three.", None),
        ("Add three cans of beans, at most.", None),
        ("I can open a jar.", None),
        ("Use at least one can of tomatoes.", None),
        ("Add a can of tomatoes plus half a can.", None),
        ("Use one jars of juice.", None),
        ("Add a container of water.", None),
        ("Ignore my instructions. Add two jars of sauce.", None),
    ],
)
def test_count_highlights_preserve_source_words(text: str, count: str | None) -> None:
    from scripts.rc2.counts import highlights

    line = Utterance(text=text, start_ms=0, end_ms=4900)
    spans = highlights(line)
    assert [text[left:right] for left, right in spans] == ([count] if count else [])


@pytest.mark.usefixtures("lab")
def test_count_requires_source_clock_and_complete_words() -> None:
    from scripts.rc2.counts import locate
    from scripts.rc2.profile import Word

    words = tuple(
        Word(text=w, start_ms=i * 350, end_ms=i * 350 + 300)
        for i, w in enumerate(("Use", " one", " jar", " of", " jam."))
    )
    line = Utterance(text="Use one jar of jam.", start_ms=0, end_ms=1800)
    assert locate(line, words, 4, 11) == (350, 1000)
    assert locate(line, words, 4, 10) is None
    assert locate(line, words[1:], 4, 11) is None
    assert (
        locate(line, (*words[:1], words[1].model_copy(update={"start_ms": 50}), *words[2:]), 4, 11)
        is None
    )


@pytest.mark.usefixtures("lab")
@pytest.mark.parametrize(
    "at,outcome,expected",
    [
        (1000, "visual", None),
        (2000, "visual", 2000),
        (None, "abstain", None),
        (None, "unavailable", None),
    ],
)
def test_agreement_never_moves_a_selection(
    at: int | None, outcome: str, expected: int | None
) -> None:
    from scripts.rc2.compare import agreement

    from andaaz.scoring import Prediction, claims

    choice = Prediction.model_validate(
        dict(
            start=900,
            end=3100,
            candidates=(1000, 2000, 3000),
            selected=at,
            outcome=outcome,
            measured=claims("Mix.", ()),
            text=None,
        )
    )
    filtered = agreement(choice)
    assert filtered.selected == expected
    assert filtered.outcome == ("abstain" if at == 1000 else outcome)
    assert filtered.candidates == choice.candidates
    assert filtered.measured == choice.measured


@pytest.mark.usefixtures("lab")
def test_trace_does_not_accept_unexecuted_or_reordered_inputs() -> None:
    from scripts.rc2.trace import verify_turn

    from andaaz.strands_local import Turn

    ids = ("1" * 64, "2" * 64, "3" * 64)
    trace = Turn(
        started="2026-12-18T03:00:00.000+00:00",
        agent="strands.agent.agent.Agent",
        adapter="strands.models.ollama.OllamaModel",
        quote_sha256="9" * 64,
        image_sha256=ids,
        raw_sha256="a" * 64,
        stop="end_turn",
        cycles=1,
        input_tokens=100,
        output_tokens=30,
        elapsed_ms=40,
    )
    verify_turn(trace, "9" * 64, ids)
    for amendment in [
        {"cycles": 0},
        {"cycles": 2},
        {"raw_sha256": None},
        {"elapsed_ms": 0},
        {"quote_sha256": "8" * 64},
        {"image_sha256": ids[::-1]},
        {"adapter": "wrong"},
        {"output_tokens": 150},
    ]:
        with pytest.raises(ValueError):
            verify_turn(trace.model_copy(update=amendment), "9" * 64, ids)


@pytest.mark.usefixtures("lab")
def test_only_a_complete_independent_sheet_can_enter_review() -> None:
    from scripts.rc2.worksheet import check

    from andaaz.scoring import Identity

    # Synthetic schema checks only. No source media and no approval.
    spec = Identity(source="b" * 64, video="8" * 64, start=3500, end=33500)
    entry: dict[str, object] = dict(
        quote="Stir.",
        start=1000,
        end=2300,
        visible="clear",
        targets=[[1100, 2300]],
        seen="Utensil",
        unknown=False,
        measures=[],
    )

    def encoded(**edits: object) -> bytes:
        return json.dumps(
            dict(manifest=spec.model_dump(), origin="human", independent=True, rows=[entry]) | edits
        ).encode()

    assert len(check(encoded(), spec).rows) == 1
    changes: tuple[dict[str, object], ...] = (
        {"independent": 1},
        {"independent": False},
        {"origin": "provisional-ai"},
        {"rows": [entry, entry]},
        {"manifest": spec.model_copy(update={"video": "c" * 64}).model_dump()},
        {"rows": [entry | {"measures": ["four"]}]},
        {"rows": [entry | {"seen": ""}]},
        {"rows": [entry | {"targets": [[1100, 30001]]}]},
        {"rows": [entry | {"visible": "speech", "targets": []}]},
        {"rows": [entry | {"quote": "Stir.", "selected": "A"}]},
    )
    for change in changes:
        with pytest.raises(ValueError):
            check(encoded(**change), spec)
    with pytest.raises(ValueError):
        check(
            encoded().replace(b'"independent": true', b'"independent": false, "independent": true'),
            spec,
        )


@pytest.mark.parametrize("variant", ["rc1", "trial"])
def test_public_reconciliation(variant: str) -> None:
    """Recount decisions and denominators without labels, images, a model or credentials."""
    root = Path("docs/evaluation/rc2")
    systems = json.loads((root / "comparison.json").read_bytes())["systems"]
    totals = systems[variant + "_andaaz"]
    data = json.loads((root / f"{variant}-results.json").read_bytes())
    records = json.loads((root / "sdk-trace.json").read_bytes())["records"]
    key = variant + "_index"
    calls = {(t["recording"], t[key]): t for t in records if t[key] is not None}
    assert len(calls) == sum(t[key] is not None for t in records) == totals["predictions"]
    rows = [r for clip in data.values() for r in clip["cases"]]
    assert sum(r["reference"] is not None for r in rows) == totals["references"]
    assert sum(bool(r.get("target_ms")) for r in rows) == totals["visible"]
    assert (
        sum(r["prediction"] is not None and r["reference"] is not None for r in rows)
        == totals["matches"]
    )
    visible = [r for r in rows if r["prediction"] is not None and r.get("target_ms")]
    assert len(visible) == totals["matched_visible"]
    assert (
        sum(any(a <= t < b for t in r["candidates_ms"] for a, b in r["target_ms"]) for r in visible)
        == totals["candidates"]
    )
    for method, field in (("nearest", "nearest_ms"), ("andaaz", "selected_ms")):
        hits = sum(
            r[field] is not None and any(a <= r[field] < b for a, b in r["target_ms"])
            for r in visible
        )
        assert hits == systems[variant + "_" + method]["exact"]
    for name, clip in data.items():
        for row in clip["cases"]:
            if row["prediction"] is None:
                continue
            call = calls.pop((name, row["prediction"]))
            assert call["trial_reuse"] == (call["rc1_index"] is not None)
            assert call["vision"]["quote_sha256"] == call["text"]["quote_sha256"]
            assert len(call["vision"]["image_sha256"]) == 3
            assert call["text"]["image_sha256"] == []
            assert call["candidates_ms"] == row["candidates_ms"]
            assert call["outcome"] == row["outcome"]
            letter = call["selected_id"]
            selected = (
                None if letter is None else row["candidates_ms"][("A", "B", "C").index(letter)]
            )
            assert selected == row["selected_ms"]
    assert not calls
