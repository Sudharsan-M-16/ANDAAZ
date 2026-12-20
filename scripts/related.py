"""Owner-only, in-memory multilingual retrieval. Return locations, never an answer."""

import argparse
import getpass
import json
import os
import subprocess
import sys
from collections.abc import Callable
from contextlib import redirect_stdout
from io import StringIO

import numpy as np
from scripts import library
from scripts.product.meaning_assets import encoder

from andaaz.cache import fingerprint
from andaaz.library import Shelf
from andaaz.meaning import BATCH, Encoder, Matrix, Role, check_vectors, ordered, prompt, rank
from andaaz.passages import pieces
from andaaz.privacy import owner_command
from andaaz.subprocesses import bounded
from andaaz.vault import MAX_INDEX

LIMIT = 20


def concepts(shelf: Shelf, text: str, book: int | None) -> list[int]:
    payload = json.dumps(
        dict(shelf=shelf.model_dump(), text=text, book=book),
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode()
    if len(payload) > MAX_INDEX + 8192:
        raise ValueError("oversized query")
    response, _ = bounded(
        ["node", "scripts/related.mjs"],
        input_data=payload,
        output_limit=64,
        timeout=15,
        env={"PATH": os.environ["PATH"], "LANG": "C.UTF-8"},
    )
    ids: list[int] = json.loads(response)
    if type(ids) is not list or len(ids) > 5 or any(type(i) is not int for i in ids):
        raise ValueError("unexpected reply")
    return ids


def locator(shelf: Shelf, ids: list[int]) -> str:
    if not ids or ordered(ids, [], sum(len(c.quotes) for c in shelf.chapters)) != ids:
        raise ValueError("invalid list of locations")
    seal = fingerprint("related-1", [c.speech for c in shelf.chapters], ids)
    return "@" + seal + "." + ".".join(map(str, ids))


class LineIndex:
    """Match against the best short passage while returning whole, distinct source lines."""

    def __init__(
        self, texts: list[str], model: Encoder, verify: Callable[[], None], short: bool
    ) -> None:
        groups = [pieces(s) for s in texts] if short else []
        inputs = list(dict.fromkeys(p for g in groups for p in g)) if short else texts
        role: Role = "query" if short else "passage"
        parts: list[Matrix] = []
        for pos in range(0, len(inputs), BATCH):
            if pos and pos % 128 == 0:
                verify()
            batch = inputs[pos : pos + BATCH]
            vectors = model.encode(batch, role)
            check_vectors(vectors)
            if len(vectors) != len(batch):
                raise ValueError("missing passage")
            parts.append(vectors)
        self.index = np.vstack(parts)
        positions = {s: i for i, s in enumerate(inputs)}
        self.spans = np.array([positions[p] for g in groups for p in g], dtype=np.int64)
        self.starts = np.cumsum([0, *(len(g) for g in groups[:-1])], dtype=np.int64)

    def find(self, query: Matrix) -> list[int]:
        if not self.spans.size:
            return [j for j, _ in rank(self.index, query)]
        check_vectors(query)
        if len(query) != 1:
            raise ValueError("one search required")
        similarity = np.einsum("ij,j->i", self.index, query[0], dtype=np.float64)
        best = np.maximum.reduceat(similarity[self.spans], self.starts)
        return [int(j) for j in np.argsort(-np.rint(best * 1e6), kind="stable")[:5]]


class Navigator:
    def __init__(
        self,
        shelf: Shelf,
        book: int | None,
        verify: Callable[[], None],
        prepare: Callable[[], Encoder] = encoder,
        *,
        short: bool = False,
    ) -> None:
        if book is not None and (type(book) is not int or not 0 <= book < len(shelf.chapters)):
            raise ValueError("invalid search scope")
        self.shelf = shelf
        self.book = book
        self.verify = verify
        self.calls = 0
        self.rows = [(i, q.line.text) for i, c in enumerate(shelf.chapters) for q in c.quotes]
        self.scope = [n for n, (i, _) in enumerate(self.rows) if book is None or i == book]
        verify()
        self.model = prepare()
        inputs = [self.rows[j][1] for j in self.scope]
        self.index = LineIndex(inputs, self.model, verify, short)
        verify()

    def find(self, text: str) -> list[int]:
        if self.calls >= LIMIT or len(text.encode("utf-16-le")) > 256:
            raise ValueError("search limit")
        prompt("query", text)
        self.verify()
        self.calls += 1
        exact = concepts(self.shelf, text, self.book)
        if not set(exact).issubset(self.scope):
            raise ValueError("unrelated search scope")
        self.verify()
        ranked = self.index.find(self.model.encode([text], "query"))
        result = ordered(exact, [self.scope[j] for j in ranked], len(self.rows))
        self.verify()
        return result


def read_query() -> str:
    if sys.stdin.isatty():
        return getpass.getpass("Words to explore (hidden, Enter to finish): ")
    return sys.stdin.readline(512).rstrip("\r\n")


def session(mode: str, short: bool) -> None:
    with redirect_stdout(StringIO()):
        doc = library.Collection.read() if mode == "collection" else None
        books = tuple(library.selected(mode))
        shelf = library.catalog(books)
        if doc:
            doc.confirm()

    def verify() -> None:
        with redirect_stdout(StringIO()):
            library.guard(mode, books, doc)

    verify()
    path = library.create(mode)
    verify()
    print("Open locally", path, flush=True)
    print("Use the order on the recording shelf. 0 searches all recordings.")
    where = input(f"Recording number (0 to {len(books)}): ").strip()
    if where not in [str(i) for i in range(len(books) + 1)]:
        raise ValueError("invalid recording number")
    print(
        "Experimental. A nearest line can be unrelated. Paste each @ code into Search across recordings."
    )
    print("Treat codes as private. Only source locations and an integrity checksum are included.")
    search: Navigator | None = None
    for _ in range(LIMIT):
        text = read_query()
        if not text:
            return
        if search is None:
            search = Navigator(shelf, int(where) - 1 if where != "0" else None, verify, short=short)
        print(locator(shelf, search.find(text)), flush=True)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["development", "current", "collection", "reviewed"])
    parser.add_argument("--passages", action="store_true", help="match shorter parts of each line")
    args = parser.parse_args()
    try:
        session(args.mode, args.passages)
    except (ValueError, RuntimeError, EOFError, OSError, subprocess.SubprocessError):
        print(
            "Search stopped. Check permissions, the local encoder, the recording number and the 128-character limit.",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    os.umask(0o077)
    raise SystemExit(owner_command(main))
