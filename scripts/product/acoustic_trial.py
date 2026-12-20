"""Offline, version-locked CPU analysis. Replay reads checked cached outputs only."""

import hashlib
import os
import resource
import sys
from importlib.metadata import version
from pathlib import Path
from time import perf_counter, perf_counter_ns, process_time

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import Record
from andaaz.inputs import digest
from andaaz.session import lock_job, private_directory
from andaaz.sound import COLUMNS, RATE, RUNTIME, YAMNET, Profile, Session, analyze, open_model
from andaaz.subprocesses import bounded

from .acoustic_assets import ASSETS, MODEL, REV, ROOT, assets
from .acoustic_corpus import LIST, LIST_HASH, Clip, corpus
from .acoustic_score import TAGS, report
from .events import Row, write
from .language_assets import verify
from .navigation import check
from .ordering import read

PUBLIC = LIST.parent
RULES = PUBLIC / "acoustic-protocol.md"
PROTOCOL = "293da723808be1337fb5ee24f6833990b34bf36b42a31a784f9785dad6e26a67"
LOCK = PUBLIC / "acoustic-lock.json"
RESULT = PUBLIC / "acoustic-scores.json"
STORE = ROOT / "private-windows"
SCRIPTS = (
    "scripts/product/acoustic_assets.py",
    "scripts/product/acoustic_corpus.py",
    "scripts/product/acoustic_trial.py",
    "scripts/product/acoustic_score.py",
    "src/andaaz/sound.py",
)


def configuration() -> Row:
    check(RULES, PROTOCOL)
    check(LIST, LIST_HASH)
    if ASSETS[MODEL][1] != YAMNET or version("onnxruntime") != RUNTIME:
        raise ValueError("sound model revision")
    assets(model=True, download=False)
    ffmpeg, _ = bounded(["ffmpeg", "-version"], timeout=5, output_limit=16384)
    return dict(
        protocol=PROTOCOL,
        inputs=LIST_HASH,
        model=REV,
        sha256=YAMNET,
        runtime=RUNTIME,
        numpy=version("numpy"),
        ffmpeg=hashlib.sha256(ffmpeg).hexdigest(),
        code={p: digest(Path(p)) for p in SCRIPTS},
    )


def convert(clip: Clip) -> bytes:
    verify(clip.local, clip.nbytes, clip.sha256)
    raw, _ = bounded(
        [
            "ffmpeg",
            "-v",
            "error",
            "-nostdin",
            "-xerror",
            "-threads",
            "1",
            "-protocol_whitelist",
            "file",
            "-f",
            "wav",
            "-i",
            str(clip.local),
            "-map",
            "0:a:0",
            "-ar",
            str(RATE),
            "-ac",
            "1",
            "-f",
            "s16le",
            "pipe:1",
        ],
        timeout=8,
        output_limit=RATE * 2 * 31,
    )
    if not raw or len(raw) % 2:
        raise ValueError("invalid resampling output")
    return raw


class Cached(Record):
    profile: Profile
    elapsed_us: int


def encode(clips: tuple[Clip, ...], fresh: bool, key: str) -> tuple[tuple[Profile, ...], list[int]]:
    profiles: list[Profile] = []
    durations: list[int] = []
    model: Session | None = None
    calls = 0
    with private_directory(STORE, create=fresh), lock_job(STORE):
        for clip in clips:
            pcm = convert(clip)
            sha = hashlib.sha256(pcm).hexdigest()
            dest = STORE / (fingerprint(key, clip.sha256, sha) + ".json")
            raw = load(dest)
            if raw is None:
                if not fresh or dest.is_symlink() or calls >= len(clips):
                    raise ValueError(f"missing or invalid sound cache entry for {clip.code}")
                if model is None:
                    model = open_model((ROOT / MODEL).read_bytes())
                calls += 1
                start = perf_counter_ns()
                try:
                    profile = analyze(model, pcm)
                except Exception:
                    print("Sound inference failure", clip.code, flush=True)
                    raise
                raw = Cached(
                    profile=profile, elapsed_us=(perf_counter_ns() - start) // 1000
                ).model_dump_json()
                store(dest, raw)
            saved = Cached.model_validate_json(raw)
            if (
                saved.profile.pcm != sha
                or saved.profile.samples * 2 != len(pcm)
                or saved.elapsed_us <= 0
            ):
                raise ValueError("cache identity mismatch")
            profiles.append(saved.profile)
            durations.append(saved.elapsed_us)
    print("WAV clips", len(profiles), "new model calls", calls, "reused", len(profiles) - calls)
    return tuple(profiles), durations


def main(mode: str) -> None:
    start = perf_counter()
    cpu = process_time()
    config = configuration()
    clips = corpus()
    if mode == "lock":
        for c in clips:
            verify(c.local, c.nbytes, c.sha256)
        write(LOCK, config)
        return
    if mode not in {"run", "replay"} or read(LOCK) != config:
        raise ValueError("unexpected mode or changed experiment")
    key = digest(LOCK)
    profiles, durations = encode(clips, mode == "run", key)
    if configuration() != config or digest(LOCK) != key:
        raise ValueError("stale scores")
    scored = report(clips, profiles)
    times = sorted(durations)
    print(
        "Original model time in microseconds total, middle pair, p95, max",
        sum(times),
        times[len(times) // 2 - 1 : len(times) // 2 + 1],
        times[(len(times) * 95 - 1) // 100],
        times[-1],
    )
    payload = dict(lock=key, rate=RATE, columns=COLUMNS, labels=TAGS, **scored)
    write(RESULT, payload)
    print(
        "Time-indexed windows",
        sum(len(p.windows) for p in profiles),
        "PCM samples",
        sum(p.samples for p in profiles),
    )
    for method, table in scored["methods"].items():
        print(
            method,
            "TP/FP/FN",
            *(f"{table[tag]['tp']}/{table[tag]['fp']}/{table[tag]['fn']}" for tag in TAGS),
        )
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    print(
        "Wall, worker and child CPU seconds",
        round(perf_counter() - start, 3),
        round(process_time() - cpu, 3),
        round(child.ru_utime + child.ru_stime, 3),
        "peak KiB",
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        child.ru_maxrss,
    )


if __name__ == "__main__":
    os.umask(0o077)
    main(sys.argv[1])
