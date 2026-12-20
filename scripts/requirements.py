"""Check the independently enumerated source inventory, evidence and task graph."""

import json
from collections import Counter
from graphlib import TopologicalSorter
from hashlib import sha256
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

GROUPS = dict(
    MED=7,
    ASR=6,
    CUE=6,
    FRM=5,
    ALN=6,
    VAL=3,
    ASM=5,
    CLD=7,
    UI=10,
    EVL=5,
    PUB=3,
    SEC=5,
    CLAIM=1,
    TEMP=1,
    QA=1,
)
REQUIRED = (
    {f"R-{group}-{number:02}" for group, total in GROUPS.items() for number in range(1, total + 1)}
    | {
        f"{group}{number:02}"
        for group, total in dict(I=10, TM=34, D=39, AC=8, V=15).items()
        for number in range(1, total + 1)
    }
    | set(
        [
            "U-RECOVERY",
            "U-DELETE",
            "U-WORDS",
            "U-PAGING",
            "U-COMPARE",
            "U-ARCHIVE",
            "U-COLLECTION",
            "U-GRAPH",
            "U-DIFFERENCE",
            "U-OFFLINE",
            "U-BACKUP",
            "U-MULTI",
            "U-TRANSLATE",
            "U-RETRIEVE",
            "U-AUDIO",
            "U-UNCERTAIN",
            "U-STATE",
            "U-OWNER",
            "U-TEST",
            "U-CI",
            "U-CLOUD",
            "U-BLIND",
            "U-UX",
            "U-DEMO",
            "U-SUBMIT",
            "U-COST",
            "U-RESEARCH",
            "U-PRODUCT",
            "M-PRECISION",
            "M-RECALL",
            "M-F1",
            "M-CANDIDATE",
            "M-VISUAL",
            "M-ANSWERABLE",
            "M-TIME",
            "M-DESCRIBE",
            "M-QUANTITY",
            "M-UNKNOWN",
            "M-ABSTAIN",
            "M-CITE",
            "M-NUMBER",
            "M-QA",
            "M-QA-CITE",
            "M-REJECT",
            "M-RANK",
            "M-EN",
            "M-TA",
            "M-MIX",
            "M-HI",
            "M-TRANSLATE",
            "M-AUDIO",
            "M-GATES",
            "M-BRANCH",
            "M-DEFECTS",
            "M-AA",
            "M-RECOVER",
            "M-REPEAT",
            "M-COMPLETION",
            "M-SUS",
            "M-LATENCY",
            "M-COST",
            "M-SPEC",
            "M-FEATURE",
            "N-SPEED",
            "N-A11Y",
            "N-COST",
            "N-CLEAN",
            "N-DEMO",
            "N-AGENT",
            "N-CLAIM",
            "N-INTAKE",
            "N-RESOURCE",
            "SC-ALIGNMENT-RESULT",
            "SC-AMOUNT",
            "SC-BASELINE-TEXT",
            "SC-CANDIDATES",
            "SC-CONSENT",
            "SC-CORRECTION",
            "SC-CUE-CANDIDATE",
            "SC-CUE-CARD",
            "SC-CUE-PROPOSAL",
            "SC-EVAL-SUMMARY",
            "SC-JOB",
            "SC-LABELS",
            "SC-MANIFEST",
            "SC-PUBLIC-INDEX",
            "SC-PUBLIC-RECIPE",
            "SC-RESULT",
            "SC-REVIEW-REQUEST",
            "SC-TRACE",
            "SC-TRANSCRIPT",
            "SC-TRANSLATION-RESULT",
        ]
    )
)


class Requirement(BaseModel):
    model_config = ConfigDict(
        extra="forbid", strict=True, str_strip_whitespace=True, str_min_length=1, frozen=True
    )
    id: str
    source: str
    description: str
    status: Literal[
        "NOT_STARTED",
        "PARTIAL",
        "IMPLEMENTED_UNVERIFIED",
        "VERIFIED_PASS",
        "VERIFIED_FAIL",
        "BLOCKED",
        "STALE",
        "NOT_APPLICABLE",
    ]
    implementation: list[str]
    tests: list[str]
    evidence: list[str]
    tasks: list[str]
    route: Literal["local", "Strands", "release", "cloud", "all"]
    depends_on: list[str]
    metric: str | None
    target: str
    gap: str
    priority: Literal["P0", "P1", "P2"]
    blocker: str | None
    next_action: str


class Link(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    level: Literal["decision", "scenario", "unit", "integration", "e2e", "CI", "manual"]
    accepted_by: str | None = None
    cited_by: list[str]
    associated_with: list[str]
    constraints: list[str]


class HistoricalContext(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_min_length=1)
    edition: str
    dependencies: dict[str, list[str]]
    conditions: dict[str, str]
    items: dict[str, Link]


# SHA-256 of the ordered source cells transcribed from the owner-supplied edition.
# Excludes implementation, route, verification result and current dependencies.
SOURCE_CELLS = "d322bf9fa76faccb8616270ca1362452ca775eca6139b8acab1de0bdfc328797"
HISTORICAL_GRAPH = "dcaf982ae4f00e88fdaee1d997bce5d5d60f9861a039130dee73919b65efdfe3"


def check_source(rows: dict[str, Requirement], data: object) -> dict[str, str]:
    context = HistoricalContext.model_validate(data)
    graph = context.dependencies
    TopologicalSorter(graph).prepare()
    if any(dep not in graph for deps in graph.values() for dep in deps) or (
        sha256(json.dumps(graph, sort_keys=True).encode()).hexdigest() != HISTORICAL_GRAPH
    ):
        raise ValueError("historical task dependency drift")
    ids = [f"D{i}" for i in range(26, 40)] + [f"TM{i:02}" for i in range(1, 33)]
    if set(ids) != context.items.keys():
        raise ValueError("missing source definition")
    commands: dict[str, str] = {}
    lines: list[str] = []
    for key in ids:
        row = rows[key]
        link = context.items[key]
        tasks = link.cited_by + link.associated_with
        if (
            not tasks
            or not set(tasks) <= graph.keys()
            or len(tasks) != len(set(tasks))
            or not link.constraints
            or not set(link.constraints) <= context.conditions.keys()
        ):
            raise ValueError(f"{key} unknown historical task or constraint")
        if row.status == "VERIFIED_PASS":
            if not link.accepted_by:
                raise ValueError(f"{key} has no acceptance command")
            commands[key] = link.accepted_by
        cells = [key, row.description]
        if key.startswith("D"):
            source = "09-execution-contract.md"
            if link.level != "decision":
                raise ValueError(f"{key} source definition level")
            cells.append(row.target)
        elif key < "TM24":
            source = "06-evaluation.md"
            cells.extend([row.target, link.level])
        else:
            source = "12-execution-board.md"
            # The board provides one complete Given/When/Then sentence per ID.
            split = "unit, " if key == "TM28" else ", "
            if link.level != "scenario" or row.description.partition(split)[2] != row.target:
                raise ValueError(f"{key} source definition changed")
        if row.source != f"Master docs/{source} {key}":
            raise ValueError(f"{key} source definition location")
        lines.append("\t".join(cells) + "\n")
    if sha256("".join(lines).encode()).hexdigest() != SOURCE_CELLS:
        raise ValueError("source definition changed")
    return commands


def verified_path(root: Path, name: str) -> Path:
    path = root / name
    if (
        Path(name).is_absolute()
        or ".." in path.parts
        or not path.is_file()
        or path.resolve() != path
    ):
        raise ValueError(f"invalid file reference {name}")
    return path


def inventory(root: Path) -> list[Requirement]:
    return [
        Requirement.model_validate_json(line)
        for line in (root / "docs/requirements.jsonl").read_text().splitlines()
    ]


def validate(root: Path, items: list[Requirement]) -> None:
    rows = {row.id: row for row in items}
    if len(items) != len(rows) or rows.keys() != REQUIRED:
        raise ValueError(f"duplicate or missing requirements {sorted(REQUIRED - rows.keys())}")
    accepted_by = check_source(
        rows, json.loads(verified_path(root, "docs/criteria.json").read_bytes())
    )
    tasks = json.loads((root / "docs/tasks.json").read_text())["tasks"]
    states: dict[str, str] = {item["id"]: item["status"] for item in tasks}
    if len(states) != len(tasks) or any(
        dep not in states for t in tasks for dep in t["depends_on"]
    ):
        raise ValueError("invalid task dependencies")
    TopologicalSorter({item["id"]: item["depends_on"] for item in tasks}).prepare()
    TopologicalSorter({row.id: row.depends_on for row in items}).prepare()
    ledger = (root / "docs/execution-ledger.jsonl").read_text().splitlines()
    passed: dict[str, set[str]] = {}
    for entry in map(json.loads, ledger):
        if (
            entry["exit_code"] == 0
            and entry["evidence"] == f"evidence/{entry['output_sha256']}.txt"
        ):
            passed.setdefault(entry["evidence"], set()).add(" ".join(entry["command"]))
    checked: set[str] = set()
    for row in items:
        if (
            row.id not in row.source
            or not set(row.tasks) <= states.keys()
            or not set(row.depends_on) <= rows.keys()
        ):
            raise ValueError(f"{row.id} unknown source, task or requirement")
        if (row.status == "BLOCKED") != bool(row.blocker):
            raise ValueError(f"{row.id} inconsistent blocker")
        if row.status == "VERIFIED_PASS":
            if not all((row.implementation, row.tests, row.evidence, row.tasks, row.metric)):
                raise ValueError(f"{row.id} lacks proof")
            if row.id in accepted_by and not any(
                accepted_by[row.id] in passed.get(name, set()) for name in row.evidence
            ):
                raise ValueError(f"{row.id} lacks acceptance receipt")
            if any(states[t] != "verified" for t in row.tasks) or any(
                rows[d].status != "VERIFIED_PASS" for d in row.depends_on
            ):
                raise ValueError(f"{row.id} unresolved prerequisite")
        for path in row.implementation + row.tests:
            verified_path(root, path)
        for name in row.evidence:
            if name in checked:
                continue
            proof = verified_path(root, name)
            if (
                name not in passed
                or proof.parent != root / "evidence"
                or sha256(proof.read_bytes()).hexdigest() != proof.stem
            ):
                raise ValueError(f"{row.id} unverified receipt")
            checked.add(name)


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    items = inventory(root)
    validate(root, items)
    print(len(items), "mapped entries. D26-39 and TM01-32 source cells and dependencies verified.")
    print(dict(sorted(Counter(row.status for row in items).items())))
