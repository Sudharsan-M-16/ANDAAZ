<div align="center">

# ANDAAZ

**Learn the moment, not just the recipe.**

Evidence-grounded multimodal AI that links spoken cooking instructions to the exact moments in the original video, and says so when the evidence is not enough.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-frontend-3178C6?logo=typescript&logoColor=white)
![AWS Strands Agents](https://img.shields.io/badge/AWS-Strands%20Agents-FF9900?logo=amazonaws&logoColor=white)
![AWS Amplify](https://img.shields.io/badge/AWS-Amplify-FF9900?logo=awsamplify&logoColor=white)
![License](https://img.shields.io/badge/License-Apache%202.0-blue)

[**Live demo (AWS Amplify)**](https://andaaz-rc1.amplify.app) · [**Watch the 3-minute video**](https://youtu.be/HV5sNY6ogG8) · [GitHub Pages mirror](https://sudharsan-m-16.github.io/ANDAAZ/)

<img src="docs/assets/interface-illustration.svg" alt="Illustration of the ANDAAZ lesson view: a source video, a list of cooking moments and a source-linked instruction" width="760">

<sub>Interface illustration. See the live demo for the real application.</sub>

</div>

---

## The problem

Experienced cooks teach by what they see, hear and feel: "cook until it looks like this", "add water until it feels right", "wait until the oil separates". A recipe reduces that to a line of text, and an ordinary cooking video leaves the learner to guess which moment the cook meant.

A beginner hears "stir in the sugar" and is left asking what it looked like and how much was added.

## What ANDAAZ does

ANDAAZ turns a cooking video into an interactive lesson in which every instruction is tied to its source:

- **Timed transcript.** Speech is transcribed with timestamps.
- **Candidate moments.** Frames around each spoken instruction are extracted as visual evidence candidates.
- **Grounded selection.** An AWS Strands agent looks at the quote and three candidate images and picks the one that best shows the action, or abstains.
- **Validation.** The application checks the agent's answer, resolves the timestamp itself and accepts only a valid candidate and a bounded visible description.
- **Honest unknowns.** If a pour shows no measurement, the lesson says the amount is unknown. If the evidence is weak, the model abstains and the words remain available.
- **Replayable.** Learners can jump to the original moment and compare earlier and selected frames side by side.

**Who it is for:** beginner and home cooks, culinary students, food educators, and families preserving recipes that were never written down.

## Try it in 60–90 seconds

Open the [live demo](https://andaaz-rc1.amplify.app) and:

1. Open **Mugu Bondibai** and select **Add lentils and water**. Press **Play cue** to start at the spoken words.
2. Choose **View frame**. The video pauses at 30.750 s. Compare the three candidates, then try **Earlier and selected** to see the lentils beside the water pour.
3. Choose **Stir in the sugar**. A visible pour does not establish an amount, so the lesson says so.
4. Open **Mix for a minute**. The model abstained here.
5. Open **Evidence** to read the two recorded Strands responses, replay the water pour and see the Jollof rice field test, including the tomato paste error.

Cards, transcript, numbered markers and dialogs all work with the keyboard.

> **What the hosted site is.** The public site replays preprocessed results for two licensed teaching excerpts. It does not run inference and cannot process an arbitrary video. The video-processing pipeline described below runs locally.

## Architecture

```mermaid
flowchart LR
    A[Cooking video] --> B[FFmpeg: audio extraction and media normalisation]
    B --> C[faster-whisper: timed transcript]
    C --> D[Instruction detection]
    D --> E[Candidate frame generation: three frames per instruction]
    E --> F[AWS Strands Agents SDK]
    F <--> G[Ollama + Qwen3-VL]
    F --> H[Evidence validation: candidate, description, abstention]
    H --> I[Lesson data with source timestamps]
    I --> J[Interactive player, TypeScript]
    J --> K[AWS Amplify hosting]
```

The Strands [adapter](src/andaaz/strands_local.py) creates a new tool-free agent for each turn and sends the text and three images through `OllamaModel`. [Validation](src/andaaz/alignment.py) admits only a candidate letter with a bounded visible description, or an abstention.

## Technology stack

| Layer | Tools |
|---|---|
| Video and audio | FFmpeg, FFprobe |
| Speech recognition | faster-whisper (`small.en`) |
| Agent framework | AWS Strands Agents SDK |
| Model runtime | Ollama, `qwen3-vl:4b-instruct` |
| Pipeline | Python 3.12, uv |
| Frontend | TypeScript, React |
| Testing | pytest, Playwright, strict type checks, lint |
| Hosting | AWS Amplify (replay site), GitHub Pages (mirror) |

## How AWS is used

| Component | Status |
|---|---|
| **AWS Strands Agents SDK** | Used. It orchestrates visual evidence selection through `OllamaModel`. |
| **Local multimodal inference** | Used. Strands calls Qwen3-VL served by a local Ollama instance. No paid API is called. |
| **AWS Amplify** | Used for hosting the public replay site (`ap-southeast-2`, Sydney). |
| **AWS CLI** | Used in the development and deployment workflow. |
| **Amazon Bedrock** | Explored only. **There is no live Bedrock inference in this release.** |

**Strands evidence.** The film shows a fresh Strands command at 1:36. Reversing the order of the three input images changed the selected answer from C to A while the same water pour was identified. This indicates the selection depends on the images and not on a fixed answer. [Original command output](evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt) · [SDK role and raw receipts](docs/evaluation/aws-execution.md)

## Evaluation

The evaluation is small and provisional. We report it as measured, including where ANDAAZ did not beat the baseline.

**Held-out test:** one 120-second excerpt of Jollof rice, not used during development.

| Measure | Result |
|---|---|
| Instructions found | 6 of 14 provisional reference instructions |
| Target frame present among the three candidates | 3 of those 6 |
| Nearest-time baseline, exact target | 3 / 6 |
| ANDAAZ selection, exact target | 2 / 6 |
| Both methods with 2 s tolerance | 4 / 6 |
| Text-only control | Received no frames, so it cannot select visual evidence |

**What this does and does not show**

- ANDAAZ did **not** outperform the nearest-time baseline on this sample. Model superiority is not established.
- A valid reference does not guarantee a correct description. The model described grains in a picture of tomato paste.
- The reference annotations are AI-assisted, were frozen before inference and have no independent human review.
- This is a single excerpt, so the numbers are indicative and not statistically meaningful.

Details: [Report](docs/evaluation/report.md) · [Protocol](docs/evaluation/protocol.md) · [Per-case data](evals/results/per_case.csv) · [Run](evals/results/run.json). Do not rerun the held-out trial.

## Quick start

**Option A: playable archive (no accounts, models or downloads).** Extract the zip, then:

```bash
node play.mjs
```

Open http://127.0.0.1:5174/ (Node 24 is sufficient).

**Option B: build from source.**

```bash
make setup
make sources
make archive
make view
```

Open http://127.0.0.1:5173/. This needs about 343 MB for the source recordings and the tools listed in the stack. Windows users: see [docs/windows.md](docs/windows.md). Live inference with a local Ollama instance and processing your own authorized recording are described in the [setup notes](docs/private.md).

## Engineering and verification

```bash
make verify          # lint, formatting, strict types, tests, architecture, secret scan, Strands proof, build
make coverage
make candidate       # real lessons, browser flows, coverage, asset inventory
make security-audit  # current advisory databases
```

Checksums are verified for both source recordings. Playback media is verified in the browser before use. Never replace a checksum to make a changed lesson pass.

## Privacy and limits

- No public upload interface exists. Private recordings are processed locally into self-contained lessons ([guide](docs/private.md)).
- The words are a fallible English ASR transcript.
- A still can show a stream of liquid but cannot establish taste, doneness or safe handling.
- The public lessons are excerpts and omit parts of the recipes.

## Roadmap (not implemented in this release)

- Larger held-out evaluation with independent human annotation.
- Better candidate generation and temporal reasoning.
- Multilingual speech, including Tamil.
- Optional managed cloud inference, for example Amazon Bedrock, with strict cost controls.
- Owner correction workflow and shareable private lessons.

## Credits, licence and provenance

Both lessons use credited recordings by independent creators. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md), which also credits the organizer's *Andaaz Se* prompt. Released under the [Apache-2.0 licence](LICENSE).

**AI-assisted development.** ChatGPT helped with pre-event planning. OpenAI Codex assisted implementation, testing, provisional annotation, review, documentation and demo production. The runtime uses local open models. [Checkpoint](docs/checkpoint.md)

Built for [Winter Hacks 2026](https://www.wemakedevs.org/aws/winter) ([rules](https://www.wemakedevs.org/aws/winter/rules)).
