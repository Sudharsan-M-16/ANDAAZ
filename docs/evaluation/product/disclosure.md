# RC1 exposure review · 19 December 2026

**The original history is publicly accessible.** The [earlier private observation](rc1-hosted.json) is superseded by a [signed-out check at 09:24 UTC](publication.md). RC1 contains historical command output with local directory names. Review this exposure before sharing the entry further.

## What the owner needs to check

[These 11 receipt filenames](../../../evidence/f2ed0a7fbd56f2430f5a0b2cd1ce2aeea5b35d21926f36750eaa079b8751647b.txt) identify 62 occurrences of a local home path in the 80 original RC1 receipts. No path values are included in this review. Inspect those files privately, as well as author metadata and any other public branches or tags. Only the owner can decide whether the existing disclosure is acceptable. A new commit that removes a path from the tip cannot remove it from old objects. The review made no history, visibility or account changes.

The [source packaging process](../../submission/packaging.md) already provides a separate review copy. I matched all eleven original hashes to their derivatives in `ANDAAZ-source.zip`, reproduced the path substitutions byte for byte and found zero matches to the same home-directory pattern anywhere in the ZIP. This is a narrow path check. It cannot find every personal detail. The ZIP contains no Git history and cannot stand in for the public repository. If the original history cannot be shared, keep the entry blocked and ask the organizer how to handle a privacy-safe historical record. Do not invent a new commit history.

## Scanner evidence

The [previous RC1 record](../../release/README.md) reports 27 commits scanned, 22 reviewed findings and a baseline rescan. Extend that check through the tag and separate subsequent local work.

| Range | Commits | Gitleaks exit | Findings | Reconciliation |
| --- | --- | --- | --- | --- |
| `7104b74..2534408` | 5 | 0 | 0 | Remaining RC1 commits |
| `2534408..140a0ea` | 34 | 1 | 221 | 176 local inference digests, 43 development request digests and 2 tokenizer asset hashes |
| `140a0ea..2ae6108` | 6 | 0 | 0 | Local follow-up on navigation, history and SDK checks |

The second result is a positive scan. All 221 locations were verified independently of the scanner's matched string. The [review script](../../../scripts/product/disclosure.py) checks the historical revision and line, regenerates the input identifier using frozen development inputs or original receipt metadata and the model configuration, or verifies the tokenizer bytes against their pinned asset identity. No rule was disabled. The [recorded output](../../../evidence/f2ed0a7fbd56f2430f5a0b2cd1ce2aeea5b35d21926f36750eaa079b8751647b.txt) contains both private report digests. [26 regression and packaging tests](../../../evidence/701eb893a407b08baa632e61ddfa28ff4dbc48e0d59bd346df95e541f9983d9b.txt) include wrong identifiers, misplaced fields and unexpected metadata. These checks cannot certify arbitrary later revisions.

## Older files and metadata

The ZIP review covered the files at the release tip. A separate [read-only history check](../../../scripts/product/history.py) covers every Git object reachable from the annotated RC1 tag in the local clone. Run `make product-history` on the product branch with complete RC1 history. It uses Git with replacement objects and transport protocols disabled, checks the sorted object inventory against the pinned digest and reads exact object lengths. It emits aggregate counts only.

[680 objects checked](../../../evidence/aba39baa3e11be37c67f6722b8469eb4185379f265d47c742edbbd90366a9732.txt) include 424 unique file contents, 223 trees, 32 commits and the tag. Of the 424, 241 were present at RC1 and 183 existed only in earlier versions. All 62 path matches belonged to the same 11 receipts by digest and count. The 32 author, 32 committer and one tagger address fields all used the GitHub noreply format. No further match for the tested ASCII email pattern was found outside those fields. [Negative tests](../../../evidence/b1eb6abf9e348ecbf135268790ce41a3309300c1c62afbc045ef987b2ea247d9.txt) include an older copy of a known receipt, altered counts, unexpected contact details and incomplete streams.

GitHub noreply addresses and the displayed names can still identify the contributor. The two patterns cannot find arbitrary personal details. Other refs, hosted logs, issues, releases and attachments are outside the local tag. **The disclosure decision remains with the owner.** The public repository already pointed at RC1 in the signed-out check. Keep this development branch private.

## Reproduction

Installed Ubuntu package `gitleaks 8.16.0-1ubuntu0.24.04.3`, default rules, no baseline or report suppression. Exact ranges appear in the receipt. Use `gitleaks detect --no-banner --redact --report-path "$report" --log-opts "$base..$end"` for each range in a private scratch directory outside tracked files. Keep the command working directory at the repository root and direct stdout and stderr to private logs. Preserve exit 1 for a positive scan. Never publish the raw reports. The original logs remain under the ignored, private `artifacts/product/privacy-140a0ea/` directory. The final six-commit check has separate local records under `artifacts/product/privacy-2ae61084/`. The empty report has SHA-256 `37517e5f3dc66819f61f5a7bb8ace1921282415f10551d2defa5c3eb0985b570`.

On the owner machine, `make product-disclosure` verifies those two specific reports, the original development-only receipts, the tokenizer files and the RC1 source package. It needs no inference, cloud, account or network access. It is deliberately separate from the portable offline test suite.
