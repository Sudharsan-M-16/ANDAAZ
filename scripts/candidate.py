"""Offline verification of exactly the two reviewed static lessons and their AWS proof."""

import hashlib
import json
import re
from pathlib import Path

from andaaz.evidence import Result
from andaaz.inputs import development_source, digest, held_out_source
from andaaz.pipeline import SNAPSHOT, captions
from andaaz.proof import verify_archive

ROOT = Path("frontend/dist")
RECORDED = {"lesson": SNAPSHOT, "held-out": Path("evals/results/result.json")}


def files(root: Path) -> dict[str, str]:
    if not root.is_dir() or root.is_symlink():
        raise ValueError("missing or unsafe asset root")
    inventory: dict[str, str] = {}
    for f in sorted(root.rglob("*")):
        if f.is_symlink() or not (f.is_file() or f.is_dir()):
            raise ValueError("no linked or special assets")
        if f.is_file():
            inventory[f.relative_to(root).as_posix()] = digest(f)
    return inventory


def expected_files(name: str, snapshot: Path) -> dict[str, str]:
    result = Result.model_validate_json(snapshot.read_bytes())
    source = result.source
    if source != (development_source() if name == "lesson" else held_out_source()):
        raise ValueError("unapproved recording")
    expected = {"clip.webm": result.video_sha256, "result.json": digest(snapshot)}
    track = captions(result.transcript, source.start_ms)
    expected["captions.vtt"] = hashlib.sha256(track.encode()).hexdigest()
    approved = json.loads(Path("data/playback.json").read_bytes())[name]
    if any(approved[k] != expected[k] for k in ("captions.vtt", "result.json")):
        raise ValueError("stale playback identity")
    credits = (
        f"{source.title} by {source.creator}\n{source.original_url}\n{source.commons_url}\n"
        f"{source.license.id} · {source.license.url}\n"
        f"Source interval [{source.start_ms}, {source.end_ms}) ms. {source.transformations}\n"
        f"Automatic speech transcription by faster-whisper. Visual selection by "
        f"{result.provider.model} via {result.provider.route}. AI can make mistakes.\n"
    )
    expected["CREDITS.txt"] = hashlib.sha256(credits.encode()).hexdigest()
    for moment in result.moments:
        for frame in moment.candidates:
            expected[f"frame-{frame.at_ms}.jpg"] = frame.sha256
    return {f"{name}/{path}": sha for path, sha in expected.items()}


def approved_media() -> dict[str, str]:
    return {
        p: sha
        for name, snapshot in RECORDED.items()
        for p, sha in expected_files(name, snapshot).items()
    }


def verify(root: Path = ROOT) -> dict[str, str]:
    verify_archive()
    actual = files(root)
    expected = approved_media()
    if any(actual.get(key) != value for key, value in expected.items()):
        raise ValueError("missing or altered approved media, transcript, credit or result")
    extras = set(actual) - set(expected)
    if "index.html" not in extras or len(extras) != 3:
        raise ValueError("unexpected asset count")
    html = (root / "index.html").read_text()
    for suffix in ("css", "js"):
        paths = [p for p in extras if re.fullmatch(r"assets/index-[\w-]+\." + suffix, p)]
        if len(paths) != 1 or f'"/{paths[0]}"' not in html:
            raise ValueError("unrecognized viewer output")
    if re.search(r'\b(?:href|src)="(?:https?:)?//', html):
        raise ValueError("external asset in viewer")
    return actual


def main() -> None:
    if files(Path("frontend/public")) != approved_media():
        raise ValueError("unexpected public input. Restore just the approved archive.")
    verified = verify()
    checksum = hashlib.sha256(json.dumps(verified, sort_keys=True).encode()).hexdigest()
    print(
        f"Local candidate · {len(verified)} files · 2 verified lessons · exact credits, audio/video, VTT, JPEGs, results and SDK proof."
    )
    print(f"Manifest digest {checksum}")
    print("Local checks only. No deployment, external CI, registration verification or submission.")


if __name__ == "__main__":
    main()
