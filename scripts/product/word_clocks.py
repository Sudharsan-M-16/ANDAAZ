"""Measure clock-to-text linkage on existing forced-language development speech only."""

import json
import re
from collections import Counter
from collections.abc import Iterator

from andaaz.cache import fingerprint, load
from andaaz.contracts import Utterance
from andaaz.inputs import digest
from andaaz.library import quote
from andaaz.locate import Word
from andaaz.proof import sha

from .language import CACHE, Answer
from .transfer import RESULTS, Row
from .transfer_compare import PLAN


def groups() -> Iterator[tuple[str, str, str, list[Row]]]:
    for part, models in PLAN.items():
        for model in models:
            arm = json.loads((RESULTS / f"transfer-{model}.json").read_bytes())
            yield part[:2], model, arm["config"], arm["partitions"][part]["rows"]
    for prefix, name in (("language", "small"), ("large", "large-v3")):
        arm = json.loads((RESULTS / f"{prefix}-results.json").read_bytes())
        yield "ta", name, arm["config"], arm["ta"]["cases"]


def turn(config: str, language: str, row: Row) -> Answer:
    key = fingerprint(config, row["audio_sha256"], language)
    file = CACHE / f"{key}.json"
    raw = load(file)
    if (
        not raw
        or digest(file) != row["receipt_sha256"]
        or (CACHE / ("reserved-" + key)).read_text() != key
    ):
        raise ValueError("unregistered response")
    answer = Answer.model_validate_json(raw)
    if sha(" ".join(s.text.strip() for s in answer.segments)) != row["prediction_sha256"]:
        raise ValueError("transcript mismatch")
    return answer


def profile(answer: Answer, duration: int) -> Counter[str]:
    score: Counter[str] = Counter(cases=1, errors=int(answer.error is not None))
    last = 0
    for seg in answer.segments:
        score.update(segments=1, tokens=len(seg.words))
        parts = list(re.finditer(r"\S+", seg.text.strip()))
        score.update(terms=len(parts))
        try:
            line = Utterance(
                start_ms=round(seg.start * 1000),
                end_ms=round(seg.end * 1000),
                text=seg.text.strip(),
            )
            if line.start_ms < last or line.end_ms > duration:
                raise ValueError("off clock")
            last = line.end_ms
            words = tuple(Word.model_validate(w.model_dump()) for w in seg.words)
            q = quote(line, words)
        except ValueError:
            score.update(invalid=1)
            continue
        score.update(linked=len(q.words))
        for part in parts:
            starts = [w for w in q.words if w.begin < part.end() and w.finish > part.start()]
            score.update(
                complete=int(
                    any(w.begin <= part.start() and w.finish >= part.end() for w in starts)
                ),
                split=int(len(starts) > 1),
            )
    return score


def main() -> None:
    for language, model, config, rows in groups():
        score: Counter[str] = Counter()
        if len(rows) != 32:
            raise ValueError("incomplete cohort")
        for row in rows:
            score.update(profile(turn(config, language, row), row["duration_ms"]))
        print(language, model, dict(score))


if __name__ == "__main__":
    main()
