# ANDAAZ

**Learn the moment, not just the recipe.** Play a cooking cue, hear the original
narration, and pause on a selected frame. A timed transcript, spoken measures,
unknown amounts and AI observations stay separate.

The Phase 1 lesson uses 00:00–01:04 of
[Shaai Sattar's Easy Maldivian Dessert Recipe – Maldives Traditional Food](https://www.youtube.com/watch?v=XDcVASDh8WI)
under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/).
The excerpt was resized, transcoded and annotated with automatic captions,
stills and AI observations. It ends after the spice cue, before the original
picture track ends. Keep the credit, links and changes with copies.
[License review and reserved recording](docs/evaluation/source-review.md) ·
[Source manifest](data/sources/mugu-bondibai.json)

## Play locally

From a prepared workspace, run `make view` and open the loopback URL printed
by Vite (usually <http://127.0.0.1:5173>). Select a moment to play its narration,
**View frame** to pause on the chosen still, or **Transcript** to seek by line.
**Source & credits** includes the evidence download. All playback is local.

For a clean checkout, use Python 3.12 with uv, Node 24 with npm, curl, FFmpeg
and ffprobe. This run used Ubuntu 24.04, FFmpeg 6.1.1 with libvpx-vp9 and
libopus, uv 0.13.17 and Node 24.24.0. Run from the repository root.

```sh
make setup
make source
make replay
make view
```

Setup installs locked dependencies with npm lifecycle scripts disabled.
`make source` gets the reviewed original from Wikimedia Commons if missing
and checks size, SHA-256 and Commons SHA-1. `make replay` uses that file and
the [retained model run](docs/evaluation/phase1-result.json) offline. It
checks the excerpt, audio and every candidate against the recorded hashes.
Different encoder builds can change bytes. On a mismatch, use the matching
build or run fresh local processing. A checkout without a generated lesson
shows setup instructions.

## Process the recording again

For fresh inference, have an unauthenticated **local** Ollama instance at
`http://localhost:11434` with `qwen3-vl:4b-instruct` already available.

```sh
make acquire
make process
make vision-check
```

- `make acquire` adds the pinned faster-whisper small.en files from Hugging Face.
  Downloads are explicit and hash-checked. No cloud account or API key is needed.
- `make process` extracts 16 kHz speech, normalizes video and transcribes on CPU.
  Conservative English rules identify cues. Per cue, a tool-free AWS Strands
  agent sends three local images and one quote to Qwen3-VL through Ollama.
  A strict schema admits a candidate and a visual description, or abstention.
  A provider failure is recorded separately and makes the command fail.
- Cached runs reuse validated outputs in `data/processed/`. The optional
  `make vision-check` explicitly runs two live turns with reversed image order.
  Neither workflow invokes Bedrock. [Architecture](docs/decisions/0003-local-evidence.md)
- `frontend/public/lesson/` contains the clip, stills, WebVTT captions,
  `result.json` and `CREDITS.txt`. The browser verifies the clip and selected
  images before showing them. Raw media, generated playback assets, weights
  and review screenshots stay out of Git.

The [development check](docs/evaluation/development.md) recorded eleven
utterances, seven cues, six visual selections and one abstention. The
transcript retains Whisper's spelling of the dish. The heading follows the
title card. A still cannot confirm softness or doneness. No subtitles or
human corrections were substituted. Codex assisted with implementation,
testing and review. Independent evaluation is pending.

## Verify

- `make doctor` reports local harness prerequisites. `make verify` (also
  `make check`) runs Python and frontend lint, formatting, strict types, tests,
  architecture, offline secret patterns and the production build. It runs no
  live inference. `make coverage` enforces the 90% Python gate. `uv build`
  checks Python packaging.
- `make smoke` runs Playwright Chromium separately. If the browser is missing,
  install it with `cd frontend && npx --no-install playwright install chromium`.
  Without a local lesson the tests cover readiness and rejection. Prepare the
  lesson first to exercise playback, captions, integrity, navigation and credits.
- `make security` scans tracked and nonignored candidate files for selected
  patterns. It cannot detect every secret. `make security-audit` explicitly
  contacts the Python and npm vulnerability services. These are separate
  checks. `make eval` and `make release` remain blocked pending approved
  acceptance data and evaluation.
- Run `.venv/bin/python scripts/record.py COMMAND ...` sequentially for real
  outputs in `evidence/` and the [hash-linked ledger](docs/execution-ledger.jsonl).
  Never record credentials. Receipts are unsigned. Only the architecture
  check caches successful verification by source and checker content.

[Current checkpoint](docs/checkpoint.md) · [Task registry](docs/tasks.json) ·
[Harness decisions](docs/decisions/0001-harness.md) · [Hooks review](docs/hooks-review.md)
