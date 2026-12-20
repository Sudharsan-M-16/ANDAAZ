# ANDAAZ Ultimate

Turn a cooking recording into a searchable, multilingual collection of source passages, measured ingredients and visual checkpoints. Follow the exact words and timestamps or leave uncertain details unresolved.

**Development snapshot** · [Open the local guide](docs/private.md) · [Explore the library](docs/library.md) · [Check the 35 targets](docs/evaluation/product/ultimate-distances.md) · [Frozen competition release](https://github.com/Sudharsan-M-16/ANDAAZ/tree/winter-hacks-2026-rc1)

The competition submission stays on RC1. The Ultimate results use development inputs. Some acceptance checks require local recordings, models or independent reviewers. The repository does not include the private working directory. Live AWS inference is disabled.

This source snapshot omits private development history. Two failed commands have public copies with checkout paths removed. Each retains its original output digest. Their references, the receipt chain and its pinned digest reflect those two substitutions. Successful receipts are unchanged. See [the original RC1 exposure review](docs/evaluation/product/disclosure.md) for historical paths already present in RC1.

**Learn the moment, not just the recipe.**

> **Development notes** · [Release decision and architecture](docs/evaluation/product/report.md) · [33 quality decisions](docs/evaluation/product/quality.md) · [Separate preview](docs/evaluation/product/build.md)
>
> Keep the Winter Hacks submission at `winter-hacks-2026-rc1` (`2534408`).
> The experiments and the private preview have no independent promotion result.
> Use the original kit and film together. Do not publish this branch as RC1.
> On the production machine open `artifacts/product/ANDAAZ-review.html` in Edge
> to play the original film, compare the three development recordings and
> filter the quality matrix. **Prepare submission** contains the verified RC1
> text. [Public RC1 and owner checklist](docs/evaluation/product/publication.md)
> · [Offline page checks](docs/evaluation/product/report.md#owner-review-page)
> · [Private transcript and measurement exports](docs/evaluation/product/statements.md)
> · [Review individual cue cards offline](docs/evaluation/product/card-reader.md)
> · [Review, play and withdraw the licensed offline lesson](docs/evaluation/product/demo-scope.md)

A first-time cook preparing a winter gathering hears “stir in the sugar.”
What did that look like? How much sugar? ANDAAZ lets the learner replay the
pour and see why that spoken line leaves the amount unknown.

This local, read-only cookbook contains two licensed teaching excerpts.
Mugu Bondibai is the featured lesson. Jollof rice is the held-out field test.
The winter story is the learner's gathering. The recordings are credited
works by independent creators and the excerpts omit parts of the recipes.

**Winter Hacks review** · [What the judges see](docs/submission/README.md) · [2:53 film and capture evidence](docs/release/film.md) · [Strands run](docs/evaluation/aws-execution.md) · [Evaluation](docs/evaluation/report.md)

The local film shows a fresh Strands command at **1:36**. Reversing the three
inputs changed the answer from C to A while preserving the same water pour.
[Inspect the original command output](evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt)
or run `make film-receipts` after setup. The site replays an earlier run.
The code repository contains the scripts and hashes. The full film and
playable archive are separate local artifacts.

## Try it

With the **playable archive**, extract the zip, run `node play.mjs` from
the extracted folder and open **http://127.0.0.1:5174/**. Node 24 is
sufficient. No accounts, models, credentials or network downloads are
needed for this route. With the **source**, follow the setup section below.

1. Open Mugu Bondibai. Select **Add lentils and water**. A card pauses
   two seconds before the selected picture. **Play cue** starts at the words.
2. Choose **View frame** to pause at 30.750 s. Compare the three candidates.
   **Earlier and selected** puts the lentils beside the water pour.
3. Choose **Stir in the sugar**. A visible pour supplies no measurement.
   On **Mix for a minute**, the model abstained. The words remain available.
4. Open **Evidence**. Inspect the two actual Strands responses, then replay
   the water pour. Compare the field test with both baselines and inspect
   the tomato paste error in the Jollof footage.

Cards, transcript, numbered markers and dialogs work with the keyboard.
The browser verifies short clips, captions and stills in full before use.
Source times in the result are absolute. The player subtracts 119 seconds
for Jollof. The words are a fallible English ASR transcript. A still can
show a stream of liquid but cannot establish taste, doneness or safe handling.

## Build both lessons from source

Tested in Ubuntu 24.04 on WSL2 with Python 3.12.16, uv 0.13.17, Node
24.24.0, npm, Git, Make, curl and FFmpeg/FFprobe 6.1.1-3ubuntu5. The build
needs libvpx-vp9, libopus and libx264. Use the repository root.

```sh
make setup
make sources
make archive
make view
```

Open **http://127.0.0.1:5173/**. In Windows Edge on WSL use
`make view-windows` instead of the last command and open port 5174.
[Windows troubleshooting](docs/windows.md). Ctrl+C stops the local viewer.

- Setup installs the locked dependencies with npm lifecycle scripts disabled.
  `make sources` downloads the two originals from Commons if missing and
  checks size, SHA-256 and Commons SHA-1. Allow about 343 MB for these files.
- `make archive` uses the [recorded development result](docs/evaluation/phase1-result.json)
  and [held-out result](evals/results/result.json). FFmpeg regenerates media.
  No inference runs. Other encoder builds can produce different bytes.
  On mismatch use the recorded FFmpeg build or the verified playable archive.
  Never replace checksums to make a changed lesson pass.
- A checkout without playback media displays setup instructions.
  `make aws-check` and `make study-check` work without those media after setup.

## Where AWS runs

![A quote and three stills go to a local Strands agent. Ollama serves Qwen3-VL. ANDAAZ checks the decision, then the learner can replay the source.](docs/submission/architecture.svg)

**AWS Strands Agents** is the AWS open-source component. The
[adapter](src/andaaz/strands_local.py) creates a new tool-free agent for
each turn. Strands dispatches the text and three images through
`OllamaModel`, streams the response, limits execution and returns usage.
[Validation](src/andaaz/alignment.py) admits a candidate letter and bounded
visible description or abstention. The application resolves the timestamp.
No AWS cloud services, credit consumption or paid APIs are required.
[SDK role, raw receipts and reproducible proof](docs/evaluation/aws-execution.md).

### Explicit live inference

Use an unauthenticated local Ollama instance on `http://localhost:11434`
with [qwen3-vl:4b-instruct](https://ollama.com/library/qwen3-vl:4b-instruct),
digest beginning `84f7ed8042fa`. The recording environment used Ollama
0.40.23 and an RTX 4070. The exact [provider contract](docs/evaluation/strands-proof.json)
must match. Keep credentials out of this environment.

- `make acquire` downloads and verifies the pinned small.en weights and
  development source. `make process` runs or reuses the development pipeline.
  It writes local playback assets. Restore the pinned version with
  `make archive` before packaging. New model choices can vary.
- `make vision-check` on the restored archive deliberately sends two
  fresh local turns with reversed frame order and writes a new private
  trace. The offline gate verifies the preserved calls without rerunning them.
- [Process another authorized recording](docs/private.md) into a private,
  self-contained HTML lesson. No public upload interface exists.
  [Record a correction](docs/decisions/0005-owner-review.md) with a named
  reviewer and a revision check. History is separate from speech and the site.

## Where it failed

On a single 120-second held-out excerpt, ANDAAZ found **6 of 14** provisional
instructions. One of the three candidate images was inside the target for
3 of those 6. The nearest-time baseline hit 3/6, ANDAAZ 2/6. Both hit 4/6
with two seconds of tolerance. The text-only control received no frames.
The model described grains in a picture of tomato paste. A valid reference
does not guarantee a correct description.

The references are AI-assisted, frozen before inference and lack independent
human review. The report covers all misses, controls, timing, quantities and
resource limits. [Report](docs/evaluation/report.md) · [Protocol](docs/evaluation/protocol.md)
· [Per-case data](evals/results/per_case.csv) · [Run](evals/results/run.json).
Do not rerun the held-out trial. `make score` needs the original private
labels. `make worksheet` can prepare an unmarked worksheet for a new reviewer.

## Verification

```sh
make verify
make coverage
(cd frontend && npx --no-install playwright install chromium)
make candidate
make security-audit
uv build --offline
```

The browser installation is only needed when missing. `make verify` runs
lint, formatting, strict types, tests, architecture, a secret pattern scan,
the mandatory Strands proof, saved study check and production build.
`make candidate` also requires the two real lessons, browser flows, coverage
and the exact approved asset inventory. `make screenshots` captures both
desktop and phone layouts. `make edge-check` uses local Windows Node and Edge.
`make security-audit` queries current advisory databases separately.

`make mounted-check` tests a signed-out production build below a folder, delayed
loading, range requests and an empty-cue fixture. It uses the local development
lesson, FFmpeg and Chromium. The [playback report](docs/evaluation/product/mounted.md)
describes the two tested widths. Keep a trailing slash before hash links such as
`/family/recipes/#lesson/2`. Existing frozen previews require their recorded revision.

On a Git checkout with warm dependency caches, verified originals and a
built candidate, `make clean-check` makes a temporary local clone and
compares every regenerated file. No model cache is copied. The original
`make eval` and `make release` gates remain blocked without an independently
approved acceptance set. The provisional study and local candidate are
separate. The [release log](docs/release/README.md) records a previous hosted workflow.
Check the exact revision before relying on it. [Packaging](docs/submission/packaging.md)
describes the offline handoff, signed-out checks and remaining owner steps.

## Credits and provenance

[Third-party notices](THIRD_PARTY_NOTICES.md) include both source recordings
and the organizer's *Andaaz Se* prompt. ChatGPT helped with pre-event planning.
OpenAI Codex assisted implementation, testing, provisional annotation, review,
documentation and demo production. The runtime uses local open models.
The [checkpoint](docs/checkpoint.md) links to exact local execution receipts.
The [competition overview](https://www.wemakedevs.org/aws/winter) and
[rules](https://www.wemakedevs.org/aws/winter/rules) govern participation.
