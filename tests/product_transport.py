"""Opt-in offline contract check with actual SDK serialization and interrupted transport.

Only the retained demonstration takes represent completed model calls. No model answer
or successful service response is injected by this test.
"""

import asyncio
import base64
import hashlib
import json
import os
import socket
import sys
from collections.abc import Generator
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from types import CodeType
from typing import Any, Never

import httpx
import pytest
from scripts.check_film import COMMAND, TRACE, check_command

from andaaz import strands_local as sdk
from andaaz.alignment import select, unique_fields
from andaaz.contracts import Decision, Sample, Unavailable
from andaaz.evidence import Result
from andaaz.inputs import digest
from andaaz.media import frame_path, read_image
from andaaz.pipeline import LESSON, SNAPSHOT
from andaaz.proof import Proof, sha


@contextmanager
def observed_calls() -> Generator[list[str], None, None]:
    """Record actual starts of the four installed functions, never arguments or return values."""
    from ollama import AsyncClient
    from strands import Agent
    from strands.models.ollama import OllamaModel

    methods = (
        (Agent, "invoke_async"),
        (OllamaModel, "stream"),
        (OllamaModel, "format_request"),
        (AsyncClient, "chat"),
    )
    events: list[str] = []

    def started(code: CodeType, offset: int) -> None:
        events.append(code.co_qualname)

    monitor = sys.monitoring
    tool = 3
    monitor.use_tool_id(tool, "andaaz-offline-test")
    codes: list[CodeType] = []
    try:
        monitor.register_callback(tool, monitor.events.PY_START, started)
        for owner, name in methods:
            code = getattr(owner, name).__code__
            if not isinstance(code, CodeType):
                raise TypeError("no Python code available for the SDK contract")
            codes.append(code)
            monitor.set_local_events(tool, code, monitor.events.PY_START)
        yield events
    finally:
        for code in codes:
            monitor.set_local_events(tool, code, 0)
        monitor.register_callback(tool, monitor.events.PY_START, None)
        monitor.free_tool_id(tool)


def check_request(req: httpx.Request, quote: str, samples: tuple[Sample, ...], model: str) -> None:
    if (
        req.method != "POST"
        or str(req.url) != "http://localhost:11434/api/chat"
        or req.headers.get("content-type") != "application/json"
        or any(k in req.headers for k in ("authorization", "proxy-authorization", "cookie"))
        or req.extensions.get("timeout") != dict.fromkeys(("read", "write", "connect", "pool"), 65)
    ):
        raise ValueError("unexpected request route, authentication or time bound")
    body: dict[str, Any] = json.loads(req.content, object_pairs_hook=unique_fields)
    messages = body.pop("messages")
    expected: dict[str, object] = {
        "model": model,
        "stream": True,
        "tools": [],
        "options": {"num_ctx": 4096, "seed": 0, "temperature": 0.0, "num_predict": 128},
        "format": Decision.model_json_schema(),
    }
    if body != expected or len(messages) != 8:
        raise ValueError("unexpected client payload, schema or limits")
    if messages[0] != {"role": "system", "content": sdk.SYSTEM} or messages[-1] != {
        "role": "user",
        "content": "Match this narrator quote to one image: " + json.dumps(quote),
    }:
        raise ValueError("unexpected instructions or altered quote")
    for i, sample in enumerate(samples):
        label, picture = messages[2 * i + 1 : 2 * i + 3]
        if label != {"role": "user", "content": f"Candidate {sample.frame_id}:"}:
            raise ValueError("candidate label misplaced")
        if (
            set(picture) != {"role", "images"}
            or picture["role"] != "user"
            or len(picture["images"]) != 1
            or hashlib.sha256(base64.b64decode(picture["images"][0], validate=True)).hexdigest()
            != sample.sha256
        ):
            raise ValueError("image order, cardinality or identity changed")


def blocked(*args: object, **kwargs: object) -> Never:
    raise AssertionError("unexpected network or cache operation")


def test_local_wire_contract(monkeypatch: pytest.MonkeyPatch) -> None:
    if os.environ.get("ANDAAZ_OFFLINE_WIRE_CHECK") != "1":
        pytest.fail("Use make product-transport in a clean process")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", blocked)
    monkeypatch.setattr(socket, "getaddrinfo", blocked)
    monkeypatch.setattr("andaaz.alignment.store", blocked)
    proof = Proof.model_validate_json(TRACE.read_bytes())
    check_command(proof, Path(f"evidence/{COMMAND}.txt"))
    assert digest(LESSON / "result.json") == digest(SNAPSHOT)
    result = Result.model_validate_json(SNAPSHOT.read_bytes())
    # Use the locked identity. Never contact the model inventory.
    monkeypatch.setattr(sdk, "local_identity", lambda: proof.provider)
    captured: list[httpx.Request] = []

    async def stop_at_transport(
        transport: httpx.AsyncHTTPTransport, request: httpx.Request
    ) -> Never:
        captured.append(request)
        if len(captured) > 1:
            raise AssertionError("unexpected transport retry")
        if fail_timeout:
            raise httpx.ReadTimeout("offline contract probe")
        raise httpx.RemoteProtocolError("offline contract probe")

    monkeypatch.setattr(httpx.AsyncHTTPTransport, "handle_async_request", stop_at_transport)
    print("OFFLINE. SDK serialization only. No connection, inference or returned model answer.")
    print(proof.provider.route, version("ollama"), "HTTPX", version("httpx"), proof.provider.model)
    bodies: list[str] = []
    with TemporaryDirectory() as temp, observed_calls() as calls:
        sandbox = Path(temp)
        for n, moment in enumerate(result.moments, 1):
            line = result.transcript.utterances[moment.utterance_index]
            for sample in moment.candidates:
                path = frame_path(sandbox, sample.at_ms)
                data = read_image(frame_path(LESSON, sample.at_ms))
                assert hashlib.sha256(data).hexdigest() == sample.sha256
                if path.exists():
                    assert digest(path) == sample.sha256
                else:
                    path.write_bytes(data)
            for reverse in (False, True) if moment.cue == "hydrate" else (False,):
                captured.clear()
                calls.clear()
                fail_timeout = not reverse
                source = moment.candidates[::-1] if reverse else moment.candidates
                samples = tuple(
                    Sample.model_validate(s.model_dump() | {"frame_id": k})
                    for k, s in zip("ABC", source, strict=True)
                )
                provider = sdk.StrandsLocal()
                decision, _, attempts = asyncio.run(select(provider, sandbox, line, samples))
                assert calls == [
                    "Agent.invoke_async",
                    "OllamaModel.stream",
                    "OllamaModel.format_request",
                    "AsyncClient.chat",
                ]
                assert isinstance(decision, Unavailable)
                assert decision.reason == ("timeout" if fail_timeout else "provider_error")
                assert attempts == len(provider.turns) == len(captured) == 1
                turn = provider.turns[0]
                assert turn.stop == ("timeout" if fail_timeout else "error")
                assert turn.raw_sha256 is turn.input_tokens is turn.output_tokens is None
                assert turn.cycles == 0 and not list(sandbox.glob("vision-*"))
                assert (
                    turn.agent == proof.forward.turn.agent
                    and turn.adapter == proof.forward.turn.adapter
                )
                assert turn.quote_sha256 == sha(line.text)
                assert turn.image_sha256 == tuple(s.sha256 for s in samples)
                check_request(captured[0], line.text, samples, proof.provider.model)
                if moment.cue == "hydrate":
                    filmed = proof.reversed.turn if reverse else proof.forward.turn
                    assert turn.image_sha256 == filmed.image_sha256
                    assert turn.quote_sha256 == filmed.quote_sha256
                    # Keep the labels and alter only the order of two image bodies in memory.
                    req = captured[0]
                    altered = json.loads(req.content)
                    messages = altered["messages"]
                    messages[2], messages[4] = messages[4], messages[2]
                    swapped = httpx.Request(
                        "POST", req.url, json=altered, extensions=req.extensions
                    )
                    with pytest.raises(ValueError, match="image order"):
                        check_request(swapped, line.text, samples, proof.provider.model)
                body_hash = hashlib.sha256(captured[0].content).hexdigest()
                bodies.append(body_hash)
                print(
                    n,
                    "reversed" if reverse else "forward",
                    [s.at_ms for s in samples],
                    "ms",
                    decision.reason,
                    "serialized SHA-256",
                    body_hash,
                )
    assert len(set(bodies)) == len(bodies) == 8
    print("Installed Python call order for each input", " -> ".join(calls))
    print("Both in-memory probes with displaced image bytes rejected.")
    print(
        "7 unique recorded inputs plus 1 recorded reverse order. Each transport stopped once, zero cache writes."
    )
