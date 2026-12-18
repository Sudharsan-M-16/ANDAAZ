import importlib.util
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("harness", ROOT / "scripts/harness.py")
assert spec and spec.loader
harness = importlib.util.module_from_spec(spec)
spec.loader.exec_module(harness)


def test_architecture_negative_control(tmp_path: Path) -> None:
    folder = tmp_path / "src/andaaz"
    folder.mkdir(parents=True)
    contract = folder / "contracts.py"
    contract.write_text("from pydantic import BaseModel\n")
    assert harness.architecture(tmp_path) == []
    contract.write_text("import subprocess\n")
    assert harness.architecture(tmp_path)
    contract.write_text("from . import adapter\n")
    assert harness.architecture(tmp_path)


def test_secret_negative_control() -> None:
    assert harness.secrets("AKIA" + "A" * 16)
    assert harness.secrets("-----BEGIN " + "PRIVATE KEY-----")
    assert not harness.secrets("ordinary source text")


def test_unmet_prerequisites_fail() -> None:
    for command in ("eval", "release"):
        result = subprocess.run(
            [sys.executable, "scripts/harness.py", command],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 2
        assert "BLOCKED" in result.stdout
        assert "approved acceptance dataset" in result.stdout
        assert "Development evidence alone is insufficient" in result.stdout


def test_architecture_integration() -> None:
    assert harness.architecture(ROOT) == []


def test_architecture_cli_cache() -> None:
    command = [sys.executable, "scripts/harness.py", "architecture"]
    first = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert first.returncode == 0
    result = subprocess.run(command, cwd=ROOT, capture_output=True, text=True, check=False)
    assert result.returncode == 0
    assert "content cache" in result.stdout


def test_missing_contract_is_not_architecture_success(tmp_path: Path) -> None:
    assert harness.architecture(tmp_path)


def test_changed_source_invalidates_cached_success(tmp_path: Path) -> None:
    scripts = tmp_path / "scripts"
    contracts = tmp_path / "src/andaaz/contracts.py"
    scripts.mkdir()
    contracts.parent.mkdir(parents=True)
    checker = scripts / "harness.py"
    checker.write_bytes((ROOT / "scripts/harness.py").read_bytes())
    contracts.write_text("import typing\n")
    command = [sys.executable, str(checker), "architecture"]
    assert subprocess.run(command, capture_output=True, check=False).returncode == 0
    contracts.write_text("import subprocess\n")
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    assert result.returncode == 1
    assert "forbidden contract dependency" in result.stdout


def test_execution_receipts_match_evidence() -> None:
    import hashlib
    import json

    previous = b""
    for line in (ROOT / "docs/execution-ledger.jsonl").read_bytes().splitlines():
        receipt = json.loads(line)
        assert receipt["previous_sha256"] == hashlib.sha256(previous).hexdigest()
        evidence = (ROOT / receipt["evidence"]).read_bytes()
        assert receipt["output_sha256"] == hashlib.sha256(evidence).hexdigest()
        previous = line


def test_hook_proposal_is_bounded_and_keeps_rtk(tmp_path: Path) -> None:
    import json

    folder = tmp_path / "scripts"
    folder.mkdir()
    script = folder / "hook_proposal.py"
    script.write_bytes((ROOT / "scripts/hook_proposal.py").read_bytes())
    for event in ("SessionStart", "PreCompact", "PostToolUse", "Stop"):
        result = subprocess.run(
            [sys.executable, str(script), event],
            input="{}",
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        assert result.returncode == 0
        assert isinstance(json.loads(result.stdout), dict)
    assert (tmp_path / ".harness/verification-stale").exists()
    current = json.loads((ROOT / ".codex/hooks.json").read_text())
    proposed = json.loads((ROOT / "docs/hooks.proposed.json").read_text())
    assert proposed["hooks"]["PreToolUse"] == current["hooks"]["PreToolUse"]
