"""Prepare only reviewed offline files. The blind excerpt has no inference entry point."""

import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

from pydantic import Field, TypeAdapter

from andaaz.contracts import Digest, Record
from andaaz.inputs import digest
from andaaz.media import AUDIO, VIDEO, decoded_times, probe, transcode, video_args
from andaaz.scoring import Identity, Sheet

BASE = Path("artifacts/rc2")
DOCS = Path("docs/evaluation/rc2")
DEV = ("pasta", "eggplant", "noodles")
BLIND = "pumpkin"
SOURCES_SHA256 = "2621147ae25e0381d4c260beed4de791c8ec9810564bb94cef86e2b4f0309ee5"


class Clip(Record):
    role: Literal["dev", "blind"]
    sha256: Digest
    commons_sha1: str = Field(pattern=r"^[a-f0-9]{40}$")
    size: int = Field(gt=0, le=250_000_000)
    duration: int = Field(gt=0)
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    url: str
    license_url: str
    creator: str
    original: str
    review: str
    title: str

    @property
    def length(self) -> int:
        return self.end - self.start


def clip(name: str, *, blind: bool = False) -> Clip:
    if name not in ((BLIND,) if blind else DEV):
        raise ValueError("recording outside this study partition")
    manifest = DOCS / "sources.json"
    if digest(manifest) != SOURCES_SHA256:
        raise ValueError("source register changed")
    source = TypeAdapter(dict[str, Clip]).validate_json(manifest.read_bytes())[name]
    if (source.role == "blind") != blind or not 30_000 <= source.length <= 180_000:
        raise ValueError("invalid recording role or excerpt")
    return source


def original(source: Clip) -> Path:
    path = BASE / "sources" / source.url.rsplit("/", 1)[1]
    if not path.exists() and source.title == "How to make pasta sauce.ogv":
        path = Path("data/raw/58627257.ogv")
    if path.is_symlink() or path.stat().st_size != source.size or digest(path) != source.sha256:
        raise ValueError("wrong source bytes")
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha1").hexdigest() != source.commons_sha1:
            raise ValueError("Commons digest mismatch")
    probe(path, source.duration, excerpt_end=source.end)
    return path


def once(path: Path, content: str) -> None:
    if path.is_symlink():
        raise ValueError("linked file")
    if path.is_file() and path.read_bytes() == content.encode():
        return
    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)


class Development(Record):
    identity: Identity
    audio: Digest
    reference_sha256: Digest
    origin: Literal["provisional-ai"]
    references: int
    visible: int
    measures: int
    unknown: int


def fixed(name: str) -> Development:
    source = clip(name)
    dev = TypeAdapter(dict[str, Development]).validate_json(
        (DOCS / "development.json").read_bytes()
    )[name]
    expected = Identity(
        source=source.sha256, video=dev.identity.video, start=source.start, end=source.end
    )
    if dev.identity != expected:
        raise ValueError("wrong development source")
    return dev


def references(name: str) -> Sheet:
    dev = fixed(name)
    path = BASE / name / "references.json"
    if path.is_symlink() or digest(path) != dev.reference_sha256:
        raise ValueError("changed references")
    sheet = Sheet.model_validate_json(path.read_bytes())
    if (
        sheet.origin != dev.origin
        or sheet.manifest != dev.identity
        or len(sheet.rows) != dev.references
        or sum(bool(r.targets) for r in sheet.rows) != dev.visible
        or sum(len(r.measures) for r in sheet.rows) != dev.measures
        or sum(r.unknown for r in sheet.rows) != dev.unknown
    ):
        raise ValueError("wrong annotation source or count")
    return sheet


def prepare(name: str, *, blind: bool = False) -> None:
    source = clip(name, blind=blind)
    path = original(source)
    directory = BASE / ("blind" if blind else name)
    if BASE.is_symlink() or directory.is_symlink():
        raise ValueError("linked directory")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    video = directory / VIDEO
    audio = directory / AUDIO
    with TemporaryDirectory(dir=directory) as scratch:
        for file, args in (
            (video, video_args(source.start)),
            (audio, ("-map", "0:a:0", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le")),
        ):
            if file.is_symlink():
                raise ValueError("unexpected media link")
            if not file.exists() and not (blind and file == audio):
                tmp = Path(scratch) / file.name
                transcode(path, tmp, source.start, "-t", f"{source.length}ms", *args)
                tmp.rename(file)
    probe(video, source.length)
    count = len(decoded_times(video, source.length))
    identity = Identity(
        source=source.sha256, video=digest(video), start=source.start, end=source.end
    )
    if blind:
        if Identity.model_validate_json((DOCS / "blind.json").read_bytes()) != identity:
            raise ValueError("worksheet belongs to another excerpt")
        template = Path(__file__).with_name("worksheet.html").read_text()
        once(
            directory / "index.html",
            template.replace("/*MANIFEST*/", json.dumps(identity.model_dump())),
        )
    else:
        dev = fixed(name)
        if dev.identity != identity or digest(audio) != dev.audio:
            raise ValueError("unverified audiovisual input")
        once(directory / "identity.json", identity.model_dump_json(indent=2) + "\n")
        once(directory / "audio.sha256", digest(audio) + "\n")
    print(
        f"{name} · {source.role} · {source.length} ms · {count} frames · {identity.video}",
        flush=True,
    )


if __name__ == "__main__":
    os.umask(0o077)
    prepare(BLIND, blind=True)
    for key in DEV:
        prepare(key)
