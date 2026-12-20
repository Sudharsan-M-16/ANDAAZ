"""The only two files used by private text retrieval. Public acquisition is explicit."""

import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.request import build_opener

from andaaz.alignment import unique_fields
from andaaz.meaning import MODEL_SHA, REV, TOKEN_SHA, Encoder
from andaaz.session import checked_bytes

from .language_assets import Mirror, acquire, allowed, verify

REPO = "intfloat/multilingual-e5-small"
ROOT = Path("artifacts/ultimate/encoders") / REV
WEIGHTS = "onnx/model.onnx"
TOKENS = "tokenizer.json"
ASSETS = {
    WEIGHTS: (470268510, MODEL_SHA),
    TOKENS: (17082730, TOKEN_SHA),
}


def validate(d: dict[str, Any]) -> None:
    status = d["securityRepoStatus"]
    files = {x["rfilename"]: x for x in d["siblings"]}
    if (
        d["id"] != REPO
        or d["sha"] != REV
        or d["cardData"]["license"] != "mit"
        or any(d[k] is not False for k in ("private", "gated", "disabled"))
        or status["scansDone"] is not True
        or status["filesWithIssues"] != []
        or len(files) != len(d["siblings"])
    ):
        raise ValueError("changed registry or security review")
    for name, (size, want) in ASSETS.items():
        f = files[name]
        if (f["size"], f["lfs"]["size"], f["lfs"]["sha256"]) != (size, size, want):
            raise ValueError("unreviewed asset")


def preflight() -> None:
    url = f"https://huggingface.co/api/models/{REPO}/revision/{REV}?securityStatus=true&blobs=true"
    try:
        with build_opener(Mirror()).open(url, timeout=30) as response:
            if response.status != 200 or not allowed(response.geturl()):
                raise ValueError("untrusted response")
            data: bytes = response.read(1_200_001)
    except OSError as exc:
        raise ValueError("registry unavailable " + type(exc).__name__) from None
    if len(data) > 1_200_000:
        raise ValueError("registry limit")
    validate(json.loads(data, object_pairs_hook=unique_fields))
    print(REPO, REV, "public, MIT, scanned with no flagged files", flush=True)


def encoder() -> Encoder:
    root = Path(__file__).resolve().parents[2] / ROOT
    return Encoder(
        checked_bytes(root / Path(WEIGHTS).name, ASSETS[WEIGHTS][0]),
        checked_bytes(root / TOKENS, ASSETS[TOKENS][0]),
    )


def main() -> None:
    if sys.argv[1:] not in (["acquire"], ["verify"]):
        raise ValueError("choose public acquisition or offline verification")
    download = sys.argv[1] == "acquire"
    if download:
        preflight()
    for name, (n, want) in ASSETS.items():
        file = ROOT / Path(name).name
        acquire(f"{REPO}/resolve/{REV}/{name}", file, n, want, download=download)
        print(verify(file, n, want), name, flush=True)
    if {x.name for x in ROOT.iterdir()} != {Path(n).name for n in ASSETS}:
        raise ValueError("unexpected model files")


if __name__ == "__main__":
    os.umask(0o077)
    main()
