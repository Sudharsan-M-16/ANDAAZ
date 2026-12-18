# ANDAAZ checkpoint · 2026-12-18

Phase 1 started from clean 0215117. The retained harness receipt f6c5347e40d8
matches its SHA-256. Python 3.12.16, uv 0.13.17, Node 24.24.0, FFmpeg 6.1.1,
RTX 4070. Bounded GET /api/tags at localhost:11434 succeeded after resuming.
Ollama 0.40.23 lists qwen3-vl:4b-instruct, digest 84f7ed8042fa, with vision.

Selected Shaai Sattar's Mugu Bondibai (0–64 s) and reserved africaricecenter's
Jollof rice. Both CC BY 3.0, SHA-1 checked against Commons. Review and
provenance in docs/evaluation/source-review.md and data/sources. SHA-256
receipt 2749d7fd98d4 includes ASR weights. Media and models stay local.
No billable API, cloud access, publication or deployment. Hosted CI unverified.

Intake commit 820a322. The first 81 s trial exposed an audio-only tail.
Original video ends at 67.949 s. The 64 s excerpt has 1,536 VP9 frames
(2958a3ea4715). Local faster-whisper 1.2.1 uses FFmpeg mono PCM samples,
avoiding the PyAV 19 metadata_errors issue. There are 11 utterances,
7 cues and 21 candidates in data/processed/425d94fa… .
The focused 71 tests passed (7d1d33f68fee).

Media and evidence committed as 682b6fa. Strands 1.70.0 Agent.invoke_async
and OllamaModel accepted image blocks and constrained JSON. make process
produced six visual selections and one abstention. The candidate-order
check preserved the source time. Cached processing and make replay
matched the recorded result. See docs/evaluation/development.md.
Next task is the player using frontend/public/lesson/ and final gates.
