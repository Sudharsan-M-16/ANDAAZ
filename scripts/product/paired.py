"""Recount the paired speech diagnostic from redacted case records, without a model."""

import json
from collections import Counter
from pathlib import Path
from typing import Any

from .language_assets import ASR, FLEURS, LARGE

ROOT = Path("docs/evaluation/product")
Row = dict[str, Any]


def compare(a: list[Row], b: list[Row]) -> dict[str, int | float]:
    changes: list[int] = []
    words: list[int] = []
    seen: set[str] = set()
    for small, large in zip(a, b, strict=True):
        keys = ("audio_sha256", "file_sha256", "reference_sha256", "words", "codepoints")
        if (
            any(small[k] != large[k] for k in keys)
            or small["audio_sha256"] in seen
            or small["words"] <= 0
        ):
            raise ValueError("unpaired or repeated sample")
        seen.add(small["audio_sha256"])
        changes.append(small["word_edits"] - large["word_edits"])
        words.append(small["words"])
    if len(changes) < 2:
        raise ValueError("need paired observations")
    total = sum(changes)
    size = sum(words)
    leave_out = [100 * (total - d) / (size - w) for d, w in zip(changes, words, strict=True)]
    return dict(
        samples=len(changes),
        words=size,
        edits_saved=total,
        improved=sum(d > 0 for d in changes),
        tied=changes.count(0),
        worse=sum(d < 0 for d in changes),
        min_pp=round(min(leave_out), 2),
        max_pp=round(max(leave_out), 2),
    )


def main() -> None:
    a, b = [
        json.loads((ROOT / f"{name}-results.json").read_bytes()) for name in ("language", "large")
    ]
    for doc, revision in ((a, ASR), (b, LARGE)):
        if (
            doc["revision"] != revision
            or doc["dataset"] != FLEURS
            or doc["origin"] != "development"
        ):
            raise ValueError("wrong revisions or split")
        for key in ("ta", "auto"):
            cases = doc[key]["cases"]
            counts = doc[key]["counts"]
            if len(cases) != 32 or counts["samples"] != len(cases):
                raise ValueError("incomplete sample")
            for k in (
                "words",
                "word_edits",
                "codepoints",
                "codepoint_edits",
                "elapsed_ms",
                "exact",
                "empty",
            ):
                if sum(c[k] for c in cases) != counts[k]:
                    raise ValueError("aggregate differs from cases")
            print(revision[:8], key, counts)
    if a["english"].keys() != b["english"].keys() or len(a["english"]) != 3:
        raise ValueError("mismatched controls")
    for name, row in a["english"].items():
        other = b["english"][name]
        if (
            row["original"] != other["original"]
            or row["run"]["audio_sha256"] != other["run"]["audio_sha256"]
        ):
            raise ValueError("wrong English pairing")
    for label, doc, system in (
        ("small.en", a, "original"),
        ("small", a, "multilingual"),
        ("large-v3", b, "multilingual"),
    ):
        total: Counter[str] = Counter()
        for row in doc["english"].values():
            total.update(row[system]["counts"])
        print(label, dict(total))
    for key in ("ta", "auto"):
        print(key, compare(a[key]["cases"], b[key]["cases"]))


if __name__ == "__main__":
    main()
