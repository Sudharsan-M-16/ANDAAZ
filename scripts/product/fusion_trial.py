"""Offline development comparison. Omit the entire predicted recording during fitting."""

import resource
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np
from scripts.rc2.media import BASE, DEV, fixed

from andaaz.cache import fingerprint
from andaaz.inputs import digest
from andaaz.media import AUDIO
from andaaz.scoring import Annotation, error_ms
from andaaz.sequence import SLOTS, Pick
from andaaz.speech import pcm

from . import bracket_policy, fusion, visibility_policy
from .bracket_trial import ORIGINAL
from .dual_trial import Export
from .events import Row, assigned, sample, write
from .fusion import Array, Cue
from .navigation import check
from .ordering import read
from .sequence_inputs import operations
from .sequence_trial import outcome, validate
from .vision import PUBLIC

INDEX = PUBLIC / "fusion-inputs.json"
OUTPUT = PUBLIC / "fusion-scores.json"
FILES = (
    "sequence-inputs",
    "sequence-grades",
    "sequence-turns",
    "visibility-inputs",
    "visibility-turns",
    "visibility-scores",
    "brackets-inputs",
    "brackets-turns",
    "activity-context-inputs",
    "activity-context-turns",
    "dual-lock",
    "dual-similarities",
)
ARMS = ("rerank", "silent", "fusion", "agreement")


@dataclass(frozen=True)
class Case:
    word: int
    cue: Cue
    x: Array
    baseline: int | None
    reference: int | None
    label: Annotation | None
    relevant: tuple[bool, ...]

    def values(self, at: int | None) -> Row:
        if at is not None and at not in self.cue.times:
            raise ValueError("outside the six registered positions")
        j = self.cue.times.index(at) if at is not None else None
        visible = bool(self.label and self.label.targets)
        distance = error_ms(at, self.label) if self.label and visible and at is not None else None
        counts = outcome(
            Pick(cell=SLOTS[j] if j is not None else "none", feature="unknown"),
            at=at,
            visible=visible,
            matched=self.label is not None,
            distance=distance,
            relevant=j is not None and self.relevant[j],
            supported=False,
        )
        return dict(at=at, distance=distance, **{k: v for k, v in counts.items() if v})

    def targets(self) -> Array:
        return np.array([self.values(t).get("joint", 0) for t in self.cue.times], dtype=np.float64)


def current(data: Row, key: str) -> list[Row]:
    values: list[Row] = data[key]
    return values


def join(name: str, data: dict[str, Row], dual: Export) -> list[Case]:
    source = sample(name)
    op = operations(name)
    references = {w: j for j, w in assigned(source, tuple(o.event for o in op)).items()}
    if set(references.values()) != set(range(len(source.refs))):
        raise ValueError("missing reference")
    audio = BASE / name / AUDIO
    check(audio, fixed(name).audio)
    wave = pcm(audio, source.length)
    seq, vis, br, ac = [
        data[k + "-inputs"]["recordings"][name]
        for k in ("sequence", "visibility", "brackets", "activity-context")
    ]
    turns = {
        k: current(data[k + "-turns"]["records"], name)
        for k in ("sequence", "visibility", "brackets", "activity-context")
    }
    prior = data["visibility-scores"]["recordings"][name]["cases"]
    grades = data["sequence-grades"]["recordings"][name]
    if (
        br["proxy"] != source.proxy
        or ac["proxy"] != source.proxy
        or len(dual.recordings[name]) != len(op)
    ):
        raise ValueError("wrong clip or similarity count")
    rows: list[Case] = []
    for i, (
        base,
        ratings,
        brackets,
        activity,
        old,
        grade,
        seq_in,
        vis_in,
        br_in,
        ac_in,
    ) in enumerate(
        zip(
            turns["sequence"],
            turns["visibility"],
            turns["brackets"],
            turns["activity-context"],
            prior,
            grades,
            seq,
            vis,
            br["cases"],
            ac["cases"],
            strict=True,
        )
    ):
        action = op[i]
        e = action.event
        views = dual.recordings[name][i]
        if any(
            item["word"] != e.word
            for item in [base, ratings, brackets, activity, old, seq_in, vis_in, br_in, ac_in]
        ) or (
            views.word != e.word
            or views.times != action.window.times
            or list(views.times) != seq_in["times"]
            or vis_in["previous"] != seq_in["key"]
            or br_in["old"] != seq_in["key"]
            or ac_in["previous"] != seq_in["key"]
            or br_in["rows"] != [list(r) for r in bracket_policy.positions(action)]
            or old["reference"] != references.get(e.word)
        ):
            raise ValueError("wrong source word, clock or prior")
        for response, registered in (
            (base, seq_in),
            (ratings, vis_in),
            (brackets, br_in),
            (activity, ac_in),
        ):
            if (
                response["trace"]["key"] != registered["key"]
                or response["trace"].get("status", "ok") != "ok"
            ):
                raise ValueError("changed or failed turn")
        at: int | None = activity["at"]
        if (
            activity["failed"]
            or activity["codes"]
            or activity["clear"] != (at is not None)
            or (at is not None and at not in ac_in["times"])
        ):
            raise ValueError("unverified independent image")
        original = Pick.model_validate(base["answer"])
        visible = visibility_policy.Ratings.model_validate(ratings["ratings"])
        motion = bracket_policy.Verdict.model_validate(brackets["votes"])
        control = visibility_policy.select(action, visible, original, "rerank")
        if control is None:
            raise ValueError("unsettled visibility control")
        line = source.lines[e.line]
        cue, features = fusion.describe(
            views.times,
            (e.at_ms + e.end_ms) / 2,
            (line.start_ms, line.end_ms),
            action.scope in ("non_use", "completed")
            or e.term.casefold() in bracket_policy.NONVISUAL,
            wave,
            original.time(action),
            visible.ordered(),
            motion.ordered(),
            at,
            views.action,
            views.raw,
        )
        j = references.get(e.word)
        case = Case(
            e.word,
            cue,
            features,
            control.time(action),
            j,
            source.refs[j] if j is not None else None,
            tuple(cell.endswith("+") for cell in grade.split()),
        )
        if case.values(case.baseline) != old["scores"]["rerank"]:
            raise ValueError("changed prior result")
        rows.append(case)
    if len(rows) != len(op):
        raise ValueError("missing operation")
    return rows


def enroll(freeze: bool) -> dict[str, list[Case]]:
    validate()
    paths = {k: PUBLIC / (k + ".json") for k in FILES}
    if any(p.is_symlink() for p in paths.values()):
        raise ValueError("unsafe data")
    hashes = {k: digest(p) for k, p in paths.items()}
    data = {k: read(p) for k, p in paths.items()}
    dual = Export.model_validate_json(paths["dual-similarities"].read_bytes())
    if (
        dual.lock != hashes["dual-lock"]
        or data["brackets-turns"]["enrollment"] != ORIGINAL
        or data["brackets-inputs"]["original_manifest"] != ORIGINAL
        or data["visibility-turns"]["enrollment"] != hashes["visibility-inputs"]
        or data["visibility-scores"]["turns"] != hashes["visibility-turns"]
        or data["visibility-inputs"]["turns"] != hashes["sequence-turns"]
        or data["activity-context-turns"]["registration"] != hashes["activity-context-inputs"]
    ):
        raise ValueError("wrong experiment bindings")
    groups = {name: join(name, data, dual) for name in DEV}
    totals: Counter[str] = Counter()
    for rows in groups.values():
        for row in rows:
            totals.update(
                {k: v for k, v in row.values(row.baseline).items() if k not in ("at", "distance")}
            )
    if totals != Counter(data["visibility-scores"]["totals"]["rerank"]) or (
        totals["proposed"],
        totals["visible"],
        totals["hidden"],
        totals["extra"],
        totals["joint"],
    ) != (43, 31, 10, 2, 16):
        raise ValueError("incomplete population or wrong baseline")
    expected = dict(
        methods={
            p.name: digest(p)
            for p in (Path(__file__), Path(fusion.__file__), PUBLIC / "fusion-protocol.md")
        },
        inputs=hashes,
        recordings={
            name: dict(
                audio=fixed(name).audio,
                proxy=fixed(name).identity.video,
                features=fingerprint(
                    [
                        [
                            r.word,
                            r.cue.times,
                            r.cue.votes,
                            r.cue.excluded,
                            r.x.astype("<f8").tobytes().hex(),
                        ]
                        for r in rows
                    ]
                ),
                folds=[n for n in DEV if n != name],
            )
            for name, rows in groups.items()
        },
    )
    if freeze:
        write(INDEX, expected)
    if INDEX.is_symlink() or read(INDEX) != expected:
        raise ValueError("changed evaluation")
    print("43 reranked choices and counts reproduced · 258 source views · no new inference")
    return groups


def passes(totals: Counter[str], lost: int) -> bool:
    return (
        (totals["proposed"], totals["visible"], totals["hidden"], totals["extra"])
        == (43, 31, 10, 2)
        and totals["joint"] > 16
        and lost == 0
        and totals["relevant"] * 33 > totals["selected"] * 20
        and totals["near"] >= 25
        and totals["hidden_abstained"] >= 8
        and not (totals["extra_selected"] or totals["invalid_reference"] or totals["failed"])
    )


def predict(test: str, groups: dict[str, list[Case]]) -> list[Row]:
    training = {
        name: (np.vstack([r.x for r in rows]), np.concatenate([r.targets() for r in rows]))
        for name, rows in groups.items()
        if name != test
    }
    full = fusion.fit(test, training)
    silent = fusion.fit(test, {n: (x[:, :-2], y) for n, (x, y) in training.items()})
    records: list[Row] = []
    for case in groups[test]:
        cue = case.cue
        all_scores = full(case.x)
        visual = silent(case.x[:, :-2])
        choices = {
            "rerank": case.baseline,
            "silent": fusion.select(cue, visual, 1),
            "fusion": fusion.select(cue, all_scores, 1),
            "agreement": fusion.select(cue, all_scores, 2),
        }
        records.append(
            dict(
                word=case.word,
                reference=case.reference,
                times=cue.times,
                votes=cue.votes,
                excluded=cue.excluded,
                silent=visual.tolist(),
                fusion=all_scores.tolist(),
                scores={
                    arm: dict(
                        cell=SLOTS[cue.times.index(at)] if at is not None else None,
                        **case.values(at),
                    )
                    for arm, at in choices.items()
                },
            )
        )
    return records


def score(groups: dict[str, list[Case]]) -> Row:
    totals = {arm: Counter[str]() for arm in ARMS}
    hits: dict[str, set[tuple[str, int]]] = {arm: set() for arm in ARMS}
    recordings: dict[str, Row] = {}
    for test in DEV:
        records = predict(test, groups)
        counts = {arm: Counter[str]() for arm in ARMS}
        for record in records:
            for arm in ARMS:
                values: Row = record["scores"][arm]
                counts[arm].update(
                    {k: v for k, v in values.items() if k not in ("cell", "at", "distance")}
                )
                if values.get("joint"):
                    hits[arm].add((test, record["word"]))
        recordings[test] = dict(cases=records, totals=counts)
        for arm in ARMS:
            totals[arm].update(counts[arm])
    changes: dict[str, Row] = {}
    for arm in ARMS:
        if len(hits[arm]) != totals[arm]["joint"]:
            raise ValueError("duplicate joint hit")
        lost = sorted(hits["rerank"] - hits[arm])
        gained = sorted(hits[arm] - hits["rerank"])
        changes[arm] = dict(lost=lost, gained=gained, passes=passes(totals[arm], len(lost)))
        t = totals[arm]
        print(
            arm,
            "joint",
            t["joint"],
            "relevant",
            t["relevant"],
            "/",
            t["selected"],
            "exact",
            t["exact"],
            "near",
            t["near"],
            "hidden declines",
            t["hidden_abstained"],
            "extra picks",
            t["extra_selected"],
            "lost",
            len(lost),
            "gained",
            len(gained),
        )
    return dict(
        registration=digest(INDEX),
        recordings=recordings,
        totals=totals,
        changes=changes,
        audio=dict(
            gained=sorted(hits["fusion"] - hits["silent"]),
            lost=sorted(hits["silent"] - hits["fusion"]),
        ),
    )


def main(mode: str) -> None:
    if mode not in ("freeze", "score", "replay"):
        raise ValueError("unknown mode")
    start = perf_counter()
    groups = enroll(mode == "freeze")
    if mode != "freeze":
        if mode == "replay" and not OUTPUT.is_file():
            raise ValueError("missing previous scores")
        write(OUTPUT, score(groups))
    print(
        "elapsed ms",
        round((perf_counter() - start) * 1000),
        "maximum RSS KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    main(sys.argv[1])
