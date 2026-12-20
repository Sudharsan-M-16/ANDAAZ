"""One bounded CPU graph. Parent supplies only acoustic features, no filesystem paths."""

import hashlib
import resource
import struct
import sys
from importlib import import_module
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

BLANK = 5632
MAX_STEPS = 1600
BEAM_INPUTS = 8
type Float = NDArray[np.float32]


def shortlist(raw: Float) -> bytes:
    if (
        raw.ndim != 3
        or raw.shape[0] != 1
        or raw.shape[2] != BLANK + 1
        or not 1 <= raw.shape[1] <= MAX_STEPS
        or raw.dtype != np.float32
        or not np.isfinite(raw).all()
    ):
        raise ValueError("invalid acoustic output")
    # Stable ties prefer smaller token IDs. Keep the full blank for CTC path sums.
    rows = raw[0]
    ids = np.argsort(-rows[:, :BLANK], axis=1, kind="stable")[:, :BEAM_INPUTS]
    ids = np.column_stack([np.full(len(rows), BLANK), ids])
    scores = np.take_along_axis(rows, ids, axis=1)
    return np.stack((ids, scores), axis=2).astype("<f4").tobytes()


def main() -> None:
    data = Path("/model.onnx").read_bytes()
    if len(sys.argv) != 2 or hashlib.sha256(data).hexdigest() != sys.argv[1]:
        raise ValueError("invalid model identity")
    # https://onnxruntime.ai/docs/api/python/api_summary.html#inferencesession
    ort = import_module("onnxruntime")
    ort.disable_telemetry_events()
    options = ort.SessionOptions()
    options.inter_op_num_threads = 1
    options.intra_op_num_threads = 6
    options.use_deterministic_compute = True
    model = ort.InferenceSession(data, sess_options=options, providers=["CPUExecutionProvider"])
    del data
    if (
        model.get_providers() != ["CPUExecutionProvider"]
        or [(v.name, v.type, len(v.shape)) for v in model.get_inputs()]
        != [("audio_signal", "tensor(float)", 3), ("length", "tensor(int64)", 1)]
        or model.get_inputs()[0].shape[1] != 80
        or [(v.name, v.type, len(v.shape), v.shape[-1]) for v in model.get_outputs()]
        != [("logprobs", "tensor(float)", 3, BLANK + 1)]
    ):
        raise ValueError("invalid model contract")
    incoming = sys.stdin.buffer
    outgoing = sys.stdout.buffer
    outgoing.write(b"ready\n")
    outgoing.flush()
    while packet := incoming.read(4):
        (size,) = struct.unpack("<I", packet)
        if not 1 <= size <= 5001:
            raise ValueError("invalid feature length")
        mel = np.frombuffer(incoming.read(320 * size), dtype="<f4").reshape(1, 80, size)
        if not np.isfinite(mel).all():
            raise ValueError("invalid features")
        try:
            (output,) = model.run(
                ["logprobs"], {"audio_signal": mel, "length": np.array([size], dtype=np.int64)}
            )
            reply = shortlist(output)
        except (ValueError, RuntimeError):
            reply = b""
        outgoing.write(
            struct.pack("<II", len(reply), resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            + reply
        )
        outgoing.flush()


if __name__ == "__main__":
    main()
