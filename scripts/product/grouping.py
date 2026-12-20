"""Post-hoc development ablation. Never alter plots, word lists or source timings."""

import json
import re
from collections import Counter
from typing import Literal

from scripts.rc2.media import DEV, once
from scripts.rc2.profile import recording

from .anchors import Row, encode, evaluate, frozen
from .vision import PUBLIC

Strategy = Literal["clause", "modifiers"]
BOUNDARY = re.compile(r"[,.;:!?]|\b(?:and|or|then|now|but|next|not|never|don't)\b", re.I)
DURATION = re.compile(r"(?:seconds?|minutes?|hours?)\b", re.I)


def group(words: list[str], ids: tuple[int, ...], variant: Strategy) -> tuple[int, ...]:
    if ids != tuple(sorted(set(ids))) or (ids and (ids[0] < 0 or ids[-1] >= len(words))):
        raise ValueError("invalid word order")
    result: list[int] = []
    for j, current in enumerate(ids):
        if j:
            bridge = words[ids[j - 1] : current]
            modifier = bridge[-1].casefold() in ("to", "until") or DURATION.match(words[current])
            if not BOUNDARY.search(" ".join(bridge)) and (variant == "clause" or modifier):
                continue
        result.append(current)
    return tuple(result)


def main() -> None:
    labels = frozen()
    experiments: list[Row] = []
    variants: tuple[Strategy, ...] = ("clause", "modifiers")
    for variant in variants:
        rows: list[Row] = []
        counts: Counter[str] = Counter()
        for name in DEV:
            raw = recording(name)
            words = [w.text.strip() for s in raw.segments for w in s.words]
            eligible = encode(raw, "lexicon")[1]
            ids = group(words, tuple(eligible), variant)
            row = evaluate(name, labels[name], eligible, ids)
            counts.update(row["counts"])
            print(variant, name, row["counts"])
            rows.append(row)
        print(variant, "all", dict(counts))
        experiments.append(dict(strategy=variant, counts=dict(counts), rows=rows))
    once(PUBLIC / "grouping.json", json.dumps(experiments, indent=2) + "\n")


if __name__ == "__main__":
    main()
