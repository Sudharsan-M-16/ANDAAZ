"""Score source-only navigation using the actual browser recognizer, without modifying ASR."""

import json
import subprocess
from collections import Counter
from pathlib import Path
from typing import Any

from pydantic import Field, TypeAdapter
from scripts.rc2.media import DEV, once, references
from scripts.rc2.profile import recording

from andaaz.contracts import Record, Spoken, Utterance
from andaaz.evidence import amounts
from andaaz.inputs import digest
from andaaz.proof import sha
from andaaz.scoring import SLACK, Annotation

from .speech import NUMBERS, PUBLIC, speech

SOURCE = Path("frontend/src/phrases.ts")
Row = dict[str, Any]
# Fixed code and JSON input over stdin. No transcript is ever evaluated or logged.
NODE = """import { readFileSync } from 'node:fs';
import { mentions } from './frontend/src/phrases.ts';
process.stdout.write(JSON.stringify(mentions(JSON.parse(readFileSync(0,'utf8')))));"""


class Pointer(Record):
    line: int = Field(ge=0)
    start: int = Field(ge=0, alias="from")
    end: int = Field(gt=0, alias="to")
    context: bool

    def surface(self, lines: tuple[Utterance, ...]) -> str:
        data = lines[self.line].text.encode("utf-16-le")
        if not self.start < self.end <= len(data) // 2:
            raise ValueError("unsupported offset")
        return data[self.start * 2 : self.end * 2].decode("utf-16-le")


def lookup(lines: tuple[Utterance, ...]) -> list[Pointer]:
    result = subprocess.run(
        ["node", "--experimental-strip-types", "--input-type=module", "-e", NODE],
        input=json.dumps([line.text for line in lines]).encode(),
        capture_output=True,
        check=True,
        timeout=10,
    )
    items = TypeAdapter(list[Pointer]).validate_json(result.stdout)
    prior = (-1, 0)
    for item in items:
        if (
            item.line >= len(lines)
            or (item.line, item.start) < prior
            or not item.surface(lines).strip()
        ):
            raise ValueError("unbound mention")
        prior = item.line, item.end
    return items


def control(lines: tuple[Utterance, ...]) -> list[Pointer]:
    found: list[Pointer] = []
    for i, line in enumerate(lines):
        position = 0
        for candidate in amounts(line.text):
            if isinstance(candidate, Spoken):
                j = line.text.index(candidate.quote, position)
                position = j + len(candidate.quote)
                found.append(
                    Pointer.model_validate(
                        {
                            "line": i,
                            "from": len(line.text[:j].encode("utf-16-le")) // 2,
                            "to": len(line.text[:position].encode("utf-16-le")) // 2,
                            "context": False,
                        }
                    )
                )
    return found


def normalized(phrase: str, digits: bool) -> str:
    words = phrase.casefold().split()
    return " ".join(NUMBERS.get(t, t) if digits else t for t in words)


def grade(
    lines: tuple[Utterance, ...],
    refs: tuple[Annotation, ...],
    items: list[Pointer],
    *,
    digits: bool,
) -> Row:
    labels = {
        (i, j): normalized(m, digits) for i, r in enumerate(refs) for j, m in enumerate(r.measures)
    }
    matches: list[Row] = []
    for p in items:
        line = lines[p.line]
        term = p.surface(lines)
        options = [
            key
            for key, t in labels.items()
            if normalized(term, digits) == t
            and (
                (line.start_ms < refs[key[0]].end and line.end_ms > refs[key[0]].start)
                or abs(line.start_ms - refs[key[0]].start) <= SLACK
            )
        ]
        selected = None
        if options:
            selected = min(options, key=lambda k: (abs(line.start_ms - refs[k[0]].start), k))
            labels.pop(selected)
        matches.append(
            dict(**p.model_dump(by_alias=True), phrase_sha256=sha(term), reference=selected)
        )
    right = sum(m["reference"] is not None for m in matches)
    return dict(
        hits=matches,
        missed=sorted(labels),
        counts=dict(
            operations=len(refs),
            lines=len(lines),
            reference_measures=right + len(labels),
            hits=len(items),
            correct=right,
            extra=len(items) - right,
            missing=len(labels),
            context_only=sum(i.context for i in items),
        ),
    )


def main() -> None:
    experiments: list[Row] = []
    for method in (control, lookup):
        rows: list[Row] = []
        counters = {k: Counter[str]() for k in ("literal", "digits")}
        for name in DEV:
            refs = references(name).rows
            raw = recording(name)
            lines = speech(raw, refs)[2]
            found = method(lines)
            row: Row = dict(clip=name, input=raw.source_sha256, audio=raw.provenance.audio_sha256)
            for name_of_metric in counters:
                result = grade(lines, refs, found, digits=name_of_metric == "digits")
                row[name_of_metric] = result
                counters[name_of_metric].update(result["counts"])
            print(
                method.__name__,
                name,
                "hits",
                len(found),
                "literal",
                row["literal"]["counts"]["correct"],
                "digit-equivalent",
                row["digits"]["counts"]["correct"],
            )
            rows.append(row)
        totals = {k: dict(score) for k, score in counters.items()}
        print(method.__name__, totals)
        experiments.append(dict(method=method.__name__, rows=rows, totals=totals))
    once(
        PUBLIC / "measures.json",
        json.dumps(
            dict(
                lookup_sha256=digest(SOURCE),
                control_sha256=digest(Path("src/andaaz/evidence.py")),
                trials=experiments,
            ),
            indent=2,
        )
        + "\n",
    )


if __name__ == "__main__":
    main()
