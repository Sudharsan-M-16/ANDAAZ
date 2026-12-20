"""Regression and boundary checks for timing-only navigation on the product branch."""

import sys
from dataclasses import replace
from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st

# The pytest console entry point does not put the checkout on the import path.
with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product import navigation as nav
    from scripts.product.navigation import Marker

A = Marker(2, 0, 0, 30, 0, 2700, True)
B = Marker(5, 0, 500, 750, 0, 2700, False)
C = Marker(6, 0, 1000, 1100, 0, 2700, True)


def test_bin_ties_cap_and_partial_windows() -> None:
    assert nav.positions(range(8), 2) == (1, 5)
    assert nav.positions(range(2), 3) == (0, 1)
    assert nav.positions(range(4), 0) == ()
    assert nav.schedule([A, B, C], 3, "triples") == {2: (0, 125, 250), 5: (), 6: ()}
    assert nav.schedule([A, B, C], 2, "spread") == {2: (125,), 5: (625,), 6: ()}
    # A and B have identical durations. After C fills, earlier A wins the remaining slot.
    spread = nav.schedule([A, B, C], 6, "spread")
    assert spread == {2: (0, 250), 5: (625,), 6: (1125, 1750, 2375)}
    left = nav.schedule([A, B, C], 6, "spread_first")
    assert left == {2: (0, 250), 5: (500,), 6: (1000, 1500, 2125)}
    short = replace(A, start=1, end=50, right=125)
    assert nav.schedule([short], 3, "spread") == {2: ()}
    assert nav.schedule([short], 3, "triples") == {2: ()}


@given(st.lists(st.integers(1, 6500), min_size=1, max_size=20), st.integers(0, 27))
def test_each_policy_respects_marker_boundaries(lengths: list[int], budget: int) -> None:
    t = 0
    marks: list[Marker] = []
    for i, width in enumerate(lengths):
        marks.append(Marker(i, 0, t, t + 1, 0, sum(lengths), True))
        t += width
    for p in nav.POLICIES:
        result = nav.schedule(marks, budget, p)
        assert list(result) == list(range(len(marks)))
        assert sum(map(len, result.values())) <= budget
        for m, width in zip(marks, lengths, strict=True):
            assert len(set(result[m.word])) == len(result[m.word]) <= 3
            assert all(
                t % 125 == 0 and m.start <= t < m.start + min(width, 4000) for t in result[m.word]
            )
    assert list(map(len, nav.schedule(marks, budget, "spread").values())) == list(
        map(len, nav.schedule(marks, budget, "spread_first").values())
    )


def test_duplicates_never_reassign_a_hit_or_recover_a_hidden_action() -> None:
    cases: list[nav.Row] = [
        dict(reference=0, speech_ms=[0, 750], target_ms=[[500, 700]]),
        dict(reference=1, speech_ms=[1000, 1100], target_ms=[]),
        dict(reference=2, speech_ms=[2000, 2300], target_ms=[[0, 200]]),
    ]
    markers = [A, B, C]
    matched = nav.match(markers, [[2, 5], [6], [8]], cases)
    assert matched == {0: A, 1: C}
    # Word 5 lies in target 0, and word 2 lies in target 2. Neither owns that picture.
    scored = nav.evaluate(markers, {2: (0,), 5: (500,), 6: (1000,)}, matched, cases, 3)
    assert scored["extras"] == [5]
    assert scored["counts"]["exact"] == 0
    assert scored["counts"]["near"] == 1
    assert scored["counts"]["hidden_scheduled"] == 1
    assert [r["error_ms"] for r in scored["cases"]] == [500, None, None]
    assert not nav.match([B], [[5]], [dict(reference=0, speech_ms=[0, 500])])
    with pytest.raises(ValueError, match="ambiguous grade"):
        nav.match(markers, [[2], [2], [6]], cases)


def test_declared_half_open_interval_and_continuous_overlap() -> None:
    cases: list[nav.Row] = [dict(reference=0, speech_ms=[500, 750], target_ms=[[100, 500]])]
    observed = nav.evaluate([B], {5: (500,)}, {0: B}, cases, 1)
    assert observed["cases"][0]["error_ms"] == 1
    played = nav.replay([B], {0: B}, cases)
    assert played["cases"][0]["word"] == B.word
    assert played["cases"][0]["line_overlap_ms"] == 400
    assert played["cases"][0]["word_overlap_ms"] == 0
    assert nav.overlap(0, 1000, [[0, 300], [650, 1000]]) == 350
    assert nav.overlap(0, 1000, []) == 0


def test_changed_input_and_unsafe_clock_rejected(tmp_path: Path) -> None:
    path = tmp_path / "substitute"
    path.write_text("changed")
    with pytest.raises(ValueError, match="changed navigation input"):
        nav.check(path, nav.SNAPSHOT)
    with pytest.raises(ValueError, match="order"):
        nav.schedule([B, A], 6, "spread")
    with pytest.raises(ValueError, match="parent"):
        nav.schedule([replace(B, right=600)], 3, "triples")
    with pytest.raises(ValueError, match="navigation request"):
        nav.schedule([A], 28, "triples")
    with pytest.raises(ValueError, match="inventory"):
        nav.evaluate([A, B], {2: (125,)}, {}, [], 1)
    with pytest.raises(ValueError, match="invalid or repeated"):
        nav.evaluate([A], {2: (125, 125)}, {}, [], 2)
    with pytest.raises(ValueError, match="invalid or repeated"):
        nav.evaluate([A], {2: (124,)}, {}, [], 1)
    with pytest.raises(ValueError, match="invalid or repeated"):
        nav.evaluate([A, B], {2: (500,), 5: ()}, {}, [], 1)
    with pytest.raises(ValueError, match="invalid or repeated"):
        nav.evaluate([A], {2: (0, 125, 250, 375)}, {}, [], 4)


def test_all_reference_records_and_word_ownership() -> None:
    result = nav.recount()
    assert result == nav.read(nav.RESULTS)
    assert not result["spread_for_independent_study"]
    assert not result["word_only"]
    assert set(result["replay"]["paired_500ms"]["lost"]) == {"pasta/9", "eggplant/2"}
    assert result["variants"]["primary_full"]["exact"]["lost"] == ["pasta/2"]
    clocks = nav.read(nav.CLOCKS)["recordings"]
    trial = nav.read(nav.DOCS / "trial-results.json")
    labels = nav.read(nav.PUBLIC / "anchor-grades.json")["recordings"]
    for key, variant in result["variants"].items():
        for policy, scores in variant["arms"].items():
            summary = scores["counts"]
            assert summary["references"] == 41
            assert summary["hidden"] == 10
            assert summary["visible"] == 31
            assert summary["invalid"] == summary["repeated"] == 0
            assert summary["slots"] == (51 if key.startswith("primary") else 81)
            # Retrospective bound from ALL grid points, independent of sampled positions.
            visible_counts = [0] * 6
            for name in nav.DEV:
                index = [nav.Marker(*m) for m in clocks[name]["rows"]]
                selected = [m for m in index if m.clause or key.endswith("_full")]
                clip = scores["recordings"][name]
                slots = clip["slots_ms"]
                assert list(map(int, slots)) == [m.word for m in selected]
                for row, replay, src, group in zip(
                    clip["cases"],
                    result["replay"]["recordings"][name]["cases"],
                    trial[name]["cases"],
                    labels[name],
                    strict=True,
                ):
                    assert src["reference"] == row["reference"] == replay["reference"]
                    # First owner in transcript order, regardless of picture scores.
                    owner = next((m for m in selected if m.word in group), None)
                    assert row["word"] == (owner.word if owner else None)
                    if key.endswith("_full"):
                        assert row["word"] == replay["word"]
                    if not src["target_ms"]:
                        assert row["error_ms"] is None and replay["word_overlap_ms"] is None
                        continue
                    assert owner and len(src["target_ms"]) == 1
                    a, b = src["target_ms"][0]
                    pts = slots[str(owner.word)]
                    stop = min(
                        [owner.right, owner.start + 4000]
                        + [
                            m.start
                            for m in selected
                            if m.word > owner.word and m.line == owner.line
                        ]
                    )
                    eligible = set(range(0, owner.right, 125))
                    targets = eligible.intersection(range(a, b))
                    line = targets.intersection(range(owner.left, owner.right))
                    tail = line.intersection(range(owner.start, owner.right))
                    bounded = tail.intersection(range(owner.start, stop))
                    hits = bounded.intersection(pts)
                    assert row["scheduled"] == bool(pts)
                    assert (row["error_ms"] == 0) == bool(hits)
                    if key.endswith("_full"):
                        assert replay["line_overlap_ms"] == len(
                            range(max(a, owner.left), min(b, owner.right))
                        )
                        assert replay["word_overlap_ms"] == len(
                            range(max(a, owner.start), min(b, owner.right))
                        )
                    steps = [
                        True,
                        bool(line),
                        bool(tail),
                        bool(bounded),
                        bool(bounded and pts),
                        bool(hits),
                    ]
                    for i, kept in enumerate(steps):
                        visible_counts[i] += int(kept)
            assert (
                visible_counts[0] == summary["visible"] and visible_counts[-1] == summary["exact"]
            )
            if policy == "spread":
                print(
                    key,
                    "visible / line / from word / bounded / scheduled and possible / exact",
                    *visible_counts,
                )
