"""Bounded range reads of train-only DESED synthetic mixtures. No archive extraction."""

import hashlib
import io
import json
import os
import re
import sys
import time
import zipfile
import zlib
from collections import defaultdict
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

from andaaz.alignment import unique_fields
from andaaz.session import checked_bytes, private_directory, save_new

BASE = Path("artifacts/ultimate/sound-timing")
API = "https://zenodo.org/api/records/6026841"
URL = API + "/files/dcase_synth.zip/content"
TOTAL = 20_424_158_921
DIRECTORY = 20_418_770_522
CENTRAL = "cdf5587a9e8cb132dfc216a2316664dae3fb0b205ee1f2162cbbf9210201b709"
LABELS = "e304c8e01433076faaf6f9c2b37499b4b6abd6955e32bf3ac0aaca7297284f27"
TABLE = "dcase_synth/metadata/train/synthetic21_train/soundscapes.tsv"
PREFIX = "dcase_synth/audio/train/synthetic21_train/soundscapes/"
TAGS = ("Frying", "Dishes", "Blender", "Running_water")
type Event = tuple[str, int, int]


def sha(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def check_license() -> None:
    with urlopen(API, timeout=20) as reply:
        if reply.status != 200 or reply.geturl() != API:
            raise ValueError("unexpected record response")
        data = json.loads(reply.read(1_000_000), object_pairs_hook=unique_fields)
    record = data["metadata"]
    if (
        int(data["id"]) != 6026841
        or record["title"] != "DESED_synthetic"
        or record["version"] != "v4.0"
        or record["license"]["id"] != "cc-by-4.0"
        or record["access_right"] != "open"
        or [(f["size"], f["checksum"]) for f in data["files"] if f["key"] == "dcase_synth.zip"]
        != [(TOTAL, "md5:897d616a237a146e2b95b11a3292aa44")]
    ):
        raise ValueError("unverified training source")
    print("Turpault and Serizel · DESED_synthetic v4.0 · CC BY 4.0 · Zenodo 6026841", flush=True)


def part(start: int, stop: int) -> bytes:
    from urllib.request import Request

    if not 0 <= start < stop <= TOTAL or stop - start > 6_000_000:
        raise ValueError("invalid training file extent")
    req = Request(
        URL, headers={"Range": f"bytes={start}-{stop - 1}", "Accept-Encoding": "identity"}
    )
    for retry in range(3):
        try:
            with urlopen(req, timeout=45) as reply:
                if (
                    reply.status != 206
                    or reply.geturl() != URL
                    or reply.headers.get("Content-Range") != f"bytes {start}-{stop - 1}/{TOTAL}"
                ):
                    raise ValueError("unverified range response")
                raw: bytes = reply.read(stop - start + 1)
                if len(raw) != stop - start:
                    raise ValueError("incorrect data length")
                return raw
        except HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or retry == 2:
                raise
            delay = int(error.headers.get("Retry-After", "60"))
            if delay > 180:
                raise
            time.sleep(max(5, delay))
        except OSError:
            if retry == 2:
                raise
            time.sleep(5)
    raise ValueError("training source unavailable")


class Directory(io.BytesIO):
    """Present just the locked ZIP64 directory at its original offset."""

    def tell(self) -> int:
        return super().tell() + DIRECTORY

    def seek(self, offset: int, whence: int = 0) -> int:
        return super().seek(offset - (0 if whence else DIRECTORY), whence) + DIRECTORY


def member(meta: zipfile.ZipInfo, data: bytes) -> bytes:
    name = meta.filename
    if name != TABLE and not re.fullmatch(re.escape(PREFIX) + r"[0-9]{1,4}\.(?:jams|wav)", name):
        raise ValueError("training partition required")
    if (
        meta.compress_type != 8
        or not 0 < meta.file_size <= 2_000_000
        or not 0 < meta.compress_size <= 2_000_000
        or data[:4] != b"PK\x03\x04"
        or len(data) < 30
        or int.from_bytes(data[8:10], "little") != 8
        or meta.flag_bits & 1
        or int.from_bytes(data[6:8], "little") != meta.flag_bits
    ):
        raise ValueError("invalid compressed member")
    n = int.from_bytes(data[26:28], "little")
    offset = 30 + n + int.from_bytes(data[28:30], "little")
    if data[30 : 30 + n] != name.encode("ascii") or offset + meta.compress_size > len(data):
        raise ValueError("wrong file name or size")
    decoder = zlib.decompressobj(-15)
    content = decoder.decompress(data[offset : offset + meta.compress_size], meta.file_size + 1)
    if (
        not decoder.eof
        or decoder.unused_data
        or len(content) != meta.file_size
        or zlib.crc32(content) != meta.CRC
    ):
        raise ValueError("training member changed")
    return content


def asset(book: zipfile.ZipFile, file: str, *, download: bool = False) -> bytes:
    if file != "train.tsv" and not re.fullmatch(r"[0-9]{1,4}\.(?:jams|wav)", file):
        raise ValueError("unknown file")
    entry = book.getinfo(TABLE if file == "train.tsv" else PREFIX + file)
    target = BASE / file
    if not target.exists() and download:
        time.sleep(0.55)
        a = entry.header_offset
        raw = member(entry, part(a, a + entry.compress_size + 512))
        save_new(BASE, file, raw)
    result = checked_bytes(target, 2_000_000)
    if (
        len(result) != entry.file_size
        or zlib.crc32(result) != entry.CRC
        or (file == "train.tsv" and sha(result) != LABELS)
    ):
        raise ValueError("changed local data")
    return result


def catalog(*, download: bool = False) -> zipfile.ZipFile:
    with private_directory(BASE, create=download):
        if download:
            check_license()
        if not (BASE / "central.zip").exists() and download:
            raw = part(DIRECTORY, TOTAL)
            if sha(raw) != CENTRAL:
                raise ValueError("wrong central directory")
            save_new(BASE, "central.zip", raw)
        raw = checked_bytes(BASE / "central.zip", TOTAL - DIRECTORY)
    if sha(raw) != CENTRAL:
        raise ValueError("incorrect index")
    return zipfile.ZipFile(Directory(raw))


def cases(book: zipfile.ZipFile, *, download: bool = False) -> dict[str, tuple[Event, ...]]:
    table = asset(book, "train.tsv", download=download).decode().splitlines()
    if table[0] != "filename\tonset\toffset\tevent_label":
        raise ValueError("incorrect label columns")
    result: dict[str, list[Event]] = defaultdict(list)
    for line in table[1:]:
        name, begin, end, tag = line.split("\t")
        if not re.fullmatch(r"[0-9]{1,4}\.wav", name):
            raise ValueError("unexpected sound identifier")
        a = round(float(begin) * 1000)
        b = round(float(end) * 1000)
        if not 0 <= a < b <= 10000:
            raise ValueError("out-of-range sound label")
        result[name[:-4]].append((tag, a, b))
    return {k: tuple(v) for k, v in result.items() if all(t in TAGS for t, _, _ in v)}


def main() -> None:
    os.umask(0o077)
    if sys.argv[1:] != ["metadata"]:
        raise ValueError("expected training metadata only")
    with catalog(download=True) as book:
        items = cases(book, download=True)
        print(len(items), "candidate training mixtures", flush=True)
        for i, k in enumerate(sorted(items, key=int), 1):
            asset(book, k + ".jams", download=True)
            if i % 25 == 0:
                print("verified", i, flush=True)
        print("verified all", len(items), "source records. No inference.", flush=True)


if __name__ == "__main__":
    main()
