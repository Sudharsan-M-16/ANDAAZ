"""Compare word boundaries and sampling without running any new model calls."""

import csv
import io
from collections import Counter
from itertools import product
from typing import get_args

from andaaz.scoring import Prediction, claims, error_ms, match, score

from .media import DEV, DOCS, once, references
from .profile import recording
from .segments import Grid, Mode, choose, literals, request


def nearest(raw: str, start: int, end: int, times: tuple[int, int, int]) -> Prediction:
    """This deterministic control never represents a model answer."""
    at = min(times, key=lambda t: (abs(2 * t - start - end), t))
    return Prediction(
        start=start,
        end=end,
        candidates=times,
        selected=at,
        outcome="visual",
        measured=claims(raw, literals(raw)),
        text=None,
    )


def ablate(series: int) -> None:
    stream = io.StringIO()
    table = csv.writer(stream, lineterminator="\n")
    table.writerow(
        [
            "mode",
            "grid",
            "clip",
            "ref",
            "prediction",
            "parent",
            "char_start",
            "char_end",
            "start_ms",
            "end_ms",
            "candidate_1",
            "candidate_2",
            "candidate_3",
            "visible",
            "candidate_error_ms",
            "nearest_ms",
            "nearest_error_ms",
            "truncated",
        ]
    )
    totals: dict[tuple[str, str], Counter[str]] = {}
    for name in DEV:
        raw = recording(name)
        rows = references(name).rows
        for mode, grid in product(get_args(Mode), get_args(Grid)):
            if (3 if mode == "protected" else 2 if mode in {"guarded", "joined"} else 1) != series:
                continue
            parts, dropped = choose(raw, mode)
            outputs = tuple(
                nearest(p.line.text, p.line.start_ms, p.line.end_ms, request(p.line, grid).times)
                for p in parts
            )
            result = score(rows, outputs)
            hits = match(rows, outputs)
            for i, r in enumerate(rows):
                j = hits.get(i)
                if j is None:
                    table.writerow(
                        [mode, grid, name, i, *([None] * 9), r.visible, None, None, None, dropped]
                    )
                    continue
                p = parts[j]
                output = outputs[j]
                table.writerow(
                    [
                        mode,
                        grid,
                        name,
                        i,
                        j,
                        p.parent,
                        p.left,
                        p.right,
                        output.start,
                        output.end,
                        *output.candidates,
                        r.visible,
                        min(error_ms(t, r) for t in output.candidates) if r.targets else None,
                        output.nearest,
                        error_ms(output.nearest, r) if r.targets else None,
                        dropped,
                    ]
                )
            for j, o in enumerate(outputs):
                if j not in hits.values():
                    p = parts[j]
                    table.writerow(
                        [
                            mode,
                            grid,
                            name,
                            None,
                            j,
                            p.parent,
                            p.left,
                            p.right,
                            o.start,
                            o.end,
                            *o.candidates,
                            None,
                            None,
                            o.nearest,
                            None,
                            dropped,
                        ]
                    )
            exact, slack = result.nearest.timing_hits, result.nearest.within_2s
            if exact is None or slack is None:
                raise ValueError("missing nearest comparison")
            totals.setdefault((mode, grid), Counter()).update(
                matched=len(hits),
                predicted=len(outputs),
                total=len(rows),
                visible=sum(bool(r.targets) for r in rows),
                matched_visible=exact.total,
                candidates=result.candidate_recall.count,
                candidates_2s=result.candidates_within_2s.count,
                nearest=exact.count,
                nearest_2s=slack.count,
                amounts=result.nearest.reference_measures.count,
                truncated=dropped,
            )
    summary = io.StringIO()
    report = csv.writer(summary, lineterminator="\n")
    report.writerow(["mode", "grid", *next(iter(totals.values()))])
    for (mode, grid), counts in totals.items():
        report.writerow([mode, grid, *counts.values()])
    print(summary.getvalue(), end="")
    prefix = {1: "", 2: "second-", 3: "protected-"}[series]
    once(DOCS / (prefix + "ablations.csv"), summary.getvalue())
    once(DOCS / (prefix + "timing-cases.csv"), stream.getvalue())


if __name__ == "__main__":
    for experiment in (1, 2, 3):
        ablate(experiment)
