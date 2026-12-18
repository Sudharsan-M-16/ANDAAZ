"""Prepare an offline, prediction-free annotation copy of the held-out recording."""

import json
import shutil
from pathlib import Path

from andaaz.inputs import digest, held_out_source, recording
from andaaz.media import VIDEO, prepare


def main() -> None:
    source = held_out_source()
    recording(source, download=True, evaluation=True)
    folder, media = prepare(source, evaluation=True)
    destination = Path("artifacts/blind")
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / VIDEO
    if not target.exists():
        shutil.copyfile(folder / VIDEO, target)
    if digest(target) != media.video_sha256:
        raise ValueError("blind copy integrity failure")
    manifest = {
        "source": source.sha256,
        "video": media.video_sha256,
        "start": source.start_ms,
        "end": source.end_ms,
    }
    page = Path("scripts/worksheet.html").read_text().replace("/*MANIFEST*/", json.dumps(manifest))
    (destination / "index.html").write_text(page)
    print("Blind worksheet · artifacts/blind/index.html")
    print(json.dumps(manifest, sort_keys=True))


if __name__ == "__main__":
    main()
