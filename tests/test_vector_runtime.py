"""Pin the offline encoder boundary without loading a model, tokenizer or network client."""

import hashlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import numpy as np
import pytest

from andaaz import meaning

MODEL = b"synthetic model"
TOKENIZER = b"synthetic vocabulary"


@pytest.fixture
def runtime(monkeypatch: pytest.MonkeyPatch) -> tuple[Mock, Mock]:
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setattr(meaning, "version", Mock(side_effect=meaning.PINS.__getitem__))
    monkeypatch.setattr(meaning, "MODEL_SHA", hashlib.sha256(MODEL).hexdigest())
    monkeypatch.setattr(meaning, "TOKEN_SHA", hashlib.sha256(TOKENIZER).hexdigest())
    ort, tokenizer = Mock(), Mock()
    session = ort.InferenceSession.return_value
    session.get_providers.return_value = ["CPUExecutionProvider"]
    shape = ["batch_size", "sequence_length"]
    session.get_inputs.return_value = [
        SimpleNamespace(name=k, type="tensor(int64)", shape=shape)
        for k in ("input_ids", "attention_mask", "token_type_ids")
    ]
    session.get_outputs.return_value = [
        SimpleNamespace(name="last_hidden_state", type="tensor(float)", shape=[*shape, meaning.DIM])
    ]
    codec = tokenizer.Tokenizer.from_buffer.return_value
    codec.truncation = None
    codec.padding = None
    codec.get_vocab_size.return_value = 250002
    codec.token_to_id.return_value = 1
    codec.encode.return_value = SimpleNamespace(ids=[0, 42, 2])
    modules = {"onnxruntime": ort, "tokenizers": tokenizer}
    monkeypatch.setattr(meaning, "import_module", Mock(side_effect=modules.__getitem__))
    return ort, codec


def test_cpu_options_role_and_query_cardinality(runtime: tuple[Mock, Mock]) -> None:
    ort, codec = runtime
    encoder = meaning.Encoder(MODEL, TOKENIZER)
    ort.disable_telemetry_events.assert_called_once_with()
    opts = ort.SessionOptions.return_value
    assert opts.intra_op_num_threads == 4 and opts.inter_op_num_threads == 1
    assert opts.use_deterministic_compute is True
    ort.InferenceSession.assert_called_once_with(
        MODEL, sess_options=opts, providers=["CPUExecutionProvider"]
    )
    session = ort.InferenceSession.return_value
    session.run.return_value = [np.ones((1, 3, meaning.DIM), np.float32)]
    q = encoder.encode(["நெய்"], "query")
    codec.encode.assert_called_once_with("query: நெய்")
    chapter = encoder.encode(["घी"], "passage")
    codec.encode.assert_called_with("passage: घी")
    assert meaning.rank(chapter, q) == [(0, 1_000_000)]
    with pytest.raises(ValueError, match="one query"):
        meaning.rank(chapter, np.concatenate((q, q)))
    for limit in (0, 6, True):
        with pytest.raises(ValueError, match="five hits"):
            meaning.rank(chapter, q, limit)
    for size in (0, meaning.BATCH + 1):
        with pytest.raises(ValueError, match="batch"):
            encoder.encode(["test"] * size, "query")
    assert session.run.call_count == 2


@pytest.mark.parametrize("bad", ["offline", "version", "model", "tokens"])
def test_unverified_assets_stop_before_session(
    runtime: tuple[Mock, Mock], monkeypatch: pytest.MonkeyPatch, bad: str
) -> None:
    ort, _ = runtime
    if bad == "offline":
        monkeypatch.delenv("HF_HUB_OFFLINE")
    if bad == "version":
        monkeypatch.setattr(meaning, "version", Mock(return_value="different"))
    with pytest.raises(ValueError, match="unverified"):
        meaning.Encoder(
            b"changed" if bad == "model" else MODEL, b"changed" if bad == "tokens" else TOKENIZER
        )
    ort.InferenceSession.assert_not_called()


@pytest.mark.parametrize(
    "bad", ["device", "input", "output", "truncation", "padding", "vocab", "pad_id"]
)
def test_incompatible_components_stop_before_encoding(runtime: tuple[Mock, Mock], bad: str) -> None:
    ort, codec = runtime
    session = ort.InferenceSession.return_value
    if bad == "device":
        session.get_providers.return_value = ["remote"]
    elif bad == "input":
        session.get_inputs.return_value[0].type = "tensor(float)"
    elif bad == "output":
        session.get_outputs.return_value[0].shape[-1] = 128
    elif bad == "truncation":
        codec.truncation = {"max_length": 16}
    elif bad == "padding":
        codec.padding = {"pad_id": 1}
    elif bad == "vocab":
        codec.get_vocab_size.return_value = 250001
    elif bad == "pad_id":
        codec.token_to_id.return_value = 0
    with pytest.raises(ValueError, match="unexpected"):
        meaning.Encoder(MODEL, TOKENIZER)
    session.run.assert_not_called()


@pytest.mark.parametrize("case", ["ok", "dimension", "inputs", "device", "runtime", "online"])
def test_sound_runtime_shape_and_execution_boundary(
    monkeypatch: pytest.MonkeyPatch, case: str
) -> None:
    from andaaz import sound

    monkeypatch.setattr(sound, "YAMNET", hashlib.sha256(MODEL).hexdigest())
    monkeypatch.setenv("HF_HUB_OFFLINE", "0" if case == "online" else "1")
    monkeypatch.setattr(
        sound, "version", Mock(return_value="other" if case == "runtime" else sound.RUNTIME)
    )
    ort = Mock()
    monkeypatch.setattr(sound, "import_module", Mock(return_value=ort))
    session = ort.InferenceSession.return_value
    session.get_providers.return_value = ["remote" if case == "device" else "CPUExecutionProvider"]
    session.get_inputs.return_value = [
        SimpleNamespace(
            name="waveform", type="tensor(float)", shape=[] if case == "inputs" else [None]
        )
    ]
    session.get_outputs.return_value = [
        SimpleNamespace(name=f"output_{i}", type="tensor(float)", shape=[None, width])
        for i, width in enumerate([521, 1024, 32 if case == "dimension" else 64])
    ]
    if case == "ok":
        assert sound.open_model(MODEL) is session
        ort.disable_telemetry_events.assert_called_once()
        opts = ort.SessionOptions.return_value
        assert (
            opts.use_deterministic_compute
            and opts.intra_op_num_threads == 2
            and opts.inter_op_num_threads == 1
        )
        ort.InferenceSession.assert_called_once_with(
            MODEL, sess_options=opts, providers=["CPUExecutionProvider"]
        )
    else:
        with pytest.raises(ValueError, match="sound model"):
            sound.open_model(MODEL)
        if case in ("runtime", "online"):
            ort.InferenceSession.assert_not_called()
    session.run.assert_not_called()


def test_voice_runtime_requires_the_verified_asset_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from andaaz import voice

    monkeypatch.setattr(voice, "version", Mock(return_value="other"))
    with pytest.raises(ValueError, match="version"):
        voice.weights()
    path = tmp_path / "silero_vad_v6.onnx"
    path.write_bytes(MODEL)
    monkeypatch.setattr(voice, "weights", Mock(return_value=path))
    monkeypatch.setattr(voice, "VAD_SHA256", hashlib.sha256(MODEL).hexdigest())
    module = Mock()
    module.get_assets_path.return_value = tmp_path / "other"
    monkeypatch.setattr(voice, "import_module", Mock(return_value=module))
    with pytest.raises(ValueError, match="path mismatch"):
        voice.activity(np.ones(16000, np.float32))
    module.get_speech_timestamps.assert_not_called()
