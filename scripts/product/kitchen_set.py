"""Preregistered DESED training subset with source-level exclusions."""

import json
import os
import re
import sys
from collections import Counter
from pathlib import Path
from typing import NamedTuple

from andaaz.alignment import unique_fields
from andaaz.session import checked_file

from . import soundbank as bank
from .acoustic_assets import META, ROOT
from .acoustic_corpus import LIST, LIST_HASH, PUBLIC_DOMAIN
from .events import Row, write
from .navigation import check

INDEX = Path("docs/evaluation/product/kitchen-set.json")
ALLOWED = frozenset(bank.TAGS) | frozenset(
    (
        "Mechanisms",
        "Tick",
        "Tap",
        "Water",
        "Glass chink, clink",
        "Splash, splatter",
        "Liquid",
        "Drip",
        "Crumpling, crinkling",
        "Glass",
        "Thump, thud",
        "Wind",
        "Tools",
        "Fill (with liquid)",
        "Hiss",
        "Engine",
        "Microwave oven",
        "Cricket",
        "Rattle",
    )
)
BY = "http://creativecommons.org/licenses/by/3.0/"


class Mixture(NamedTuple):
    code: str
    events: tuple[bank.Event, ...]
    source: str
    background: str
    ids: tuple[str, ...]
    groups: tuple[int, ...]


def sources(*, download: bool = False) -> tuple[Mixture, ...]:
    check(LIST, LIST_HASH)
    prior = {row["code"] for row in json.loads(LIST.read_bytes())["clips"]}
    meta = ROOT / "dev_clips_info_FSD50K.json"
    size, expected = META["metadata/" + meta.name]
    check(meta, expected)
    info = json.loads(checked_file(meta, size))
    groups = {name: i for i, name in enumerate(sorted({row["uploader"] for row in info.values()}))}
    result: list[Mixture] = []
    with bank.catalog(download=download) as book:
        population = bank.cases(book)
        for code in sorted(population, key=int):
            raw = bank.asset(book, code + ".jams")
            events = json.loads(raw, object_pairs_hook=unique_fields)["annotations"][0]["data"]
            if not all(e["value"]["role"] in ("foreground", "background") for e in events):
                raise ValueError("invalid sound role")
            bg = [e["value"] for e in events if e["value"]["role"] == "background"]
            targets = [e["value"] for e in events if e["value"]["role"] == "foreground"]
            if len(bg) != 1 or bg[0]["label"] not in ("sins", "tut-scenes-2017-dev"):
                raise ValueError("unknown background")
            ids: set[str] = set()
            for target in targets:
                match = re.fullmatch(r"([0-9]+)(?:_[^/]*)?\.wav", Path(target["source_file"]).name)
                if not match:
                    raise ValueError("unrecognized foreground")
                ids.add(match[1])
            if {t for t, _, _ in population[code]} != {
                r["label"] for r in targets if r["label"] in bank.TAGS
            }:
                raise ValueError("annotation mismatch")
            if (
                not ids
                or prior & ids
                or any(row["label"] not in ALLOWED for row in targets)
                or any(
                    i not in info
                    or info[i]["license"] not in (BY, PUBLIC_DOMAIN)
                    or not info[i]["uploader"]
                    for i in ids
                )
            ):
                continue
            background = bank.sha(bg[0]["source_file"].encode())
            row = Mixture(
                code,
                population[code],
                bank.sha(raw),
                background,
                tuple(sorted(ids)),
                tuple(sorted({groups[info[i]["uploader"]] for i in ids})),
            )
            result.append(row)
    if len(result) != 92 or Counter(t for mix in result for t, _, _ in mix.events) != dict(
        zip(bank.TAGS, (14, 77, 28, 25), strict=True)
    ):
        raise ValueError("changed mixture selection")
    return tuple(result)


def prepare(*, download: bool) -> None:
    selected = sources(download=download)
    records: list[Row] = []
    with bank.catalog() as book:
        for idx, item in enumerate(selected, 1):
            audio = bank.asset(book, item.code + ".wav", download=download)
            if audio[:4] != b"RIFF" or audio[8:12] != b"WAVE" or len(audio) != 1764044:
                raise ValueError("unexpected audio format")
            records.append(dict(**item._asdict(), audio=bank.sha(audio)))
            if idx % 10 == 0:
                print(idx, "training mixtures checked", flush=True)
    if len({x["audio"] for x in records}) != len(records):
        raise ValueError("repeated sound file")
    print(
        "DESED train",
        len(records),
        "mixtures",
        sum(len(x.events) for x in selected),
        "event references",
    )
    print(
        "unique foreground sources",
        len({i for x in selected for i in x.ids}),
        "recordists",
        len({g for x in selected for g in x.groups}),
    )
    write(
        INDEX,
        dict(
            record=6026841,
            release="v4.0",
            license="CC BY 4.0",
            split="synthetic21_train",
            directory=bank.CENTRAL,
            labels=bank.LABELS,
            excluded=LIST_HASH,
            mixtures=records,
        ),
    )


if __name__ == "__main__":
    os.umask(0o077)
    if sys.argv[1:] not in (["acquire"], ["verify"]):
        raise ValueError("expected acquire or verify")
    prepare(download=sys.argv[1] == "acquire")
