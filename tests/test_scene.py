import asyncio
import json
import sys
from pathlib import Path
from typing import get_args

import pytest

from andaaz.scene import WORDING, Check, Choice, Property, parsed, supported


def test_can_show_an_image_without_a_caption() -> None:
    choice = Choice(frame="C", feature="uncertain")
    assert supported(choice, Check(visible="yes")) is None
    pouring = Choice(frame="B", feature="stream")
    assert supported(pouring, None) is None
    for answer in (Check(visible="no"), Check(visible="unclear")):
        assert supported(pouring, answer) is None
    assert supported(pouring, Check(visible="yes")) == WORDING["stream"]
    assert set(get_args(Property)) == set(WORDING)


@pytest.mark.parametrize(
    "raw",
    [
        '{"frame":"A","feature":"contact","grams":2}',
        '{"frame":"none","feature":"stream"}',
        '{"frame":"A","feature":"done"}',
        '{"frame":"B","frame":"A","feature":"contact"}',
        '{"frame":"D","feature":"pieces"}',
        '{"frame":"A","feature":"pieces"} trailing',
        " " * 1025,
    ],
)
def test_untrusted_response_is_never_a_claim(raw: str) -> None:
    with pytest.raises(ValueError):
        parsed(raw)


def test_unknown_model_cannot_contact_the_registry(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.adapter import local_identity

    with pytest.raises(ValueError, match="reviewed"):
        local_identity("unverified:cloud")


def test_no_retry_or_mislabeled_receipt(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import vision

    monkeypatch.setattr(vision, "PRIVATE", tmp_path)
    name = vision.MODEL
    pics = (b"one", b"two", b"three")
    key = vision.key_for(name, "property", "cue", pics)
    assert key != vision.key_for(name, "property", "cue", pics[::-1])
    assert key != vision.key_for(name, "property", "different", pics)
    assert key != vision.key_for(name, "classic", "cue", pics)
    assert key != vision.key_for(vision.LARGE_MODEL, "property", "cue", pics)
    reservation = tmp_path / f"reserved-{key}"
    reservation.write_text(key)
    with pytest.raises(ValueError, match="offline"):
        asyncio.run(vision.one(name, "property", "cue", pics, online=False))
    with pytest.raises(ValueError, match="interrupted"):
        asyncio.run(vision.one(name, "property", "cue", pics, online=True))
    path = tmp_path / f"{key}.json"
    path.write_text('{"status":"timeout","status":"ok"}')
    with pytest.raises(ValueError):
        asyncio.run(vision.one(name, "property", "cue", pics, online=True))
    path.unlink()
    path.symlink_to(reservation)
    with pytest.raises(ValueError, match="unsafe"):
        asyncio.run(vision.one(name, "property", "cue", pics, online=True))


def test_immutable_trial_recount(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.score import PUBLIC, scored

    table = scored()
    assert table == json.loads((PUBLIC / "vision-results.json").read_bytes())
    for size in ("4b", "8b"):
        arm = table[f"property-{size}"]
        checked = table[f"property-{size}-verified"]
        assert arm["totals"]["attempted"] + len(table["missed"]) == table["references"]
        for initial, final in zip(arm["cases"], checked["cases"], strict=True):
            assert initial["at"] == final["at"]
            assert final["shown"] in (None, initial["shown"])
