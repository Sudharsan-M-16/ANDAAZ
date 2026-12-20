"""Explicit, public HTTPS downloads of pinned data assets. Never import repository code."""

import hashlib
import os
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

from andaaz.inputs import digest

ASR = "536b0662742c02347bc0e980a01041f333bce120"
FLEURS = "70bb2e84b976b7e960aa89f1c648e09c59f894dd"
LANDING = Path("artifacts/product/language")
MODEL = LANDING / "whisper"
SPEECH = LANDING / "fleurs"
SPECS = {
    "config.json": (2370, "e5047537059bd8f182d9ca64c470201585015187"),
    "model.bin": (483546902, "3e305921506d8872816023e4c273e75d2419fb89b24da97b4fe7bce14170d671"),
    "tokenizer.json": (2203239, "7818adb6de9fa3064d3ff81226fdd675be1f6344"),
    "vocabulary.txt": (459861, "c9074644d9d1205686f16d411564729461324b75"),
    "data/ta_in/dev.tsv": (507783, "b5d163f709c6941b56e653fd8e3d6f6ed2dee6b5"),
    "data/ta_in/audio/dev.tar.gz": (
        238893728,
        "63faa53c804949dae73c9a953927fb50d59540830261cff374588ba4c901f09e",
    ),
}


def allowed(url: str) -> bool:
    p = urlsplit(url)
    return (
        p.scheme == "https"
        and p.username is None
        and p.port in (None, 443)
        and p.hostname
        in {
            "huggingface.co",
            "us.aws.cdn.hf.co",
        }
    )


class Mirror(HTTPRedirectHandler):
    def redirect_request(
        self, req: Request, fp: object, code: int, msg: str, headers: object, newurl: str
    ) -> Request:
        if not allowed(newurl):
            raise ValueError("unreviewed redirect")
        return Request(newurl)


def verify(p: Path, n: int, want: str) -> str:
    if any(x.is_symlink() for x in (p, *p.parents)) or not p.is_file() or p.stat().st_size != n:
        raise ValueError("file size or type")
    sha = digest(p)
    if len(want) == 64:
        if want != sha:
            raise ValueError("asset hash")
    elif n > 3_000_000 or hashlib.sha1(f"blob {n}\0".encode() + p.read_bytes()).hexdigest() != want:
        raise ValueError("git blob mismatch")
    return sha


LARGE = "edaa852ec7e145841d8ffdb056a99866b5f0a478"
LARGE_FOLDER = LANDING / "large-v3"
LARGE_FILES = {
    "config.json": (2394, "75336feae814999bae6ccccdecf177639ffc6f9d"),
    "model.bin": (3087284237, "69f74147e3334731bc3a76048724833325d2ec74642fb52620eda87352e3d4f1"),
    "preprocessor_config.json": (340, "931c77a740890c46365c7ae0c9d350ba3cca908f"),
    "tokenizer.json": (2480617, "3a5e2ba63acdcac9a19ba56cf9bd27f185bfff61"),
    "vocabulary.json": (1068114, "0adcd01e7c237205d593b707e66dd5d7bc785d2d"),
    **{k: v for k, v in SPECS.items() if k.startswith("data/")},
}


def acquire(path: str, file: Path, n: int, want: str, *, download: bool) -> None:
    if any(x.is_symlink() for x in (file, *file.parents)):
        raise ValueError("linked asset")
    if download and not file.exists():
        file.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        url = "https://huggingface.co/" + path
        print("Fetching verified source", path, flush=True)
        try:
            with (
                NamedTemporaryFile(dir=file.parent) as tmp,
                build_opener(Mirror()).open(url, timeout=60) as response,
            ):
                if response.status != 200 or not allowed(response.geturl()):
                    raise ValueError("untrusted response")
                while part := response.read(262144):
                    if tmp.tell() + len(part) > n:
                        raise ValueError("oversize file")
                    tmp.write(part)
                tmp.flush()
                verify(Path(tmp.name), n, want)
                os.link(tmp.name, file)
        except OSError as error:
            raise ValueError(
                "asset acquisition failed: "
                + type(error).__name__
                + " "
                + str(getattr(error, "code", ""))
            ) from None


def assets(*, download: bool = False, large: bool = False) -> dict[str, str]:
    result: dict[str, str] = {}
    specs = LARGE_FILES if large else SPECS
    folder = LARGE_FOLDER if large else MODEL
    model = (
        "Systran/faster-whisper-large-v3/resolve/" + LARGE
        if large
        else "Systran/faster-whisper-small/resolve/" + ASR
    )
    for path, (n, want) in specs.items():
        corpus = path.startswith("data/")
        upstream = "datasets/google/fleurs/resolve/" + FLEURS if corpus else model
        file = (SPEECH if corpus else folder) / Path(path).name
        acquire(upstream + "/" + path, file, n, want, download=download)
        result[path] = verify(file, n, want)
        if download:
            print(result[path], path, flush=True)
    if set(f.name for f in folder.iterdir()) != {p for p in specs if "/" not in p}:
        raise ValueError("unreviewed model files")
    return result


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] not in ([], ["large"]):
        raise SystemExit("unknown model")
    assets(download=True, large=bool(sys.argv[1:]))
