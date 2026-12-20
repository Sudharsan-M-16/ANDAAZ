# Private player verification · 19 December 2026

**Keep the [Winter Hacks kit](../../submission/README.md) at RC1.** Product code at `666c96d530db4402560817bf3df64b0a185123b8` has a separate [build inventory](build.json). This is a local preview for owner review. There is no new release tag.

## Reproduce

From this branch, follow the [pinned setup](../../../README.md) to install reviewed dependencies and acquire the two approved originals. With those available, run `make archive`, `make build`, then `make product-preview-check`. These commands assemble recorded results, verify the product snapshot and run an unpacked browser test. The current working tree must match the inventory. Use the recorded Linux toolchain for byte comparisons. Offline setup assumes populated package caches.

For playback alone extract `artifacts/product/ANDAAZ-private-preview.zip`, run `node play.mjs` next to that file in the extracted folder, and open `http://127.0.0.1:5174/`. No account, package install or AI model is needed. The viewer is loopback only. Press Ctrl+C to stop it. One process uses that port at a time. The ZIP contains the 50 site files, launcher, instructions, license and credits. Local recordings, journals, research inputs and weights stay outside it.

## Evidence

- [Product gate](../../../evidence/bd7396c0d11522873302b8df3c78892dd95f5032f54165f3354875b404e259bc.txt) · 326 Python tests, 29 UI tests, 17 browser tests, 96.80% branch-aware code coverage, types, formatting, security, build, recorded Strands calls, filmed JPEGs and two source manifests. Coverage is a software testing measure. Only the checkout path in this receipt was replaced. The digest of the private original is retained.
- [Clean clone](../../../evidence/d9c36f3a5e9b18b8bbc4a7778a1777c33e6a5bd2d9c10a83c317d93b2a6ccc30.txt) · first verified the empty viewer without media, built the Python wheel and source distribution, checked the two original downloads by hash and rebuilt from saved transcripts and inference decisions. All 50 files identical. No live model calls. Stochastic output from a fresh inference run may differ.
- [Package tests](../../../evidence/fa665775964cf05a4b8c9ca6f3bb541d55819b03a8e9277e22b2aa4799804700.txt) · reject drift, links and post-check changes. [First smoke](../../../evidence/235f94a1a1a502ddea9c7bf9c446660ee94791fa320f26e15294b64d8b60c68d.txt) matched both the closed credits dialog and open inspector. Targeting the accessible name corrected the test. [Extracted player](../../../evidence/a7573d977a1dd1d76e6216d5d3f7cdbf1d26be995eef8ba76fc4adbb56a4277e.txt) · two widths, uncued search, speech end 7.579 s, water pre-roll and selection, no-selection comparison, both SDK trials and Jollof source offset. Owner requests returned 404 and writes 405.
- [Dependency audit](../../../evidence/0e95cea3ba9d619cda9bf74016a7cdc7432e7ff9b95429767f9bcea509528766.txt) found no known advisories for the checked dependencies. The local ANDAAZ distribution could not be matched to PyPI. No blanket security guarantee. [Owner isolation](review.md) and [receipt safeguards](../../decisions/0009-receipts.md) have separate tests.
- [GitHub check](rc1-hosted.json) · only RC1 has observed hosted CI. It was private at 03:55 UTC. A [later anonymous check](publication.md) matched the public tree to RC1. The review made no account, status or visibility changes.
