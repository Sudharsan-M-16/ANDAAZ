"""Local sound windows. An acoustic similarity is never a cooking instruction."""

import hashlib
import os
from importlib import import_module
from importlib.metadata import version
from typing import Annotated, Protocol, Self

import numpy as np
from numpy.typing import NDArray
from pydantic import Field, model_validator

from andaaz.contracts import Digest, Record

YAMNET = "1510041dce24a2e9e84ec546807ac408ae496da6d1ed41bc3ccba649623f8e19"
RUNTIME = "1.32.0"
RATE = 16000
SPAN = 15600
STEP = 7680
COLUMNS = (360, 361, 450, 432, 484)
SCALE = 1_000_000
type Probability = Annotated[int, Field(ge=0, le=SCALE)]
type ScoreRow = tuple[Probability, Probability, Probability, Probability, Probability]
type Component = Annotated[int, Field(ge=-SCALE, le=SCALE)]
type Tensor = NDArray[np.float32]


def window_count(samples: int) -> int:
    if not 0 < samples <= RATE * 180:
        raise ValueError("unsupported PCM duration")
    return 1 + (max(0, samples - SPAN) + STEP - 1) // STEP


class Profile(Record):
    """Retain exact sound clock and fixed-point model outputs separately from ASR."""

    pcm: Digest
    samples: int = Field(ge=1, le=RATE * 180)
    windows: tuple[ScoreRow, ...] = Field(min_length=1, max_length=375)
    embedding: tuple[Component, ...] = Field(min_length=1024, max_length=1024)

    @model_validator(mode="after")
    def check(self) -> Self:
        if len(self.windows) != window_count(self.samples):
            raise ValueError("unbound sound windows")
        if abs(sum(x * x for x in self.embedding) - SCALE * SCALE) > 33 * SCALE:
            raise ValueError("invalid mean vector")
        return self

    def peak(self, column: int) -> tuple[int, int, int]:
        if not 0 <= column < len(COLUMNS):
            raise ValueError("unknown class")
        best = max(range(len(self.windows)), key=lambda i: self.windows[i][column])
        start = best * STEP
        return self.windows[best][column], start, min(self.samples, start + SPAN)


class Session(Protocol):
    def run(self, names: list[str], values: dict[str, Tensor]) -> list[Tensor]: ...


def open_model(data: bytes) -> Session:
    if (
        hashlib.sha256(data).hexdigest() != YAMNET
        or version("onnxruntime") != RUNTIME
        or os.environ.get("HF_HUB_OFFLINE") != "1"
    ):
        raise ValueError("unverified local sound model or runtime")
    ort = import_module("onnxruntime")
    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.use_deterministic_compute = True
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    session = ort.InferenceSession(data, sess_options=options, providers=["CPUExecutionProvider"])
    if (
        session.get_providers() != ["CPUExecutionProvider"]
        or [(v.name, v.type, len(v.shape)) for v in session.get_inputs()]
        != [("waveform", "tensor(float)", 1)]
        or [(v.name, v.type, v.shape[1:]) for v in session.get_outputs()]
        != [
            ("output_0", "tensor(float)", [521]),
            ("output_1", "tensor(float)", [1024]),
            ("output_2", "tensor(float)", [64]),
        ]
    ):
        raise ValueError("invalid sound model interface")
    return session


def analyze(session: Session, pcm: bytes) -> Profile:
    if len(pcm) % 2:
        raise ValueError("partial PCM sample")
    samples = len(pcm) // 2
    count = window_count(samples)
    audio: Tensor = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / np.float32(32768)
    scores, hidden = session.run(["output_0", "output_1"], {"waveform": audio})
    if (
        scores.shape != (count, 521)
        or hidden.shape != (count, 1024)
        or scores.dtype != np.float32
        or hidden.dtype != np.float32
        or not np.isfinite(scores).all()
        or not np.isfinite(hidden).all()
        or scores.min() < 0
        or scores.max() > 1
    ):
        raise ValueError("invalid sound output")
    vector: NDArray[np.float64] = np.mean(hidden, axis=0, dtype=np.float64)
    norm = float(np.linalg.norm(vector))
    if not 0 < norm < float("inf"):
        raise ValueError("missing sound representation")
    indices = np.rint(scores[:, COLUMNS].astype(np.float64) * SCALE).astype(np.int64)
    windows: tuple[ScoreRow, ...] = tuple(
        (int(a), int(b), int(c), int(d), int(e)) for a, b, c, d, e in indices
    )
    return Profile(
        pcm=hashlib.sha256(pcm).hexdigest(),
        samples=samples,
        windows=windows,
        embedding=tuple(int(x) for x in np.rint(vector / norm * SCALE)),
    )
