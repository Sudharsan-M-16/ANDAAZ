"""Reconstruct the registered sound controls and compare interval decoders from cache."""

import json
import os
import resource
import sys
from pathlib import Path
from time import perf_counter_ns, process_time_ns

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.session import lock_job, private_directory

from . import continuity as seq
from . import kitchen_events as metric
from . import kitchen_trial as prior
from .events import Row, write
from .kitchen_set import INDEX, Mixture, sources
from .navigation import check
from .soundbank import sha

LOCK = prior.PUBLIC / "continuity-lock.json"
RULES = prior.PUBLIC / "continuity-protocol.md"
REPORT = prior.PUBLIC / "continuity-scores.json"
BASE_HASH = "268466c18c5113fec4012bd82a5292ed1ee7b1b788e4d5202ba3b38f71b6f3da"


def inputs() -> tuple[
    tuple[Mixture, ...], Row, dict[str, prior.Features], dict[str, metric.Matrix]
]:
    check(prior.REPORT, BASE_HASH)
    old = json.loads(prior.REPORT.read_bytes())
    check(prior.LOCK, old["lock"])
    lock = json.loads(prior.LOCK.read_bytes())
    if json.loads(json.dumps(prior.configuration())) != lock["config"]:
        raise ValueError("sound configuration changed")
    rows = sources()
    table = json.loads(INDEX.read_bytes())["mixtures"]
    if len(rows) != 92 or sum(len(r.events) for r in rows) != 144:
        raise ValueError("wrong mixture set")
    projected = seq.projection()
    cache: dict[str, prior.Features] = {}
    hybrid: dict[str, metric.Matrix] = {}
    with private_directory(prior.CACHE, create=False), lock_job(prior.CACHE):
        for row, record in zip(rows, table, strict=True):
            code = row.code
            if json.loads(json.dumps(row._asdict())) != {
                k: v for k, v in record.items() if k != "audio"
            }:
                raise ValueError("changed grouping or targets")
            pcm = prior.audio(record)
            if sha(pcm) != lock["pcm"][code]:
                raise ValueError("wrong PCM")
            hit = prior.recall(prior.CACHE, fingerprint(old["lock"], code, sha(pcm)))
            if (
                hit is None
                or hit[1] is None
                or hit[0].model_dump(mode="json") != old["traces"][code]
            ):
                raise ValueError("missing or changed receipt")
            cache[code] = hit[1]
            hybrid[code] = seq.features(pcm, hit[1].design, projected)
    print(len(cache), "unchanged local recordings and receipts, zero model calls")
    return rows, old, cache, hybrid


def controls(
    rows: tuple[Mixture, ...], old: Row, cache: dict[str, prior.Features]
) -> dict[str, seq.Table]:
    designs = {key: f.design for key, f in cache.items()}
    predictions: dict[str, seq.Table] = {"direct": {}, "learned": {}, "continuity": {}}
    for item in rows:
        key = item.code
        scores, training = metric.scores(item, rows, designs)
        if old["training"][key] != training:
            raise ValueError("changed training masks")
        predictions["direct"][key] = metric.proposals(cache[key].direct, dense=False)
        predictions["learned"][key] = metric.proposals(scores, dense=True)
        predictions["continuity"][key] = seq.runs(scores, [seq.FIXED] * 4, 160)
    for arm in ("direct", "learned"):
        if json.loads(json.dumps(predictions[arm])) != old["proposals"][arm]:
            raise ValueError("baseline proposals changed")
    return predictions


def score(rows: tuple[Mixture, ...], old: Row, predictions: dict[str, seq.Table]) -> Row:
    results: Row = {}
    for measure in ("iou", "collar"):
        results[measure] = {}
        for method, pred in predictions.items():
            report = metric.tally(rows, pred, measure, predictions["direct"])
            if method in ("direct", "learned") and report != old["results"][measure][method]:
                raise ValueError("baseline scoring changed")
            learned = metric.tally(rows, pred, measure, predictions["learned"])
            report["vs_learned"] = {k: learned[k] for k in ("gained", "lost", "new_alarms")}
            results[measure][method] = report
            print(
                measure,
                method,
                report["summary"],
                "absent alarms",
                report["false_alarms"],
                "new",
                report["new_alarms"],
            )
    return results


def main(mode: str) -> None:
    if mode not in ("freeze", "replay"):
        raise ValueError("only frozen input validation and local replay are available")
    os.umask(0o077)
    start, cpu = perf_counter_ns(), process_time_ns()
    rows, old, cache, hybrid = inputs()
    folds = seq.exclusions(rows)
    nested = {f & folds[j] for f in folds for j in f}
    lock = dict(
        baseline=BASE_HASH,
        protocol=digest(RULES),
        code=[digest(Path(path)) for path in (seq.__file__, __file__)],
        features={k: sha(v.astype("<f8").tobytes()) for k, v in hybrid.items()},
        nested_fits=len(nested),
        validation_pairs=sum(map(len, folds)),
        minimum_training=min(map(len, nested)),
        settings=seq.GRID,
    )
    print(
        "inner training sets",
        len(nested),
        "validation pairs",
        lock["validation_pairs"],
        "minimum training",
        lock["minimum_training"],
    )
    if mode == "freeze":
        write(LOCK, lock)
        return
    check(LOCK, sha((json.dumps(lock, separators=(",", ":"), allow_nan=False) + "\n").encode()))
    predictions = controls(rows, old, cache)
    print("all original direct and learned proposals reproduced")
    new, calibration = seq.predict(rows, hybrid)
    if any(v["training"] != old["training"][k] for k, v in calibration.items()):
        raise ValueError("outer training mismatch")
    predictions.update(new)
    results = score(rows, old, predictions)
    write(
        REPORT,
        dict(lock=digest(LOCK), calibration=calibration, proposals=predictions, results=results),
    )
    children = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "wall ms",
        (perf_counter_ns() - start) // 1_000_000,
        "cpu ms",
        (process_time_ns() - cpu) // 1_000_000,
        "child cpu ms",
        round(1000 * (children.ru_utime + children.ru_stime)),
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    main(sys.argv[1])
