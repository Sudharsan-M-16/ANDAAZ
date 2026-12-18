"""The development manifest and hash-chained receipt are public, licensed evidence."""

import json
from pathlib import Path

import pytest

from andaaz import proof
from andaaz.evidence import Result
from andaaz.inputs import digest
from andaaz.pipeline import SNAPSHOT
from andaaz.proof import (
    ORIGINAL,
    Proof,
    verify_archive,
    verify_original,
    verify_proof,
    verify_provider,
)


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


def test_proof_is_replayable_without_local_models() -> None:
    saved = verify_archive()
    assert saved.forward.selected_ms == 30750
    assert saved.reversed.selected_ms == 30750
    assert saved.forward.turn.image_sha256 == saved.reversed.turn.image_sha256[::-1]
    assert (
        json.loads(Path("schemas/strands-proof.schema.json").read_bytes())
        == Proof.model_json_schema()
    )


@pytest.mark.parametrize(
    ("part", "value"),
    [
        ("agent", "pretend"),
        ("adapter", "bedrock"),
        ("elapsed_ms", 0),
        ("cycles", 2),
        ("image_sha256", ()),
        ("quote_sha256", "2" * 64),
        ("input_tokens", None),
        ("output_tokens", 0),
        ("raw_sha256", "1" * 64),
        ("stop", "timeout"),
    ],
)
def test_reject_missing_or_contradictory_invocation_evidence(part: str, value: object) -> None:
    saved = verify_archive()
    invalid = saved.reversed.turn.model_copy(update={part: value})
    changed = saved.model_copy(
        update={"reversed": saved.reversed.model_copy(update={"turn": invalid})}
    )
    with pytest.raises(ValueError, match="invocation"):
        verify_proof(changed, Result.model_validate_json(SNAPSHOT.read_bytes()), digest(SNAPSHOT))


def test_trace_refuses_replay_or_unlinked_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved = verify_archive()
    result = Result.model_validate_json(SNAPSHOT.read_bytes())
    for updates in (
        {"reversed": saved.forward},
        {"snapshot_sha256": "0" * 64},
        {"forward": saved.forward.model_copy(update={"selected_ms": 1234})},
    ):
        with pytest.raises(ValueError):
            verify_proof(saved.model_copy(update=updates), result, digest(SNAPSHOT))
    raw = saved.model_dump()
    raw["execution"] = "cached"
    with pytest.raises(ValueError):
        Proof.model_validate(raw)
    path = tmp_path / "modified.json"
    path.write_bytes(proof.PROOF.read_bytes() + b" ")
    monkeypatch.setattr(proof, "PROOF", path)
    with pytest.raises(ValueError, match="receipt"):
        verify_archive()
