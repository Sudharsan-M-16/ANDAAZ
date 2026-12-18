"""Record or verify the already-rebuilt local viewer with its exact product revision."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from candidate import verify

from andaaz.inputs import digest
from andaaz.proof import PROOF

FREEZE = Path("docs/release/candidate.json")
PATHS = (
    "play.mjs",
    "frontend/src",
    "frontend/index.html",
    "frontend/vite.config.ts",
    "frontend/package-lock.json",
    "frontend/package.json",
    "frontend/tsconfig.json",
    "src/andaaz",
    "data/playback.json",
    "data/sources",
    "data/measure-patterns.json",
    "data/visual-observations.json",
    "docs/evaluation/freeze.json",
    "docs/evaluation/phase1-result.json",
    "evals/results",
    "uv.lock",
    "pyproject.toml",
    "scripts/vision_check.py",
    "scripts/ingest.py",
    "scripts/private.mjs",
    "scripts/owner.py",
    "scripts/benchmark.py",
    "scripts/candidate.py",
    "THIRD_PARTY_NOTICES.md",
)


def snapshot(revision: str) -> dict[str, object]:
    files: dict[str, str] = {}
    for name in PATHS:
        path = Path(name)
        if not path.exists() or path.is_symlink():
            raise ValueError("Missing candidate source")
        if path.is_file():
            files[name] = digest(path)
        else:
            files.update(
                {
                    str(p): digest(p)
                    for p in sorted(path.rglob("*"))
                    if p.is_file() and "__pycache__" not in p.parts
                }
            )
    assets = verify()
    return {
        "product_commit": revision,
        "strands_proof": digest(PROOF),
        "manifest_sha256": hashlib.sha256(json.dumps(assets, sort_keys=True).encode()).hexdigest(),
        "assets": assets,
        "sources": files,
    }


def check() -> str:
    record = json.loads(FREEZE.read_bytes())
    revision = str(record["product_commit"])
    if len(revision) != 40 or not all(char in "0123456789abcdef" for char in revision):
        raise ValueError("Invalid revision")
    if snapshot(revision) != record:
        raise ValueError("Release inputs or output bytes changed. Verify the frozen checkout.")
    if Path(".git").exists():
        subprocess.run(["git", "merge-base", "--is-ancestor", revision, "HEAD"], check=True)
        subprocess.run(["git", "diff", "--quiet", revision, "--", *PATHS, str(PROOF)], check=True)
    return revision


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--capture", action="store_true")
    options = parser.parse_args()
    if options.capture:
        revision = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
        if subprocess.check_output(["git", "status", "--porcelain", "--", *PATHS, str(PROOF)]):
            raise ValueError("Uncommitted product inputs")
        record = snapshot(revision)
        FREEZE.parent.mkdir(parents=True, exist_ok=True)
        with FREEZE.open("x") as stream:
            stream.write(json.dumps(record, indent=2, sort_keys=True) + "\n")
    print(f"Frozen player and inference sources match {check()}")


if __name__ == "__main__":
    main()
