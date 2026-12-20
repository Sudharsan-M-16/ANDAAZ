"""Leave one uploader out of neighbor evidence. Recompute every attempted case."""

from collections import Counter
from typing import Any

import numpy as np
from numpy.typing import NDArray

from andaaz.sound import Profile

from .acoustic_corpus import CONTROLS, TAGS, Clip

type Rows = dict[str, Any]
type Matrix = NDArray[np.int64]
METHODS = ("none", "direct", "sensitive", "related", "neighbors", "agreement", "union")


def neighbors(clips: tuple[Clip, ...], similarity: Matrix, q: int) -> list[int]:
    groups = {clips[q].group}
    others: list[int] = []
    order = sorted(range(len(clips)), key=lambda i: (-int(similarity[q, i]), int(clips[i].code)))
    for i in order:
        if clips[i].group in groups:
            continue
        others.append(i)
        groups.add(clips[i].group)
        if len(others) == 5:
            return others
    raise ValueError("insufficient distinct uploaders")


def decisions(peaks: tuple[int, ...], votes: tuple[int, ...]) -> dict[str, tuple[bool, ...]]:
    if (
        len(peaks) != 5
        or len(votes) != 3
        or not all(0 <= p <= 1_000_000 for p in peaks)
        or not all(0 <= n <= 5 for n in votes)
    ):
        raise ValueError("invalid scores or neighbor count")
    a, b, c, d, e = peaks
    direct = tuple(p >= 500000 for p in peaks[:3])
    nearby = tuple(n >= 3 for n in votes)
    return {
        "none": (False, False, False),
        "direct": direct,
        "sensitive": tuple(p >= 100000 for p in peaks[:3]),
        "related": tuple(p >= 500000 for p in (max(a, d), max(b, e), c)),
        "neighbors": nearby,
        "agreement": tuple(n >= 2 and p >= 250000 for n, p in zip(votes, peaks[:3], strict=True)),
        "union": tuple(x or y for x, y in zip(direct, nearby, strict=True)),
    }


def ratio(n: int, d: int) -> list[int] | None:
    return [n, d] if d else None


def counts(t: int, p: int, n: int, z: int) -> Rows:
    return dict(
        tp=t,
        fp=p,
        fn=n,
        tn=z,
        precision=ratio(t, t + p),
        recall=ratio(t, t + n),
        f1=ratio(2 * t, 2 * t + p + n),
    )


def interval(draws: Matrix, result: Matrix) -> Rows:
    """Percentile bootstrap intervals in parts per million. Count undefined draws."""
    a, b, c, _ = (draws @ result).T
    values: Rows = {}
    for name, num, den in (
        ("precision", a, a + b),
        ("recall", a, a + c),
        ("f1", 2 * a, 2 * a + b + c),
    ):
        scores = num[den > 0] / den[den > 0]
        values[name] = {
            "defined": len(scores),
            "interval_ppm": [round(float(v) * 1e6) for v in np.quantile(scores, (0.025, 0.975))]
            if len(scores)
            else None,
        }
    return values


def report(clips: tuple[Clip, ...], profiles: tuple[Profile, ...]) -> Rows:
    if len(clips) != len(profiles) or len(set(p.pcm for p in profiles)) != len(clips):
        raise ValueError("missing or duplicate waveforms")
    vectors = np.asarray([p.embedding for p in profiles], dtype=np.int64)
    similarity = vectors @ vectors.T
    groups = sorted({c.group for c in clips})
    rng = np.random.default_rng(156)
    draws: Matrix = rng.multinomial(len(groups), np.ones(len(groups)) / len(groups), size=2000)
    predicted: dict[str, list[tuple[bool, ...]]] = {k: [] for k in METHODS}
    records: Rows = {}
    for i, (sound, p) in enumerate(zip(clips, profiles, strict=True)):
        refs = neighbors(clips, similarity, i)
        votes = tuple(sum(tag in clips[r].positive for r in refs) for tag in TAGS)
        peaks = tuple(p.peak(j) for j in range(5))
        labels = decisions(tuple(x[0] for x in peaks), votes)
        if tuple(labels) != METHODS:
            raise ValueError("method mismatch")
        for k, v in labels.items():
            predicted[k].append(v)
        records[sound.code] = dict(
            pcm=p.pcm,
            samples=p.samples,
            frames=len(p.windows),
            peak_score_start_end=peaks,
            uploader_group=sound.group,
            split=sound.split,
            control=sound.control,
            reference=sound.positive,
            neighbors=[clips[r].code for r in refs],
            votes=votes,
            predicted={
                k: [t for t, flag in zip(TAGS, v, strict=True) if flag] for k, v in labels.items()
            },
        )
    summaries: Rows = {}
    for method, flags in predicted.items():
        by_class: Rows = {}
        for label, labels in [
            *((t, (t,)) for t in TAGS),
            ("published", TAGS[1:]),
            ("exploratory_all", TAGS),
        ]:
            rows = np.zeros((len(clips), 4), dtype=np.int64)
            alarms: Counter[str] = Counter()
            lost: list[str] = []
            new_false: list[str] = []
            providers: set[int] = set()
            covered = 0
            for i, c in enumerate(clips):
                if any(flags[i][TAGS.index(t)] for t in labels):
                    covered += 1
                    if c.control:
                        alarms[c.control] += 1
                for t in labels:
                    j = TAGS.index(t)
                    gold = t in c.positive
                    if gold:
                        providers.add(c.group)
                    hit = flags[i][j]
                    direct = predicted["direct"][i][j]
                    rows[i, (0 if gold else 1) if hit else (2 if gold else 3)] += 1
                    if gold and direct and not hit:
                        lost.append(c.code)
                    if not gold and not direct and hit:
                        new_false.append(c.code)
            grouped = np.zeros((len(groups), 4), dtype=np.int64)
            for i, c in enumerate(clips):
                grouped[groups.index(c.group)] += rows[i]
            t, p, n, z = map(int, rows.sum(axis=0))
            qualified = (
                label in TAGS[1:]
                and len(providers) >= 12
                and t > 0
                and 100 * t >= 95 * (t + p)
                and 100 * t >= 80 * (t + n)
                and 200 * t >= 90 * (2 * t + p + n)
                and sum(alarms.values()) <= 1
                and not lost
                and not new_false
            )
            strata: Rows = {}
            for part in ("train", "val"):
                selected = rows[[i for i, c in enumerate(clips) if c.split == part], :]
                a, b, cnt, d = map(int, selected.sum(axis=0))
                strata[part] = counts(a, b, cnt, d)
            by_class[label] = dict(
                **counts(t, p, n, z),
                strata=strata,
                cluster_bootstrap=interval(draws, grouped),
                tagged_clips=[covered, len(clips)],
                positive_providers=len(providers),
                controls={k: alarms[k] for k in CONTROLS},
                lost_vs_direct=lost,
                new_false_vs_direct=new_false,
                eligible_for_new_study=qualified,
            )
        summaries[method] = by_class
    return dict(methods=summaries, cases=records)
