"""A local retrieval score can point to a quote, never certify its meaning."""

import hashlib
import os
import unicodedata
from collections.abc import Sequence
from importlib import import_module
from importlib.metadata import version
from typing import Literal, Protocol

import numpy as np
from numpy.typing import NDArray

from andaaz.cache import fingerprint

DIM = 384
BATCH = 8
MAX_TOKENS = 512
MODEL_SHA = "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665"
TOKEN_SHA = "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39"
REV = "614241f622f53c4eeff9890bdc4f31cfecc418b3"
PINS = {"onnxruntime": "1.32.0", "tokenizers": "0.23.3", "numpy": "2.5.5"}
CONFIG = fingerprint(
    "e5-masked-mean-v1", REV, MODEL_SHA, TOKEN_SHA, PINS, BATCH, MAX_TOKENS, "cpu-4"
)
type Role = Literal["query", "passage"]
type Matrix = NDArray[np.float32]
type Tokens = NDArray[np.int64]


class Model(Protocol):
    def run(self, names: list[str], inputs: dict[str, Tokens]) -> list[Matrix]: ...


def prompt(role: Role, text: str) -> str:
    if (
        role not in ("query", "passage")
        or not 1 <= len(text) <= 4096
        or not text.strip()
        or any(unicodedata.category(c) in ("Cc", "Cs") for c in text)
    ):
        raise ValueError("invalid search input")
    return role + ": " + text


def pool(tokens: Sequence[list[int]], model: Model) -> Matrix:
    if not 1 <= len(tokens) <= BATCH or any(
        not 2 <= len(x) <= MAX_TOKENS
        or x[0] != 0
        or x[-1] != 2
        or any(type(i) is not int or i < 0 or i >= 250002 for i in x)
        for x in tokens
    ):
        raise ValueError("invalid encoding or token limit")
    size = (len(tokens), max(map(len, tokens)))
    ids: Tokens = np.ones(size, dtype=np.int64)
    mask: Tokens = np.zeros(size, dtype=np.int64)
    for i, x in enumerate(tokens):
        ids[i, : len(x)] = x
        mask[i, : len(x)] = 1
    (raw,) = model.run(
        ["last_hidden_state"],
        {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)},
    )
    if raw.shape != (*size, DIM) or raw.dtype != np.float32 or not np.isfinite(raw).all():
        raise ValueError("invalid encoder output")
    active: Matrix = np.where(mask[:, :, None] != 0, raw, np.float32(0))
    mean = active.sum(axis=1, dtype=np.float64) / mask.sum(axis=1, keepdims=True)
    norm = np.linalg.norm(mean, axis=1, keepdims=True)
    if not np.isfinite(norm).all() or (norm < 1e-12).any():
        raise ValueError("missing representation")
    return (mean / norm).astype(np.float32)


class Encoder:
    def __init__(self, model: bytes, tokens: bytes) -> None:
        if (
            os.environ.get("HF_HUB_OFFLINE") != "1"
            or any(version(k) != v for k, v in PINS.items())
            or hashlib.sha256(model).hexdigest() != MODEL_SHA
            or hashlib.sha256(tokens).hexdigest() != TOKEN_SHA
        ):
            raise ValueError("unverified retrieval runtime or asset")
        ort = import_module("onnxruntime")
        ort.disable_telemetry_events()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 4
        options.inter_op_num_threads = 1
        options.use_deterministic_compute = True
        session = ort.InferenceSession(
            model, sess_options=options, providers=["CPUExecutionProvider"]
        )
        if (
            session.get_providers() != ["CPUExecutionProvider"]
            or [(s.name, s.type, s.shape) for s in session.get_inputs()]
            != [
                (k, "tensor(int64)", ["batch_size", "sequence_length"])
                for k in ("input_ids", "attention_mask", "token_type_ids")
            ]
            or [(s.name, s.type, s.shape) for s in session.get_outputs()]
            != [("last_hidden_state", "tensor(float)", ["batch_size", "sequence_length", DIM])]
        ):
            raise ValueError("unexpected encoder interface")
        self._session: Model = session
        self._codec = import_module("tokenizers").Tokenizer.from_buffer(tokens)
        if (
            self._codec.truncation,
            self._codec.padding,
            self._codec.get_vocab_size(),
            self._codec.token_to_id("<pad>"),
        ) != (None, None, 250002, 1):
            raise ValueError("unexpected tokenizer contract")

    def encode(self, texts: Sequence[str], role: Role) -> Matrix:
        if not 1 <= len(texts) <= BATCH:
            raise ValueError("invalid batch size")
        ids: list[list[int]] = [self._codec.encode(prompt(role, t)).ids for t in texts]
        return pool(ids, self._session)


def check_vectors(v: Matrix) -> None:
    if (
        v.ndim != 2
        or v.shape[1] != DIM
        or not 1 <= v.shape[0] <= 4096
        or v.dtype != np.float32
        or not np.isfinite(v).all()
        or (np.abs(np.linalg.norm(v, axis=1) - 1) > 1e-6).any()
    ):
        raise ValueError("invalid index or query vector")


def rank(index: Matrix, query: Matrix, limit: int = 5) -> list[tuple[int, int]]:
    """Rank ordered source rows. Ties prefer the earlier supplied row."""
    check_vectors(index)
    check_vectors(query)
    if query.shape[0] != 1 or type(limit) is not int or not 1 <= limit <= 5:
        raise ValueError("expected one query and at most five hits")
    similarity = np.einsum("ij,j->i", index, query[0], dtype=np.float64)
    score = np.rint(1_000_000 * np.clip(similarity, -1, 1)).astype(np.int64)
    return [(int(k), int(score[k])) for k in np.argsort(-score, kind="stable")[:limit]]


def ordered(exact: Sequence[int], dense: Sequence[int], size: int) -> list[int]:
    if size <= 0 or any(
        len(set(indices)) != len(indices)
        or any(type(i) is not int or not 0 <= i < size for i in indices)
        for indices in (exact, dense)
    ):
        raise ValueError("unbound search target")
    return list(dict.fromkeys((*exact, *dense)))[:5]
