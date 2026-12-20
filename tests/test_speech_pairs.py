"""Speech comparisons must pair the same examples and count failures as deletions."""

import json
import sys
from pathlib import Path

import pytest

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts.product.transfer import LOCK, RESULTS, Row
    from scripts.product.transfer_compare import audit, pair


def cases() -> tuple[list[Row], list[Row]]:
    items = json.loads(LOCK.read_bytes())["partition"]["en_us"]["items"]
    rows = json.loads((RESULTS / "transfer-small.en.json").read_bytes())["partitions"]["en_us"][
        "rows"
    ]
    return rows, items


def test_no_unequal_denominators_or_replaced_speech() -> None:
    rows, items = cases()
    audit(rows, items)
    same = pair(rows, rows)
    assert same["same"] == 32 and same["paired_wer_delta95"] == [0, 0]
    for broken in (rows[::-1], rows[:-1], [rows[0], *rows[:-1]]):
        with pytest.raises(ValueError):
            audit(broken, items)
        with pytest.raises(ValueError):
            pair(rows, broken)
    for key in ("duration_ms", "audio_sha256", "reference_sha256"):
        with pytest.raises(ValueError):
            audit([{**rows[0], key: None}, *rows[1:]], items)
    with pytest.raises(ValueError):
        pair(rows, [{**rows[0], "words": 1}, *rows[1:]])


def test_paired_intervals_preserve_losses_and_missing_responses() -> None:
    rows, items = cases()
    lost = {**rows[0], "error": "FAIL", "empty": 1, "exact": 0}
    with pytest.raises(ValueError):
        audit([lost, *rows[1:]], items)
    lost.update(word_edits=lost["words"], codepoint_edits=lost["codepoints"])
    audit([lost, *rows[1:]], items)
    result = pair([rows[0]], [lost])
    loss = (lost["words"] - rows[0]["word_edits"]) / lost["words"]
    assert result["worse"] == 1 and result["paired_wer_delta95"] == [loss, loss]
    assert pair([lost], [rows[0]])["better"] == 1
