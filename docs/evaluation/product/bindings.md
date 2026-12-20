# Ingredient-specific measurements

[Predeclared criteria](bindings-protocol.md) · [Before](bindings-control.json) · [After](bindings-result.json) · [Fixed cases](../../../tests/binding-cases.json)

The reader at `fa03e07` refused every multi-ingredient line. It also ignored one conflicting ingredient mention because that line looked like a prompt. [Two failing tests](../../../evidence/fc3aece8ede62bad5333aee2ae38fe81e9b30d8c0d894b2506932b221402097c.txt) reproduced those errors. Unsafe content now blocks the amount reply, including when a different line looks valid. To accept several measures each must have a distinct ingredient, a complete affirmative action and its own verbatim unit and amount. A shared verb, repeated ingredient, unparsed clause, fragment, range or hedge leaves the aggregate unresolved. No unit conversion.

## Software tests only

| Condition | Earlier reader | Complete clauses |
|---|---:|---:|
| Single-ingredient prompts answered correctly | 6/6 | 6/6 |
| Multiple complete imperatives, English | 0/17 | 17/17 |
| Same, Tamil | 0/2 | 2/2 |
| Same, Hindi | 0/2 | 2/2 |
| Same, mixed Tamil and English | 0/2 | 2/2 |
| Appropriate refusal | 31/32 | 32/32 |
| Incorrect affirmative among returned measures | 1/7 | 0/29 |
| Bound measure, ingredient and parent references | 21/21 | 87/87 |
| Unauthorized affirmative on draft or notes | 0/122 | 0/122 |

All 61 correlated questions were authored for software testing. The before condition is the earlier whole-line parser. Warm p95 over 1,830 Node queries on single-record inputs changed from 0.0083 to 0.0568 ms. Peak process RSS was 85,560 and 85,952 KiB. Timing excludes browser startup, inference and transfer. No population precision estimate.

## Unchanged real development inputs

On the three previously observed sources, answers remained 8/9 (pasta), 11/11 (eggplant), and 8/8 (noodles). Total 27/28, 7/7 locations, 3/4 measures, 17/17 unsupported declined, 16/16 answer references correct. No new direct hits. Search retained the same 55/56 relevant lines in five. The habitual can of paste remains a missed answer. The reader now links the full parent line, including that qualification. There are 4/4, 2/2 and 6/6 expected secondary links respectively across eight unresolved prompts. The original number of affirmed facts did not change.

[Chromium checks](../../../evidence/400182e553564d74067f47152fe7e14a8c94fbc3ad94edc0d9e9adbffaaf57dc.txt) exercised these twelve jumps at 1350 and 360 px and the word-timed coconut oil citation. [Temporary fixtures](../../../evidence/5e88bfd24f9d1f4f43650a1aeac8f832937cc88d915e28d4b635d8213759c9b2.txt) checked separate Tamil and English measures, print, export, an unknown, notes and silent inputs. Those fixtures include no actual human speech.

Keep these changes for private navigation. ASR mistakes remain possible. A transcript phrase identifies the words in the transcript. It cannot verify the underlying fact or establish a recipe total. Independent generalization, accented speech and native-language kitchen validation remain open. No model requests or evaluation-partition changes.

Replay with `make binding-probes library-language-test manual-flow` and `make library-development-check` using the original local sources. The control matches the pre-change reader hashes. Preserve both JSON files.
