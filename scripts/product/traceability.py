"""Summarize the original twelve groups and the inverse task graph offline."""

import argparse
import json
import posixpath
import re
from collections import Counter
from graphlib import TopologicalSorter
from hashlib import sha256
from pathlib import Path

from scripts.requirements import GROUPS, Requirement, inventory, validate, verified_path
from scripts.submission import Registry

ORIGINAL = ("MED", "ASR", "CUE", "FRM", "ALN", "VAL", "ASM", "CLD", "UI", "EVL", "PUB", "SEC")
RECEIPT = re.compile(r"evidence/[a-f0-9]{64}\.txt")


def linked(row: Requirement) -> bool:
    return bool(row.tasks and row.implementation and row.tests and row.evidence)


def coverage(rows: list[Requirement], *, strict: bool = False) -> dict[str, list[Requirement]]:
    groups: dict[str, list[Requirement]] = {}
    for group in ORIGINAL:
        selected = [r for r in rows if r.id.startswith(f"R-{group}-")]
        expected = {f"R-{group}-{k:02}" for k in range(1, GROUPS[group] + 1)}
        if len(selected) != len(expected) or {r.id for r in selected} != expected:
            raise ValueError("incomplete original group")
        for row in selected:
            if row.source != "Master docs/02 " + row.id:
                raise ValueError("changed original source")
            if (
                strict
                and row.status in {"PARTIAL", "VERIFIED_PASS", "VERIFIED_FAIL"}
                and not linked(row)
            ):
                raise ValueError("original requirement missing links")
        groups[group] = selected
    return groups


def route(graph: dict[str, list[str]], direct: set[str], *, strict: bool = False) -> set[str]:
    if not direct <= graph.keys() or any(not set(v) <= graph.keys() for v in graph.values()):
        raise ValueError("unknown task")
    reachable = direct.copy()
    for name in reversed(tuple(TopologicalSorter(graph).static_order())):
        if name in reachable:
            reachable.update(graph[name])
    if strict and reachable != graph.keys():
        raise ValueError("unmapped tasks")
    return reachable


def task_receipt(root: Path, evidence: str, ledger: dict[str, bool]) -> str | None:
    """Check direct references and allow one hop through a cited Markdown report."""
    reports: list[Path] = []

    def passed(name: str) -> bool:
        if not RECEIPT.fullmatch(name) or name not in ledger:
            raise ValueError("unregistered receipt")
        path = verified_path(root, name)
        if sha256(path.read_bytes()).hexdigest() != path.stem:
            raise ValueError("changed task evidence")
        return ledger[name]

    direct = False
    for name in evidence.split(", "):
        # The original viewer and processing tasks name disposable directories.
        # Never inspect them or count a directory as proof.
        if name == "frontend/public/lesson/ (local)" or re.fullmatch(
            r"data/processed/[a-f0-9]{64}/", name
        ):
            continue
        if name in ("data/sources/", "frontend/e2e/", "evals/results/"):
            folder = root / name
            if folder.resolve() != folder or not folder.is_dir():
                raise ValueError("invalid inventory directory")
            continue
        if name.startswith("evidence/"):
            direct = passed(name) or direct
        else:
            file = verified_path(root, name)
            if name.startswith("docs/") and name.endswith(".md"):
                reports.append(file)
    if direct:
        return "direct"
    linked = False
    for file in reports:
        for target in re.findall(r"\]\(([^\s)]+)\)", file.read_text()):
            relative = posixpath.normpath(str(file.parent.relative_to(root) / target))
            if RECEIPT.fullmatch(relative):
                if (
                    not (file.parent / target).is_file()
                    or (file.parent / target).resolve() != root / relative
                ):
                    raise ValueError("broken report link")
                linked = passed(relative) or linked
    return "report" if linked else None


def summary(rows: list[Requirement], *, strict: bool) -> list[str]:
    groups = coverage(rows, strict=strict)
    original = [x for g in groups.values() for x in g]
    eligible = [r for r in original if r.status not in ("BLOCKED", "NOT_APPLICABLE")]
    lines = [
        f"Original groups {len(groups)}/12 · original requirements {len(original)}",
        f"Applicable original rows with no external block · linked {sum(map(linked, eligible))}/{len(eligible)}",
    ]
    for group, items in groups.items():
        counts = Counter(x.status for x in items)
        lines.append(
            f"{group} · rows {len(items)} · linked {sum(map(linked, items))}"
            f" · verified {counts['VERIFIED_PASS']} · blocked {counts['BLOCKED']}"
            f" · inapplicable {counts['NOT_APPLICABLE']}"
        )
    for group, items in (
        ("Original", original),
        ("All R rows", [r for r in rows if r.id.startswith("R-")]),
        ("Ultimate features", [r for r in rows if r.id.startswith("U-")]),
    ):
        counts = Counter(x.status for x in items)
        lines.append(
            f"{group} · verified {counts['VERIFIED_PASS']}/{len(items)}"
            f" · partial {counts['PARTIAL']} · failed {counts['VERIFIED_FAIL']}"
            f" · blocked {counts['BLOCKED']} · inapplicable {counts['NOT_APPLICABLE']}"
        )
    return lines


def audit(root: Path, *, strict: bool = False) -> str:
    rows = inventory(root)
    validate(root, rows)
    lines = summary(rows, strict=strict)
    ledger: dict[str, bool] = {}
    for raw in verified_path(root, "docs/execution-ledger.jsonl").read_text().splitlines():
        item = json.loads(raw)
        if item["evidence"] != f"evidence/{item['output_sha256']}.txt":
            raise ValueError("broken ledger reference")
        name = item["evidence"]
        ledger[name] = ledger.get(name, False) or item["exit_code"] == 0
    registry: Registry = json.loads(verified_path(root, "docs/tasks.json").read_bytes())
    tasks = registry["tasks"]
    graph = {x["id"]: x["depends_on"] for x in tasks}
    if registry["next_task"] not in graph or any(
        not re.fullmatch("[a-z0-9-]{1,80}", key) for key in graph
    ):
        raise ValueError("invalid checkpoint")
    direct = {key for row in rows for key in row.tasks}
    mapped = route(graph, direct, strict=strict)
    verified = {x["id"] for x in tasks if x["status"] == "verified"}
    indirect = 0
    for t in tasks:
        evidence = t.get("evidence")
        proof = task_receipt(root, evidence, ledger) if evidence else None
        if t["id"] in verified:
            if (
                not proof
                or not t["acceptance"]
                or not t.get("result")
                or not set(t["depends_on"]) <= verified
            ):
                raise ValueError("unproven task")
            indirect += int(proof == "report")
    lines.extend(
        (
            f"Tasks {len(tasks)} · direct {len(direct)} · dependency only {len(mapped - direct)} · unmapped {len(graph.keys() - mapped)}",
            f"Verified tasks {len(verified)} · direct success {len(verified) - indirect} · report only {indirect} · unmapped verified {len(verified - mapped)}",
            f"Pending tasks {len(graph) - len(verified)} · open dependencies {sum(not set(v) <= verified for v in graph.values())}",
            "Unmapped IDs " + (", ".join(sorted(graph.keys() - mapped)) or "none"),
        )
    )
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--strict", action="store_true", help="also fail on any task outside the requirements graph"
    )
    try:
        print(audit(Path(__file__).resolve().parents[2], strict=parser.parse_args().strict))
    except (ValueError, KeyError, TypeError, OSError):
        raise SystemExit(
            "Traceability check failed. Inspect the local registry and receipts."
        ) from None
