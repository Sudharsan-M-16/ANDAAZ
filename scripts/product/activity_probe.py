"""Local diagnostic. Six generated gray frames only. No development or owner inputs."""

import asyncio
import json
import logging
import os
import re
import subprocess

from scripts import local_choice

from andaaz.claims import inspect_choice
from andaaz.selection import Fault, Request
from andaaz.stills import split_jpegs

TIMES = tuple(range(0, 3000, 500))


async def probe(size: tuple[int, int]) -> bool:
    from strands.types.exceptions import ContextWindowOverflowException

    data = subprocess.check_output(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-f",
            "lavfi",
            "-i",
            f"color=c=gray:size={size[0]}x{size[1]}:duration=3:rate=2",
            "-c:v",
            "mjpeg",
            "-q:v",
            "2",
            "-threads",
            "1",
            "-flags",
            "+bitexact",
            "-f",
            "image2pipe",
            "pipe:1",
        ],
        timeout=15,
        stderr=subprocess.DEVNULL,
    )
    frames = split_jpegs(data, TIMES, size)
    views = {f"c01-f{i:02d}": t for i, t in enumerate(TIMES, 1)}
    text = json.dumps(
        dict(
            cue_id="c01",
            quote="Wait for bubbles.",
            start_ms=500,
            end_ms=1000,
            views=list(views.items()),
        )
    )
    request = Request(text, tuple(views), tuple(frames[t] for t in TIMES), None)
    print("Local model", local_choice.route().model, "gray test panels", len(views), "size", size)
    try:
        async with asyncio.timeout(75):
            result = await local_choice.dispatch(request)
    except Fault as error:
        origin = error.__context__
        if isinstance(origin, ContextWindowOverflowException):
            sizes = re.findall(r"\((\d+) tokens\)", str(origin))
            print("Context overflow. Required and available tokens", sizes)
        else:
            print("Provider failure", error.code)
        return False
    answer, codes = inspect_choice("c01", views, 0, 3000, result.raw)
    print(
        "Tokens",
        result.tokens_in,
        result.tokens_out,
        "rejections",
        list(codes),
        "declined",
        answer is not None and answer.selected_frame_id is None,
    )
    return answer is not None and answer.selected_frame_id is None


async def main() -> int:
    for size in ((384, 216), (768, 432)):
        if not await probe(size):
            return 1
    return 0


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    os.umask(0o077)
    raise SystemExit(asyncio.run(main()))
