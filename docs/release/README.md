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
