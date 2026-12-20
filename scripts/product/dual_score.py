"""Paired evaluation on registered development operations. No model execution."""

from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from scripts.rc2.media import DEV

from andaaz.inputs import digest
from andaaz.scoring import SLACK, Annotation, error_ms
from andaaz.sequence import SLOTS, Feature, Pick

from .dual_trial import CATEGORIES, EXPORT, LOCKED, PIN, Export, Scores
from .events import Row, sample, write
from .navigation import check
from .ordering import read
from .sequence_inputs import operations
from .sequence_trial import LABELS, OUTPUT, RESULT, validate
from .vision import PUBLIC

TOTAL = PUBLIC / "dual-scores.json"
SINGLES = ("whole", "action", "decay", "hybrid", "agree")
PAIRS = ("word_pair", "line_pair", "model_pair", "action_pair")
CAPTIONS = ("describe", "margin", "confirm")
CONTROLS = ("word", "line", "model")


@dataclass(frozen=True)
class Probe:
    slots: tuple[int, ...]
    detail: Feature = "unknown"

    def __post_init__(self) -> None:
        if (
            len(self.slots) > 2
            or len(set(self.slots)) != len(self.slots)
            or any(type(i) is not int or i not in range(6) for i in self.slots)
            or (
                self.detail != "unknown" and (len(self.slots) != 1 or self.detail not in CATEGORIES)
            )
        ):
            raise ValueError("invalid selection")


def rank(scores: Scores, word: int, line: int, pick: Pick) -> dict[str, Probe]:
    """Centers are start_ms + end_ms to avoid rounding ties."""
    slots = range(6)
    distance = [abs(t * 2 - word) for t in scores.times]
    order = sorted(slots, key=distance.__getitem__)
    sent = sorted(slots, key=lambda i: abs(scores.times[i] * 2 - line))
    act = sorted(slots, key=lambda i: -scores.action[i])
    first, whole = act[0], max(slots, key=scores.raw.__getitem__)
    decay = max(slots, key=lambda i: 2 * scores.action[i] - 5 * distance[i])
    a, b = order[:2]
    out = dict(
        speech=Probe(()),
        word=Probe((a,)),
        line=Probe((sent[0],)),
        whole=Probe((whole,)),
        action=Probe((first,)),
        decay=Probe((decay,)),
        word_pair=Probe((a, b)),
        line_pair=Probe((a, next(i for i in sent if i != a))),
        action_pair=Probe((a, next(i for i in act if i != a))),
    )
    if pick.cell == "none":
        out.update(dict.fromkeys(("model", "hybrid", "agree", *CAPTIONS), Probe(())))
        out["model_pair"] = out["word_pair"]
        return out
    i = SLOTS.index(pick.cell)
    change = first in {a, sent[0]} and scores.action[first] - scores.action[i] >= 10000
    row = scores.features[i]
    top, second = sorted(range(len(CATEGORIES)), key=lambda j: -row[j])[:2]
    strongest = CATEGORIES[top]
    certain = row[top] >= max(row[second], row[-1]) + 10000
    out.update(
        model=Probe((i,), pick.feature),
        hybrid=Probe((first if change else i,)),
        agree=Probe((i,)) if first == i else Probe(()),
        model_pair=Probe((a, i if i != a else b)),
        describe=Probe((i,), strongest),
        margin=Probe((i,), strongest if certain else "unknown"),
        confirm=Probe((i,), strongest if strongest == pick.feature else "unknown"),
    )
    return out


def assess(
    probe: Probe, ref: Annotation | None, scores: Scores, codes: list[str], symbols: dict[str, str]
) -> Row:
    shown = bool(ref and ref.targets)
    hidden = ref is not None and not shown
    slots = probe.slots
    good: set[int] = {i for i in slots if codes[i].endswith("+")} if shown else set()
    errors = {i: error_ms(scores.times[i], ref) for i in slots} if ref and ref.targets else {}
    exact = {i for i, d in errors.items() if d == 0}
    joint = bool(good & exact)
    caption = probe.detail != "unknown"
    supported = caption and probe.detail in {
        symbols[k] for k in codes[slots[0]].rstrip("+") if k != "-"
    }
    flags = dict(
        proposed=True,
        visible=shown,
        hidden=hidden,
        extra=ref is None,
        selected=bool(slots),
        hidden_selected=hidden and bool(slots),
        extra_selected=ref is None and bool(slots),
        abstained=not slots,
        hidden_abstained=hidden and not slots,
        visible_abstained=shown and not slots,
        exact=bool(exact),
        near=any(d <= SLACK for d in errors.values()),
        relevant=bool(good),
        joint=joint,
        described=caption,
        supported=supported,
        unsupported=caption and not supported,
        useful=supported and joint,
    )
    return dict(slots=list(slots), detail=probe.detail, hits=[k for k, v in flags.items() if v])


def compare(name: str, rows: tuple[Scores, ...], prior: Row, grades: Row, picks: Row) -> Row:
    source = sample(name)
    totals: dict[str, Counter[str]] = {}
    cases: list[Row] = []
    for op, s, prev, label, answer in zip(
        operations(name),
        rows,
        prior["recordings"][name]["cases"],
        grades["recordings"][name],
        picks["records"][name],
        strict=True,
    ):
        event = op.event
        line = source.lines[event.line]
        j: int | None = prev["reference"]
        ref = source.refs[j] if j is not None else None
        if (
            s.times != op.window.times
            or s.word != event.word
            or s.word != prev["word"]
            or s.word != answer["word"]
            or answer["trace"]["status"] != "ok"
        ):
            raise ValueError("changed selection or missing answer")
        probes = rank(
            s,
            event.at_ms + event.end_ms,
            line.start_ms + line.end_ms,
            Pick.model_validate(answer["answer"]),
        )
        results: Row = {}
        for arm, p in probes.items():
            entry = assess(p, ref, s, label.split(), grades["symbols"])
            if arm in ("speech", *CONTROLS):
                expected = prev["scores"][arm]
                if expected.get("at") != (s.times[p.slots[0]] if p.slots else None) or set(
                    k for k, v in expected.items() if k not in ("at", "distance") and v
                ) != set(entry["hits"]):
                    raise ValueError("changed original case results")
            tally = totals.setdefault(arm, Counter())
            tally.update(entry["hits"])
            tally.update(
                views=len(p.slots),
                invalid_references=sum(s.times[i] not in op.window.times for i in p.slots),
            )
            results[arm] = entry
        cases.append(dict(word=s.word, reference=j, arms=results))
    return dict(counts=totals, cases=cases)


def decision(arm: str, sources: Row, totals: dict[str, Counter[str]]) -> Row:
    pair, caption = arm in PAIRS, arm in CAPTIONS
    bases = PAIRS[:-1] if pair else (("model",) if caption else CONTROLS)
    measures = ("joint", "near") if pair else (("useful",) if caption else ("joint",))
    changes: Row = {}
    for ref in bases:
        changes[ref] = {}
        for metric in measures:
            gained: list[list[str | int]] = []
            lost: list[list[str | int]] = []
            for name, data in sources.items():
                for case in data["cases"]:
                    after = metric in case["arms"][arm]["hits"]
                    before = metric in case["arms"][ref]["hits"]
                    if before != after:
                        (gained if after else lost).append([name, case["word"]])
            changes[ref][metric] = dict(gained=gained, lost=lost)
    a = totals[arm]
    model = totals["model"]
    checks = dict(
        valid=a["proposed"] == 43 and a["invalid_references"] == 0,
        preserves=all(not d["lost"] for b in changes.values() for d in b.values()),
    )
    if caption:
        checks.update(
            support=a["described"] > 0 and 100 * a["supported"] >= 98 * a["described"],
            yield_floor=a["useful"] >= 10,
        )
    else:
        checks.update(improves=all(a["joint"] > totals[b]["joint"] for b in bases))
        if pair:
            checks.update(budget=a["views"] == 86)
        else:
            checks.update(
                near=a["near"] >= model["near"],
                hidden=a["hidden_selected"] <= model["hidden_selected"],
                extra=a["extra_selected"] <= model["extra_selected"],
            )
    return dict(accepted=all(checks.values()), checks=checks, changes=changes)


def score() -> None:
    for path, expected in LOCKED.items():
        check(path, expected)
    validate()
    if EXPORT.is_symlink() or EXPORT.stat().st_size > 200000 or PIN.is_symlink():
        raise ValueError("invalid observations")
    read(EXPORT)  # Reject ambiguous keys before parsing typed tuples.
    export = Export.model_validate_json(EXPORT.read_bytes())
    if export.lock != digest(PIN) or tuple(export.recordings) != DEV:
        raise ValueError("wrong study inventory")
    code = read(PIN)["code"]
    if set(code) != {"dual_assets", "dual_encoder", "dual_trial", "dual_score"}:
        raise ValueError("unreviewed measurement code")
    for mod, sha in code.items():
        check(Path(__file__).with_name(mod + ".py"), sha)
    prior, grades, picks = read(OUTPUT), read(LABELS), read(RESULT)
    sources: Row = {}
    totals: dict[str, Counter[str]] = {}
    for name, rows in export.recordings.items():
        sources[name] = data = compare(name, rows, prior, grades, picks)
        for k, n in data["counts"].items():
            totals.setdefault(k, Counter()).update(n)
    choices = {k: decision(k, sources, totals) for k in (*SINGLES, PAIRS[-1], *CAPTIONS)}
    print("arm | exact near relevant joint | selected hidden | supported described useful | accept")
    for arm, t in totals.items():
        print(
            arm,
            *(
                t[k]
                for k in (
                    "exact",
                    "near",
                    "relevant",
                    "joint",
                    "selected",
                    "hidden_selected",
                    "supported",
                    "described",
                    "useful",
                )
            ),
            choices[arm]["accepted"] if arm in choices else "control",
        )
    write(
        TOTAL,
        dict(
            origin="provisional-ai",
            input=digest(EXPORT),
            lock=export.lock,
            totals=totals,
            decisions=choices,
            recordings=sources,
        ),
    )


if __name__ == "__main__":
    score()
