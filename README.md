<div align="center">

<h1><picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/assets/wordmark-dark.svg">
  <img src="docs/assets/wordmark-light.svg" width="286" alt="ANDAAZ">
</picture></h1>

**Learn the moment, not just the recipe.**

ANDAAZ turns cooking videos into interactive lessons. Hear the cook’s words, compare the pictures and replay the moment a dish starts to change.

[**Open the live demo**](https://andaaz-rc1.amplify.app/) · [**Watch the film (2:53)**](https://youtu.be/HV5sNY6ogG8) · [GitHub Pages mirror](https://sudharsan-m-16.github.io/ANDAAZ/)

[![AWS Amplify · Static replay](docs/assets/amplify.svg)](https://andaaz-rc1.amplify.app/)

[![Mugu Bondibai lesson paused as water pours into the lentils, with the cook’s words, spoken amounts and seven navigable moments](docs/assets/screenshots/lesson.png)](https://andaaz-rc1.amplify.app/#lesson/2)

*Shaai Sattar’s Mugu Bondibai · Water pour at 00:30.750 · [Watch this moment](https://andaaz-rc1.amplify.app/#lesson/2)*

[Walkthrough](#a-minute-in-the-kitchen) · [Architecture](#architecture) · [Results](#what-the-model-missed) · [Run locally](#run-locally) · [Verification](#verification)

</div>

## A minute in the kitchen

“Stir in the sugar.” The cook showed the quantity on an earlier slide. Here you can see the pour, but the spoken line gives no amount. **What can a learner check for themselves?**

For a first-time cook, a student or a family passing on a dish, the useful detail might be how thick the pudding looks as the spoon moves. ANDAAZ keeps the original video beside the transcript, separates spoken measurements from visual observations and lets you check the model’s choice against its alternatives.

**The public demo replays two preprocessed, licensed excerpts.** It needs no account and accepts no uploads. Transcription and model inference run locally when preparing lessons.

| Try this in 60–90 seconds | What to look for |
|---|---|
| 1. Open [Mugu Bondibai](https://andaaz-rc1.amplify.app/#lesson/2) and press **Play cue**. | The cook specifies one cup of lentils and two and a half cups of water. |
| 2. Choose **View frame** → **Compare 3 frames** → **Earlier and selected**. | Lentils at 29.375 s, then water at 30.750 s. Select either picture to seek. |
| 3. Choose **Stir in the sugar**, then **Mix for a minute**. | The first line leaves the amount unknown. On the second, the model chose no picture. The speech is still playable. |
| 4. Open [Evidence](https://andaaz-rc1.amplify.app/#evidence) → **Inspect the execution record**. | Compare the two recorded responses. Then [inspect the tomato paste error](https://andaaz-rc1.amplify.app/#held-out/5). |

Use **Tab** and **Enter** to navigate the cards, transcript and numbered markers. **Esc** closes the comparison. [Film captions](docs/submission/ANDAAZ.en.srt)

| Earlier and selected | Inspect the evidence |
|---|---|
| [![Two views 1.375 seconds apart show lentils followed by the water pour](docs/assets/screenshots/frame-comparison.png)](docs/assets/screenshots/frame-comparison.png) | [![The same images in reverse order, with the two recorded Strands responses expanded](docs/assets/screenshots/evidence.png)](docs/assets/screenshots/evidence.png) |

<details>
<summary>Watch the interaction, see the phone layout and inspect an abstention</summary>

The sequence below follows the deployed player from the cookbook to the comparison and saved evaluation. It uses timed browser captures. The [film](https://youtu.be/HV5sNY6ogG8) includes sound and captions.

![Cookbook, water cue, candidate comparison, speech-only cue and evidence review](docs/assets/demo.gif)

<table>
<tr><th>Speech remains available when the model abstains</th><th>Phone layout</th></tr>
<tr><td width="74%"><img src="docs/assets/screenshots/abstention.png" alt="Mix for a minute is labelled Speech only. The player offers the original speech without a proposed visual match."></td><td><img src="docs/assets/screenshots/mobile.png" width="230" alt="The same water cue in a 390-pixel-wide mobile viewport, with controls, transcript and observation stacked."></td></tr>
</table>

</details>

## Architecture

```mermaid
flowchart LR
    subgraph prep["1 · Local processing"]
        direction TB
        M["Authorized video<br/>FFmpeg extracts audio"] --> T["faster-whisper<br/>Timed transcript"]
        T --> F["Detect instructions<br/>Sample three frames"]
    end
    subgraph reason["2 · Local inference"]
        direction TB
        A["AWS Strands Agents<br/>Quote + three frames"] --> O["Ollama · Qwen3-VL<br/>Choose or abstain"]
        O --> C["Validate and build<br/>a timed lesson"]
    end
    subgraph site["3 · Static hosting"]
        direction TB
        S["AWS Amplify<br/>GitHub Pages mirror"] --> B["React player<br/>Video, captions, stills"]
        B --> R["Replay speech<br/>Compare frames"]
    end
    prep --> reason
    reason --> site
    classDef local fill:#e9eee4,stroke:#738572,color:#243d30
    classDef publicSite fill:#fff1e8,stroke:#bd704e,color:#763117
    class M,T,F,A,O,C local
    class S,B,R publicSite
    style prep fill:transparent,stroke:#8c9988
    style reason fill:transparent,stroke:#8c9988
    style site fill:transparent,stroke:#bd704e
```

### Technology and AWS

| Layer | What runs |
|---|---|
| Media and speech | Python 3.12, uv, FFmpeg, FFprobe and faster-whisper `small.en` for English speech |
| Visual reasoning | AWS open-source **Strands Agents SDK 1.70.0** with `OllamaModel` and local `qwen3-vl:4b-instruct` |
| Lesson player | [React 19.2, TypeScript and Vite](frontend/package.json), with source video, captions and a keyboard-accessible transcript |
| Public delivery | AWS Amplify serves static files. GitHub Pages mirrors the lessons. Neither host performs inference. |
| Development | AWS CLI and Agent Toolkit for AWS are development tools. The configured region is Sydney (`ap-southeast-2`). Amazon Bedrock was explored only. RC1 makes no live Bedrock calls. |

For each turn the [Strands adapter](src/andaaz/strands_local.py) creates an agent without tools. It sends one quote and three JPEGs to Ollama. The [validator](src/andaaz/alignment.py) checks the candidate letter and a short description, or accepts an abstention. ANDAAZ looks up the timestamp itself. Only the transcript can supply an automatic measurement.

**One check you can reproduce.** At 1:36 in the [film](docs/release/film.md), reversing the three pictures moves the water pour from C to A. The model follows it in both calls. That checks one choice under reordering. The public player replays a separate saved run. [Original command output](evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt) · [SDK evidence](docs/evaluation/aws-execution.md)

## What the model missed

**The simple midpoint rule won on exact timing.** On one 120-second Jollof rice excerpt, ANDAAZ found six of fourteen instructions. Only three of those six had a candidate inside the target interval. The model picked an in-window frame twice.

| Stage | Result | Share |
|---|---:|---:|
| Instructions detected | 6 / 14 | 42.9% |
| Detected instructions with an in-window candidate | 3 / 6 | 50.0% |
| Exact selections across all spoken instructions | 2 / 14 | 14.3% |

Both visual methods saw the same three candidates per detected instruction. Each filled circle represents one hit out of six. The text-only control received no pictures.

| Timing criterion | Nearest to speech midpoint | ANDAAZ |
|---|---|---|
| Inside the target interval | ●●●○○○  **3/6** | ●●○○○○  **2/6** |
| Within two seconds | ●●●●○○  **4/6** | ●●●●○○  **4/6** |

- **Detection.** All six predictions matched, with eight misses and F1 of 0.60. The detector skipped two long transcript segments containing six instructions.
- **Timing and description.** One picture missed by 1 ms. The [tomato paste](https://andaaz-rc1.amplify.app/#held-out/5) frame landed inside its interval, yet the model described grains.
- **Uncertainty.** The model selected a frame on all six detected cues. It missed the speech-only reference entirely, earning no abstention credit. All three methods left 5 of 11 labelled missing amounts unknown and recovered 0 of 4 exact reference measurement phrases.

The provisional, AI-assisted references were frozen before inference. Thirteen instructions had visual targets. There was no independent human review. This single excerpt establishes neither generalization nor model superiority.

[Full failure analysis](docs/evaluation/report.md) · [Protocol](docs/evaluation/protocol.md) · [Scores](evals/results/summary.json) · [Every case](evals/results/per_case.csv) · [Run trace](evals/results/run.json) · [Evaluation screen](docs/assets/screenshots/evaluation.png)

## Run locally

**Play the two lessons.** [Download the static player ZIP](https://github.com/Sudharsan-M-16/ANDAAZ/archive/818f9c6d8963c63555f16a7e34658fe9e9e496bc.zip) (32 MiB). Extract it, open a terminal in the folder containing `index.html` and run the following command with Python 3.

```sh
python3 -m http.server 5174 --bind 127.0.0.1
```

Open `http://127.0.0.1:5174/`. This route uses the packaged media and needs no models or download after extraction. Stop with Ctrl+C.

<details>
<summary>Build from the RC1 source or run local inference</summary>

Use the [frozen source](https://github.com/Sudharsan-M-16/ANDAAZ/tree/winter-hacks-2026-rc1) on Linux or WSL. The recorded build used Ubuntu 24.04, Python 3.12.16, uv 0.13.17, Node 24.24.0, npm, Git, Make, curl and FFmpeg/FFprobe 6.1.1-3ubuntu5 with libvpx-vp9, libopus and libx264. From the repository root run

```sh
make setup
make sources
make archive
make view
```

Open `http://127.0.0.1:5173/`. [Windows instructions](docs/windows.md) cover `make view-windows` on port 5174. Setup uses dependency locks and disables npm lifecycle scripts. Allow about 343 MB for the two source downloads. The build checks the originals and regenerates media using saved results. Encoder versions can change the bytes. Use the recorded build or the packaged player if hashes differ. Keep the checksums intact.

For **fresh development inference**, use local Ollama at `http://localhost:11434` with [the pinned model and digest](docs/evaluation/strands-proof.json). The recording machine used Ollama 0.40.23 and an RTX 4070. `make acquire` fetches the pinned speech model and development source. `make process` runs or reuses the development pipeline. Restore the approved lessons with `make archive`. On that archive, `make vision-check` issues two fresh local turns. Keep traces private and **do not rerun the held-out trial**.

</details>

## Verification

[GitHub Actions run 50310212995](https://github.com/Sudharsan-M-16/ANDAAZ/actions/runs/50310212995) passed at RC1 revision [`2534408`](https://github.com/Sudharsan-M-16/ANDAAZ/commit/2534408bcac706f5cac11abee1b6c70fe765fca6). Coverage includes branches. The coverage run repeats the Python suite.

| Python · pytest | Frontend · Vitest | Chromium smoke | Python coverage |
|---:|---:|---:|---:|
| 211 passed | 23 passed | 3 passed | 98.27% |

After setup, `make verify` checks lint, formatting, types, tests, architecture, secret patterns, recorded Strands evidence, study results and the production build. `make coverage` measures Python coverage. `make aws-check` and `make study-check` check saved evidence without model calls. With both lessons and Chromium installed, `make candidate` also exercises playback and checks the asset inventory. The separate `make security-audit` queries advisory databases.

The [release log](docs/release/README.md) records earlier candidate and clean-clone results. Independent acceptance remains open. [Packaging](docs/submission/packaging.md) · [Competition walkthrough](docs/submission/README.md)

## Privacy and limits

[Private processing](docs/private.md) supports authorized English clips of 30–180 seconds up to 100 MB. Each standalone lesson contains the recording and transcript. Keep the file private. [Owner corrections](docs/decisions/0005-owner-review.md) have a separate local history. The public excerpts omit parts of each recipe. Transcripts can be wrong, and a still cannot establish taste, safe handling or doneness.

## Beyond RC1

The next priorities are to recover instructions in long speech segments, improve candidate coverage and compare against simple timing rules on independently annotated recordings. Longer-term goals include multilingual lessons, source-cited questions, recipe reconstruction and a culinary knowledge graph. These are research and development goals outside this release.

## Contributing and credit

Contributions are welcome. Include a small licensed or synthetic example, the expected source timestamp and a regression check. Keep private footage, credentials and held-out labels out of issues and patches. To cite RC1, use *Srisudharsan Mukundan, ANDAAZ, Winter Hacks 2026*, tag `winter-hacks-2026-rc1`, with the [evaluation report](docs/evaluation/report.md) for metrics.

[Apache 2.0](LICENSE) covers the original code. The player, screenshots and animated tour include excerpts or stills from Shaai Sattar and africaricecenter under CC BY 3.0. [Source links, adaptations, licenses and the organizer’s *Andaaz Se* prompt](THIRD_PARTY_NOTICES.md).

Built for [Winter Hacks](https://www.wemakedevs.org/aws/winter). ChatGPT assisted planning. Codex assisted implementation, testing, provisional annotation, review, documentation and demo production. [Competition rules](https://www.wemakedevs.org/aws/winter/rules)
