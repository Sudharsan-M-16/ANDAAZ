"""The development manifest and hash-chained receipt are public, licensed evidence."""

from pathlib import Path

import pytest

from andaaz.evidence import Result
from andaaz.inputs import digest
from andaaz.pipeline import SNAPSHOT
from andaaz.proof import ORIGINAL, verify_original, verify_provider


def test_recompute_original_call_keys_from_archive(tmp_path: Path) -> None:
    result = Result.model_validate_json(SNAPSHOT.read_bytes())
    receipt = Path(f"evidence/{ORIGINAL}.txt")
    verify_provider(result.provider)
    verify_original(result, digest(SNAPSHOT), receipt)
    changed = tmp_path / "cached.txt"
    changed.write_text(receipt.read_text().replace("calls=1", "calls=0"))
    with pytest.raises(ValueError, match="receipt"):
        verify_original(result, digest(SNAPSHOT), changed)
    with pytest.raises(ValueError, match="snapshot"):
        verify_original(result, "0" * 64, receipt)
    with pytest.raises(ValueError, match="route"):
        verify_provider(result.provider.model_copy(update={"route": "local"}))
    different = result.model_copy(
        update={"moments": (result.moments[0].model_copy(update={"cue": "season"}),)}
    )
    with pytest.raises(ValueError, match="unique live call"):
        verify_original(different, digest(SNAPSHOT), receipt)
