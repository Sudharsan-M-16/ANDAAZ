"""Small offline checks. Network audits deliberately live in separate Make targets."""

from __future__ import annotations

import ast
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def architecture(root: Path) -> list[str]:
    errors: list[str] = []
    if not (root / "src/andaaz/contracts.py").is_file():
        errors.append("Missing required domain contract module")
    for path in (root / "src/andaaz").rglob("*.py"):
        if path.name != "contracts.py":
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            names = []
            if isinstance(node, ast.Import):
                names = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
                if node.level:
                    errors.append(f"{path}: relative import crosses contract boundary")
            for name in names:
                if name.split(".")[0] not in {"pydantic", "__future__", "typing", "enum"}:
                    errors.append(f"{path}: forbidden contract dependency {name}")
    return errors


def secrets(text: str) -> bool:
    patterns = [
        r"AKIA[0-9A-Z]{16}",
        r"ASIA[0-9A-Z]{16}",
        r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----",
        r"gh[pousr]_[A-Za-z0-9]{30,}",
        r"sk-[A-Za-z0-9]{32,}",
        r"(?i)(?:password|api_key|secret_key)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]",
    ]
    return any(re.search(pattern, text) for pattern in patterns)


def tracked() -> list[Path]:
    # An extracted source kit has no .git directory. Never scan a parent repository.
    if not (ROOT / ".git").exists():
        ignored = {
            ".venv",
            "node_modules",
            ".harness",
            ".pytest_cache",
            "__pycache__",
            ".ruff_cache",
            "dist",
            "build",
            "artifacts",
            "models",
            "public",
            "test-results",
        }
        private = {"data/raw", "data/processed", "data/jobs", "evals/annotations"}
        files: list[Path] = []
        for root, folders, names in ROOT.walk():
            folders[:] = [
                f
                for f in folders
                if f not in ignored and str((root / f).relative_to(ROOT)) not in private
            ]
            files.extend(root / n for n in names if n != ".coverage")
        return files
    output = subprocess.check_output(
        ["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT
    )
    return [ROOT / name for name in output.decode().split("\0") if name]


def main() -> int:
    command = sys.argv[1]
    if command == "architecture":
        paths = [*sorted((ROOT / "src").rglob("*.py")), Path(__file__)]
        digest = hashlib.sha256(
            b"".join(str(p.relative_to(ROOT)).encode() + p.read_bytes() for p in paths)
        ).hexdigest()
        cache = ROOT / ".harness/cache" / f"architecture-{digest}.json"
        if (
            cache.exists()
            and cache.read_text() == json.dumps({"sha256": digest, "result": "pass"}) + "\n"
        ):
            print(f"Architecture PASS (content cache {digest[:12]})")
            return 0
        errors = architecture(ROOT)
        if errors:
            print("\n".join(errors))
            return 1
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"sha256": digest, "result": "pass"}) + "\n")
        print("Architecture PASS")
        return 0
    if command == "security":
        findings = [
            str(p.relative_to(ROOT))
            for p in tracked()
            if p.is_symlink() or (p.is_file() and secrets(p.read_text(errors="replace")))
        ]
        print(
            "Potential secrets: " + ", ".join(findings)
            if findings
            else "Offline secret scan PASS (pattern-based; not a vulnerability audit)"
        )
        return int(bool(findings))
    if command == "doctor":
        missing = [name for name in ["uv", "node", "npm", "git"] if not shutil.which(name)]
        missing += [
            name
            for name in ["pydantic", "hypothesis", "pip_audit"]
            if importlib.util.find_spec(name) is None
        ]
        if not (ROOT / "frontend/package-lock.json").exists():
            missing.append("frontend/package-lock.json")
        if not (ROOT / "frontend/node_modules").is_dir():
            missing.append("frontend/node_modules")
        print(
            json.dumps(
                {
                    "missing": missing,
                    "python": sys.version.split()[0],
                    "aws": "run make aws-check for the retained local Strands proof",
                    "inference": "doctor invokes no model",
                }
            )
        )
        return int(bool(missing))
    if command in {"eval", "release"}:
        print(
            f"BLOCKED {command}: independent evaluation requires an approved acceptance dataset, "
            "licensed provenance and measured results. Development evidence alone is insufficient. "
            "Release also requires completed verification and current network audits. "
            "Use make study-check for provisional results and make candidate for local validation."
        )
        return 2
    raise ValueError(command)


if __name__ == "__main__":
    raise SystemExit(main())
