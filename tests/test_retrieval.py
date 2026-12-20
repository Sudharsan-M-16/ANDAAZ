import json
import sys
from pathlib import Path

import pytest

from andaaz.inputs import digest


def test_sampling_matches_the_sealed_proposals(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.speech import PUBLIC, Span, sample
    from scripts.product.wide import PLAN, PLAN_DIGEST

    assert digest(PLAN) == PLAN_DIGEST
    plan = json.loads(PLAN.read_bytes())
    study = json.loads((PUBLIC / "retrieval.json").read_bytes())
    for row in plan["rows"]:
        expected = study["recordings"][row["clip"]]["protected_wide"]["candidates"][row["index"]]
        assert [frame["at"] for frame in row["frames"]] == expected
    ticks = dict.fromkeys(range(0, 9000, 125), 4)
    ticks[2000] = 50
    for budget in (3, 6):
        for s in (Span(0, 600, "a"), Span(2000, 2500, "b"), Span(8500, 9000, "c")):
            for motion in (False, True):
                selected = sample(s, ticks, budget, wide=True, adaptive=motion)
                assert tuple(sorted(set(selected))) == selected
                assert len(selected) == budget
                assert all(t in ticks and s.start - 1000 <= t < s.end + 2000 for t in selected)
                if s.term == "b" and motion:
                    assert 2000 in selected


def test_comparison_only_digit_equivalence(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.speech import contains, tokens

    wanted = tokens("about two minutes")
    raw = tokens("Cook for about 2 minutes.")
    assert not contains(raw, wanted)
    assert contains(raw, wanted, digits=True)
    for phrase in (
        "two minutes",
        "about two or three minutes",
        "about 2.5 minutes",
        "about 1/2 minutes",
    ):
        assert not contains(tokens(phrase), wanted, digits=True)
