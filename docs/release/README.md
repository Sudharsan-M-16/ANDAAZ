# Local release candidate

The product under review is commit `3757d7a4b056c287fd01bc181eb74f601c170e53`.
The [freeze](candidate.json) covers the player, inference modules, prompts,
dependency locks, approved source manifests, retained results, AWS trace
and every byte of the 50-file production site. Packaging, documentation
and film capture revisions follow separately. Run `make freeze-check`
after replay and build. A Git checkout also checks ancestry and changes
against the product commit. A source zip uses the byte checks.

## What ran

- [Candidate](../../evidence/ddf2a775561ef62251bd9433418fb17640bc9db37cd35d5ef2124eba35928f26.txt)
  passed 182 Python tests, 23 Vitest tests, 12 Chromium flows and the
  90% coverage threshold with 98.27% including branches. This percentage
  describes execution of Python code in the suite, independent of model quality.
- [Clean local clone](../../evidence/0a0ce3e2b0c83d9875524ae9729c1cf7d3191afe74d6a06b10a0239dd70578de.txt)
  installed from warm dependency caches. Three readiness checks ran before
  media. After verifying the two raw files by hash, it rebuilt clips, 39
  stills, captions and credits using saved inference. Twelve Chromium checks
  passed with the lessons present. All 50 files matched byte for byte. The
  source checkout finished clean. The first attempt was interrupted while
  copying an original. The successful retry used local file links to the
  originals and fresh job directories. Reproduction needs the recorded
  FFmpeg build. Neither test establishes deterministic fresh AI inference.
- [Network audit](../../evidence/471de1346f36f2082e703625d986bd1173ff3c9310bddb99ef0dbf3b1189e653.txt)
  checked the dependencies at test time. The local unpublished project was
  skipped by pip-audit. Offline pattern matching is a separate control.
- [Private trial](../decisions/0006-private-recordings.md) is outside both
  the release gallery and evaluation dataset. The [study](../evaluation/report.md)
  uses provisional pre-frozen references. Independent acceptance is pending.

## Subsequent release verification

Hosted GitHub Actions CI passed after installing the required FFmpeg
system dependencies in the runner.

Successful workflow:
https://github.com/Sudharsan-M-16/ANDAAZ/actions/runs/50299872087

Subsequent local quality gates passed 186 Python tests and 23 frontend
tests. The hosted workflow also completed coverage, package building,
browser smoke testing and dependency vulnerability auditing.

## Security and licensing

- Historical Gitleaks scanning covered 27 commits.
- All 22 reported findings were reviewed: 20 matched local inference
  cache identifiers and two matched model integrity checksums.
- The historical rescan passed using the reviewed private baseline.
- All 22 current-source findings matched previously reviewed findings.
- No unresolved findings remained in these scans.
- Dependency audits reported no known vulnerabilities in audited
  Python packages and zero npm vulnerabilities.
- The unpublished ANDAAZ package was not audited by pip-audit.
- Original project source code is licensed under Apache 2.0.
- Third-party media and dependencies retain their respective licenses.

Original evidence receipts are preserved to maintain cryptographic
integrity. Scanner reports remain private.

These checks do not constitute a guarantee of complete security.
The frozen evaluation remains unchanged, with independent reference
acceptance pending.

## Competition handoff verification

On 18 December the original checkout contained a record of the hosted run
above. An anonymous request to the workflow and repository returned HTTP 404.
There is no hosted check for the final local revision in these results.

| Command and checkout | Observed result |
| --- | --- |
| [make clean-check at 7b9d2b2](../../evidence/870e5104666007588dc8138541fe67107ce70833e20dd076d44868ea765a45ae.txt) | Locked offline installation, package builds and replay from two approved originals. All 50 output files matched and 12 browser checks passed. |
| [make kit-check at 0823445](../../evidence/ba4dad4fe4f52397015cfc48ee63d2d235cda50213f81315c0a29eab84c5e3df.txt) | From the extracted ZIP, 211 Python and 23 frontend tests, exact player rebuild, command comparisons, 17 local links and both lesson flows passed. |
| [make kit-movie](../../evidence/fc94bd9ad90ea895ea50dfefdd9ee1a254f68aeb1f7786dce1ad5b086cd1fa73.txt) | All ten chapters played in isolated Windows Edge at 360 and 1366 px. |
| [make edge-check](../../evidence/96e4e8b8834a9a9c2a6188c560e7ac09c075251c2fd895a47dda3fd0c69d43c7.txt) | Host, path, method and range checks passed. Edge cancelled three blob requests around seeking, then decoded the exact frame and continued with no page errors. |
| [make security-audit](../../evidence/0e95cea3ba9d619cda9bf74016a7cdc7432e7ff9b95429767f9bcea509528766.txt) | No advisories reported in audited dependencies. pip-audit skipped the local app. |
| [make release](../../evidence/ee9c4ce17b05d6978aa4c479627c50759ac57b17bab0a497821d9d2dc5d2fb44.txt) | Exit 2. AWS evidence, study, film receipt and submission guide checks passed. Independent acceptance data remains unavailable. |

The first local package attempt ran alongside the clean clone and encountered
a port 4172 collision. Running the checks sequentially resolved it. A separate
playback test originally expected the sugar frame immediately on card click.
The corrected test checks the 40.125 s lead-in, then uses View frame and
checks the 42.125 s selection. The frozen application did not change.

The [handoff guide](../submission/README.md) describes the owner decisions.
The release ZIP names its own source SHA in `release.json`. The source commit
includes receipts for the preceding verification revision. The final archive
digest belongs in the local annotated release tag so the commit never needs
to contain its own digest. Use `git show --no-patch winter-hacks-2026-rc1`
in the original checkout to inspect the tag. The local tag conveys neither
organizer acceptance nor authorization to publish.
