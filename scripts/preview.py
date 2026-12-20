"""Verify the separate product build and pack its two approved read-only lessons."""

import argparse
import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

from build_kit import bundle, checked_files, regular, sha
from freeze_candidate import PATHS, PROOF, snapshot

REVISION = "666c96d530db4402560817bf3df64b0a185123b8"
BUILD = Path("docs/evaluation/product/build.json")
DEST = Path("artifacts/product/ANDAAZ-private-preview.zip")
INTRO = f"""ANDAAZ  /  Private product preview
{REVISION}
Keep the Winter Hacks RC1 kit separate.

Extract this entire folder. From the directory containing play.mjs run
node play.mjs with Node 24. Open http://127.0.0.1:5174/ in Edge or Chrome.
Press Ctrl+C in the terminal to stop. No installation or account required.

Search for lentil pudding. Follow the line to its recording, then select
“Pause after the line I choose” and play a line. In Mugu Bondibai, compare
the frames for Add lentils and water. Check the pour at 30.750 seconds.
See Mix for a minute for a cue without an AI selection. Try all three pairs.

The Evidence page shows recorded AWS Strands Agents calls to Qwen3-VL via
local Ollama. The viewer makes no inference calls. Model observations can
be wrong. Jollof scores use provisional AI-assisted labels. No human accuracy
claim. ChatGPT and Codex assisted development, research and film production.
The sources are excerpts by Shaai Sattar and africaricecenter, CC BY 3.0.
Keep both CREDITS.txt files and THIRD_PARTY_NOTICES.md with the player.
"""


def compare(saved: dict[str, object], current: dict[str, object]) -> None:
    if saved.get("product_commit") != REVISION or saved != current:
        raise ValueError("Product input or asset drift. Keep the product preview separate.")


def package(assets: dict[str, str]) -> bytes:
    files = {
        name: regular(Path(name)) for name in ("play.mjs", "LICENSE", "THIRD_PARTY_NOTICES.md")
    }
    files["START-HERE.txt"] = INTRO.encode()
    for name, data in checked_files(Path("frontend/dist"), assets).items():
        files["frontend/dist/" + name] = data
    return bundle(files, datetime(2026, 12, 19, tzinfo=UTC))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture", action="store_true")
    parser.add_argument("--package", action="store_true")
    args = parser.parse_args()
    if Path(".git").exists():
        subprocess.run(["git", "merge-base", "--is-ancestor", REVISION, "HEAD"], check=True)
        subprocess.run(
            ["git", "diff", "--quiet", REVISION, "--", *PATHS, str(PROOF), "LICENSE"], check=True
        )
    current = snapshot(REVISION)
    current["license_sha256"] = sha(regular(Path("LICENSE")))
    archive = package(cast(dict[str, str], current["assets"]))
    current["preview_sha256"] = sha(archive)
    if args.capture:
        if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != REVISION:
            raise ValueError("Capture only at the clean-checked product revision")
        with BUILD.open("x") as stream:
            stream.write(json.dumps(current, indent=2, sort_keys=True) + "\n")
    compare(json.loads(regular(BUILD)), current)
    print(f"Private product {REVISION} · verified viewer, inputs and recorded Strands proof")
    print(f"Viewer manifest {current['manifest_sha256']}")
    if args.package:
        DEST.parent.mkdir(parents=True, exist_ok=True)
        if any(parent.is_symlink() for parent in DEST.parents):
            raise ValueError("Unsafe preview folder")
        if not DEST.exists():
            with DEST.open("xb") as output:
                output.write(archive)
        if regular(DEST) != archive:
            raise ValueError("Existing preview differs. Retain it for review.")
        print(f"{DEST} · {sha(archive)}")


if __name__ == "__main__":
    main()
