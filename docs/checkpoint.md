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

[Windows playback](windows.md), [mandatory Strands evidence](evaluation/aws-execution.md) and [one provisional Jollof trial](evaluation/report.md) verified. Keep the blind freeze at 595e761. Never rerun the held-out inference. The technical view and both lessons use the recorded outputs. From a clean checkout run `make setup`, `make sources`, `make archive`, then `make view` or `make view-windows`. The local archive is read-only. [Owner corrections](decisions/0005-owner-review.md), real earlier/selected inspection and [private intake](private.md) verified. The extra trial stays out of the submission. Private files and logs remain ignored. Offline candidate passed 182 Python tests, 23 frontend tests, 12 Chromium flows and 98.27% Python coverage. The release check independently matches all 47 lesson files and requires 3 app assets. At product freeze, hosted CI and publication were unverified. No cloud inference or new spend.

**Product freeze** `3757d7a4b056c287fd01bc181eb74f601c170e53`. [Manifest](release/candidate.json) covers the SDK proof, 50 source inputs and all 50 site files. [Clean-checkout receipt](../evidence/0a0ce3e2b0c83d9875524ae9729c1cf7d3191afe74d6a06b10a0239dd70578de.txt) confirms identical bytes. Only verified media, documentation and submission packaging follow. Keep the development recording probe separate from the held-out trial.

**Demo master** `artifacts/submission/ANDAAZ.mp4` is a 173.2 s local film. [Film proof](release/film.md) includes two fresh development calls, confirmed visible in the master. Complete decode, 37 captions, thumbnail and Windows Edge playback passed. A second render matched the movie, captions and thumbnail byte for byte. The 186 Python and 23 frontend tests passed with the new media gates. Keep captures and media outside Git. Public URL checks, owner eligibility and submission remain pending.

**Handoff** The [judging map and owner checklist](submission/README.md) cover all five criteria. [Release receipts](release/README.md) include the clean rebuild and extraction test at `0823445`. Source paths were removed only in derivative ZIP logs. The final local tag `winter-hacks-2026-rc1` identifies the handoff SHA and archive digest. Run `make kit`, `make kit-check`, then `make kit-movie` on Windows with WSL. Run `make clean-check` separately because browser suites share port 4172. The strict independent acceptance gate still returns 2. No cloud calls, uploads or submissions are part of these commands.

Commit `ccaeddf` records an earlier hosted run. The public repository and workflow returned 404 while signed out. Confirm the final SHA, review original history for local paths and obtain owner authorization before any public action. No signed-in actions or submissions were performed by this review.

**Next task** — p5-owner. See [registry](tasks.json).
