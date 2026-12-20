"""Research-only dispatcher for the paired local trials. Leave the RC1 adapter frozen."""

import hashlib
import json
import os
from asyncio import CancelledError
from datetime import UTC, datetime
from http.client import HTTPConnection
from importlib.metadata import version
from time import perf_counter_ns
from typing import Literal

from andaaz.contracts import ProviderInfo, Record
from andaaz.strands_local import (
    CONTEXT,
    HOST,
    MAX_TOKENS,
    MODEL,
    PROMPT_VERSION,
    Turn,
    vision_config,
)

LARGE_MODEL = "qwen3-vl:8b-instruct"
REVIEWED = {
    MODEL: "84f7ed8042fa7cdbd902f7dcb7d0370e032095047cc3244179f263b77b5bc318",
    LARGE_MODEL: "70e58e37beb15464e19aa903dedb2cba828b89c0fb186f75ff2738c7347b96eb",
}


def local_identity(name: str = MODEL) -> ProviderInfo:
    if name not in REVIEWED:
        raise ValueError("model has not been reviewed")
    if "OLLAMA_API_KEY" in os.environ:
        raise ValueError("local inference requires an unauthenticated Ollama client")
    connection = HTTPConnection("localhost", 11434, timeout=5)
    try:
        connection.request("GET", "/api/tags")
        response = connection.getresponse()
        data = response.read(65_537)
        if response.status != 200 or len(data) > 65_536:
            raise ValueError("local model inventory unavailable")
        for model in json.loads(data)["models"]:
            if model["name"] == name and "vision" in model["capabilities"]:
                return ProviderInfo(
                    route=f"strands-agents {version('strands-agents')} / Ollama",
                    model=name,
                    digest=model["digest"],
                    prompt_version=PROMPT_VERSION,
                    config_sha256=vision_config(),
                )
    finally:
        connection.close()
    raise ValueError("required local vision model is unavailable")


async def dispatch(
    name: str,
    text: str,
    images: tuple[bytes, ...],
    system: str,
    schema: type[Record],
    turns: list[Turn],
    *,
    task: str | None = None,
    structured: bool = False,
) -> str:
    """One bounded Strands turn, with an isolated context and ordered image ledger."""
    if name not in REVIEWED or len(images) not in (0, 1, 3) or "OLLAMA_API_KEY" in os.environ:
        raise ValueError("unapproved local inference route")
    # Import only for explicit processing, after checking local-only prerequisites.
    from httpx import HTTPError, TimeoutException
    from ollama import ResponseError
    from strands import Agent
    from strands.models.ollama import OllamaModel
    from strands.types.content import ContentBlock
    from strands.types.exceptions import (
        ContextWindowOverflowException,
        MaxTokensReachedException,
    )

    model = OllamaModel(
        host=HOST,
        model_id=name,
        ollama_client_args={"timeout": 65, "trust_env": False, "follow_redirects": False},
        temperature=0.0,
        max_tokens=MAX_TOKENS,
        options={"num_ctx": CONTEXT, "seed": 0},
        additional_args={"format": schema.model_json_schema()},
    )
    agent = Agent(
        model=model,
        system_prompt=system,
        tools=[],
        callback_handler=None,
        retry_strategy=None,
        context_manager=False,
    )
    blocks: list[ContentBlock] = []
    for label, image in zip("ABC"[: len(images)], images, strict=True):
        blocks.append({"text": f"Candidate {label}:"})
        blocks.append({"image": {"format": "jpeg", "source": {"bytes": image}}})
    question = {
        0: "Transcript with word IDs: ",
        1: "Check the statement on the photograph: ",
        3: "Match this narrator quote to one image: ",
    }[len(images)]
    blocks.append({"text": (task or question) + (text if structured else json.dumps(text))})
    started = datetime.now(UTC).isoformat(timespec="milliseconds")
    before = perf_counter_ns()
    status: Literal["end_turn", "incomplete", "timeout", "error"] = "error"
    raw_sha = None
    tokens_in = tokens_out = None
    cycles = 0
    try:
        result = await agent.invoke_async(blocks, limits={"turns": 1, "output_tokens": MAX_TOKENS})
        usage = result.metrics.accumulated_usage
        cycles = result.metrics.cycle_count
        tokens_in = usage.get("inputTokens")
        tokens_out = usage.get("outputTokens")
        if result.stop_reason != "end_turn":
            status = "incomplete"
            raise ValueError("incomplete model answer")
        status = "end_turn"
        raw = str(result)
        raw_sha = hashlib.sha256(raw.encode()).hexdigest()
        return raw
    except CancelledError:
        status = "timeout"
        raise
    except TimeoutException as error:
        status = "timeout"
        raise TimeoutError("local request timed out") from error
    except (HTTPError, ResponseError) as error:
        raise OSError("local inference failed") from error
    except (ContextWindowOverflowException, MaxTokensReachedException) as error:
        status = "incomplete"
        raise ValueError("incomplete model answer") from error
    finally:
        turns.append(
            Turn(
                started=started,
                agent=f"{type(agent).__module__}.{type(agent).__name__}",
                adapter=f"{type(model).__module__}.{type(model).__name__}",
                quote_sha256=hashlib.sha256(text.encode()).hexdigest(),
                image_sha256=tuple(hashlib.sha256(image).hexdigest() for image in images),
                raw_sha256=raw_sha,
                stop=status,
                cycles=cycles,
                input_tokens=tokens_in,
                output_tokens=tokens_out,
                elapsed_ms=(perf_counter_ns() - before) // 1_000_000,
            )
        )
