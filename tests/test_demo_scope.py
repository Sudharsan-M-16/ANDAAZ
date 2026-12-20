"""A release dry-run must have both a checked trace and current approval."""

import json
import sys
from pathlib import Path

import pytest

from andaaz.clearance import Destination, Review
from andaaz.v1_run import Consent

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path.cwd()), *sys.path])
    from scripts.product import demo_scope as demo


def dummy(plan: Destination) -> Review:
    """Simulate the decision in memory. Never persist a participant record."""
    c = Consent.model_validate_json(
        json.dumps(
            dict(
                consent_ref=demo.REFERENCE,
                adult_confirmed=True,
                local_processing=True,
                public_site=True,
                competition_video=False,
                voice_allowed=True,
                face_allowed=True,
                cloud_processing=False,
                cloud_region=None,
                cloud_provider=None,
                recorded_at="2026-12-20T00:00:00Z",
                withdrawn=False,
                approved_asset_sha256=sorted({plan.source, *[a.digest for a in plan.assets]}),
            )
        )
    )
    return Review(consent=c, reviewed=True, review_key=plan.review_key(c))


def test_altered_provider_trace_cannot_generate_a_review(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    raw = json.loads(demo.TRACE.read_bytes())
    raw["provider"]["model"] = "test-double"
    altered = tmp_path / "altered.json"
    altered.write_text(json.dumps(raw))
    monkeypatch.setattr(demo, "TRACE", altered)
    with pytest.raises(ValueError):
        demo.plan()


def test_no_approval_stops_before_opening_any_derivative(monkeypatch: pytest.MonkeyPatch) -> None:
    def unexpected() -> dict[str, bytes]:
        raise AssertionError("opened media without permission")

    monkeypatch.setattr(demo, "media", unexpected)
    with pytest.raises(ValueError), demo.rehearse(lambda: None):
        pytest.fail("visible derivative")


@pytest.mark.parametrize(
    "raw",
    [
        b'{"reviewed":true,"reviewed":false}',
        b'{"public_use":true}',
        b'{"private":"synthetic"}',
        b"null",
        b"x" * 65537,
    ],
)
def test_cli_never_echoes_owner_fields(raw: bytes) -> None:
    with pytest.raises(ValueError, match=r"^invalid approval$"):
        demo.load(raw)


def test_second_review_must_still_authorize(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = 0
    approval = dummy(demo.plan())

    def revoked() -> Review | None:
        nonlocal calls
        calls += 1
        return approval if calls == 1 else None

    monkeypatch.setattr(demo, "media", lambda: dict[str, bytes]())
    with pytest.raises(ValueError), demo.rehearse(revoked):
        pytest.fail("withdrawal ignored")
    assert calls == 2


def test_manifest_is_built_from_checked_production_outputs() -> None:
    plan = demo.plan()
    assert len(plan.assets) == 27
    assert plan.voice and plan.face and plan.purpose == "site"
    assert len([a for a in plan.assets if a.name.startswith("images/")]) == 21
    assert all("private" not in a.name and "fixture" not in a.name for a in plan.assets)


def test_page_and_captions_bound_to_the_review() -> None:
    documents, _, plan = demo.inventory()
    assert plan.version == "demo-v2"
    page = documents["gallery/watch.html"]
    assert b"../media/clip.webm" in page and b"data:text/vtt;base64," in page
    assert b"Content-Security-Policy" in page and b"autoplay" not in page
    assert b"../media/CREDITS.txt" in page and b"fetch(" not in page
    assert page.count(b"data-ms=") == 28
    assert b"review_key" not in page and b"private" not in page


@pytest.mark.parametrize(
    "bad", [b"{}", b'{"confirmed":true,"confirmed":false}', b"\xff", b"x" * 65537]
)
def test_bad_withdrawal_never_hides_an_export(bad: bytes) -> None:
    with pytest.raises(ValueError):
        demo.removal(bad)


def test_export_stops_before_access_if_proof_mocked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    valid = dummy(demo.plan())
    fake = tmp_path / "fake.json"
    proof = json.loads(demo.TRACE.read_bytes())
    proof["provider"]["model"] = "test-double"
    fake.write_text(json.dumps(proof))
    monkeypatch.setattr(demo, "TRACE", fake)
    monkeypatch.setattr(demo, "OUT", tmp_path / "no")
    with pytest.raises(ValueError):
        demo.export(lambda: valid)
    assert not demo.OUT.exists()
