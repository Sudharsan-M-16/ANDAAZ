import json
import sys
from pathlib import Path

import pytest


def test_owner_screen_never_grants_review_or_spoken_data(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product.screen import REPORT, screening
    from scripts.rc2.worksheet import check

    raw = REPORT.read_bytes()
    sheet = screening(raw)
    assert sheet.rows == () and not sheet.independent and not sheet.eligible_for_scoring
    with pytest.raises(ValueError):
        check(raw, sheet.manifest)
    changes: tuple[dict[str, object], ...] = (
        {"independent": True},
        {"independent": 0},
        {"eligible_for_scoring": True},
        {"reported_spoken_cooking_instructions": 1},
        {"rows": [{}]},
        {"manifest": sheet.manifest.model_copy(update={"start": 0}).model_dump()},
    )
    for change in changes:
        with pytest.raises(ValueError):
            screening(json.dumps(json.loads(raw) | change).encode())
