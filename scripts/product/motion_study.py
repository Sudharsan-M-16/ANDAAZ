"""Review identical-cost motion alternatives on permitted development footage only."""

import hashlib
import os
import resource
from pathlib import Path
from time import perf_counter, process_time

from scripts.rc2.media import BASE, DEV

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.media import VIDEO
from andaaz.motion import ARMS, bracket, reframe, scan
from andaaz.scoring import SLACK, error_ms
from andaaz.windows import retrieve

from .event_score import GRADING, INVENTORY, OUT, REVIEW, evidence
from .events import Row, assigned, sample, write
from .navigation import check
from .ordering import read
from .sequence_inputs import operations
from .sequence_trial import validate
from .sheets import BATCH, pixels, tile
from .vision import PUBLIC

PROTOCOL = "622b72683acc37939d930e92264119f4432e9eaf7069b6bda9eb1de07400d2af"
SCHEDULE = PUBLIC / "motion-schedule.json"
FOLDER = Path("artifacts/ultimate/motion")
REVIEWED = PUBLIC / "motion-inventory.json"


def enroll(name: str, baseline: list[Row]) -> Row:
    s = sample(name)
    ops = operations(name)
    events = tuple(op.event for op in ops)
    refs = {w: j for j, w in assigned(s, events).items()}
    local = retrieve(s.lines, events, s.ticks, s.length, "local3")
    start, cpu = perf_counter(), process_time()
    views = scan(BASE / name / VIDEO, s.proxy, s.length)
    speed = perf_counter() - start
    rows: list[Row] = []
    for op, inside, b in zip(ops, local, baseline, strict=True):
        w = op.window
        if b["word"] != w.word or tuple(b["times"]) != w.times:
            raise ValueError("changed base cells")
        ref = refs.get(w.word)
        detail: Row = {}
        for arm in ARMS:
            times = reframe(w, inside, views, arm)
            for key, points in ((arm, times), (arm + "-replay", bracket(w, times))):
                valid = ref is not None and bool(s.refs[ref].targets)
                distances = (
                    [] if ref is None or not valid else [error_ms(t, s.refs[ref]) for t in points]
                )
                detail[key] = dict(
                    times=points,
                    exact=[t for t, d in zip(points, distances, strict=bool(distances)) if d == 0],
                    near=bool(distances and min(distances) <= SLACK),
                )
        rows.append(
            dict(
                word=w.word,
                ref=ref,
                visible=ref is not None and bool(s.refs[ref].targets),
                arms=detail,
            )
        )
    print(
        name,
        len(views),
        "frames",
        sum(v.abrupt for v in views),
        "abrupt",
        len(rows),
        "mentions",
        "scan/total/client CPU seconds",
        round(speed, 3),
        round(perf_counter() - start, 3),
        round(process_time() - cpu, 3),
        flush=True,
    )
    return dict(
        proxy=s.proxy,
        features=fingerprint([v.model_dump() for v in views]),
        count=len(views),
        abrupt=sum(v.abrupt for v in views),
        rows=rows,
    )


def fresh(name: str, record: Row) -> list[tuple[int, int]]:
    nav = read(OUT)["recordings"][name]["navigation"]
    keep = evidence(
        name, nav, read(INVENTORY)["recordings"][name], read(REVIEW)["recordings"][name]
    )
    return sorted(
        {
            (row["ref"], t)
            for row in record["rows"]
            for arm in row["arms"].values()
            for t in arm["exact"]
        }
        - keep.keys()
    )


def render(name: str, record: Row) -> list[Row]:
    needed = fresh(name, record)
    ticks = sorted({t for _, t in needed})
    images: dict[int, bytes] = {}
    for start in range(0, len(ticks), 170):
        images.update(pixels(name, ticks[start : start + 170]))
    for j in range(0, len(needed), BATCH):
        tile([images[t] for _, t in needed[j : j + BATCH]], FOLDER / f"{name}-{j}.png", j)
    print(
        name,
        "review",
        len(needed),
        "reference-time pairs",
        len(ticks),
        "unique new frames",
        flush=True,
    )
    return [dict(ref=r, at=t, rgb_sha256=hashlib.sha256(images[t]).hexdigest()) for r, t in needed]


def main() -> None:
    os.umask(0o077)
    check(PUBLIC / "motion-protocol.md", PROTOCOL)
    if any(p.is_symlink() for p in (FOLDER, *FOLDER.parents)):
        raise ValueError("unexpected link")
    FOLDER.mkdir(mode=0o700, parents=True, exist_ok=True)
    base = validate()
    records = {name: enroll(name, base["recordings"][name]) for name in DEV}
    own, child = (
        resource.getrusage(resource.RUSAGE_SELF),
        resource.getrusage(resource.RUSAGE_CHILDREN),
    )
    print(
        "Before contact sheets, client and max child KiB",
        own.ru_maxrss,
        child.ru_maxrss,
        "children CPU s",
        round(child.ru_utime + child.ru_stime, 3),
        "model calls 0",
    )
    write(SCHEDULE, dict(protocol=PROTOCOL, prior=GRADING, recordings=records))
    write(
        REVIEWED,
        dict(schedule=digest(SCHEDULE), recordings={n: render(n, records[n]) for n in DEV}),
    )


if __name__ == "__main__":
    main()
