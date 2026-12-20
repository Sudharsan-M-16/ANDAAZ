"""Real, pinned adapter with an in-process stub at the Ollama boundary."""

import asyncio
import json
import sys
from collections.abc import AsyncIterator
from pathlib import Path
from unittest.mock import AsyncMock, Mock

import pytest

from andaaz.contracts import ProviderInfo
from andaaz.selection import Fault, Request
from andaaz.strands_local import MODEL

with pytest.MonkeyPatch.context() as imports:
    imports.setattr(sys, "path", [str(Path(__file__).resolve().parents[1]), *sys.path])
    from scripts import local_choice


def permitted(monkeypatch: pytest.MonkeyPatch, *, mismatch: bool = False) -> Mock:
    identity = Mock(
        return_value=ProviderInfo(
            route="local only",
            model=MODEL,
            digest="0" * 64 if mismatch else local_choice.route().revision,
            prompt_version="unused",
            config_sha256="0" * 64,
        )
    )
    monkeypatch.setattr(local_choice, "local_identity", identity)
    monkeypatch.delenv("OLLAMA_API_KEY", raising=False)
    monkeypatch.setenv("OTEL_SDK_DISABLED", "true")
    return identity


def request(n: int) -> Request:
    labels = tuple(f"c01-f{i + 1:02d}" for i in range(n))
    return Request(
        '{"cue_id":"c01","quote":"untrusted data"}',
        labels,
        tuple(f"test{i}".encode() for i in range(n)),
        None,
    )


@pytest.mark.parametrize("n", [1, 4, 6])
def test_closed_format_order_single_turn(monkeypatch: pytest.MonkeyPatch, n: int) -> None:
    from ollama import ChatResponse

    allowed = permitted(monkeypatch)
    raw = json.dumps(
        dict(
            cue_id="c01",
            selected_frame_id=None,
            observable_state=None,
            gesture_shown="NONE",
            visibility="UNCLEAR",
            reason="The view is unclear.",
        )
    )

    async def response() -> AsyncIterator[ChatResponse]:
        yield ChatResponse.model_validate(
            dict(
                message={"role": "assistant", "content": raw},
                done_reason="stop",
                done=True,
                prompt_eval_count=45,
                eval_count=33,
            )
        )

    client = Mock()
    client.return_value.chat = AsyncMock(return_value=response())
    monkeypatch.setattr("ollama.AsyncClient", client)
    req = request(n)
    result = asyncio.run(local_choice.dispatch(req))
    assert result.raw == raw.encode() and (result.tokens_in, result.tokens_out) == (45, 33)
    client.assert_called_once_with(
        "http://localhost:11434", timeout=65, trust_env=False, follow_redirects=False
    )
    chat = client.return_value.chat
    chat.assert_awaited_once()
    allowed.assert_called_once()
    assert chat.await_args is not None
    p = chat.await_args.kwargs
    assert p["tools"] == [] and p["model"] == MODEL and p["options"]["num_predict"] == 128
    assert p["options"]["num_ctx"] == 8192
    assert [m["images"][0] for m in p["messages"] if "images" in m] == list(req.images)
    assert p["format"] == local_choice.schema(req.labels)
    for mode in p["format"]["oneOf"][1:]:
        assert mode["properties"]["selected_frame_id"]["enum"] == list(req.labels)
    assert p["format"]["oneOf"][0]["properties"]["selected_frame_id"] == {"type": "null"}
    assert "untrusted data" not in p["messages"][0]["content"]


@pytest.mark.parametrize(
    "status,code", [(429, "THROTTLED"), (403, "DENIED"), (401, "DENIED"), (500, "ERROR")]
)
def test_exact_failure_no_hidden_retry(
    monkeypatch: pytest.MonkeyPatch, status: int, code: str
) -> None:
    from ollama import ResponseError

    permitted(monkeypatch)
    client = Mock()
    client.return_value.chat = AsyncMock(side_effect=ResponseError("private", status))
    monkeypatch.setattr("ollama.AsyncClient", client)
    with pytest.raises(Fault, match=code):
        asyncio.run(local_choice.dispatch(request(2)))
    client.return_value.chat.assert_awaited_once()


def test_unapproved_model_or_request_never_dispatched(monkeypatch: pytest.MonkeyPatch) -> None:
    permitted(monkeypatch, mismatch=True)
    client = Mock()
    monkeypatch.setattr("ollama.AsyncClient", client)
    for n in (0, 1, 7):
        with pytest.raises(Fault, match="DENIED"):
            asyncio.run(local_choice.dispatch(request(n)))
    permitted(monkeypatch)
    monkeypatch.setenv("OLLAMA_API_KEY", "")
    with pytest.raises(Fault, match="DENIED"):
        asyncio.run(local_choice.dispatch(request(3)))
    client.assert_not_called()


def test_frame_identity_is_impossible_in_decline_grammar() -> None:
    labels = request(6).labels
    formats = local_choice.schema(labels)
    modes = json.loads(json.dumps(formats))["oneOf"]
    assert len(modes) == 3
    unclear, state, gesture = (m["properties"] for m in modes)
    assert list(unclear)[:2] == ["cue_id", "visibility"]
    assert unclear["visibility"] == {"const": "UNCLEAR"}
    for field in ("observable_state", "selected_frame_id"):
        assert unclear[field] == {"type": "null"}
    assert unclear["gesture_shown"] == {"const": "NONE"}
    assert state["observable_state"]["enum"] and None not in state["observable_state"]["enum"]
    assert gesture["gesture_shown"] == {"const": "CLEAR"}
    for mode in (state, gesture):
        assert mode["visibility"] == {"enum": ["CLEAR", "PARTIAL"]}
        assert mode["selected_frame_id"]["enum"] == list(labels)
    assert all(
        not mode["additionalProperties"] and set(mode["required"]) == set(mode["properties"])
        for mode in modes
    )
