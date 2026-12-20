"""CTC decoding and feature calculation for the registered IndicConformer comparison."""

import math
import struct
import subprocess
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from importlib import import_module
from pathlib import Path
from typing import NamedTuple

import numpy as np

from .ctc_assets import MODELS, ROOT
from .ctc_worker import BEAM_INPUTS, BLANK, MAX_STEPS, Float

MISSING = -math.inf
WIDTH = 12
type Prefix = tuple[int, ...]
type Step = list[tuple[int, float]]


def features(audio: Float) -> Float:
    """Match the public export recipe listed in docs/evaluation/product/ctc-protocol.md."""
    if (
        audio.ndim != 1
        or not 400 <= len(audio) <= 800000
        or audio.dtype != np.float32
        or not np.isfinite(audio).all()
        or np.abs(audio).max() > 2
    ):
        raise ValueError("expected a bounded 16 kHz signal")
    bank: Float = (
        import_module("faster_whisper.feature_extractor")
        .FeatureExtractor.get_mel_filters(16000, 512, 80)
        .astype(np.float32)
    )
    window = np.pad(np.hanning(401)[:-1], (56, 56)).astype(np.float32)
    high = audio.copy()
    high[1:] -= np.float32(0.97) * audio[:-1]
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(high, 256), 512)[::160]
    power = (np.abs(np.fft.rfft(frames * window)) ** 2).astype(np.float32)
    bands: Float = np.log(bank @ power.T + np.float32(2**-24))
    return np.ascontiguousarray(
        (bands - bands.mean(axis=1, keepdims=True))
        / (bands.std(axis=1, ddof=1, keepdims=True) + 1e-5),
        dtype=np.float32,
    )


def steps(raw: bytes) -> list[Step]:
    stride = 8 * (BEAM_INPUTS + 1)
    if not stride <= len(raw) <= MAX_STEPS * stride or len(raw) % stride:
        raise ValueError("bad shortlist size")
    values = np.frombuffer(raw, dtype="<f4").reshape(-1, BEAM_INPUTS + 1, 2)
    ids = values[:, :, 0]
    if (
        not np.isfinite(values).all()
        or not np.all(ids[:, 0] == BLANK)
        or np.any(ids < 0)
        or np.any(ids > BLANK)
        or not np.all(np.floor(ids) == ids)
        or np.any(np.diff(np.sort(ids, axis=1), axis=1) == 0)
        or np.any(np.diff(values[:, 1:, 1], axis=1) > 0)
    ):
        raise ValueError("invalid shortlist")
    return [[(int(i), float(s)) for i, s in row] for row in values]


def greedy(frames: Sequence[Step]) -> Prefix:
    output: list[int] = []
    last = BLANK
    for row in frames:
        token = max(row, key=lambda item: (item[1], -item[0]))[0]
        if token != BLANK and token != last:
            output.append(token)
        last = token
    return tuple(output)


def add(a: float, b: float) -> float:
    if a == MISSING:
        return b
    if b == MISSING:
        return a
    return max(a, b) + math.log1p(math.exp(-abs(a - b)))


def beam(frames: Sequence[Step]) -> Prefix:
    """Combine paths with a common prefix separately for blank and emitting endings."""
    active: dict[Prefix, tuple[float, float]] = {(): (0.0, MISSING)}
    for row in frames:
        following: dict[Prefix, tuple[float, float]] = {}
        for prefix, (blank, emit) in active.items():
            total = add(blank, emit)
            for tok, score in row:
                if tok == BLANK:
                    b, e = following.get(prefix, (MISSING, MISSING))
                    following[prefix] = (add(b, total + score), e)
                    continue
                initial = total
                if prefix and prefix[-1] == tok:
                    b, e = following.get(prefix, (MISSING, MISSING))
                    following[prefix] = (b, add(e, emit + score))
                    initial = blank
                if initial != MISSING:
                    extended = (*prefix, tok)
                    b, e = following.get(extended, (MISSING, MISSING))
                    following[extended] = (b, add(e, initial + score))
        active = dict(sorted(following.items(), key=lambda x: (-add(*x[1]), x[0]))[:WIDTH])
    return next(iter(active))


def decode(ids: Prefix, vocab: list[str]) -> str:
    if len(vocab) != BLANK or any(not 0 <= token < BLANK for token in ids):
        raise ValueError("invalid token binding")
    return "".join(vocab[i] for i in ids).replace("▁", " ").strip()


class Reply(NamedTuple):
    payload: bytes
    rss_kib: int


def forward(child: subprocess.Popen[bytes], mel: Float) -> Reply:
    if child.stdin is None or child.stdout is None:
        raise ValueError("worker unavailable")
    child.stdin.write(struct.pack("<I", mel.shape[1]) + mel.astype("<f4", copy=False).tobytes())
    child.stdin.flush()
    header = child.stdout.read(8)
    if len(header) != 8:
        raise RuntimeError("worker stopped")
    size, rss = struct.unpack("<II", header)
    if size > MAX_STEPS * (BEAM_INPUTS + 1) * 8:
        raise ValueError("oversized reply")
    reply = child.stdout.read(size)
    if len(reply) != size:
        raise ValueError("truncated reply")
    return Reply(reply, rss)


@contextmanager
def worker(lang: str) -> Generator[subprocess.Popen[bytes]]:
    if lang not in MODELS:
        raise ValueError("unknown speech model")
    python_root = Path(".venv/bin/python").resolve().parents[1]
    source = Path(__file__).with_name("ctc_worker.py")
    weights = ROOT / lang / "model.onnx"
    command = [
        "prlimit",
        "--as=6442450944",
        "--cpu=600",
        "--core=0",
        "--",
        "bwrap",
        "--unshare-all",
        "--new-session",
        "--die-with-parent",
        "--ro-bind",
        "/usr",
        "/usr",
        "--symlink",
        "usr/lib",
        "/lib",
        "--symlink",
        "usr/lib64",
        "/lib64",
        "--dev",
        "/dev",
        "--proc",
        "/proc",
        "--tmpfs",
        "/tmp",
        "--ro-bind",
        str(python_root),
        str(python_root),
        "--ro-bind",
        ".venv",
        "/venv",
        "--ro-bind",
        str(source),
        "/worker.py",
        "--ro-bind",
        str(weights),
        "/model.onnx",
        "--chdir",
        "/tmp",
        "/venv/bin/python",
        "-IB",
        "/worker.py",
        MODELS[lang],
    ]
    env = dict(
        PATH="/usr/bin:/bin",
        LANG="C.UTF-8",
        HOME="/tmp",
        OPENBLAS_NUM_THREADS="1",
        OMP_NUM_THREADS="6",
    )
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env) as child:
        if child.stdout is None or child.stdin is None or child.stdout.read(6) != b"ready\n":
            raise RuntimeError("CTC startup failed")
        try:
            yield child
        finally:
            child.stdin.close()
            if child.wait(timeout=20):
                raise RuntimeError("CTC process failed")
