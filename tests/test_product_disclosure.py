"""An identifier-looking line is never sufficient to dismiss a scanner finding."""

import json
import sys
from pathlib import Path

import pytest


def test_disclosure_requires_independently_derived_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), "scripts", *sys.path])
    from scripts.product.disclosure import CAMERA, TRACE, classify

    checksum = "5" * 64
    line = f'  "vision_key": "{checksum}",'
    computed: dict[str, set[str]] = {"vision_key": {checksum}, "text_key": set()}
    assert classify(TRACE, line, computed) == "development_request_digest"
    for file, content in (
        (TRACE, line.replace(checksum, "6" * 64)),
        (TRACE, line.replace("vision_key", "text_key")),
        (TRACE, line + " another field"),
        (CAMERA, line),
    ):
        with pytest.raises(ValueError):
            classify(file, content, computed)


def test_review_uses_locations_without_reading_back_matches(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(sys, "path", [str(Path.cwd()), "scripts", *sys.path])
    from scripts.product.disclosure import locations

    report = tmp_path / "findings.json"
    metadata = dict(
        Commit="a" * 40,
        File="docs/evaluation/product/property-4b.json",
        StartLine=30,
        EndLine=30,
        RuleID="generic-api-key",
        Match="test-only-value",
    )
    report.write_text(json.dumps([metadata]))
    fields = locations(report)[0].model_dump()
    assert "Match" not in fields and fields["StartLine"] == 30
    for bad in (dict(File="../unsuitable.json"), dict(StartLine=-5), dict(Commit="main")):
        report.write_text(json.dumps([metadata | bad]))
        with pytest.raises(ValueError, match="unexpected finding metadata") as caught:
            locations(report)
        assert "test-only-value" not in str(caught.value)
