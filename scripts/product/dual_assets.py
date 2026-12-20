"""Optional local image/text study. Pin data files and check upstream reports before download."""

import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.request import build_opener

from andaaz.alignment import unique_fields

from .language_assets import Mirror, acquire, allowed, verify

BASE = "google/siglip2-base-patch16-224"
SOURCE = "75de2d55ec2d0b4efc50b3e9ad70dba96a7b2fa2"
REPO = "onnx-community/siglip2-base-patch16-224-ONNX"
REV = "dedd1e35000301332db9d8d769b3c0f9d5af72ad"
LOCAL = Path("artifacts/ultimate/encoders") / REV
VISION = "onnx/vision_model_int8.onnx"
TEXT = "onnx/text_model_int8.onnx"
TOKENIZER = "tokenizer.json"
ASSETS = {
    VISION: (94553333, "0dd31785a2713f1113ef2272472165c69d580473dae38d7b47568ac587795e70"),
    TEXT: (283438275, "3a0603d3a00c05a80a6ded4743c16aaac7b1e62cdcc7e362e7ce418659b96400"),
    TOKENIZER: (34363039, "cb9140fae3ac5122c972d37adf83e1248471a38147ad76f8215c8872c6fd8322"),
}


def review(repo: str, revision: str, meta: dict[str, Any]) -> None:
    if (
        meta["id"] != repo
        or meta["sha"] != revision
        or meta["gated"] is not False
        or meta["private"] is not False
        or meta["disabled"] is not False
        or meta["cardData"]["license"] != "apache-2.0"
        or meta["securityRepoStatus"]["scansDone"] is not True
        or meta["securityRepoStatus"]["filesWithIssues"] != []
    ):
        raise ValueError("registry check failed")
    if (repo, revision) == (BASE, SOURCE):
        return
    if (repo, revision) != (REPO, REV) or meta["cardData"]["base_model"] != BASE:
        raise ValueError("unreviewed conversion")
    files = {s["rfilename"]: s for s in meta["siblings"]}
    if len(files) != len(meta["siblings"]):
        raise ValueError("ambiguous registry")
    for name, (size, digest) in ASSETS.items():
        info = files[name]
        if (info["size"], info["lfs"]["sha256"]) != (size, digest):
            raise ValueError("unexpected artifact")


def preflight() -> None:
    for repo, revision in ((BASE, SOURCE), (REPO, REV)):
        url = (
            f"https://huggingface.co/api/models/{repo}/revision/{revision}"
            "?securityStatus=true&blobs=true"
        )
        try:
            with build_opener(Mirror()).open(url, timeout=30) as response:
                if response.status != 200 or not allowed(response.geturl()):
                    raise ValueError("registry response")
                raw: bytes = response.read(1000001)
        except OSError as exc:
            raise ValueError("registry unavailable " + type(exc).__name__) from None
        if len(raw) > 1000000:
            raise ValueError("oversize registry")
        review(repo, revision, json.loads(raw, object_pairs_hook=unique_fields))
        print(repo, revision, "Apache-2.0, public, registry scan complete, no files flagged")


def path(name: str) -> Path:
    if name not in ASSETS:
        raise ValueError("unknown encoder asset")
    return LOCAL / Path(name).name


def checked(name: str) -> bytes:
    p = path(name)
    n, sha = ASSETS[name]
    if any(x.is_symlink() for x in (p, *p.parents)) or not p.is_file() or p.stat().st_size != n:
        raise ValueError("unexpected asset type or size")
    with p.open("rb") as f:
        raw = f.read(n + 1)
    if len(raw) != n or hashlib.sha256(raw).hexdigest() != sha:
        raise ValueError("unexpected asset digest")
    return raw


def prepare(*, download: bool) -> None:
    if download:
        preflight()
    for name, (n, sha) in ASSETS.items():
        p = path(name)
        acquire(f"{REPO}/resolve/{REV}/{name}", p, n, sha, download=download)
        print(name, n, verify(p, n, sha))


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] == ["registry"]:
        preflight()
    elif sys.argv[1:] in (["acquire"], ["verify"]):
        prepare(download=sys.argv[1] == "acquire")
    else:
        raise SystemExit("Expected registry, acquire or verify")
