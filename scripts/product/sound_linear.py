"""Final fixed development diagnostic on the cached acoustic features. No new inference."""

import os
import resource
from collections import Counter
from time import perf_counter, process_time

import numpy as np
from numpy.typing import NDArray

from andaaz.inputs import digest
from andaaz.sound import SCALE

from .acoustic_corpus import CONTROLS, TAGS, corpus
from .acoustic_score import Matrix, counts, interval
from .acoustic_trial import LOCK, PUBLIC, RESULT, configuration, encode
from .events import Row, write
from .navigation import check
from .ordering import read

type Float = NDArray[np.float64]
RULE = PUBLIC / "sound-linear-protocol.md"
POLICY = "2cb74a88157f8c6902cbed69b8d6ae3dff174bdb10c4b81d261ffec90dc555e4"
OUTPUT = PUBLIC / "sound-linear-scores.json"
REFERENCE = "5544c211f1e74171f5e96def5cfd7db0e85b03f15d882e799666f0fe1225a30e"


def estimate(kernel: Float, labels: Float, groups: tuple[int, ...]) -> Float:
    """Unpenalized intercept, total weight one per training group."""
    n = len(groups)
    if (
        len(set(groups)) < 2
        or kernel.shape != (n, n)
        or labels.ndim != 2
        or labels.shape[0] != n
        or not np.isfinite(kernel).all()
        or not np.isfinite(labels).all()
    ):
        raise ValueError("invalid kernel or providers")
    answers = np.zeros_like(labels)
    for q in sorted(set(groups)):
        train = [i for i, g in enumerate(groups) if g != q]
        test = [i for i, g in enumerate(groups) if g == q]
        k = len(train)
        size = Counter(groups[i] for i in train)
        system = np.ones((k + 1, k + 1), dtype=np.float64)
        system[:k, :k] = kernel[np.ix_(train, train)] + np.diag(
            [0.25 * size[groups[i]] for i in train]
        )
        system[-1, -1] = 0.0
        targets = np.zeros((k + 1, labels.shape[1]), dtype=np.float64)
        targets[:k] = labels[train]
        fit = np.linalg.solve(system, targets)
        answers[test] = kernel[np.ix_(test, train)] @ fit[:k] + fit[-1]
    if not np.isfinite(answers).all():
        raise ValueError("nonfinite predictions")
    return answers


def analyze() -> Row:
    check(RULE, POLICY)
    check(RESULT, REFERENCE)
    if read(LOCK) != configuration():
        raise ValueError("stale acoustic environment")
    clips = corpus()
    profiles, _ = encode(clips, False, digest(LOCK))
    raw = read(RESULT)
    cases = raw["cases"]
    for clip, p in zip(clips, profiles, strict=True):
        if cases[clip.code]["pcm"] != p.pcm or list(clip.positive) != cases[clip.code]["reference"]:
            raise ValueError("reference or waveform changed")
    x = np.asarray([p.embedding for p in profiles], dtype=np.int64)
    kernel: Float = (x @ x.T).astype(np.float64) / (SCALE * SCALE)
    labels = np.asarray([[t in c.positive for t in TAGS] for c in clips], dtype=np.float64)
    groups = tuple(c.group for c in clips)
    ranks = {k: estimate(g, labels, groups) for k, g in (("linear", kernel), ("square", kernel**2))}
    predictions = {
        k: np.asarray(
            [[t in cases[c.code]["predicted"][k] for t in TAGS] for c in clips], dtype=np.bool_
        )
        for k in ("direct", "union")
    }
    for kind, r in ranks.items():
        predictions[kind] = r >= 0.5
        predictions[kind + "_or_direct"] = predictions[kind] | predictions["direct"]
    by_clip: Row = {}
    for i, c in enumerate(clips):
        by_clip[c.code] = dict(
            group=c.group,
            reference=c.positive,
            score_ppm={m: [round(float(v) * SCALE) for v in r[i]] for m, r in ranks.items()},
            predicted={
                m: [t for t, value in zip(TAGS, flags[i], strict=True) if value]
                for m, flags in predictions.items()
            },
        )
    providers = sorted(set(groups))
    rng = np.random.default_rng(156)
    draws: Matrix = rng.multinomial(
        len(providers), np.ones(len(providers)) / len(providers), size=2000
    )
    results: Row = {}
    for method, flags in predictions.items():
        categories: Row = {}
        for key, selected in [*((t, [t]) for t in TAGS), ("published", list(TAGS[1:]))]:
            confusion = np.zeros((len(clips), 4), dtype=np.int64)
            lost: list[str] = []
            gained: list[str] = []
            extra: list[str] = []
            removed: list[str] = []
            alarms: Counter[str] = Counter()
            support: set[int] = set()
            for i, c in enumerate(clips):
                if c.control and any(flags[i, TAGS.index(t)] for t in selected):
                    alarms[c.control] += 1
                for t in selected:
                    j = TAGS.index(t)
                    gold = bool(labels[i, j])
                    hit = bool(flags[i, j])
                    if gold:
                        support.add(c.group)
                    confusion[i, int(not hit) * 2 + int(not gold)] += 1
                    if hit != predictions["direct"][i, j]:
                        if gold:
                            (gained if hit else lost).append(c.code)
                        else:
                            (extra if hit else removed).append(c.code)
            tp, fp, fn, tn = map(int, confusion.sum(axis=0))
            groupsums = np.zeros((len(providers), 4), dtype=np.int64)
            strata: Row = {}
            for i, g in enumerate(groups):
                groupsums[providers.index(g)] += confusion[i]
            for part in ("train", "val"):
                parts = confusion[[i for i, c in enumerate(clips) if c.split == part], :]
                a, b, d, e = map(int, parts.sum(axis=0))
                strata[part] = counts(a, b, d, e)
            eligible = (
                key in TAGS[1:]
                and len(support) >= 12
                and tp > 0
                and 100 * tp >= 95 * (tp + fp)
                and 100 * tp >= 80 * (tp + fn)
                and 200 * tp >= 90 * (2 * tp + fp + fn)
                and sum(alarms.values()) <= 1
                and not lost
                and not extra
            )
            current = dict(
                **counts(tp, fp, fn, tn),
                strata=strata,
                cluster_bootstrap=interval(draws, groupsums),
                positive_providers=len(support),
                controls={t: alarms[t] for t in CONTROLS},
                lost_vs_direct=lost,
                new_false_vs_direct=extra,
                eligible_for_new_study=eligible,
            )
            if method in ("direct", "union") and any(
                v != raw["methods"][method][key][k] for k, v in current.items()
            ):
                raise ValueError("control counts changed")
            categories[key] = dict(**current, gained=gained, removed_false=removed)
        results[method] = categories
    return dict(policy=POLICY, baseline=REFERENCE, labels=TAGS, methods=results, cases=by_clip)


if __name__ == "__main__":
    os.umask(0o077)
    start, cpu = perf_counter(), process_time()
    results = analyze()
    write(OUTPUT, results)
    for method, table in results["methods"].items():
        print(
            method,
            "TP/FP/FN",
            *(
                f"{table[tag]['tp']}/{table[tag]['fp']}/{table[tag]['fn']}"
                for tag in (*TAGS, "published")
            ),
        )
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "Wall, worker and child CPU seconds",
        round(perf_counter() - start, 3),
        round(process_time() - cpu, 3),
        round(child.ru_utime + child.ru_stime, 3),
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        child.ru_maxrss,
    )
