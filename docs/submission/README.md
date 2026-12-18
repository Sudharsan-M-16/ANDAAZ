# ANDAAZ · Winter Hacks handoff

**Local release candidate.** The film, two read-only lessons and a short writeup are prepared for owner review. Publication, signed-out checks and the entry form still require owner action. No entry confirmation is recorded here.

[Short writeup](writeup.md) · [YouTube title and description](youtube.txt) · [English captions](ANDAAZ.en.srt) · [Architecture](architecture.svg) · [Credits and AI assistance](credits.md) · [Quality review](quality.md)

## What the judges can see

The [official overview](https://www.wemakedevs.org/aws/winter) lists five criteria and explicitly includes local Strands Agents. The [tour rules](https://www.wemakedevs.org/aws/winter/rules) require AWS use on screen. Both pages were checked on 18 December 2026. There is no live presentation. The linked files let a reviewer check each claim. No score or weighting is assumed.

| Official criterion | Time in ANDAAZ.mp4 | What to look for | Supporting artifacts |
| --- | --- | --- | --- |
| Idea and impact | 0:00–0:38, 2:30–2:44 | A first-time winter host wants to learn a familiar dish. The sugar slide states a quantity the spoken step omits. | [Writeup](writeup.md), [Shaai Sattar source](../../data/sources/mugu-bondibai.json) |
| Built on AWS | 1:30–2:05 | See Strands dispatch the same quote with two orders of JPEGs through Ollama. C becomes A at the same 30.750 s. The saved Evidence page follows. | [Agent adapter](../../src/andaaz/strands_local.py), [actual output](../../evidence/52676bc575f23df3e340cff4a941af677b4b68287d78ec15341e479f03bb1625.txt), [film trace](../release/film-proof.json), [architecture](architecture.svg) |
| Design and usability | 0:27–1:12 | Mobile cookbook, one tap to replay, precise frame inspection and the earlier lentils beside the pour. | [Keyboard, 360 px and accessibility tests](../../frontend/e2e/archive.spec.ts), [Windows playback](../windows.md) |
| The execution | 0:38–1:30, 2:05–2:30 | The player seeks, preserves a spoken duration on abstention and leaves a quantity open. The simpler baseline does better on exact timing. A red paste is misdescribed as grains. | [Verification](../release/README.md), [all three systems](../evaluation/report.md), [all cases](../../evals/results/per_case.csv) |
| The demo video | 0:00–2:53.2 | Continuous story from source speech to working app, filmed SDK execution, limitations and credits. | [Cut and validation](../release/film.md), [media hashes](../release/film.json), [thumbnail and upload copy](youtube.txt) |

[Machine-readable mapping](judging.json) ties film scenes to the [edit](../../scripts/film/edit.json), [tasks](../tasks.json) and source files. In the local kit, open `index.html` for chapter links. The material for judging is the MP4 itself. The owner journal and the separate intake trial are supporting engineering work outside the film.

## Technical AWS gate

This route uses **AWS Strands Agents Python SDK 1.70.0** locally. It supersedes the cloud options considered in planning. [Decision 0004](../decisions/0004-local-strands-proof.md) and the [execution guide](../evaluation/aws-execution.md) define responsibilities and limits. No AWS cloud services, billing credentials or credits enter the workflow.

1. `make verify` requires saved uncached execution, matching inputs and validated results. `make aws-check` checks seven development calls plus a separate two-order probe. `make film-receipts` checks two further calls captured for this film.
2. `make film-captures` checks the frozen app, decodes the final cut and compares four command images against the recorded SDK session. The player and the film use different real probe runs. Neither a replay nor a dependency import counts as fresh execution.
3. `make kit` requires both lessons, the full candidate, captures and verified film. [Reproduction steps](packaging.md) include an independent unpacking test. These local checks do not decide the entrant's eligibility. The stricter `make release` gate still needs independent acceptance data.

## Owner checklist

1. **Participation**. Confirm current enrollment at a university in India, age 18+, WeMakeDevs registration, Winter Hacks check-in and one solo team with one submission. Registration was reported by the owner. Private profiles were not checked. Verify university status in the correct AWS Builder Center profile. The rules permit verification before or after submission for general entry. Add the requested profile photo and bio for badges. Organizers, judges and AWS or WeMakeDevs employees cannot win prizes. Observe the [tour conduct and terms](https://www.wemakedevs.org/aws/winter/rules), including permission to showcase the project and team.
2. **Separate interview conditions**. The fast-track opportunity is limited to qualifying 2027 or 2028 students with correct registration and verification **before the hackathon**. Check the degree, discipline and other terms in rules §§6–8. No interview or prize is promised. Do not submit this project elsewhere without the necessary permissions.
3. **History and rights**. Confirm this was a new build during 17 December 08:00 through the end of 20 December 2026 IST. The first Git commit `403b81a` is dated 17 December 23:54:17 IST. Git dates support the timeline but cannot establish every off-repository action. Disclose pre-event planning, the organizer's idea, AI tools and the adapted recordings. Review the [rights manifest](credits.md). Keep the history intact.
4. **Public code**. The intended repository is [Sudharsan-M-16/ANDAAZ](https://github.com/Sudharsan-M-16/ANDAAZ). Its signed-out URL and recorded [earlier CI run](https://github.com/Sudharsan-M-16/ANDAAZ/actions/runs/50299872087) returned HTTP 404 here on 18 December. Review existing history, including local user paths in historical tool logs, before granting public access. The source ZIP removes those paths in derivative copies only. Uploading a source ZIP as a new repository would lose the event history. Keep private jobs, account data, annotations, local artifacts and scanner reports out. Confirm hosted Actions will incur no expense before changing visibility or pushing.
5. **YouTube**. Upload only the reviewed `ANDAAZ.mp4`, using the first line of [youtube.txt](youtube.txt) as the title and the remaining text as the description. Confirm or update the repository link first. Keep the attribution, use `thumbnail.jpg`, add `ANDAAZ.en.srt` as timed English captions, and set visibility to unlisted or public. No external narration is needed.
6. **Signed-out check**. In a private browser without accounts, open the public repository at the release SHA, open the video, confirm it plays under three minutes with speech and readable captions, and inspect both Strands answers from 1:36. Check the description links and credits. A local link, ZIP or private video cannot substitute for the required URLs.
7. **Submit once**. Use the Winter Hacks form from the [event page](https://www.wemakedevs.org/aws/winter). Enter the repository and YouTube links plus the [short writeup](writeup.md) including the AI disclosure. Review the actual form fields and current deadline before submitting. Aim for **20 December 18:00 IST** and finish before Sunday midnight IST (use 23:59 as the latest practical cutoff). Save the confirmation, release SHA, links and time privately. No public action has been performed by this check.

## Exact publication commands for the owner

Only after authorizing publication and reviewing the history. Run from the original Git checkout at the packaged revision. Compare the SHA with `release.json` in the extracted kit. If the remote changes, stop and review before retrying. These commands never force a push.

```sh
git status --short --branch
sha=$(git rev-parse --verify 'winter-hacks-2026-rc1^{commit}')
printf '%s\n' "$sha"
git log -5 --oneline
git diff --stat origin/main..HEAD
sha256sum "artifacts/submission/ANDAAZ-Winter-Hacks-${sha:0:12}.zip"
```

To update the existing remote after approval, run the following in that same Bash shell.

```sh
test -z "$(git status --porcelain)" && test "$sha" = "$(git rev-parse HEAD)" && git push origin "$sha:refs/heads/main"
```

If still private, the repository owner must set the reviewed repository to public in GitHub settings. Verify `https://github.com/Sudharsan-M-16/ANDAAZ/commit/` followed by the printed full SHA. Confirm a hosted run is for that SHA before describing it as passed. If the owner does not approve the existing history for public sharing, keep the entry on hold and resolve that privacy decision first.
