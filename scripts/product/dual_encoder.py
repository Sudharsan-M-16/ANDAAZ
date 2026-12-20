"""Fixed CPU encoder for checked development views. Similarity has no claim semantics."""

import hashlib
import os
import re
import string
import subprocess
import unicodedata
from importlib import import_module
from importlib.metadata import version
from pathlib import Path
from time import perf_counter_ns
from typing import Any, Protocol

import numpy as np
from numpy.typing import NDArray
from pydantic import Field

from andaaz.cache import fingerprint, load, store
from andaaz.contracts import Digest, Record

from .dual_assets import ASSETS, REV, TEXT, TOKENIZER, VISION, checked
from .sheets import HEIGHT, WIDTH

type Vector = NDArray[np.float32]
type Input = Vector | NDArray[np.int64]
DIM = 768
EDGE = 224
TOKENS = 64
ROOT = Path("artifacts/ultimate/dual-cache")
VERSIONS = {"onnxruntime": "1.32.0", "tokenizers": "0.23.3", "numpy": "2.5.5"}
CONFIG = fingerprint(REV, ASSETS, VERSIONS, "cpu-pooler-1", 4, TOKENS, HEIGHT, WIDTH, EDGE)


def canonical(text: str) -> str:
    if len(text) > 1000:
        raise ValueError("text too long")
    clean = (
        unicodedata.normalize("NFKC", text)
        .lower()
        .translate(str.maketrans("", "", string.punctuation))
    )
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean or any(unicodedata.category(c) == "Cc" for c in clean):
        raise ValueError("empty or invalid query")
    return clean


def resize(views: list[bytes]) -> list[bytes]:
    if not 1 <= len(views) <= 180 or any(len(b) != WIDTH * HEIGHT * 3 for b in views):
        raise ValueError("unexpected review image")
    out = subprocess.run(
        [
            "ffmpeg",
            "-nostdin",
            "-v",
            "error",
            "-protocol_whitelist",
            "pipe",
            "-f",
            "rawvideo",
            "-pixel_format",
            "rgb24",
            "-video_size",
            f"{WIDTH}x{HEIGHT}",
            "-i",
            "pipe:0",
            "-filter_threads",
            "1",
            "-vf",
            f"scale={EDGE}:{EDGE}:flags=bilinear",
            "-frames:v",
            str(len(views)),
            "-pix_fmt",
            "rgb24",
            "-f",
            "rawvideo",
            "pipe:1",
        ],
        input=b"".join(views),
        capture_output=True,
        check=True,
        timeout=30,
    ).stdout
    size = EDGE * EDGE * 3
    if len(out) != len(views) * size:
        raise ValueError("incomplete resize")
    return [out[i : i + size] for i in range(0, len(out), size)]


def normalize(result: Vector) -> Vector:
    if result.shape != (1, DIM) or result.dtype != np.float32 or not np.isfinite(result).all():
        raise ValueError("invalid embedding")
    flat = result.reshape(DIM)
    norm = float(np.linalg.norm(flat))
    if not 1e-8 <= norm <= 1e8:
        raise ValueError("degenerate embedding")
    return flat / np.float32(norm)


def similarity(x: Vector, y: Vector) -> int:
    value = float(x @ y)
    if not -1.000001 <= value <= 1.000001:
        raise ValueError("invalid cosine")
    return max(-1000000, min(1000000, round(value * 1000000)))


class VectorReceipt(Record):
    key: Digest
    micros: int = Field(ge=0)
    data: str = Field(pattern=r"^[a-f0-9]{6144}$")

    def vector(self, key: str) -> Vector:
        out: Vector = np.frombuffer(bytes.fromhex(self.data), dtype="<f4")
        if self.key != key or not 0.999999 <= float(np.linalg.norm(out)) <= 1.000001:
            raise ValueError("invalid cached vector")
        return out


class Session(Protocol):
    def run(self, names: list[str], feeds: dict[str, Input]) -> list[Vector]: ...


class Encoder:
    def __init__(self, kind: str, *, run: bool, limit: int, root: Path = ROOT) -> None:
        if kind not in (TEXT, VISION) or not 1 <= limit <= 3000:
            raise ValueError("invalid encoder scope")
        if any(p.is_symlink() for p in (root, *root.parents)):
            raise ValueError("linked vector root")
        self.root = root
        self.kind, self.run, self.limit = kind, run, limit
        self.new = self.hits = self.micros = 0
        self._session: Session | None = None
        self._tokenizer: Any = None
        if run:
            root.mkdir(exist_ok=True, parents=True, mode=0o700)

    def _open(self) -> Session:
        if any(version(k) != v for k, v in VERSIONS.items()):
            raise ValueError("unverified encoder version")
        if os.environ.get("HF_HUB_OFFLINE") != "1":
            raise ValueError("offline worker required")
        ort = import_module("onnxruntime")
        ort.disable_telemetry_events()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.use_deterministic_compute = True
        if self.kind == TEXT:
            tok = import_module("tokenizers").Tokenizer.from_buffer(checked(TOKENIZER))
            if [tok.token_to_id(x) for x in ("<pad>", "<eos>", "<bos>", "<unk>")] != [0, 1, 2, 3]:
                raise ValueError("unexpected tokenizer")
            tok.no_padding()
            tok.no_truncation()
            self._tokenizer = tok
        session = ort.InferenceSession(
            checked(self.kind), sess_options=options, providers=["CPUExecutionProvider"]
        )
        inputs = [(i.name, i.type) for i in session.get_inputs()]
        expected = (
            ("input_ids", "tensor(int64)")
            if self.kind == TEXT
            else ("pixel_values", "tensor(float)")
        )
        if (
            session.get_providers() != ["CPUExecutionProvider"]
            or inputs != [expected]
            or [o.name for o in session.get_outputs()] != ["last_hidden_state", "pooler_output"]
        ):
            raise ValueError("unexpected ONNX interface")
        return session

    def _infer(self, raw: bytes) -> Vector:
        if self._session is None:
            self._session = self._open()
        tensor: Input
        if self.kind == TEXT:
            ids: list[int] = self._tokenizer.encode(raw.decode(), add_special_tokens=False).ids
            if not 1 <= len(ids) < TOKENS or not all(3 <= i < 256000 for i in ids):
                raise ValueError("unrepresentable query")
            tensor = np.array([ids + [1] + [0] * (TOKENS - len(ids) - 1)], dtype=np.int64)
            key = "input_ids"
        else:
            rgb = np.frombuffer(raw, np.uint8).reshape(1, EDGE, EDGE, 3)
            tensor = np.ascontiguousarray(rgb.transpose(0, 3, 1, 2), dtype=np.float32)
            tensor /= np.float32(127.5)
            tensor -= np.float32(1)
            key = "pixel_values"
        return normalize(self._session.run(["pooler_output"], {key: tensor})[0])

    def embed(self, item: bytes | str) -> Vector:
        if self.new + self.hits >= self.limit:
            raise ValueError("encoder budget exhausted")
        if self.kind == TEXT and isinstance(item, str):
            raw = canonical(item).encode()
        elif self.kind == VISION and isinstance(item, bytes) and len(item) == EDGE * EDGE * 3:
            raw = item
        else:
            raise ValueError("wrong encoder modality")
        key = fingerprint(CONFIG, self.kind, hashlib.sha256(raw).hexdigest())
        p = self.root / f"{key}.json"
        if p.is_symlink():
            raise ValueError("linked vector")
        cached = load(p)
        if cached is not None:
            receipt = VectorReceipt.model_validate_json(cached)
            self.hits += 1
        else:
            if not self.run:
                raise ValueError("missing vector in replay")
            p.with_suffix(".reserved").touch(mode=0o600, exist_ok=False)
            start = perf_counter_ns()
            vector = self._infer(raw)
            receipt = VectorReceipt(
                key=key,
                micros=(perf_counter_ns() - start) // 1000,
                data=vector.astype("<f4").tobytes().hex(),
            )
            self.new += 1
            self.micros += receipt.micros
            store(p, receipt.model_dump_json())
        return receipt.vector(key)
