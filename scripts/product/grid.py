"""Inventory every in-interval development image independently of a retrieval method."""

import hashlib
import os
import resource
from pathlib import Path
from time import perf_counter, process_time

from scripts.rc2.media import DEV

from andaaz.inputs import digest
from andaaz.scoring import Annotation

from .event_score import GRADING, INVENTORY, OUT, REVIEW, evidence
from .events import Row, sample, write
from .motion_score import GRADE, LABELS, expand
from .motion_study import REVIEWED, SCHEDULE, fresh
from .navigation import check
from .ordering import read
from .sheets import BATCH, EVENTS, pixels, tile
from .vision import PUBLIC

PROTOCOL = "dc923cab78d75f522be1510745210c0cd138b846b27e1d4cb14fbc7953942c8c"
GRID = PUBLIC / "grid-cells.json"
FOLDER = Path("artifacts/ultimate/grid")
type Cells = dict[tuple[int, int], bool]


def covered(ticks: tuple[int, ...], refs: tuple[Annotation, ...]) -> list[tuple[int, int]]:
    return [
        (j, t)
        for j, ref in enumerate(refs)
        for t in ticks
        if any(lo <= t < hi for lo, hi in ref.targets)
    ]


def previous(name: str) -> tuple[Cells, dict[tuple[int, int], str]]:
    if name not in DEV:
        raise ValueError("only registered development clips")
    check(PUBLIC / "grid-protocol.md", PROTOCOL)
    check(OUT, EVENTS)
    check(REVIEW, GRADING)
    check(LABELS, GRADE)
    earlier = read(REVIEW)
    newer = read(LABELS)
    check(INVENTORY, earlier["inventory"])
    check(SCHEDULE, newer["schedule"])
    check(REVIEWED, newer["inventory"])
    nav = read(OUT)["recordings"][name]["navigation"]
    first = read(INVENTORY)["recordings"][name]
    second = read(REVIEWED)["recordings"][name]
    keep = evidence(name, nav, first, earlier["recordings"][name])
    extra = expand(fresh(name, read(SCHEDULE)["recordings"][name]), newer["recordings"][name])
    if keep.keys() & extra.keys() or list(extra) != [(r["ref"], r["at"]) for r in second]:
        raise ValueError("overlapping or displaced observations")
    expected = {(i["ref"], i["at"]): i["rgb_sha256"] for i in (*first, *second)}
    return keep | extra, expected


def collect(name: str) -> Row:
    prior, expected = previous(name)
    s = sample(name)
    cells = covered(s.ticks, s.refs)
    if not prior.keys() <= set(cells) or prior.keys() != expected.keys():
        raise ValueError("displaced prior")
    ticks = sorted({t for _, t in cells})
    images: dict[int, bytes] = {}
    for k in range(0, len(ticks), 170):
        images.update(pixels(name, ticks[k : k + 170]))
    sha = {t: hashlib.sha256(frame).hexdigest() for t, frame in images.items()}
    if any(sha[t] != h for (_, t), h in expected.items()):
        raise ValueError("earlier pixels changed")
    unseen = [(j, t) for j, t in cells if (j, t) not in prior]
    for k in range(0, len(unseen), BATCH):
        tile([images[t] for _, t in unseen[k : k + BATCH]], FOLDER / f"{name}-{k}.png", k)
    print(
        name,
        "old/new/all pairs, unique images",
        len(prior),
        len(unseen),
        len(cells),
        len(sha),
        flush=True,
    )
    return dict(
        proxy=s.proxy,
        prior=len(prior),
        unique=len(sha),
        cells=[dict(ref=j, at=t, rgb_sha256=sha[t]) for j, t in unseen],
    )


def main() -> None:
    os.umask(0o077)
    if any(p.is_symlink() for p in (FOLDER, *FOLDER.parents)):
        raise ValueError("unexpected linked directory")
    FOLDER.mkdir(mode=0o700, parents=True, exist_ok=True)
    start, cpu = perf_counter(), process_time()
    items = {n: collect(n) for n in DEV}
    write(GRID, dict(protocol=PROTOCOL, earlier=GRADING, more=GRADE, recordings=items))
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "wall / worker CPU / child CPU seconds",
        round(perf_counter() - start, 3),
        round(process_time() - cpu, 3),
        round(child.ru_utime + child.ru_stime, 3),
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        child.ru_maxrss,
        "inventory",
        digest(GRID),
    )


if __name__ == "__main__":
    main()
