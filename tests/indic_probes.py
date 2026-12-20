"""Generate ephemeral software probes, with no licensed recording or ASR involved."""

import json
import re
import subprocess
from pathlib import Path
from typing import Any

from andaaz.cache import fingerprint
from andaaz.contracts import Utterance
from andaaz.inputs import digest
from andaaz.library import Chapter, Language, Origin, assemble
from andaaz.locate import Word

CASES = Path("tests/fixtures/indic.json")
PROTOCOL = Path("docs/evaluation/product/indic-protocol.md")
DOM = Path("tests/indic_probes.mjs")


def chapter(language: Language, text: str) -> Chapter:
    key = fingerprint("ONLY A TEST", text, language)
    origin = Origin(
        title="Test case",
        credit="Unit fixture only",
        source=key,
        proxy=key,
        offset_ms=0,
        length_ms=30000,
        language=language,
        kind="HUMAN",
        engine=None,
        revision=key,
    )
    tokens = re.findall(r"\s*\S+", text)
    words = tuple(
        Word(text=w, start_ms=1000 + i * 300, end_ms=1300 + i * 300) for i, w in enumerate(tokens)
    )
    return assemble(
        origin,
        (Utterance(start_ms=1000, end_ms=words[-1].end_ms, text=text),),
        (words,),
        tuple(range(0, 30000, 125)),
    )


def score() -> dict[str, Any]:
    if (
        digest(CASES) != "ad8a8d9000b3ffe357dba55cfcb0c3bb978529b14a837d3e8570923779f420a4"
        or digest(PROTOCOL) != "7d2ad87e09e0694e9e263b49819184993921d6e96c00bbb4e11025834ef7b752"
    ):
        raise ValueError("changed development matrix")
    data = json.loads(CASES.read_bytes())
    tasks = [
        dict(group=group, n=i, chapter=chapter(k, t).model_dump(), expected=args)
        for group in ("actions", "answers")
        for i, (k, t, *args) in enumerate(data[group], 1)
    ]
    out = subprocess.run(
        ["node", str(DOM)],
        check=True,
        timeout=15,
        capture_output=True,
        input=json.dumps(tasks).encode(),
    )
    return json.loads(out.stdout)


if __name__ == "__main__":
    print("Software cases only", digest(CASES), digest(PROTOCOL))
    results = score()
    print(json.dumps(results, ensure_ascii=False))
    if any(results["failures"].values()) or len(results["groups"]) != 3:
        raise SystemExit(1)
