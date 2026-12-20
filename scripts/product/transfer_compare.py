"""Paired corpus checks and descriptive uncertainty for the frozen speech series."""

import json
import random
from collections import Counter
from typing import Any

from andaaz.inputs import digest

from .transfer import LOCK, MODELS, RESULTS, Row, summarize

PLAN = {"en_us": ("small.en", "small", "large-v3"), "hi_in": ("small", "large-v3")}


def pair(left: list[Row], right: list[Row]) -> Row:
    delta: list[tuple[int, int]] = []
    for a, b in zip(left, right, strict=True):
        if (
            any(
                a[k] != b[k]
                for k in (
                    "file_sha256",
                    "reference_sha256",
                    "audio_sha256",
                    "duration_ms",
                    "words",
                    "codepoints",
                )
            )
            or a["words"] <= 0
        ):
            raise ValueError("unpaired rows")
        delta.append((b["word_edits"] - a["word_edits"], a["words"]))
    if not delta:
        raise ValueError("empty language comparison")
    rng = random.Random(20261219)
    rates: list[float] = []
    for _ in range(2000):
        sample = rng.choices(delta, k=len(delta))
        rates.append(sum(x for x, _ in sample) / sum(n for _, n in sample))
    rates.sort()
    return dict(
        edits=sum(x for x, _ in delta),
        words=sum(n for _, n in delta),
        better=sum(x < 0 for x, _ in delta),
        same=sum(x == 0 for x, _ in delta),
        worse=sum(x > 0 for x, _ in delta),
        paired_wer_delta95=[round(rates[i], 6) for i in (49, 1949)],
        by_sentence=[x for x, _ in delta],
    )


def audit(rows: list[Row], items: list[Row]) -> None:
    if len(items) != 32 or len({x["file_sha256"] for x in items}) != 32:
        raise ValueError("partition mismatch")
    for row, item in zip(rows, items, strict=True):
        if (
            any(row[k] != item[k] for k in ("file_sha256", "reference_sha256", "audio_sha256"))
            or row["duration_ms"] != round(item["samples"] / 16)
            or (row["error"] is not None and not row["empty"])
            or (
                row["empty"]
                and (row["word_edits"], row["codepoint_edits"]) != (row["words"], row["codepoints"])
            )
            or bool(row["exact"]) != (row["word_edits"] == 0)
        ):
            raise ValueError("case mismatch")


def run() -> None:
    lock = json.loads(LOCK.read_bytes())
    data: dict[str, dict[str, Any]] = {}
    for name, revision in MODELS.items():
        part = RESULTS / f"transfer-{name}.json"
        result = json.loads(part.read_bytes())
        partitions = result["partitions"]
        run = result["run"]
        if (
            result["model"] != name
            or result["lock"] != digest(LOCK)
            or result["config"] != lock["model"][name]["config"]
            or revision != lock["model"][name]["revision"]
            or set(partitions) != {key for key, models in PLAN.items() if name in models}
            or run["fresh"] + run["cached"] != 32 * len(partitions)
        ):
            raise ValueError("unmatched speech model")
        data[name] = partitions
        print(name, digest(part), run)
    for part, models in PLAN.items():
        for name in models:
            result = data[name][part]
            rows = result["rows"]
            audit(rows, lock["partition"][part]["items"])
            if summarize(rows) != result["summary"]:
                raise ValueError("changed denominator or score")
            print(part, name, result["summary"], dict(Counter(r["language"] for r in rows)))
        for which, name in enumerate(models):
            for other in models[which + 1 :]:
                print(
                    part,
                    other,
                    "minus",
                    name,
                    json.dumps(pair(data[name][part]["rows"], data[other][part]["rows"])),
                )


if __name__ == "__main__":
    run()
