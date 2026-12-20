"""Compare direct statements and secondary replay links without conflating them."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from scripts.library import development
from scripts.product.lookup import ROOT, measure
from scripts.rc2.media import once

from andaaz.inputs import digest
from andaaz.library import Shelf


def score() -> dict[str, Any]:
    harness = Path("tests/binding-probes.mjs")
    protocol = ROOT / "bindings-protocol.md"
    if (
        digest(harness) != "ea592eb938147e3f05cc8633f5d41329cddf7b1eda37e590183d430d69d01bec"
        or digest(protocol) != "975b9f251a3a77016b5fdbe22823584d22aa34bf724623eafcf7c692d44b81f5"
    ):
        raise ValueError("changed probes")
    lookup = measure()
    earlier = json.loads((ROOT / "lookup-boundary.json").read_bytes())
    if any(lookup[k] != earlier[k] for k in ("speech", "probes", "answers")):
        raise ValueError("changed speech or authorized lookup outcomes")
    shelf = Shelf(chapters=tuple(b.chapter for b in development()))
    raw = subprocess.check_output(
        ["node", str(harness)], input=shelf.model_dump_json().encode(), timeout=25
    )
    result: dict[str, Any] = json.loads(raw)
    result["hashes"] = {
        p.name: digest(p)
        for p in (
            harness,
            protocol,
            Path("tests/binding-cases.json"),
            ROOT / "lookup-boundary.json",
            *sorted(Path("frontend/src/books").glob("*.ts")),
        )
    }
    result["lookup"] = lookup["perRecording"]
    result["speech"] = lookup["speech"]
    return result


def main() -> None:
    record = score()
    rows = record["all"]
    failures = [k for k, r in rows.items() if not r["correct"]]
    wrong = [k for k in failures if rows[k]["actual"] != "unknown"]
    references = sum(row["valid"] for row in rows.values())
    total = sum(row["total"] for row in rows.values())
    roles = sum(len(row["invalidRole"]) for row in rows.values())
    by_book: dict[str, list[int]] = {}
    for outcome in record["related"]:
        group = by_book.setdefault(outcome["name"], [0, 0])
        group[0] += outcome["correct"]
        group[1] += len(outcome["expected"])
    print("Software probes only", len(rows), record["totals"])
    print("Failed", failures, "incorrect affirmative", wrong)
    print("Bound references", references, "/", total, "role errors", roles, "/", 2 * len(rows))
    print("Secondary recording references", by_book, "original lookup outcomes preserved")
    print("Software probe profiling", record["profile"])
    previous = ROOT / "bindings-control.json"
    if sys.argv[1:] == ["control"]:
        once(previous, json.dumps(record, indent=1) + "\n")
        return
    if digest(previous) != "7c2344e38dac6f7c8c000afd95b49a86cc44a9a4d93993327d7e3b655556218d":
        raise ValueError("changed prior measurement")
    base = json.loads(previous.read_bytes())
    if (
        base["all"].keys() != rows.keys()
        or base["speech"] != record["speech"]
        or base["lookup"] != record["lookup"]
        or any(
            group not in base["totals"]
            or counts["n"] != base["totals"][group]["n"]
            or (
                group.startswith("compound-")
                and counts["correct"] <= base["totals"][group]["correct"]
            )
            for group, counts in record["totals"].items()
        )
        or failures
        or roles
        or references != total
        or record["profile"]["p95Ms"] > 500
        or any(
            r["expected"] != r["actual"] or r["correct"] != len(r["actual"])
            for r in record["related"]
        )
    ):
        raise SystemExit("No promotion")
    if sys.argv[1:] == ["freeze"]:
        once(ROOT / "bindings-result.json", json.dumps(record, indent=1) + "\n")


if __name__ == "__main__":
    main()
