"""Verified model and metadata only. No execution of upstream code or downloads by inference."""

import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.request import build_opener

from andaaz.alignment import unique_fields

from .language_assets import Mirror, acquire, allowed, verify

REPO = "zeropointnine/yamnet-onnx"
REV = "ac2ca3bd45d12ec1f19f1144205ea529b4e9dedf"
SOURCE = "Fhrozen/FSD50k"
DATA = "ccf1acaff12f3f4a4c10052dddafbb6d22152c9b"
ROOT = Path("artifacts/ultimate/acoustics")
MODEL = "yamnet.onnx"
LABELS = "yamnet_class_map.csv"
ASSETS = {
    MODEL: (16093603, "1510041dce24a2e9e84ec546807ac408ae496da6d1ed41bc3ccba649623f8e19"),
    LABELS: (14096, "cdf24d193e196d9e95912a2667051ae203e92a2ba09449218ccb40ef787c6df2"),
}
META = {
    "LICENSE-DATASET.md": (
        1599,
        "ebee1f320405cc09abfcc3c77e14fbc3adb9734d53f2ef5274d35eddcbb476f1",
    ),
    "labels/dev.csv": (3295716, "ce4ab5f01baa5a52b0ec892edaf137a7560743fce3a70155f8bf975c197ded1b"),
    "metadata/collection/collection_dev.csv": (
        1323379,
        "0a210e172dedf8ed4117cb43912c6ec08046c61000ba348d11d216dbe62bd3f9",
    ),
    "metadata/dev_clips_info_FSD50K.json": (
        22494560,
        "b31a2eb130aea6d545d4b48511b24dfd0120420567a8d1066c52d54968bb3735",
    ),
}


def registry(model: bool) -> dict[str, Any]:
    kind, repo, revision, limit = (
        ("models", REPO, REV, 500_000) if model else ("datasets", SOURCE, DATA, 32_000_000)
    )
    query = "blobs=true&securityStatus=true" if model else "blobs=true"
    url = f"https://huggingface.co/api/{kind}/{repo}/revision/{revision}?{query}"
    try:
        with build_opener(Mirror()).open(url, timeout=40) as response:
            if response.status != 200 or not allowed(response.geturl()):
                raise ValueError("untrusted response")
            raw: bytes = response.read(limit + 1)
    except OSError as error:
        raise ValueError("registry unavailable " + type(error).__name__) from None
    if len(raw) > limit:
        raise ValueError("registry limit")
    d: dict[str, Any] = json.loads(raw, object_pairs_hook=unique_fields)
    if (
        d["id"] != repo
        or d["sha"] != revision
        or d["gated"] is not False
        or d["private"] is not False
        or d["disabled"] is not False
        or d["cardData"]["license"] != ("apache-2.0" if model else "cc-by-4.0")
    ):
        raise ValueError("unexpected source")
    return d


def check_model(d: dict[str, Any]) -> None:
    status = d["securityRepoStatus"]
    files = {f["rfilename"]: f for f in d["siblings"]}
    if (
        status["scansDone"] is not True
        or status["filesWithIssues"] != []
        or len(files) != len(d["siblings"])
        or set(files) != {MODEL, LABELS, ".gitattributes", "README.md"}
        or (files[MODEL]["size"], files[MODEL]["lfs"]["sha256"]) != ASSETS[MODEL]
        or files[LABELS]["blobId"] != "9c07d818a6fba1a31c2950732c2fe49a16687c5a"
    ):
        raise ValueError("unreviewed conversion")


def assets(*, model: bool, download: bool) -> None:
    if download:
        d = registry(model)
        if model:
            check_model(d)
            print(REPO, REV, "Apache-2.0. Registry scan complete with no files flagged.")
        else:
            print(SOURCE, DATA, "CC BY 4.0 dataset metadata. Development split only.")
    base = f"{REPO}/resolve/{REV}" if model else f"datasets/{SOURCE}/resolve/{DATA}"
    for name, (size, sha) in (ASSETS if model else META).items():
        local = ROOT / Path(name).name
        acquire(f"{base}/{name}", local, size, sha, download=download)
        print(name, size, verify(local, size, sha), flush=True)


if __name__ == "__main__":
    os.umask(0o077)
    if len(sys.argv) != 2 or sys.argv[1] not in ("acquire", "verify"):
        raise SystemExit("Expected acquire or verify")
    for model in (True, False):
        assets(model=model, download=sys.argv[1] == "acquire")
