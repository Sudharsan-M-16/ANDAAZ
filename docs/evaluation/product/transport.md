# AWS Strands Agents and the local inference request

**Technical gate retained.** The [official Winter Hacks brief](https://www.wemakedevs.org/aws/winter) lists Strands Agents for local use. The [rules](https://www.wemakedevs.org/aws/winter/rules) require showing where AWS runs in the video. Watch the original `ANDAAZ.mp4` at **1:36.48–1:58.64**. The Mugu Bondibai example runs through the local AWS open-source SDK. No managed AWS service or service expenditure is claimed. Personal eligibility and public submission still require owner action.

## What actually completed

[Recorded command](../../../evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt) · [Structured turns](../../release/film-proof.json) · [Film capture checks](../../release/film.md) · [Original seven calls](../../../evidence/22363179c6a7ddfe0f6e664c9ad040d774f1ec3ac3994a37a59985eef44ad9cb.txt)

The film shows two fresh, successful invocations recorded during production. The quote stays fixed. Reversing the input changes the answer letter. Both orders resolve to the same image. Values below are from those filmed turns. The prior probe in the [technical viewer](../aws-execution.md) has its own timings.

| Candidate times A, B, C in ms | SDK cycles | Input / output tokens | SDK time | Chosen | Source |
| --- | ---: | --- | ---: | --- | --- |
| 26625, 29375, 30750 | 1 | 3439 / 38 | 10,184 ms | C | 30.750 s |
| 30750, 29375, 26625 | 1 | 3439 / 38 | 2,459 ms | A | 30.750 s |

[ANDAAZ](../../../src/andaaz/alignment.py) validates local JPEG identity and time, handles the cache and controls attempts. [The adapter](../../../src/andaaz/strands_local.py) passes the quote and three labelled JPEG byte blocks to a tool-free Strands agent. Strands Agents 1.70.0 owns the agent turn, request formatting through its Ollama model adapter, response streaming, turn limits and usage accounting. The Ollama Python client sends the formatted request to local Ollama. Qwen3-VL 4B Instruct performs visual inference. ANDAAZ checks the closed decision, resolves the source time and preserves unknowns. A transport failure stops the attempt. An invalid decision allows at most one further attempt. The public player reads verified saved results.

## What the additional offline test proves

[Opt-in test](../../../tests/product_transport.py) · [First request digests](../../../evidence/4f0acbdd16c9b518e02b97e222ee5b8433c85ccf7e7cd13d4b0703300d9a37a7.txt) · [Call order and failure checks](../../../evidence/2446a1fcfb419621dd2d98d3a9977b1a3cdb3a4b8b0fd5a5e7d062641483f8f8.txt)

All seven approved development inputs, including the original abstention, and the reverse order for the film cue went through the actual request code. Raw prompts, media and headers stay out of the receipt. The command starts in a clean environment, disables socket connections and DNS in the test, replaces inventory lookup with the verified film identity, and interrupts HTTPX immediately before transport. It does not supply a model answer, invoke a server or use an account.

Python 3.12 function-start events recorded this sequence once for each of the eight inputs. The monitored functions themselves were left intact.

| Observed function | Role in this test |
| --- | --- |
| `strands.agent.agent.Agent.invoke_async` | Starts processing the multimodal content blocks. |
| `strands.models.ollama.OllamaModel.stream` | Opens the adapter's streaming path. |
| `strands.models.ollama.OllamaModel.format_request` | Converts labelled text and image blocks into the provider message structure. |
| `ollama.AsyncClient.chat` | Serializes the local chat request through its Python client and HTTPX. |

The captured POST was addressed to `http://localhost:11434/api/chat`. Checks required the exact system message, quoted utterance, model, schema, streaming, empty tool list, no authorization or cookie headers, a 65-second client timeout, 4096 context slots, 128 output tokens, seed zero and temperature zero. Each of 24 image positions, covering 21 original JPEG inputs plus three in reverse order, decoded to the expected SHA-256. All eight body digests matched the earlier run before function monitoring. The original filmed traces record input and response hashes. The complete HTTP body digests belong only to this later offline check.

* Both copies with image bytes deliberately exchanged under unchanged labels were rejected by the test checker.
* Seven induced read timeouts and one induced protocol error produced eight unavailable outcomes with one attempt apiece. No retry, cached answer, token count or completed SDK cycle was recorded. These failures are test conditions. They do not change the historical calls or the evaluation.
* An instrumented request confirms responsibility at the client boundary. It cannot independently attest the original server execution, prove correct interpretation or estimate accuracy. The separate [position study](order.md) retained the same image in only 8/14 pairs.

## Reproduction

From `product/ultimate` in a full checkout containing RC1, use the pinned environment, Python 3.12, the approved original and the [replayed lesson](../development.md). Run `make product-transport`. This command checks the relevant adapter, contracts, proof, film checker and dependency lock against RC1. It never contacts Ollama. The source media and generated lesson remain local. A checkout lacking them must first reproduce the approved development lesson. This test is separate from ordinary CI and the published RC1 tree.

The original RC1 commands `make aws-check` and `make film-receipts` check the recorded runs offline. For an explicitly authorized fresh inference challenge on the original machine, follow the [live probe instructions](../aws-execution.md#recheck). No fresh inference is required to verify the stored records.
