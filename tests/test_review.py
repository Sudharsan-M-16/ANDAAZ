import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from andaaz.evidence import Result
from andaaz.pipeline import SNAPSHOT
from andaaz.review import Edit, Journal, Measurement

KEY = "22222222-3333-4000-8000-000000000000"


@pytest.fixture
def diary(tmp_path: Path) -> Journal:
    # No generated correction can reach a real lesson or release directory.
    return Journal(Result.model_validate_json(SNAPSHOT.read_bytes()), tmp_path)


def change() -> Edit:
    return Edit(
        cue=4,
        expected_revision=0,
        request_id=KEY,
        reviewer="test",
        reason="Unit test only",
        amount=Measurement(ingredient="sugar", value="0.5", unit="cup"),
    )


def test_append_only_idempotent_and_separate(diary: Journal) -> None:
    before = SNAPSHOT.read_bytes()
    edit = change()
    assert diary.history() == ()
    first = diary.apply(edit)
    assert diary.apply(edit) == first and first.revision == 1
    assert diary.history() == (first,)
    assert "User-confirmed" in diary.describe() and "0.5 cup" in diary.describe()
    with pytest.raises(ValueError, match="request"):
        diary.apply(edit.model_copy(update={"amount": None}))
    next_edit = edit.model_copy(
        update={"request_id": "11111111-1111-4000-8000-000000000000", "amount": None}
    )
    with pytest.raises(ValueError, match="stale"):
        diary.apply(next_edit)
    second = diary.apply(next_edit.model_copy(update={"expected_revision": 1}))
    assert second.revision == 2 and second.previous == first.checksum
    assert "Left unknown" in diary.describe()
    assert diary.history() == (first, second) and before == SNAPSHOT.read_bytes()
    assert first.utterance_index == 7
    assert oct(diary.path.stat().st_mode & 0o777) == "0o600"


@pytest.mark.parametrize(
    "changes",
    [
        {"value": "0"},
        {"value": "-1"},
        {"value": "1.0.5"},
        {"unit": "whatever"},
        {"ingredient": "system\ncommand"},
        {"value": 10},
    ],
)
def test_reject_malformed_values(changes: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Measurement.model_validate({"ingredient": "salt", "value": "1", "unit": "gram", **changes})


def test_wrong_target_and_modified_journal(diary: Journal) -> None:
    for i in (1, 3, 8):
        with pytest.raises(ValueError):
            diary.apply(change().model_copy(update={"cue": i}))
    diary.apply(change())
    raw = json.loads(diary.path.read_bytes())
    raw["edit"]["amount"]["value"] = "20"
    diary.path.write_text(json.dumps(raw) + "\n")
    with pytest.raises(ValueError, match="integrity"):
        diary.history()


def test_untrusted_link_and_incomplete_record(diary: Journal, tmp_path: Path) -> None:
    unrelated = tmp_path / "unrelated"
    unrelated.write_bytes(b"preserve")
    diary.path.symlink_to(unrelated)
    with pytest.raises(OSError):
        diary.apply(change())
    assert unrelated.read_bytes() == b"preserve"
    diary.path.unlink()
    diary.path.write_bytes(b"{}")
    with pytest.raises(ValueError, match="incomplete"):
        diary.history()


def test_time_is_not_an_ingredient_amount(diary: Journal) -> None:
    amount = Measurement(ingredient="butter", value="1", unit="gram")
    first = diary.apply(change().model_copy(update={"amount": amount, "cue": 5}))
    assert first.edit.amount == amount
    assert "a minute" in diary.describe()
    with pytest.raises(ValidationError):
        Measurement(ingredient="salt", value="0.000", unit="gram")
    with pytest.raises(ValidationError):
        Measurement(ingredient="salt", value="0.00000001", unit="gram")


def test_racing_writers_cannot_both_commit(diary: Journal) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    from uuid import uuid4

    start = Barrier(2, timeout=3)

    def save(_: int) -> str:
        edit = change().model_copy(update={"request_id": str(uuid4())})
        start.wait()
        try:
            diary.apply(edit)
        except ValueError as e:
            return str(e)
        return "saved"

    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(save, range(2))) == ["saved", "stale revision"]
    assert len(diary.history()) == 1


def test_review_permissions_and_links(diary: Journal, tmp_path: Path) -> None:
    diary.path.touch(mode=0o600)
    diary.path.chmod(0o644)
    with pytest.raises(ValueError, match="permissions"):
        diary.apply(change())
    (tmp_path / "another").hardlink_to(diary.path)
    with pytest.raises(ValueError, match="private"):
        diary.apply(change())
    assert diary.path.read_bytes() == b""


def test_current_owner_contract() -> None:
    from andaaz.review import Entry, ReviewSnapshot

    assert (
        json.loads(Path("schemas/owner-entry.schema.json").read_text()) == Entry.model_json_schema()
    )
    path = Path("docs/evaluation/product/owner-view.schema.json")
    assert json.loads(path.read_bytes()) == ReviewSnapshot.model_json_schema()


def test_journal_cannot_follow_an_ancestor_or_read_shared_entries(
    tmp_path: Path, diary: Journal
) -> None:
    target = tmp_path / "redirect"
    target.mkdir()
    through = tmp_path / "data"
    through.symlink_to(target, target_is_directory=True)
    misplaced = Journal(diary.result, through / "nested" / "reviews")
    with pytest.raises(OSError):
        misplaced.apply(change())
    assert not list(target.iterdir())
    with pytest.raises(OSError):
        misplaced.history()
    diary.apply(change())
    diary.path.chmod(0o644)
    with pytest.raises(ValueError, match="permissions"):
        diary.describe()


def test_review_area_refuses_existing_shared_writable_directory(
    tmp_path: Path, diary: Journal
) -> None:
    unsafe = tmp_path / "public"
    unsafe.mkdir()
    unsafe.chmod(0o777)
    destination = Journal(diary.result, unsafe)
    with pytest.raises(ValueError, match="directory"):
        destination.apply(change())
    assert not destination.path.exists()


def test_private_snapshot_preserves_source_and_minimizes_personal_metadata(
    diary: Journal, tmp_path: Path
) -> None:
    from andaaz.local import LocalLesson

    with pytest.raises(ValueError, match="private"):
        diary.snapshot()
    raw = json.loads(SNAPSHOT.read_bytes())
    raw["source"] = dict(
        role="private",
        description="Private recording",
        dish="Test",
        credit="Example only",
        sha256=raw["source"]["sha256"],
        start_ms=0,
        end_ms=64000,
    )
    local = LocalLesson.model_validate_json(json.dumps(raw))
    journal = Journal(local, tmp_path / "reviews")
    with pytest.raises(ValueError, match="no owner decisions"):
        journal.snapshot()
    edit = change().model_copy(update={"reviewer": "private name", "reason": "keep out of HTML"})
    entry = journal.apply(edit)
    assert entry.checksum[:12] in journal.describe()
    snap = journal.snapshot()
    assert snap.result_sha256 == journal.identity and snap.source_sha256 == local.source.sha256
    assert snap.revision == 1 and len(snap.decisions) == 1
    assert snap.decisions[0].amount == edit.amount
    assert snap.decisions[0].checksum == entry.checksum
    assert all(
        x not in snap.model_dump_json() for x in (edit.reviewer, edit.reason, edit.request_id)
    )
    next_edit = edit.model_copy(
        update={
            "expected_revision": 1,
            "request_id": "11111111-1111-4000-8000-000000000000",
            "amount": None,
        }
    )
    withdrawn = journal.apply(next_edit)
    new = journal.snapshot()
    assert new.revision == 2 and new.decisions[0].checksum == withdrawn.checksum
    assert len(new.decisions) == 1 and new.decisions[0].amount is None
    assert "0.5" not in new.model_dump_json()
    assert snap.decisions[0].amount == edit.amount and journal.result == local
