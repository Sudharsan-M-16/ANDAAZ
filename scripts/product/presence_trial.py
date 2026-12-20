"""Cache-only comparison of recording detection with earlier timed proposals."""

import json
import os
import sys
from pathlib import Path
from time import perf_counter_ns

import numpy as np

from andaaz.inputs import digest

from . import continuity as seq
from . import continuity_trial as previous
from . import kitchen_events as metric
from . import presence
from .events import Row, write
from .kitchen_set import Mixture
from .navigation import check
from .ordering import read
from .soundbank import TAGS, sha

BASE = "69723b0542eb18f2fe3098234d9a71ebdc008d8b44bae06eb61267951a28bd96"
PLAN = "9c9f7f575ce8461c4da3aab4aa3e833fe11195c3f78815081e752207c9ef84c9"
HOME = previous.LOCK.parent
LOCK = HOME / "presence-inputs.json"
REPORT = HOME / "presence-results.json"


def presence_score(rows: tuple[Mixture, ...], proofs: Row, method: str) -> Row:
    total = np.zeros((len(TAGS), 3), dtype=np.int64)
    for row in rows:
        for i, (tag, accepted) in enumerate(zip(TAGS, proofs[row.code][method], strict=True)):
            correct = any(e[0] == tag for e in row.events)
            total[i] += (int(correct and accepted), int(accepted), int(correct))
    return {
        "overall": metric.metrics(*total.sum(axis=0).tolist()),
        "class": {tag: metric.metrics(*total[i].tolist()) for i, tag in enumerate(TAGS)},
    }


def compare(
    rows: tuple[Mixture, ...],
    forecasts: seq.Table,
    direct: seq.Table,
    original: seq.Table,
    measure: metric.Measure,
) -> Row:
    raw = metric.tally(rows, forecasts, measure, direct)
    change = metric.tally(rows, forecasts, measure, original)
    raw["vs_ungated"] = {k: change[k] for k in ("gained", "lost", "new_alarms")}
    return raw


def verify(rows: tuple[Mixture, ...], old: Row) -> None:
    for measure in ("iou", "collar"):
        for method in ("direct", "learned", "primary"):
            result = metric.tally(
                rows, old["proposals"][method], measure, old["proposals"]["direct"]
            )
            control = {
                k: v for k, v in old["results"][measure][method].items() if k != "vs_learned"
            }
            if result != control:
                raise ValueError("changed baseline scores")
    if old["results"]["iou"]["primary"]["absent"] != 258:
        raise ValueError("absent control mismatch")


def enroll(*, freeze: bool) -> tuple[tuple[Mixture, ...], Row, metric.Matrix]:
    check(HOME / "presence-protocol.md", PLAN)
    check(previous.REPORT, BASE)
    old = read(previous.REPORT)
    check(previous.LOCK, old["lock"])
    lock = read(previous.LOCK)
    check(previous.RULES, lock["protocol"])
    for name, want in zip((seq.__file__, previous.__file__), lock["code"], strict=True):
        check(Path(name), want)
    rows, baseline, cache, hybrid = previous.inputs()
    if lock["features"] != {k: sha(v.astype("<f8").tobytes()) for k, v in hybrid.items()}:
        raise ValueError("changed features")
    folds = seq.exclusions(rows)
    for i, r in enumerate(rows):
        expected = [rows[j].code for j in sorted(folds[i])]
        if (
            expected != baseline["training"][r.code]
            or expected != old["calibration"][r.code]["training"]
        ):
            raise ValueError("different training exclusions")
    verify(rows, old)
    pooled = np.stack([presence.pool(cache[r.code].design) for r in rows])
    print("verified all prior controls and", len(rows), "exclusion sets", flush=True)
    doc = dict(
        baseline=BASE,
        protocol=PLAN,
        thresholds=list(presence.GRID),
        features={r.code: sha(pooled[i].astype("<f8").tobytes()) for i, r in enumerate(rows)},
        code=[digest(Path(name)) for name in (presence.__file__, __file__, metric.__file__)],
    )
    if freeze:
        write(LOCK, doc)
    if LOCK.is_symlink() or read(LOCK) != doc:
        raise ValueError("unregistered detection inputs")
    return rows, old, pooled


def run(rows: tuple[Mixture, ...], old: Row, data: metric.Matrix) -> Row:
    proofs = presence.classify(rows, data)
    direct, original = old["proposals"]["direct"], old["proposals"]["primary"]
    results: Row = {}
    for method in ("fixed", "primary"):
        clip = presence_score(rows, proofs, method)
        proposals = {
            r.code: presence.filter_events(original[r.code], proofs[r.code][method]) for r in rows
        }
        overlap = compare(rows, proposals, direct, original, "iou")
        boundaries = compare(rows, proposals, direct, original, "collar")
        control = old["results"]["iou"]["primary"]
        base = old["results"]["iou"]["direct"]["summary"]
        now = overlap["summary"]
        follow = bool(
            overlap["false_alarms"] < control["false_alarms"]
            and overlap["vs_ungated"]["lost"] == 0
            and now["f1"] > control["summary"]["f1"]
        )
        eligible = bool(
            now["f1"] >= 0.9
            and now["precision"] >= base["precision"]
            and now["recall"] >= base["recall"]
            and overlap["new_alarms"] == 0
        )
        results[method] = dict(
            occurrence=clip,
            proposals=proposals,
            iou=overlap,
            collar=boundaries,
            follow=follow,
            eligible=eligible,
        )
        print(
            method,
            "presence",
            clip["overall"],
            "intervals",
            now,
            "absent alarms",
            overlap["false_alarms"],
            "lost",
            overlap["vs_ungated"]["lost"],
            "follow",
            follow,
            "eligible",
            eligible,
        )
    # Each inner exclusion is exactly the intersection of two published outer sets.
    # Bind those IDs and avoid duplicating the full lists for all 6,926 pairs.
    for item in proofs.values():
        for pair in item["validation"]:
            training = pair.pop("training")
            if training != [v for v in item["training"] if v in proofs[pair["code"]]["training"]]:
                raise ValueError("unknown inner fit")
            pair["training_sha256"] = sha(json.dumps(training, separators=(",", ":")).encode())
    return dict(lock=digest(LOCK), tags=TAGS, proofs=proofs, results=results)


def main(action: str) -> None:
    if action not in ("freeze", "score", "replay"):
        raise ValueError("unknown sound detection phase")
    start = perf_counter_ns()
    rows, old, data = enroll(freeze=action == "freeze")
    if action == "freeze":
        return
    if action == "replay" and not REPORT.is_file():
        raise ValueError("missing presence comparison")
    write(REPORT, run(rows, old, data))
    print("wall ms", (perf_counter_ns() - start) // 1_000_000)


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1] if len(sys.argv) == 2 else "")
