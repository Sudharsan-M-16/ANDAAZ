"""Exercise the actual pinned demo in private temporary directories only."""

import hashlib
import json
import sys
from io import BytesIO, TextIOWrapper
from pathlib import Path
from zipfile import ZipFile

import pytest

from andaaz.inputs import digest
from andaaz.subprocesses import bounded
from andaaz.v1 import parse
from andaaz.v1_public import PublicIndex, PublicRecipe
from test_demo_scope import demo, dummy


@pytest.mark.parametrize(
    "name", ["media/clip.webm", "media/captions.vtt", "images/c01-f01.jpg", "private/trace.json"]
)
def test_simulated_asset_or_extra_file_fails_even_with_review(
    name: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    approval = dummy(demo.plan())
    files = demo.media()
    files[name] = b"simulated"
    monkeypatch.setattr(demo, "media", lambda: files)
    with pytest.raises(ValueError), demo.rehearse(lambda: approval):
        pytest.fail("unapproved bytes")


def test_inspect_preview() -> None:
    plan = demo.plan()
    approval = dummy(plan)
    with demo.rehearse(lambda: approval) as root:
        files = {f.relative_to(root).as_posix(): digest(f) for f in root.rglob("*") if f.is_file()}
        assert files == {a.name: a.digest for a in plan.assets}
        a = parse("public_recipe", (root / demo.RECIPE).read_bytes())
        b = parse("public_index", (root / demo.INDEX).read_bytes())
        assert isinstance(a, PublicRecipe) and isinstance(b, PublicIndex)
        b.verify({demo.RECIPE: a})
        assert len(a.cards) == 7 and all(len(c.frames) == 3 for c in a.cards)
        assert all(c.amounts == () and c.selected_frame_id is None for c in a.cards)
        text = "\n".join((root / f).read_text() for f in files if not f.endswith((".webm", ".jpg")))
        for field in (
            "consent_ref",
            "signed_url",
            "?x-amz",
            "trace",
            "job_id",
            "provider_digest",
            "prompt_version",
            "correction_id",
            "/home/",
            "/private/",
            "file://",
            plan.source,
            plan.proof,
            approval.review_key,
        ):
            assert field not in text.lower()
        assert (
            hashlib.sha256((root / a.video_asset).read_bytes()).hexdigest() == files[a.video_asset]
        )
        tags, _ = bounded(
            [
                "ffprobe",
                "-v",
                "error",
                "-of",
                "json",
                "-show_entries",
                "format_tags:stream_tags",
                str(root / a.video_asset),
            ],
            output_limit=4096,
            timeout=10,
        )
        report = json.loads(tags)
        assert report["format"]["tags"] == {"encoder": "Lavf"}
        assert [s["tags"] for s in report["streams"]] == [
            {"ENCODER": "Lavc libvpx-vp9", "DURATION": "00:01:04.000000000"},
            {"ENCODER": "Lavc libopus", "DURATION": "00:01:04.008000000"},
        ]
        for photo in (root / "images").glob("*.jpg"):
            raw = photo.read_bytes()
            assert raw.startswith(b"\xff\xd8\xff\xe0\x00\x10JFIF\0")
            assert not any(b"\xff" + bytes([marker]) in raw for marker in [*range(225, 240), 254])
        print(
            "All images checked for application metadata and comments. WebM tags limited to codec and duration."
        )
        print("27 reviewed derivatives · 7 cards · 21 views · verified temporary contents")
    assert not root.exists()
    print("Disposable directory absent after review. No approval retained.")


@pytest.mark.parametrize(
    "field",
    [
        "public_site",
        "voice_allowed",
        "face_allowed",
        "withdrawn",
        "reviewed",
        "approved_asset_sha256",
    ],
)
def test_export_rejects_invalid_permission_even_with_updated_key(
    field: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dest = demo.plan()
    original = dummy(dest)
    new = original.consent
    if field != "reviewed":
        new = new.model_copy(
            update={
                field: (dest.source,) if field == "approved_asset_sha256" else field == "withdrawn"
            }
        )
    decision = original.model_copy(
        update={"reviewed": field != "reviewed", "consent": new, "review_key": dest.review_key(new)}
    )
    monkeypatch.setattr(demo, "OUT", tmp_path / "reviewed")
    with pytest.raises(ValueError):
        demo.export(lambda: decision)
    assert not demo.OUT.exists()


def test_exact_offline_export_and_revoke(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    plan = demo.plan()
    decision = dummy(plan)
    other = tmp_path / "unrelated"
    other.write_text("keep")
    monkeypatch.setattr(demo, "OUT", tmp_path / "reviewed")
    receipt = demo.export(lambda: decision)
    path = demo.OUT / (decision.review_key + ".zip")
    assert digest(path) == receipt.sha256 and path.stat().st_mode & 0o077 == 0
    expected = {item.name: item.digest for item in plan.assets}
    with ZipFile(path) as bundle:
        assert len(bundle.namelist()) == len(expected) and set(bundle.namelist()) == set(expected)
        assert {k: hashlib.sha256(bundle.read(k)).hexdigest() for k in expected} == expected
    with pytest.raises(FileExistsError):
        demo.export(lambda: decision)
    with pytest.raises(ValueError):
        demo.withdraw(receipt.model_copy(update={"sha256": "e" * 64}))
    assert path.is_file()
    with pytest.raises(ValueError):
        demo.withdraw(receipt)
    assert path.is_file()
    delete = demo.removal(receipt.model_copy(update={"confirmed": True}).model_dump_json().encode())
    with pytest.raises(ValueError):
        demo.withdraw(delete.model_copy(update={"sha256": "e" * 64}))
    demo.withdraw(delete)
    assert not path.exists()
    with pytest.raises(ValueError), demo.rehearse(lambda: decision):
        pytest.fail("withdrawn approval used for preview")
    with pytest.raises(ValueError):
        demo.export(lambda: decision)
    assert other.read_text() == "keep" and not path.exists()
    monkeypatch.setattr(demo, "OUT", tmp_path / "isolated")
    assert demo.export(lambda: decision) == receipt
    demo.withdraw(delete)
    assert not list(demo.OUT.glob("*.zip"))
    print(
        "Reproducible ZIP, exclusive create, exact withdrawal, stale replay blocked. Other file retained."
    )


def test_no_release_on_last_minute_revocation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    decision = dummy(demo.plan())
    monkeypatch.setattr(demo, "OUT", tmp_path / "offline")

    def changing() -> demo.Review | None:
        return None if demo.OUT.exists() else decision

    with pytest.raises(ValueError):
        demo.export(changing)
    assert not list(demo.OUT.glob("*"))


def test_command_roundtrip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(demo, "OUT", tmp_path / "zip")

    def run(mode: str, raw: bytes, code: int = 0) -> str:
        monkeypatch.setattr(sys, "stdin", TextIOWrapper(BytesIO(raw)))
        assert demo.main(mode) == code
        result = capsys.readouterr()
        assert not result.out if code else not result.err
        return result.out.strip()

    run("export", b"{}", 2)
    run("withdraw", b"{}", 8)
    plan = demo.Destination.model_validate_json(run("plan", b""))
    decision = dummy(plan)
    assert run("key", decision.consent.model_dump_json().encode()) == decision.review_key
    data = decision.model_dump_json().encode()
    assert run("rehearse", data).startswith("27 files")
    receipt = demo.Copy.model_validate_json(run("export", data))
    run("withdraw", receipt.model_dump_json().encode(), 8)
    run("withdraw", receipt.model_copy(update={"confirmed": True}).model_dump_json().encode())
    run("export", data, 2)
    run("rehearse", data, 2)
    assert not list(demo.OUT.glob("*.zip"))
