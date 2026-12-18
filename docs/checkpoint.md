# ANDAAZ checkpoint · 2026-12-18 UTC

**Phase 1 verified locally.** Started at clean 0215117. Code through b62e8c4.
Codex assisted with implementation, testing and review. No new spend, cloud
inference, push, publication or deployment. Hosted CI and Bedrock unverified.

## Resume

Run `make view` from this workspace. The lesson is in `frontend/public/lesson/`.
A fresh checkout needs `make setup`, `make source`, `make replay`, then
`make view`. Replay uses the [recorded result](evaluation/phase1-result.json)
and rechecks hashes without models. [README](../README.md) covers live runs.
Keep the original, model weights and generated lesson local.

- [Shaai Sattar's Mugu Bondibai](../data/sources/mugu-bondibai.json), CC BY 3.0.
  We used 0–64 seconds because the video ends at 67.949 s and audio continues
  to 86.601 s. The excerpt omits the finish. No imported subtitles or human
  changes. The heading follows the title card. The automatic transcript retains
  its own spelling. See [rights and source checks](evaluation/source-review.md).
- FFmpeg 6.1.1, Python 3.12.16, uv 0.13.17, Node 24.24.0, RTX 4070.
  Local faster-whisper 1.2.1 produced 11 utterances. Seven cue cards reference
  21 candidates. Four cues have no identified measure. Six have a visual
  match. The model abstained on mixing. Boiling and thickening stills show
  objects but cannot establish texture.
- AWS Strands Agents 1.70.0 sent the image and text blocks through Ollama
  0.40.23 to qwen3-vl:4b-instruct, digest 84f7ed8042fa. Bounded read-only
  GET /api/tags on localhost:11434 matched that digest after resuming.
  [Development evidence](evaluation/development.md) includes the reversed
  image check, cache and clean replay. All 25 lesson files matched locally.

## Verification

Prefixes identify raw files in [evidence](../evidence/) and the commands
in the [ledger](execution-ledger.jsonl). [Task registry](tasks.json) records
dependencies, acceptance criteria and the next task.

| Check | Observed result | Receipt |
| --- | --- | --- |
| Local inventory | Vision available, 8 s outer bound | 76beda94165f |
| make process | 7 live Strands calls, no provider failures | 22363179c6a7 |
| make replay | Result SHA-256 starts 505b99bdafa5 | 687cf24599bd |
| make verify | 119 Python and 16 frontend tests passed, all offline gates passed | 90a0edf4885d |
| make coverage | 99.01% including branches | afe88297a8c7 |
| make smoke | 6 Chromium tests passed, all 6 frame presentation times matched | 8b6f3c432ca3 |
| uv build --offline | Wheel and source distribution built | d6dd1ff89598 |
| make security-audit | No known findings for audited packages, local andaaz skipped by pip-audit | 471de1346f36 |

## Competition build

Windows access and the offline Strands gate passed. Jollof 119–239 s fixed at 68bf0d1. Labels derived from original sound and pictures without any ASR or predictions, provisional AI only. Independent human acceptance unverified. Frozen manifest ab4129a7a865. Run make run-holdout exactly once, then make score. Check data/jobs for the reservation and evals/results before resuming. No tuning or label changes.

**Next task** — p3-eval. See [registry](tasks.json).
