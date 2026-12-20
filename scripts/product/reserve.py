"""Second, source-only reserve. No ASR, labels by the developer, scoring or model runs."""

import argparse
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from scripts.rc2.media import once
from scripts.rc2.worksheet import LIMIT, check

from andaaz.alignment import unique_fields
from andaaz.inputs import digest
from andaaz.media import VIDEO, decoded_times, probe, transcode, video_args
from andaaz.scoring import Identity

ROOT = Path("artifacts/product/reserve")
REGISTER = Path("docs/evaluation/product/reserve.json")
TEMPLATE = Path("scripts/rc2/worksheet.html")
SOURCE = "624667f7235d4155b858e92f933d26d67303b1794f27757d74108c3f3562571d"
CLIP = "31f8d7c39625a6b58fa83d76a34c13f8aa011f76b40fdfe1aa4b8c402ad41105"
CREDIT = """<small>Pkwong89 · <a rel="noreferrer" href="https://commons.wikimedia.org/wiki/File:Sous_vide_overview_by_Nomiku_with_VO.webm">Sous vide overview by Nomiku with VO</a> · <a rel="noreferrer" href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a> · Source 0 to 84 s, resized and transcoded for local review.</small>"""


def identity() -> Identity:
    spec = Identity(source=SOURCE, video=CLIP, start=0, end=84000)
    if REGISTER.is_symlink() or Identity.model_validate_json(REGISTER.read_bytes()) != spec:
        raise ValueError("unexpected reserve")
    return spec


def page() -> str:
    if digest(TEMPLATE) != "5f96cca913f424f0dff40588391245d6a56b19503d234d08cfb0009512e93db2":
        raise ValueError("review template changed")
    text = TEMPLATE.read_text()
    credit = next(line for line in text.splitlines() if line.startswith("<small>USDA"))
    extra = Path(__file__).with_name("screening.html").read_text()
    for old, new in (
        (credit, CREDIT),
        ("Pumpkin curry soup", "Sous vide overview"),
        ("pumpkin-labels", "nomiku-labels"),
        ("90 seconds", "84 seconds"),
        ('max="90"', 'max="84"'),
        ("Math.min(90,", "Math.min(84,"),
        (
            "If the clip has no instructions, report that separately.",
            "Use a screening note below if you cannot mark any actions.",
        ),
        ("/*MANIFEST*/", identity().model_dump_json()),
        ("</html>", extra + "</html>"),
    ):
        text = text.replace(old, new)
    return text


def prepare() -> None:
    spec = identity()
    raw = ROOT / "nomiku.webm"
    video = ROOT / VIDEO
    if any(p.is_symlink() for p in (*ROOT.parents, ROOT, raw, video)):
        raise ValueError("linked reserve")
    if not raw.is_file() or raw.stat().st_size != 21547217 or digest(raw) != spec.source:
        raise ValueError("source changed")
    probe(raw, 84488, excerpt_end=spec.end)
    if not video.exists():
        with TemporaryDirectory(dir=ROOT) as temp:
            f = Path(temp) / VIDEO
            transcode(raw, f, 0, "-t", "84000ms", *video_args(0))
            if digest(f) != spec.video:
                raise ValueError("different encoder output")
            video.hardlink_to(f)
    if not video.is_file() or digest(video) != spec.video:
        raise ValueError("wrong reserve copy")
    probe(video, spec.end)
    count = len(decoded_times(video, spec.end))
    once(ROOT / "index.html", page())
    print(f"Second reserve · {count} verified video times · 84000 ms · {spec.video}")
    print("Offline, source-only worksheet. No content judgement, inference or evaluation.")


def rows_received(data: bytes) -> int:
    if not 0 < len(data) <= LIMIT:
        raise ValueError("bad worksheet size")
    obj = json.loads(data, object_pairs_hook=unique_fields)
    if not isinstance(obj, dict) or "independent" not in obj or obj["independent"] is not True:
        raise ValueError("not a completed worksheet")
    return len(check(data, identity()).rows)


def status() -> int:
    path = ROOT / "nomiku-labels.json"
    note = ROOT / "nomiku-screening.json"
    try:
        video = ROOT / VIDEO
        if (
            any(p.is_symlink() for p in (*ROOT.parents, ROOT, video, path, note))
            or not video.is_file()
            or digest(video) != identity().video
            or note.exists()
            or not path.is_file()
            or path.stat().st_size > LIMIT
        ):
            raise ValueError("no unambiguous worksheet")
        count = rows_received(path.read_bytes())
    except (OSError, ValueError, RecursionError):
        print(
            "BLOCKED · no eligible label file, conflicting screen, or identity failure. Holdout sealed."
        )
        return 2
    print(
        f"{count} rows pass structural checks. Authorship, owner consent and release remain unverified. Holdout sealed."
    )
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    cli = argparse.ArgumentParser()
    cli.add_argument("--status", action="store_true")
    if cli.parse_args().status:
        raise SystemExit(status())
    prepare()
