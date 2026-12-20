"""Validate the independent product film against the recorded app and SDK turns."""

import argparse
import json
import re
import subprocess
from pathlib import Path
from typing import cast

import numpy as np
from build_kit import regular, sha
from check_film import (
    BASE,
    STAGES,
    TRACE,
    VIDEO,
    compare,
    pixels,
    probe,
    receipts,
    stamp,
    video_info,
)
from preview import BUILD, DEST, REVISION

ROOT = DEST.parent
WORK = ROOT / "director/render"
TAKE = ROOT / "director/take1"
PLAN = Path("scripts/product/cut.json")
REPORT = BUILD.with_name("film.json")
MOVIE = "ANDAAZ-product.mp4"
SRT = "ANDAAZ-product.en.srt"
POSTER = "product-thumbnail.jpg"
PROOF = Path("docs/evaluation/strands-proof.json")
SOURCES = (
    BUILD,
    PROOF,
    TRACE,
    PLAN,
    Path("scripts/preview_film.py"),
    Path("scripts/film/film.css"),
    Path("scripts/film/common.mjs"),
    Path("scripts/check_film.py"),
    *(
        Path(f"scripts/product/{name}.mjs")
        for name in ("player", "capture", "film", "render", "playback")
    ),
)


def checksum(path: Path) -> str:
    return sha(regular(path))


def captions(cues: list[tuple[float, str, str]], end: float) -> str:
    if not cues or cues[0][0] != 0 or end != 173.2:
        raise ValueError("wrong preview timeline")
    text: list[str] = []
    for i, (start, label, line) in enumerate(cues):
        stop = cues[i + 1][0] if i + 1 < len(cues) else end
        if not start < stop or not line.strip() or len(line) / (stop - start) > 18:
            raise ValueError("caption timing or density")
        prefix = "[Cook] " if label == "Source audio" else ""
        text.append(f"{i + 1}\n{stamp(start)} --> {stamp(stop)}\n{prefix}{line}\n")
    return "\n".join(text)


def decode(path: Path) -> None:
    result = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-nostdin",
            "-xerror",
            "-nostats",
            "-i",
            str(path),
            "-map",
            "0",
            "-af",
            "ebur128=peak=true:framelog=verbose",
            "-f",
            "null",
            "-",
        ],
        check=True,
        timeout=150,
        stderr=subprocess.PIPE,
        text=True,
    )
    volume = float(re.findall(r"I:\s+([-\d.]+) LUFS", result.stderr)[-1])
    peak = float(re.findall(r"Peak:\s+([-\d.]+) dBFS", result.stderr)[-1])
    if not (-23 <= volume <= -13 and peak <= -1.0):
        raise ValueError("audio needs review")
    print(f"Full audio + picture decode passed · {volume} LUFS · {peak} dB true peak")


def sample(path: Path, at: float, *, inset: bool) -> bytes:
    transform = "crop=1280:900:640:0," if inset else ""
    return subprocess.check_output(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-ss",
            str(at),
            "-i",
            str(path),
            "-vf",
            transform + "scale=320:225:flags=area,format=gray",
            "-frames:v",
            "1",
            "-f",
            "rawvideo",
            "-",
        ],
        timeout=12,
    )


def match_screen(left: bytes, right: bytes) -> float:
    if len(left) != 320 * 225 or len(right) != len(left):
        raise ValueError("missing player sample")
    a = np.frombuffer(left, np.uint8).astype(np.int16)
    diff = np.abs(a - np.frombuffer(right, np.uint8))
    if a.std() < 10 or diff.mean() > 4 or np.count_nonzero(diff > 36) > 0.01 * diff.size:
        raise ValueError("different player view")
    return round(float(diff.mean()), 3)


def verify(base: Path) -> dict[str, object]:
    cut = json.loads(regular(PLAN))
    build = json.loads(regular(BUILD))
    recording = json.loads(regular(TAKE / "capture.json"))
    if not (
        build["product_commit"] == recording["commit"] == REVISION
        and build["preview_sha256"] == recording["archive"] == checksum(DEST)
        and cut["master"] == checksum(VIDEO)
        and cut["capture"] == checksum(TAKE / "capture.json")
        and recording["movie"]["sha256"] == checksum(TAKE / "player.webm")
        and cut["take"] == TAKE.name
    ):
        raise ValueError("film inputs changed")
    for key, photo in recording["photos"].items():
        if not re.fullmatch("[a-z]+", key) or checksum(TAKE / f"{key}.png") != photo["sha256"]:
            raise ValueError("player still changed")
    receipts()
    movie = base / MOVIE
    video_info(probe(movie))
    (image,) = probe(base / POSTER)
    if (image["width"], image["height"]) != (1280, 720) or (
        base / POSTER
    ).stat().st_size > 2_000_000:
        raise ValueError("thumbnail format")
    if captions(cut["captions"], cut["end"]).encode() != regular(base / SRT):
        raise ValueError("captions differ from product edit")
    print(len(cut["captions"]), "timed captions · ≤18 characters/s · 1280x720 thumbnail")
    decode(movie)
    probes = json.loads(Path("docs/release/film.json").read_bytes())["recordings"]
    for name, at in STAGES.items():
        key = f"probe/{name}.png"
        if checksum(BASE / key) != probes[key]:
            raise ValueError("unexpected command capture")
        error = compare(pixels(BASE / key, 0), pixels(movie, at))
        print(f"Recorded SDK {name} at {at} s · mean absolute luma difference {error}/255")
    # Use the original browser times. No scoring against still graphics or stale RC1 UI.
    for at, ref in (
        (31.8, 5.96),
        (37.48, 11.64),
        (44, 18.16),
        (57.8, 21.72),
        (63.6, 27.52),
        (69.2, 32.6),
        (73, 36.4),
        (85, 40.92),
    ):
        error = match_screen(
            sample(TAKE / "player.webm", ref, inset=False), sample(movie, at, inset=True)
        )
        print(f"Player {ref} s → film {at} s · mean absolute luma difference {error}/255")
    return {
        "product_commit": REVISION,
        "preview_sha256": build["preview_sha256"],
        "recording": recording,
        "master_sha256": cut["master"],
        "checkpoints_seconds": STAGES,
        "sources": {p.as_posix(): checksum(p) for p in SOURCES},
        "media": {name: checksum(base / name) for name in (MOVIE, SRT, POSTER)},
    }


def preserve(target: Path, content: bytes) -> None:
    if target.exists():
        if regular(target) != content:
            raise ValueError("existing file differs, preserve both versions")
        return
    if any(parent.is_symlink() for parent in target.parents):
        raise ValueError("linked folder")
    with target.open("xb") as f:
        f.write(content)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--seal", action="store_true")
    seal = parser.parse_args().seal
    record = verify(WORK if seal else ROOT)
    if seal:
        for name in (MOVIE, SRT, POSTER):
            data = regular(WORK / name)
            if sha(data) != cast(dict[str, str], record["media"])[name]:
                raise ValueError("media changed after review")
            preserve(ROOT / name, data)
        preserve(REPORT, (json.dumps(record, sort_keys=True, indent=2) + "\n").encode())
    if json.loads(regular(REPORT)) != record:
        raise ValueError("private product film drift")
    print("Verified private preview", checksum(ROOT / MOVIE))


if __name__ == "__main__":
    main()
