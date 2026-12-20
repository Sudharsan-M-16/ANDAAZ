"""Generate private, numbered contact sheets from checked proxy timestamps for review."""

import hashlib
import os
import re
import subprocess
from pathlib import Path

from scripts.rc2.media import BASE, DEV, DOCS

from andaaz.media import VIDEO

from .events import OUT, Row, sample, write
from .losses import TRIAL
from .navigation import check
from .ordering import read
from .vision import GRADES, PUBLIC

EVENTS = "ca50c4eb984e420c076e0d0fcdce1401d3b19aa4a42765a2eadbc3cbb11f8bec"
INVENTORY = PUBLIC / "event-frames.json"
FOLDER = Path("artifacts/ultimate/events")
WIDTH, HEIGHT = 384, 216
BATCH = 16


def exact_times(nav: Row) -> list[tuple[int, int]]:
    return sorted(
        {(case["ref"], t) for arm in nav.values() for case in arm["cases"] for t in case["exact"]}
    )


def retained(name: str) -> dict[tuple[int, int], bool]:
    check(PUBLIC / "grades.json", GRADES)
    check(DOCS / "trial-results.json", TRIAL)
    mapping = {
        r["prediction"]: r["reference"]
        for r in read(DOCS / "trial-results.json")[name]["cases"]
        if r["prediction"] is not None
    }
    return {
        (mapping[r["index"]], frame["at"]): frame["relevant"]
        for r in read(PUBLIC / "grades.json")["rows"]
        if r["clip"] == name
        for frame in r["frames"]
    }


def pixels(name: str, ticks: list[int]) -> dict[int, bytes]:
    if name not in DEV or not 0 < len(ticks) <= 180 or ticks != sorted(set(ticks)):
        raise ValueError("invalid development request")
    data = sample(name)
    if not set(ticks) <= set(data.ticks):
        raise ValueError("invalid time")
    select = "+".join(f"eq(n\\,{t * 24 // 1000})" for t in ticks)
    vf = (
        f"select={select},showinfo,scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=decrease,"
        f"pad={WIDTH}:{HEIGHT}:(ow-iw)/2:(oh-ih)/2,format=rgb24"
    )
    raw = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-hide_banner",
            "-nostats",
            "-protocol_whitelist",
            "file",
            # WebM audio preroll can precede video zero. Preserve decoded PTS.
            "-copyts",
            "-threads",
            "2",
            "-i",
            str(BASE / name / VIDEO),
            "-an",
            "-vf",
            vf,
            "-fps_mode",
            "passthrough",
            "-frames:v",
            str(len(ticks)),
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        check=True,
        capture_output=True,
        timeout=90,
    )
    actual = [round(float(t) * 1000) for t in re.findall(rb"\bpts_time:([0-9.]+)", raw.stderr)]
    size = WIDTH * HEIGHT * 3
    if actual != ticks or len(raw.stdout) != len(ticks) * size:
        raise ValueError("unverified presentation time")
    return {t: raw.stdout[i * size : (i + 1) * size] for i, t in enumerate(ticks)}


def tile(rows: list[bytes], target: Path, first: int) -> None:
    if not 1 <= len(rows) <= BATCH or target.is_symlink():
        raise ValueError("invalid contact sheet request")
    vf = (
        "pad=iw:ih+24:0:24:black,"
        "drawtext=fontcolor=white:fontsize=19:x=8:y=2:"
        f"start_number={first}:text='%{{frame_num}}',"
        f"tile=4x{(len(rows) + 3) // 4}"
    )
    data = subprocess.run(
        [
            "ffmpeg",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{WIDTH}x{HEIGHT}",
            "-i",
            "pipe:0",
            "-vf",
            vf,
            "-frames:v",
            "1",
            "-f",
            "image2pipe",
            "-c:v",
            "png",
            "pipe:1",
        ],
        input=b"".join(rows),
        capture_output=True,
        timeout=30,
        check=True,
    ).stdout
    if target.exists() and target.read_bytes() == data:
        return
    with target.open("xb") as f:
        f.write(data)


def prepare() -> None:
    os.umask(0o077)
    check(OUT, EVENTS)
    if any(p.is_symlink() for p in (FOLDER, *FOLDER.parents)):
        raise ValueError("unexpected link")
    FOLDER.mkdir(parents=True, exist_ok=True, mode=0o700)
    result: Row = {}
    for name in DEV:
        exact = exact_times(read(OUT)["recordings"][name]["navigation"])
        prior = retained(name)
        frames = pixels(name, sorted({t for _, t in exact}))
        records = [
            dict(
                ref=j,
                at=t,
                retained=prior.get((j, t)),
                rgb_sha256=hashlib.sha256(frames[t]).hexdigest(),
            )
            for j, t in exact
        ]
        for i in range(0, len(exact), BATCH):
            tile([frames[t] for _, t in exact[i : i + BATCH]], FOLDER / f"{name}-{i}.png", i)
        print(
            name,
            len(exact),
            "candidate-reference pairs",
            len(frames),
            "decoded frames",
            sum(r["retained"] is not None for r in records),
            "retained",
        )
        result[name] = records
    write(INVENTORY, dict(schedule=EVENTS, prior=GRADES, recordings=result))


if __name__ == "__main__":
    prepare()
