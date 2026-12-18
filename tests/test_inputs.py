import hashlib
import json
import subprocess
from pathlib import Path

import pytest
from pydantic import ValidationError

from andaaz import inputs
from andaaz.contracts import Source


def test_reviewed_split() -> None:
    dev = inputs.development_source()
    held = Source.model_validate_json(Path("data/sources/jollof.json").read_bytes())
    assert dev.length_ms == 64_000
    assert held.sha256 != dev.sha256 and held.creator != dev.creator
    assert held.role == "evaluation"
    assert held == inputs.held_out_source()
    with pytest.raises(ValueError, match="reviewed"):
        inputs.recording(held)
    with pytest.raises(ValueError, match="reviewed"):
        inputs.recording(dev, evaluation=True)


def test_evaluation_role_and_source_are_separate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    dev = inputs.development_source()
    monkeypatch.chdir(tmp_path)
    folder = Path("data/sources")
    folder.mkdir(parents=True)
    (folder / "mugu-bondibai.json").write_text(dev.model_dump_json())
    for copy in (dev, dev.model_copy(update={"role": "evaluation"})):
        (folder / "jollof.json").write_text(copy.model_dump_json())
        with pytest.raises(ValueError, match="independent"):
            inputs.held_out_source()


@pytest.mark.parametrize(
    ("field", "bad"),
    [
        ("creator", " "),
        ("license.status", "pending"),
        ("license.id", "CC0"),
        ("license.reviewer", ""),
        ("license.url", "https://example.org"),
        ("license.evidence_url", "https://commons.wikimedia.org/w/index.php?title=File:x&oldid=2"),
        ("download_url", "file:///etc/passwd"),
        ("commons_url", "https://commons.wikimedia.org/wiki/File:Other.webm"),
        ("sha256", "00"),
        ("start_ms", -1),
        ("end_ms", 90_000),
        ("start_ms", 60_000),
        ("end_ms", "30000"),
    ],
)
def test_unreviewed_or_invalid_source(field: str, bad: object) -> None:
    obj = inputs.development_source().model_dump()
    if field.startswith("license."):
        obj["license"][field.split(".")[1]] = bad
    else:
        obj[field] = bad
    with pytest.raises(ValidationError):
        Source.model_validate(obj)


def test_verified_inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    content = b"unit test fixture"
    manifest = inputs.development_source().model_dump()
    sha = hashlib.sha256(content).hexdigest()
    manifest.update(sha256=sha, commons_sha1=hashlib.sha1(content).hexdigest(), bytes=len(content))
    monkeypatch.chdir(tmp_path)
    catalog = Path("data/sources/mugu-bondibai.json")
    catalog.parent.mkdir(parents=True)
    catalog.write_text(json.dumps(manifest))
    source = inputs.development_source()
    with pytest.raises(ValueError, match="missing"):
        inputs.recording(source)

    def fetch(args: list[str], **kwargs: object) -> None:
        assert args[-1].startswith("https://")
        assert kwargs["timeout"] == 425 and kwargs["check"]
        Path(args[args.index("-o") + 1]).write_bytes(content)

    monkeypatch.setattr(subprocess, "run", fetch)
    monkeypatch.setattr(inputs, "ASR_FILES", {"config.json": sha})
    assert inputs.recording(source, download=True) == inputs.recording(source)
    assert inputs.speech_model(download=True) == inputs.speech_model()
    monkeypatch.setattr(inputs, "ASR_FILES", {"model.bin": "0" * 64})
    with pytest.raises(ValueError, match="integrity"):
        inputs.speech_model(download=True)
    assert not Path("models/small.en/model.bin").exists()
    for key, value, reason in (("bytes", 32, "size"), ("commons_sha1", "0" * 40, "SHA-1")):
        catalog.write_text(json.dumps({**manifest, key: value}))
        with pytest.raises(ValueError, match=reason):
            inputs.recording(inputs.development_source())
    catalog.write_text(json.dumps(manifest))
    inputs.recording(source).write_bytes(b"other bytes")
    with pytest.raises(ValueError, match="unexpected content"):
        inputs.recording(source)
    catalog.write_text(json.dumps({**manifest, "role": "evaluation"}))
    with pytest.raises(ValueError, match="evaluation"):
        inputs.development_source()
