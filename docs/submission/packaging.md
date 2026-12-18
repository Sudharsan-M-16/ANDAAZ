# Reproduce the local handoff

## Start from the owner kit

Extract the full Winter Hacks ZIP into an empty folder. Open `index.html` in a local browser, or open `ANDAAZ.mp4` directly. The review page has chapter buttons for the real cut. Its links open files in the kit. No installation, account or third-party website is needed to watch the movie. The file in `docs/submission/` is the template. Its relative media links resolve from the extracted owner kit. The original source, speaker and film credits are in `THIRD_PARTY_NOTICES.md` and `youtube.txt`.

- **Try the app**. Extract `ANDAAZ-player.zip`, run `node play.mjs` from the directory containing the launcher, and open `http://127.0.0.1:5174/`. Tested with Node 24. Ctrl+C stops it. No dependency install or live model is needed.
- **Check integrity**. In the directory containing `release.json`, run `sha256sum --check SHA256SUMS`. Each sum describes an exact local file. Compare the archive hash and release commit to a trusted record separately. Hashes alone do not authenticate a publisher.
- **Check technical evidence**. Extract `ANDAAZ-source.zip` and enter `ANDAAZ/`. Run `make setup`, then `make verify`. The source snapshot has no Git history. It contains [both SDK probes](../release/film.md), [per-case results](../../evals/results/per_case.csv), licenses and local reconstruction scripts. Setup needs the [documented toolchain](../../README.md) and dependency access or compatible warm caches.
- **Verify the cut**. After the source checks, copy the extracted player's `frontend/dist/` to `frontend/dist/` under that source. Unpack `ANDAAZ-production.zip` at the source root to supply `artifacts/film/`. Put `ANDAAZ.mp4`, `ANDAAZ.en.srt` and `thumbnail.jpg` under `artifacts/submission/`. Run `make film-captures`. The check uses FFmpeg and the source hashes. It makes no inference calls. The production archive is optional for viewing.
- **Rebuild from originals**. Follow [source setup](../../README.md) and [film reproduction](../release/film.md) in a spare checkout. Remaking the site uses recorded inference. Regenerating video bytes requires the same encoders, fonts, original media and capture inputs. Preserve all existing outputs. Never rerun the held-out trial for packaging.

## Build and test a kit from Git

Use a clean, full Git checkout with the original approved site inputs, film master, three deliverables and [frozen captures](../release/film.json) in their recorded locations. Use the pinned dependencies and a local Playwright Chromium installation. From the project root run each target in order. Finish any `make clean-check` first. Its browser test and `make kit` share loopback port 4172.

```sh
make kit
make kit-check
```

`make kit` runs the offline candidate and film checks, verifies commit times against the event window, and builds a revision-specific directory plus ZIP under `artifacts/submission/`. A repeat must match the existing files. Rebuilding never publishes, fetches new assets, reruns a model or replaces a different existing kit. The field for the source revision in `release.json` identifies this handoff. The frozen product commit is recorded separately.

`make kit-check` checks the archive digests, extracts into temporary storage, installs locked source dependencies from existing local caches with npm lifecycle scripts disabled, runs offline verification, and exercises the packaged viewer and recorded command evidence. These are separate from the [clean clone](../release/README.md), Windows Edge and advisory checks. On Windows with WSL, `make kit-movie` checks all ten chapter jumps in a fresh offline Edge profile using the packaged MP4. The production archive is intended for a technical reviewer and contains only the approved recording inputs and license notices. The competition upload is the single finished MP4.

## Privacy and evidence

The original ledger and test outputs stay immutable in Git. The separate source ZIP replaces local home-directory names in historical tool receipts, updates the corresponding receipt names and references, and recalculates the derived ledger chain. `REDACTIONS.json` records the original and derivative hashes. The two Strands probes, their stdout, evaluation and frozen app inputs must stay byte-identical. Use the original checkout for auditing history. The source ZIP cannot substitute for a public repository.

The release excludes the private intake, owner reviews, blind annotation file, raw originals, model files, environment files, scanner reports and unrelated captures. The network audit is an explicit `make security-audit` step. Only an owner can verify current private account status, approve publication, set YouTube visibility and submit. See the [signed-out checklist](README.md).
