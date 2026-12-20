"""Preselect FSD50K development sounds under CC0. Never read evaluation audio or labels."""

import csv
import hashlib
import json
import os
import sys
import wave
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pydantic import Field

from andaaz.alignment import unique_fields
from andaaz.contracts import Digest, Record
from andaaz.inputs import digest

from .acoustic_assets import DATA, ROOT, SOURCE, assets, registry
from .events import write
from .language_assets import acquire, verify

LIST = Path("docs/evaluation/product/acoustic-inputs.json")
LIST_HASH = "dabcd531c23ebea594bee4931a83aceccb686333f8acea2ddfa9f478e1cd43ec"
PUBLIC_DOMAIN = "http://creativecommons.org/publicdomain/zero/1.0/"
CONTROLS = (
    "Dishes_and_pots_and_pans",
    "Cutlery_and_silverware",
    "Water_tap_and_faucet",
    "Tap",
    "Rain",
    "Fire",
    "Wood",
)
TAGS = ("Chopping_(food)", "Frying_(food)", "Boiling")


class Clip(Record):
    code: str = Field(pattern=r"^[0-9]{1,9}$")
    group: int = Field(ge=1, le=40966)
    split: str = Field(pattern=r"^(train|val)$")
    positive: tuple[str, ...] = Field(max_length=3)
    control: str | None
    nbytes: int = Field(gt=44, le=4_000_000)
    sha256: Digest

    @property
    def local(self) -> Path:
        return ROOT / "clips" / (self.code + ".wav")


def cohort() -> Iterator[tuple[str, int, str, tuple[str, ...], str | None]]:
    assets(model=False, download=False)
    rows = json.loads(
        (ROOT / "dev_clips_info_FSD50K.json").read_bytes(), object_pairs_hook=unique_fields
    )
    with (ROOT / "dev.csv").open() as fp:
        dev = {r["fname"]: (set(r["labels"].split(",")), r["split"]) for r in csv.DictReader(fp)}
    with (ROOT / "collection_dev.csv").open() as fp:
        early = {r["fname"]: set(r["labels"].split(",")) for r in csv.DictReader(fp)}
    if len(rows) != 40966 or set(rows) != set(dev) or set(early) != set(dev):
        raise ValueError("metadata mismatch")
    licensed = {k: row["uploader"] for k, row in rows.items() if row["license"] == PUBLIC_DOMAIN}
    positives: dict[str, tuple[str, ...]] = {}
    for code in licensed:
        labels = tuple(t for t in TAGS if t in (early[code] if t == TAGS[0] else dev[code][0]))
        if labels:
            positives[code] = labels
    chosen = {licensed[k] for k in positives}
    controls: dict[str, str] = {}
    # Hash order makes sampling independent of API order and labels within a stratum.
    other = sorted(
        set(licensed) - set(positives),
        key=lambda k: hashlib.sha256(("audio-v1-" + k).encode()).digest(),
    )
    for group in CONTROLS:
        n = 0
        for code in other:
            user = licensed[code]
            labels = dev[code][0]
            if user in chosen or group not in labels or labels & {"Speech", "Music", "Human_voice"}:
                continue
            controls[code] = group
            chosen.add(user)
            n += 1
            if n == 12:
                break
        if n != 12:
            raise ValueError("incomplete contrast group")
    groups: dict[str, int] = {}
    for code in sorted(set(positives) | set(controls), key=int):
        user = licensed[code]
        if not user:
            raise ValueError("missing provider")
        yield (
            code,
            groups.setdefault(user, len(groups) + 1),
            dev[code][1],
            positives.get(code, ()),
            controls.get(code),
        )


def freeze() -> None:
    meta = registry(False)
    clips = {f["rfilename"]: f for f in meta["siblings"] if f["rfilename"].startswith("clips/dev/")}
    records: list[Clip] = []
    for code, group, split, positive, control in cohort():
        file = clips["clips/dev/" + code + ".wav"]
        if file["size"] != file["lfs"]["size"]:
            raise ValueError("registry file size")
        records.append(
            Clip(
                code=code,
                group=group,
                split=split,
                positive=positive,
                control=control,
                nbytes=file["size"],
                sha256=file["lfs"]["sha256"],
            )
        )
    if len(records) != 156 or len(set(r.sha256 for r in records)) != 156:
        raise ValueError("unexpected corpus or duplicate bytes")
    write(
        LIST,
        dict(
            upstream="https://zenodo.org/records/4060432",
            metadata="CC BY 4.0",
            mirror=SOURCE,
            revision=DATA,
            license=PUBLIC_DOMAIN,
            split="dev",
            labels="FSD50K development labels. Chopping uses the earlier collection annotation.",
            clips=[c.model_dump() for c in records],
        ),
    )


def corpus() -> tuple[Clip, ...]:
    if LIST.is_symlink() or digest(LIST) != LIST_HASH:
        raise ValueError("unexpected sound manifest")
    clips = tuple(
        Clip.model_validate_json(json.dumps(a)) for a in json.loads(LIST.read_bytes())["clips"]
    )
    for c, row in zip(clips, cohort(), strict=True):
        if (c.code, c.group, c.split, c.positive, c.control) != row:
            raise ValueError("eligibility changed")
    return clips


def stage(c: Clip) -> int:
    acquire(
        f"datasets/{SOURCE}/resolve/{DATA}/clips/dev/{c.code}.wav",
        c.local,
        c.nbytes,
        c.sha256,
        download=True,
    )
    verify(c.local, c.nbytes, c.sha256)
    with wave.open(str(c.local), "rb") as wav:
        n = wav.getnframes()
        if (
            wav.getframerate() != 44100
            or wav.getnchannels() != 1
            or wav.getsampwidth() != 2
            or wav.getcomptype() != "NONE"
            or not 0 < n <= 44100 * 31
            or len(wav.readframes(n)) != 2 * n
        ):
            raise ValueError(f"unverified PCM audio {c.code}")
        return n


def main(mode: str) -> None:
    if mode == "freeze":
        return freeze()
    if mode != "acquire":
        raise ValueError("use freeze or acquire")
    clips = corpus()
    with ThreadPoolExecutor(max_workers=2) as pool:
        sizes = tuple(pool.map(stage, clips))
    print(
        "FSD50K CC0 development WAVs",
        len(sizes),
        "provider groups",
        len({c.group for c in clips}),
        "controls",
        sum(c.control is not None for c in clips),
        "sample frames",
        sum(sizes),
        "size",
        sum(c.nbytes for c in clips),
    )
    print(
        "Provisional chopping labels, final development frying and boiling",
        {tag: sum(tag in c.positive for c in clips) for tag in TAGS},
    )


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1])
