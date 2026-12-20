"""Owner-reported screening with aggregate audio checks only. Never emit a label sheet."""

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Literal

from pydantic import field_validator
from scripts.rc2.media import BASE, DOCS, once

from andaaz.alignment import unique_fields
from andaaz.contracts import Record, ShortText
from andaaz.inputs import digest
from andaaz.scoring import Identity

REPORT = Path("docs/evaluation/product/pumpkin-intake.json")


class Screen(Record):
    status: Literal["excluded_pending_independent_review"]
    reported_by: Literal["owner"]
    reported_spoken_cooking_instructions: Literal[0]
    report_basis: ShortText
    worksheet_assistance: ShortText
    independent: Literal[False]
    eligible_for_scoring: Literal[False]
    rows: tuple[()]
    manifest: Identity

    @field_validator("independent", "eligible_for_scoring", mode="before")
    @classmethod
    def only_false(cls, value: object) -> bool:
        if value is not False:
            raise ValueError("screening cannot confer approval")
        return False

    @field_validator("reported_spoken_cooking_instructions", mode="before")
    @classmethod
    def only_zero(cls, value: object) -> int:
        if type(value) is not int or value != 0:
            raise ValueError("no spoken rows were supplied")
        return 0


def screening(data: bytes) -> Screen:
    json.loads(data, object_pairs_hook=unique_fields)
    report = Screen.model_validate_json(data)
    if report.manifest != Identity.model_validate_json((DOCS / "blind.json").read_bytes()):
        raise ValueError("source identity changed")
    return report


def main() -> None:
    os.umask(0o077)
    report = screening(REPORT.read_bytes())
    folder = BASE / "blind"
    video = folder / "clip.webm"
    if (
        any(p.is_symlink() for p in (folder, *folder.parents, video))
        or digest(video) != report.manifest.video
    ):
        raise ValueError("wrong excerpt")
    cmd = [
        "ffmpeg",
        "-v",
        "info",
        "-nostdin",
        "-protocol_whitelist",
        "file",
        "-i",
        str(video),
        "-map",
        "0:a:0",
        "-af",
        "volumedetect",
        "-f",
        "null",
        "-",
    ]
    process = subprocess.run(cmd, capture_output=True, timeout=30, check=True, text=True)
    level = re.search(r"mean_volume: (-?[0-9.]+) dB", process.stderr)
    if not level:
        raise ValueError("unreadable audio level")
    db = float(level[1])
    once(folder / "pumpkin-screening.json", REPORT.read_text())
    once(
        folder / "pumpkin-screening.html",
        f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'">
<title>Pumpkin curry soup · Screening</title>
<style>body{{margin:8vh auto;padding:0 5%;max-width:40rem;background:#fbf7ef;color:#20362c;font:18px/1.55 system-ui}}
h1{{font:36px Georgia}}b{{color:#8b3f25}}dt{{font-weight:650}}dd{{margin:0 0 1rem}}small{{overflow-wrap:anywhere}}</style>
<main><b>ANDAAZ · Private source review</b>
<h1>Pumpkin curry soup</h1>
<p>USDA Multimedia, Lance Cheung · 74 to 164 s · 90-second excerpt</p>
<dl><dt>Spoken cooking instructions reported by the owner</dt><dd>None reported. No rows entered.</dd>
<dt>Exact speech, times, visual intervals and amounts</dt><dd>Left blank. No words were supplied to support a row.</dd>
<dt>Audio check</dt><dd>FFmpeg measured a mean volume of {db:.1f} dB. This check cannot identify speech.</dd>
<dt>Review status</dt><dd>Excluded from scoring. The owner's observation was recorded with AI assistance.
Independent review is unconfirmed. No predictions were run.</dd></dl>
<small>Excerpt SHA-256 · {report.manifest.video}</small></main></html>
""",
    )
    print(
        f"Owner report · 0 spoken instructions reported · 0 rows · excluded · mean volume {db:.1f} dB · 0 predictions"
    )
    print("Screening", digest(REPORT), "· source", report.manifest.video)


if __name__ == "__main__":
    main()
