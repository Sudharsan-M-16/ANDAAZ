"""Reviewed input catalog and explicit, hash-checked public downloads."""

import hashlib
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

from andaaz.contracts import Source

ASR_REVISION = "d1d751a5f8271d482d14ca55d9e2deeebbae577f"
ASR_FILES = {
    "config.json": "666a9605530ac1f61fa8177f3702b4dacec9966749e42610839fcc32661d5fae",
    "model.bin": "62b2a45b05ee59acb4a5341b33ee35e041395d378d418a18acfe4c9e768ee37a",
    "tokenizer.json": "929c5252409436dce1b38a75d1abbcb5e132d170d8e324e4e04ed915fa2d22df",
    "vocabulary.txt": "ff77588746d3a2595d32ab5b69ffd7b95ce2441ac57533cb66fc3eb575a115cf",
}


def development_source() -> Source:
    # The reviewed, versioned catalog is the authority. Never accept a license from a model.
    source = Source.model_validate_json(Path("data/sources/mugu-bondibai.json").read_bytes())
    if source.role != "development":
        raise ValueError("evaluation source cannot be used for development")
    return source


def held_out_source() -> Source:
    source = Source.model_validate_json(Path("data/sources/jollof.json").read_bytes())
    if source.role != "evaluation" or source.sha256 == development_source().sha256:
        raise ValueError("not an independent evaluation source")
    return source


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _file(path: Path, url: str, sha256: str, size_limit: int, *, download: bool) -> Path:
    if not path.exists() and download:
        path.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=path.parent) as scratch:
            temp = Path(scratch) / "download"
            subprocess.run(
                [
                    "curl",
                    "-q",
                    "-fsSL",
                    "--proto",
                    "=https",
                    "--proto-redir",
                    "=https",
                    "--max-redirs",
                    "4",
                    "--connect-timeout",
                    "10",
                    "--max-time",
                    "420",
                    "--max-filesize",
                    str(size_limit),
                    "-A",
                    "ANDAAZ/0.1 (local media study)",
                    "-o",
                    str(temp),
                    url,
                ],
                check=True,
                timeout=425,
            )
            if digest(temp) != sha256:
                raise ValueError(f"download integrity failure for {path.name}")
            temp.replace(path)
        return path
    if not path.is_file() or path.is_symlink():
        raise ValueError(f"missing or unsafe {path.name}, run make acquire")
    if path.stat().st_size > size_limit or digest(path) != sha256:
        raise ValueError(f"unexpected content for {path.name}")
    return path


def recording(source: Source, *, download: bool = False, evaluation: bool = False) -> Path:
    if source != (held_out_source() if evaluation else development_source()):
        raise ValueError("not the reviewed recording for this role")
    path = _file(
        Path("data/raw") / f"{source.sha256}.webm",
        source.download_url,
        source.sha256,
        source.bytes,
        download=download,
    )
    if path.stat().st_size != source.bytes:
        raise ValueError("source size mismatch")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha1").hexdigest() != source.commons_sha1:
            raise ValueError("Commons SHA-1 mismatch")
    return path


def speech_model(*, download: bool = False) -> Path:
    folder = Path("models/small.en")
    for name, sha in ASR_FILES.items():
        _file(
            folder / name,
            f"https://huggingface.co/Systran/faster-whisper-small.en/resolve/{ASR_REVISION}/{name}",
            sha,
            490_000_000,
            download=download,
        )
    return folder
