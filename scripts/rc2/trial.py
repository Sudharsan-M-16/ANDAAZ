"""Protected development variant. All old requests are identical or the trial stops."""

import asyncio
import json
import os
from itertools import pairwise

from andaaz.cache import fingerprint
from andaaz.contracts import Utterance
from andaaz.evidence import MAX_CUES
from andaaz.proof import sha
from andaaz.strands_local import StrandsLocal

from .live import Request, provider_info, rc1_requests, run
from .media import DEV, DOCS, fixed, once
from .profile import Decode, recording
from .regression import lesson
from .segments import choose, origin, request


def prepare(line: Utterance, *, existing: bool) -> Request:
    original = request(line, "rc1")
    if existing:
        return original
    first, middle, _ = original.times
    # Acting after speaking is common. Keep both middle probes and move the
    # latest one to the last decoded eighth-second still inside the evidence.
    return Request(line=line, times=(first, middle, (line.end_ms - 1) // 125 * 125))


def selected(raw: Decode) -> tuple[tuple[Request, ...], dict[str, object]]:
    parents = raw.baseline().utterances
    old, _ = choose(raw, "rc1")
    chosen, truncated = choose(raw, "protected")
    if tuple(p for p in chosen if p in old) != old or len(chosen) > MAX_CUES:
        raise ValueError("a retained cue moved")
    if any(a.line.end_ms > b.line.start_ms for a, b in pairwise(chosen)):
        raise ValueError("overlap")
    prepared = tuple(prepare(p.line, existing=p in old) for p in chosen)
    detail: dict[str, object] = dict(
        source=raw.source_sha256,
        retained=len(old),
        truncated=truncated,
        samples=[
            dict(
                original=p in old,
                spans=origin(p, parents),
                start_ms=p.line.start_ms,
                end_ms=p.line.end_ms,
                text_sha256=sha(p.line.text),
                times=r.times,
            )
            for p, r in zip(chosen, prepared, strict=True)
        ],
    )
    return prepared, detail


def trial_requests(name: str) -> tuple[Request, ...]:
    requests, _ = selected(recording(name))
    before = rc1_requests(name)
    if tuple(r for r in requests if r in before) != before:
        raise ValueError("original request changed")
    return requests


def lock() -> None:
    original = lesson()
    retained, detail = selected(original)
    if len(retained) != 7 or len(retained) != detail["retained"]:
        raise ValueError("lesson changed")
    data: dict[str, object] = {"mugu": detail}
    print("Mugu · all seven original requests preserved")
    for name in DEV:
        identity = fixed(name).identity
        requests = trial_requests(name)
        _, item = selected(recording(name))
        key = fingerprint(
            identity.model_dump(), provider_info().model_dump(), [r.model_dump() for r in requests]
        )
        data[name] = {**item, "inputs": key}
        print(
            f"{name} · {len(requests)} requests · {item['retained']} unchanged · {item['truncated']} truncated · {key}"
        )
    once(DOCS / "trial-inputs.json", json.dumps(data, indent=2, allow_nan=False) + "\n")


async def trial() -> None:
    if not (DOCS / "trial-inputs.json").is_file():
        raise ValueError("lock inputs before requesting a model")
    lock()
    provider = StrandsLocal()
    print(provider.info.model_dump_json(), flush=True)
    for name in DEV:
        await run(name, trial_requests(name), provider)


if __name__ == "__main__":
    os.umask(0o077)
    asyncio.run(trial())
