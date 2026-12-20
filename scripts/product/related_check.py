"""Run the interactive command on the three development clips and open its actual codes."""

import json
import re
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

import numpy as np
from scripts import library, related
from scripts.product import passages
from scripts.product.meaning_inputs import DOCS, Inputs, Row, locked

from andaaz.inputs import digest
from andaaz.meaning import Encoder, Matrix, Role, ordered
from andaaz.passages import pieces
from andaaz.session import checked_file


def passage_rows(data: Inputs) -> list[Row]:
    for path, sha in [
        (
            Path(passages.__file__),
            "fc7f1dfaa501e8e2886ad95f232320f520d9a603f0031f2957c47891469bc2cd",
        ),
        (passages.FROZEN, "fb1ca78b6c37c2f0ad054564e50c74eedfa9183dcc8a67e323a2725fa5905405"),
        (passages.OUTPUT, "a0e0bc80383e5f448d99c5a3b20dfe9a7a7a482da7eec7af91269725e3b06c48"),
    ]:
        if digest(path) != sha:
            raise ValueError("changed passage study")
    study = json.loads(checked_file(passages.OUTPUT))
    if study["eligible"] != "short":
        raise ValueError("ineligible related lines")
    rows: list[Row] = study["cases"]
    texts = [q.line.text for c in data.shelf.chapters for q in c.quotes]
    sources = [i for i, c in enumerate(data.shelf.chapters) for _ in c.quotes]
    _, vectors, _, _ = passages.previous(data, texts)
    spans = [pieces(t) for t in texts]
    groups, info = passages.build(spans, None)
    if study["index"] != info:
        raise ValueError("changed index")
    cache = {t: v for s, g in zip(spans, groups, strict=True) for t, v in zip(s, g, strict=True)}

    class Recorded(Encoder):
        def __init__(self) -> None:
            pass

        def encode(self, texts: Sequence[str], role: Role) -> Matrix:
            if role != "query":
                raise ValueError("wrong search role")
            return np.vstack([cache[t] for t in texts])

    queries = {q.key: vectors["query", q.text] for q in data.queries}
    seen = 0
    for book in [None, *range(len(data.shelf.chapters))]:
        ids = [i for i, j in enumerate(sources) if book is None or j == book]
        index = related.LineIndex([texts[i] for i in ids], Recorded(), lambda: None, True)
        for r in rows:
            if (r["book"] if r["scope"] == "single" else None) != book:
                continue
            ranking = index.find(queries[r["key"]])
            actual = ordered(r["concept"], [ids[i] for i in ranking], len(texts))
            if actual != r["short"]:
                raise ValueError("different product ranking")
            seen += 1
    if seen != 196:
        raise ValueError("missing product ranking")
    print("196/196 short-passage lists reproduced using the product index and cached vectors")
    return [r | {"fill": r["short"]} for r in rows]


def main() -> None:
    short = sys.argv[1:2] == ["passages"]
    modes = sys.argv[2:] if short else sys.argv[1:]
    if modes not in ([], ["replay"]):
        raise ValueError("choose fresh CLI or cached replay")
    data = passages.inputs() if short else locked()
    result = DOCS / "meaning-results.json"
    if digest(result) != "fe4dd6fa2482d04d622661bd9958f3ffe18ed8b3d7343599440cb2637d23d609":
        raise ValueError("different frozen retrieval result")
    rows = passage_rows(data) if short else json.loads(checked_file(result))["kitchen"]
    ids = ("L1", "Q5-hi", "Q14-ta-en", "Q3-en", "A8")
    queries = [next(q.text for q in data.queries if q.key == key) for key in ids]
    if modes:
        path = library.create("development")
        codes = [
            related.locator(
                data.shelf,
                next(r["fill"] for r in rows if r["scope"] == "archive" and r["key"] == k),
            )
            for k in ids
        ]
    else:
        path, codes = invoke(queries, short)
    if path.parent != library.DEV_DIR or path.name != "library-" + digest(path) + ".html":
        raise ValueError("different reader")
    check(path, data.shelf, ids, rows, codes)


def invoke(queries: list[str], short: bool) -> tuple[Path, list[str]]:
    process = subprocess.run(
        [
            "make",
            "--no-print-directory",
            "passages-development" if short else "related-development",
        ],
        input="\n".join(["0", *queries, "", ""]),
        text=True,
        capture_output=True,
        timeout=150,
    )
    if process.returncode:
        raise ValueError("related development command failed " + str(process.returncode))
    stream = process.stdout + process.stderr
    codes = [s for s in stream.splitlines() if s.startswith("@")]
    found = re.search(
        r"^Open locally (artifacts/ultimate/books/library-[a-f0-9]{64}\.html)$", stream, re.M
    )
    if not found or len(codes) != len(queries) or any(t in stream for t in queries):
        raise ValueError("incomplete or leaking search handoff")
    path = Path(found.group(1))
    return path, codes


def check(
    path: Path, shelf: library.Shelf, ids: tuple[str, ...], rows: list[Row], codes: list[str]
) -> None:
    checks: list[dict[str, object]] = []
    for code, key in zip(codes, ids, strict=True):
        row = next(r for r in rows if r["scope"] == "archive" and r["key"] == key)
        if code != related.locator(shelf, row["fill"]) or code.encode() in path.read_bytes():
            raise ValueError("unexpected link order or stored search")
        checks.append(dict(code=code, expected=row["fill"]))
    print(
        "5 cached query lists and no stored codes"
        if sys.argv[-1] == "replay"
        else "5 real CLI queries · identical to 5 frozen result lists · no query echoes or stored codes",
        flush=True,
    )
    subprocess.run(
        ["node", "scripts/related-check.mjs", str(path)],
        input=json.dumps(checks).encode(),
        check=True,
        timeout=115,
    )


if __name__ == "__main__":
    main()
