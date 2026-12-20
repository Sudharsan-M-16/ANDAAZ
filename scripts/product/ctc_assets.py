"""Two public CTC exports and shared vocabulary. No remote Python, model hub client or login."""

import json
import os
import sys
from pathlib import Path
from typing import Any
from urllib.request import build_opener

from andaaz.alignment import unique_fields

from .language_assets import Mirror, acquire, allowed, verify

REPO = "sulabhkatiyar/indicconformer-120m-onnx"
REV = "16f1697d0631c9bb88e371fca24577efe0aa8617"
ROOT = Path("artifacts/ultimate/encoders") / REV
MODELS = {
    "hi": "fb362cae38fd183546d92a614bab2dcb6098702d53efb8e2f6fe850cda43e0d1",
    "ta": "5770cfa60b7c528cb51c1c863e07ee2e3f47d66005ffb587399caea3f6338cad",
}
VOCAB = (68_706, "8d512bd9506d7bd5e72342ceeebf4aa20df1e357")
FILES = {
    **{k + "/model.onnx": (493_060_285, v) for k, v in MODELS.items()},
    **{k + "/vocab.json": VOCAB for k in MODELS},
}


def validate(record: dict[str, Any]) -> None:
    status = record["securityRepoStatus"]
    assets = {r["rfilename"]: r for r in record["siblings"]}
    if (
        record["id"] != REPO
        or record["sha"] != REV
        or record["cardData"]["license"] != "cc-by-4.0"
        or any(record[k] is not False for k in ("gated", "private", "disabled"))
        or status["scansDone"] is not True
        or status["filesWithIssues"] != []
        or len(assets) != len(record["siblings"])
    ):
        raise ValueError("unreviewed CTC source")
    for key, (n, value) in FILES.items():
        spec = assets[key]
        if (
            spec["size"] != n
            or (len(value) == 40 and spec["blobId"] != value)
            or (len(value) == 64 and (spec["lfs"]["sha256"] != value or spec["lfs"]["size"] != n))
        ):
            raise ValueError("changed CTC asset")


def review() -> None:
    url = f"https://huggingface.co/api/models/{REPO}/revision/{REV}?blobs=true&securityStatus=true"
    try:
        with build_opener(Mirror()).open(url, timeout=30) as response:
            raw = response.read(1_000_001)
            if not allowed(response.geturl()) or response.status != 200 or len(raw) > 1_000_000:
                raise ValueError("invalid CTC source response")
    except OSError as error:
        raise ValueError("model metadata unavailable " + type(error).__name__) from None
    validate(json.loads(raw, object_pairs_hook=unique_fields))
    print(REPO, REV, "public CC BY 4.0, registry scan completed without flags", flush=True)


def assets(*, download: bool = False) -> dict[str, str]:
    if download:
        review()
    hashes: dict[str, str] = {}
    for key, (n, want) in FILES.items():
        # The two vocabulary entries are byte-identical at this revision.
        target = ROOT / ("tokens.json" if key.endswith(".json") else key)
        acquire(f"{REPO}/resolve/{REV}/{key}", target, n, want, download=download)
        hashes[key] = verify(target, n, want)
    return hashes


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] not in (["acquire"], ["verify"]):
        raise SystemExit("expected acquire or verify")
    for name, sha in assets(download=sys.argv[1] == "acquire").items():
        print(sha, name)
