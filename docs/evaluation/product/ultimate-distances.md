# Ultimate verification distances

Snapshot of the [requirement registry](../../requirements.jsonl). Judgments stay scoped to the cited development trials. Percentage point distances are unsigned shortfalls, clipped to zero where the observed result reaches a target. A zero gap on a small probe cannot establish generalization. Unknown means that a valid denominator, measurement or method is missing. The original competition evidence stays separate.

[Source reconciliation](recovery.md) restored 40 missing definitions and six indirect summaries. [Questions](questions.md) improved on the additional development probes. [Short passage search](passages.md) raised archive recall at five from 28/60 to 45/60. [Spoken quantities](statements.md) now have checked private exports. [Frame export](frames.md) reproduced 30 pairs without scoring relevance. [Card replay](cards.md) checked claim-level rejection. [Per-view evidence](visibility.md) kept all 15 joint model hits and added one. Reranking failed promotion. The table separates evidence by trial. Figures from different clips or policies cannot be combined as a single system result. [Six separate images](activity.md) allowed all ten hidden actions to be refused, with two unmatched choices and only 12/31 joint hits. The reference below stays unchanged. [Combining timing and sound](fusion.md) improved timing to 27/31 while displacing three joint hits. Keep the common per-view reference.

## Registry

VERIFIED_PASS 164 · VERIFIED_FAIL 13 · PARTIAL 60 · BLOCKED 13 · IMPLEMENTED_UNVERIFIED 0 · NOT_STARTED 0 · STALE 0 · NOT_APPLICABLE 19 · total 269

## Ultimate objectives

| Metric | Goal | Observed | Shortfall | Basis |
|---|---|---|---|---|
| [Instruction precision](links.md) | ≥98% | 41/43 (95.35%) | 2.65 pp | small.en speech pointers only |
| [Instruction recall](links.md) | ≥95% | 41/41 (100.00%) | 0.00 pp | small.en speech pointers only |
| [Instruction F1](links.md) | ≥96% | 82/84 (97.62%) | 0.00 pp | small.en speech pointers only |
| [Joint candidate availability](grid.md) | ≥98% | 24/31 (77.42%) | 20.58 pp | manual union of both candidate strips, AI-assisted grades |
| [Selected visual precision](visibility.md) | ≥98% | 20/33 (60.61%) | 37.39 pp | development reranking, rejected. relevant views among selections |
| [Answerable visual coverage](visibility.md) | ≥95% | 16/31 (51.61%) | 43.39 pp | development reranking, rejected. relevant and on time |
| [Within two seconds](visibility.md) | ≥95% | 25/31 (80.65%) | 14.35 pp | development reranking, rejected. time only |
| [Description correctness](sequence.md) | ≥98% | 13/19 (68.42%) | 29.58 pp | only 9/31 visible cases supported and exact |
| [Quantity precision](bindings.md) | ≥99% | 3/3 (100.00%) | 0.00 pp | one unique real phrase, separately 29/29 synthetic |
| [Unknown quantity recall](bindings.md) | ≥99% | Unmeasured | Unknown | 32/32 test refusals. No independent unknown inventory |
| [Hidden abstention](visibility.md) | ≥98% | 8/10 (80.00%) | 18.00 pp | development reranking, rejected. hidden actions only |
| [Claim provenance integrity](sequence.md) | 100% | 40/40 (100.00%) | 0.00 pp | frame references only, all-claim audit pending |
| [Unsupported accepted numeric claims](bindings.md) | Zero observed | 0/3 | 0 | development measure replies. Separately 0/29 synthetic |
| [Cited answer correctness](questions.md) | ≥95% | 58/60 (96.67%) | 0.00 pp | 32/34 answerable. Prior 27/28. Developer probes only |
| [Answer citation correctness](questions.md) | ≥99% | 120/120 (100.00%) | 0.00 pp | Structural binding only. Prior 16/16 and 12/12 secondary |
| [Reject unanswerable questions](questions.md) | ≥98% | 26/26 (100.00%) | 0.00 pp | Developer probes, separately 17/17 prior |
| [Semantic recall at five](passages.md) | ≥98% | 45/60 (75.00%) | 23.00 pp | Archive paraphrases. Single 53/60. Legacy archive 53/56. All 12 absent queries got suggestions. |
| [English word error rate](transfer.md) | ≤8% | 35/733 (4.77%) | 0.00 pp | small.en, read speech only |
| [Tamil word error rate](ctc.md) | ≤15% | 149/489 (30.47%) | 15.47 pp | Greedy CTC, read speech only. [Agreement](agreement.md) rejected. |
| [Tanglish word error rate](indic.md) | ≤15% | Unmeasured | Unknown | No independently transcribed natural code switching |
| [Hindi word error rate](ctc.md) | ≤10% | 88/746 (11.80%) | 1.80 pp | Greedy CTC, read speech only. [Agreement](agreement.md) rejected. |
| [Factual translation retention](../../requirements.jsonl) | ≥98% | Unmeasured | Unknown | No paired independent kitchen translations |
| [Acoustic event F1](presence.md) | ≥90% | 74/292 (25.34%) | 64.66 pp | Primary presence filter on synthetic training mixtures, 37/144 hits. Prior timing 42/144. Neither accepted. |
| [Critical-path tests](../../../evidence/c2276cb10294ffac867e03939b06bf79874f098a81f3a14ff2ea5bf3d1950172.txt) | 100% | Unmeasured | Unknown | Only scoped gates run, no complete Ultimate gate list |
| [Meaningful branch coverage](process-limits.md) | ≥95% | 1963/2046 (95.94%) | 0.00 pp | Local Python package, 1533 tests |
| [Known high or critical defects](../../../evidence/8ee2b4e4be2eb21582c5b81b5c23b8567bf7e197a372429c58c15f75e5020272.txt) | Zero | Unmeasured | Unknown | No complete current dependency and application review |
| [Applicable WCAG 2.2 AA criteria](../../../evidence/5cf993b9f5f11873dc613aca979b97800940d9195af58af13f838158243d41e2.txt) | All | Unmeasured | Unknown | Keyboard and viewport checks do not certify all criteria |
| [Defined recovery checks](../../../evidence/3bdc6e38c26e420991a35b776b8477e88398d54bc1593de7730bc9e88148ca71.txt) | 100% | 4/4 (100.00%) | 0.00 pp | two cooperative stops and two post-write exits only |
| [Artifact reproduction](rebuild.md) | 100% | 9/9 (100.00%) | 0.00 pp | Two local clones at 801bbf7, Python distributions, static files and private reader bundles |
| [Task completion](../../../evidence/8357d3d93f2f2c717157971b53f58278c729c7c7087ccb5699e2431ee688ef1f.txt) | ≥98% | Unmeasured | Unknown | No independent participant results |
| [System usability scale](../../../evidence/8357d3d93f2f2c717157971b53f58278c729c7c7087ccb5699e2431ee688ef1f.txt) | ≥90 | Unmeasured | Unknown | No independent responses |
| [Local search p95](passages.md) | ≤500 ms | 5.191 ms | 0 ms | Estimated warm encoding plus ranking. Excludes source recheck, lexical search and CLI. |
| [Additional expenditure](../../../evidence/2446a1fcfb419621dd2d98d3a9977b1a3cdb3a4b8b0fd5a5e7d062641483f8f8.txt) | Zero | $0 | 0 | No chargeable services invoked by this work |
| [Original requirement coverage](recovery.md) | 100% | 52/71 (73.24%) | 26.76 pp | All 71 R- rows including inactive routes. Source coverage 269/269. |
| [Advanced feature coverage](../../../evidence/c680455639d3a7ec0f3957126d4fc5909581c61f60aa5fb5c9af87c2964c32f8.txt) | 100% | 12/28 (42.86%) | 57.14 pp | U- rows include research and operational work. Verification proxy only |

## Blocked requirements

| Count | External dependency or missing evidence | Affected rows |
|---|---|---|
| 4 | No approved paired cooking labels or verified translator | U-TRANSLATE, M-TRANSLATE, D25, V11 |
| 3 | No independent responses | U-UX, M-COMPLETION, M-SUS |
| 2 | No independent labels or confirmation | U-BLIND, D18 |
| 2 | External account and publication actions remain with owner | U-SUBMIT, I06 |
| 1 | No independent participant responses | R-EVL-05 |
| 1 | Live AWS operations unauthorized and not needed for local Strands | U-CLOUD |

## Failed gates

Failures remain on the record even when a smaller workflow passed.

- **R-ALN-06** · Prior trial rejected No repeat without new mechanism
- **U-UNCERTAIN** · Every strategy either selects extras or loses visible actions. Preserve all failures. Require joint gains, coverage and rejection on the same policy before promotion.
- **U-STATE** · Six unsupported visual properties Use new independent comparisons to grade interpretation before advancing automatic descriptions.
- **M-VISUAL** · Eight ungraded off-interval direct choices. None of the new arms met promotion. Preserve all failures. Require joint gains, coverage and rejection on the same policy before promotion.
- **M-ANSWERABLE** · At most 20 of 31 are jointly attainable from these positions. Fusion reached 15. Preserve all failures. Require joint gains, coverage and rejection on the same policy before promotion.
- **M-TIME** · Four timing misses in the learned comparison, with three displaced joint hits. Rejected. Preserve all failures. Require joint gains, coverage and rejection on the same policy before promotion.
- **M-DESCRIBE** · Six unsupported visual properties Keep reversible chronological inspection
- **M-ABSTAIN** · Both lose visible hits and still select unmatched proposals. No promoted policy. Preserve all failures. Require joint gains, coverage and rejection on the same policy before promotion.
- **M-TA** · 30.47% on read speech exceeds 15%. Three sentences worsened. No kitchen labels. Check separately attributed drafts on timed speech and obtain independent kitchen labels.
- **M-HI** · 11.80% on read speech exceeds 10%. No Hindi kitchen labels. Check separately attributed drafts on timed speech and obtain independent kitchen labels.
- **M-AUDIO** · 25.34% below 90%. Alarms fell from 75 to 45 out of 258 absent pairs but five matches were lost. Study brief local transients with independent training exclusions. No automatic event claims.
- **D13** · Every arm makes unsupported selections. Preserve all failures. Require joint gains, coverage and rejection on the same policy before promotion.
- **D39** · Frontend lock was not committed on the historical first day. No full day-one preflight record. Preserve actual dates and verify current locks without rewriting history.
