"""Opt-in reader benchmark. Fixed words, cases and recording order. No held-out inputs."""

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from scripts.library import development
from scripts.rc2.media import DEV, once

from andaaz.inputs import digest
from andaaz.library import Shelf

ROOT = Path("docs/evaluation/product")
LOCK = {
    "lookup-revision.md": "7a1431b9d7f44f205199b1f69279984193e919c8f693c7869d7fdbf2cd6d6a06",
    "lookup-scores.json": "3c429059612ca6891eb911d9244f25041a8ad5e5d63282b316f403ae4b97637c",
    "lookup-protocol.md": "2b6e8afc594e71fe127d66a841809ee36cc5aca0db109ca92a3e9190bf7316e6",
    "lookup-cases.json": "23825f9a6d64762b88285b2cc1b07f32833bb988e0448a18881f03504f08fe51",
}
MODULES = ("catalog", "retrieval", "topics")


def measure() -> dict[str, Any]:
    if any(digest(ROOT / name) != value for name, value in LOCK.items()):
        raise ValueError("lookup method or labels changed")
    document = Shelf(chapters=tuple(b.chapter for b in development()))
    trials = json.loads((ROOT / "lookup-cases.json").read_bytes())
    payload = dict(records=document.model_dump(), trials=trials, names=DEV)
    raw = subprocess.check_output(
        ["node", "scripts/product/lookup.mjs"], input=json.dumps(payload).encode(), timeout=20
    )
    result: dict[str, Any] = json.loads(raw)
    if (len(result["probes"]), len(result["answers"])) != (32, 28):
        raise ValueError("incomplete lookup study")
    result["origin"] = trials["origin"]
    result["speech"] = [ch.speech for ch in document.chapters]
    result["inputs"] = LOCK | {m: digest(Path(f"frontend/src/books/{m}.ts")) for m in MODULES}
    result["inputs"]["scorer"] = digest(Path("scripts/product/lookup.mjs"))
    return result


def main() -> None:
    result = measure()
    totals = result["totals"]
    print("Totals", totals)
    for name, row in result["perRecording"].items():
        print(name, row["concept"], "answers", row["correct"], "/", row["tasks"])
    print("Failed answer IDs", [i for i, r in enumerate(result["answers"]) if not r["correct"]])
    print("Missed probe IDs", [i for i, r in enumerate(result["probes"]) if r["concept"]["missed"]])
    print(result["timings"])
    previous = json.loads((ROOT / "lookup-scores.json").read_bytes())
    lost = [
        i
        for i, (a, b) in enumerate(zip(previous["probes"], result["probes"], strict=True))
        if not set(a["concept"]["hits"]) <= set(b["concept"]["hits"])
    ]
    print("Lost concept hits", lost)
    result["lost_probes"] = lost
    if sys.argv[1:] == ["freeze"]:
        once(ROOT / "lookup-boundary.json", json.dumps(result, ensure_ascii=False, indent=1) + "\n")
    if (
        lost
        or result["answers"] != previous["answers"]
        or result["speech"] != previous["speech"]
        or totals["concept"]["recovered"] <= previous["totals"]["concept"]["recovered"]
        or totals["lost"]
        or totals["concept"]["hits"] <= totals["literal"]["hits"]
        or result["timings"]["p95Ms"] > 500
        or totals["unsupported"]
        or totals["invalid"]
        or not totals["correctMeasures"]
        or not totals["correctLocations"]
    ):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
