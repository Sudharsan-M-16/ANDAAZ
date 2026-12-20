"""Six chronological positions per operation. Decode once, preserve image and cell identity."""

import hashlib
import os
import subprocess
from collections.abc import Iterator
from pathlib import Path

from scripts.rc2.media import DEV

from andaaz.evidence import MAX_CUES
from andaaz.media import read_image
from andaaz.operations import Operation, build
from andaaz.proof import sha
from andaaz.sequence import SLOTS, prompt
from andaaz.strands_local import MODEL

from .events import Row, sample, write
from .navigation import check
from .ordering import read
from .sheets import HEIGHT, WIDTH, pixels, tile
from .vision import PUBLIC, config, key_for

PRIVATE = Path("artifacts/ultimate/sequence")
INPUTS = PUBLIC / "sequence-inputs.json"
PROTOCOL = "8d110dcb9d602fb16f0811a552e7b737891e5aaf9b3a17667a0ded754202248c"
OPERATIONS = "e24a9b16f1e550351861df235c4dede584bd351ac2d956c70bd7100f91d3fe01"


def pair(a: bytes, b: bytes) -> bytes:
    if len(a) != len(b) or len(a) != WIDTH * HEIGHT * 3:
        raise ValueError("wrong image dimensions")
    return subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-s",
            f"{WIDTH}x{2 * HEIGHT}",
            "-i",
            "pipe:0",
            "-frames:v",
            "1",
            "-q:v",
            "2",
            "-c:v",
            "mjpeg",
            "-f",
            "image2pipe",
            "pipe:1",
        ],
        input=a + b,
        capture_output=True,
        timeout=20,
        check=True,
    ).stdout


def operations(name: str) -> tuple[Operation, ...]:
    s = sample(name)
    result = build(s.lines, s.clocks, s.ticks, s.length, s.proxy)
    check(PUBLIC / "operation-scores.json", OPERATIONS)
    retained = read(PUBLIC / "operation-scores.json")["recordings"][name]["arms"]["combined"]
    if [i.event.word for i in result.items] != retained["words"] or any(
        len(item.window.times) != len(SLOTS) for item in result.items
    ):
        raise ValueError("operation inventory changed")
    return result.items


def paths(name: str, word: int) -> list[Path]:
    if (
        name not in DEV
        or not 0 <= word < 100000
        or any(p.is_symlink() for p in (PRIVATE, *PRIVATE.parents))
    ):
        raise ValueError("unregistered study path")
    return [PRIVATE / f"{name}-{word}-{i}.jpg" for i in "ABC"]


def plan(name: str, *, create: bool) -> Iterator[tuple[Row, str, tuple[bytes, ...]]]:
    items = operations(name)
    data = sample(name)
    times = [t for op in items for t in op.window.times]
    frames = pixels(name, sorted(set(times))) if create else {}
    if create:
        for i in range(0, len(times), 12):
            tile([frames[t] for t in times[i : i + 12]], PRIVATE / f"{name}-{i}.png", i)
    for j, item in enumerate(items):
        focus = item.event
        timeslot = item.window.times
        text = prompt(item, data.lines[focus.line])
        files = paths(name, focus.word)
        if create:
            for k, target in enumerate(files):
                image = pair(frames[timeslot[2 * k]], frames[timeslot[2 * k + 1]])
                if target.is_symlink():
                    raise ValueError("invalid local image path")
                if not target.exists():
                    with target.open("xb") as f:
                        f.write(image)
                if read_image(target) != image:
                    raise ValueError("existing view differs")
        photos = tuple(read_image(p) for p in files)
        yield (
            dict(
                page=j // MAX_CUES + 1,
                word=focus.word,
                times=list(timeslot),
                key=key_for(MODEL, "sequence", text, photos),
                quote=sha(text),
                images=[hashlib.sha256(p).hexdigest() for p in photos],
            ),
            text,
            photos,
        )


def prepare() -> None:
    check(PUBLIC / "sequence-protocol.md", PROTOCOL)
    os.umask(0o077)
    paths(DEV[0], 0)
    PRIVATE.mkdir(parents=True, exist_ok=True, mode=0o700)
    records: Row = {}
    for name in DEV:
        records[name] = [r for r, _, _ in plan(name, create=True)]
        print(name, len(records[name]), "operations", len(records[name]) * 6, "positions")
    write(
        INPUTS,
        dict(
            protocol=PROTOCOL,
            operations=OPERATIONS,
            inference=config("sequence"),
            recordings=records,
        ),
    )


if __name__ == "__main__":
    prepare()
