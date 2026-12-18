# Source and AI disclosure

## Recordings approved for this package

| Work | Source and license evidence | Use |
| --- | --- | --- |
| Easy Maldivian Dessert Recipe - Maldives Traditional Food · Shaai Sattar | [Original](https://www.youtube.com/watch?v=XDcVASDh8WI) · [Reviewed Commons copy](https://commons.wikimedia.org/w/index.php?title=File:Easy_Maldivian_Dessert_Recipe_-_Maldives_Traditional_Food.webm&oldid=1221657161) · [Hash and manifest](../../data/sources/mugu-bondibai.json) | 0–64 s development lesson, cooked-food imagery, speech, film, thumbnail and technical capture |
| AfricaRice Recipes -- Jollof rice · africaricecenter | [Original](https://www.youtube.com/watch?v=hqjQBRiLnhU) · [Reviewed Commons copy](https://commons.wikimedia.org/w/index.php?title=File:AfricaRice_Recipes_--_Jollof_rice.webm&oldid=1039472945) · [Hash and manifest](../../data/sources/jollof.json) | 119–239 s evaluation lesson, film, error inspection and technical capture |

Both recordings are attributed under [CC BY 3.0](https://creativecommons.org/licenses/by/3.0/). ANDAAZ excerpts, resizes and transcodes footage, selects stills and adds ASR transcripts, captions, annotations and screen captures. The edit crops some frames, adjusts timing and mixes original speech with music. Keep the attribution and license links with the derivatives. Neither creator is presented as a relative, collaborator or endorser. Hosting a winter gathering is the learner's use case. The footage makes no claim about when these dishes must be served.

## Who made what

- The [organizer’s Andaaz Se prompt](https://www.wemakedevs.org/aws/winter) inspired the project. The implementation links exact candidate photographs and timestamps to recorded speech, keeps amount support separate, allows private review and compares model choices with two baselines.
- ChatGPT helped with planning before the event. OpenAI Codex assisted engineering, debugging, tests, review, provisional reference annotation, documentation, film scripting, original music code, capture, editing, captions and packaging. AI assistance was substantial. No interviews, independent reviewers or model quality scores are implied. Session model variants, reasoning settings and billing quotas are unverified.
- Runtime speech recognition uses local faster-whisper small.en. Strands Agents dispatches text and images through Ollama to Qwen3-VL 4B Instruct. The study separately sends text alone. Model weights and runtimes are not bundled. See [SDK execution](../evaluation/aws-execution.md) and the [model configuration](../evaluation/strands-proof.json).
- Playwright captured real application and command execution. Chromium rendered lettering with installed Ubuntu Sans and DejaVu fonts. FFmpeg assembled the film. The voice is Shaai Sattar’s source audio. [Music code](../../scripts/film/sound.mjs) synthesizes the instrumental bed. There is no TTS, generated cooking footage or third-party stock music. [Film notes](../release/film.md) link the font licenses and detail the edits.
- [Apache 2.0](../../LICENSE) covers original project code. [Third-party notices](../../THIRD_PARTY_NOTICES.md) cover libraries, software licenses and credits. The player includes the React license and both lesson credits. No model files, downloaded originals, owner recordings, journal entries, credentials or private annotation files belong in the kit.
