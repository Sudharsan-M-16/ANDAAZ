# Questions about the recording

[Protocol](questions-protocol.md) registered at `848d415` before the revision. [Scores and offsets](questions-results.json) retain each baseline and revision result. Three development recordings, 45 ASR lines, AI-assisted authoring after reading the transcripts. These are dependent development observations. They measure retrieval against a known transcript. No independent speech or interpretation judgments.

| Set | Previous | Revised | Answerable correct | Unsupported refused | Broken references |
|---|---|---|---|---|---|
| Original | 27/28 | 27/28 | 10/11 | 17/17 | 0/16 primary and 0/12 fallback |
| Additional | 26/60 | 58/60 | 32/34 | 26/26 | 0/120 primary |

All previous successes retained. Additional results by recording were pasta 9/20 → 19/20, eggplant 7/22 → 22/22 and noodles 10/18 → 17/18. The previous method declined all additional questions. A correct answer requires the ordered source lines, matching intent and any required anchor or exact phrase. Citation checks verify offsets and source binding. They cannot establish semantic correctness. No unsupported structured quantity was observed. The three successful structured quantity prompts all exercise the same unambiguous phrase.

* Original 2 asks how much tomato paste. A customary statement remains a refusal for this purpose. Asking for the wording separately returns the exact speaker qualification.
* Additional 10 asks about garlic. A phrase with an approximate amount and another ingredient prompted refusal. Preserve the ambiguity.
* Additional 49 found two of the three water references around boiling. The conjunction split excluded one line. This counts as incorrect. Nearby-word results support navigation only and the interface cautions about other wording and qualifications.

The local reader supports all mentions, adjacent lines of speech, nearby ingredient terms, sensory words and qualified wording. Open **More ways to ask** under **Ask this recording**. Time order refers to speech. The recorded actions may differ. Unreviewed drafts keep their original phrase lookup and measurement refusal. Owner notes stay outside questions. No generated answer, model call or cloud request.

On Node 24.24.0, 1,760 warm queries per method gave p95 of 0.041 ms and 1.568 ms in the frozen run. Peak process RSS was 286,968 KiB including loading and validating the archive. Run `make questions-replay` then `make questions-check` sequentially because both use the same library lock. Replay matched frozen outputs. Offline Chromium at 360 and 1280 px reproduced all 88 replies per width and followed 83 links per width including 12 fallback references. Axe reported no violations for the tested states. `make draft-check` caught and then verified a repair to draft phrase lookup. No original result changed.
