# Comparing two recognizers on the same speech

**Keep the current draft decoder.** The primary agreement rule added four Tamil word edits and one Hindi word edit compared with the same search without Whisper. Neither language passed the [predeclared tests](agreement-protocol.md).

All three [earlier controls](ctc.md) reproduced on the paired 32 Tamil and 32 Hindi FLEURS development recordings. This comparison fixed the [input and method digests](agreement-inputs.json) at `5586701`. Each candidate remained a string supported by a cached IndicConformer path. Every method returned 32 nonempty hypotheses in each language. [Full counts, paired differences and losses](agreement-results.json) contain only hashes and measurements.

| Language and method | Word edits | WER | Code point edits | Exact sentences |
|---|---:|---:|---:|---:|
| Tamil wide | 141/489 | 28.83% | 476/3959 | 3 |
| Tamil agreement | 145/489 | 29.65% | 480/3959 | 3 |
| Tamil word risk | 142/489 | 29.04% | 478/3959 | 3 |
| Tamil word risk with agreement | 141/489 | 28.83% | 474/3959 | 4 |
| Hindi wide | 91/746 | 12.20% | 179/3053 | 8 |
| Hindi agreement | 92/746 | 12.33% | 175/3053 | 8 |
| Hindi word risk | 90/746 | 12.06% | 178/3053 | 8 |
| Hindi word risk with agreement | 90/746 | 12.06% | 177/3053 | 8 |

| Primary relative to control | Sentences better / tied / worse | Change in word edits | Paired 95% change in WER (pp) |
|---|---:|---:|---:|
| Tamil greedy | 7 / 22 / 3 | −4 | −2.68 to +1.05 |
| Tamil width 12 | 5 / 22 / 5 | +3 | −1.33 to +2.98 |
| Tamil wide | 5 / 22 / 5 | +4 | −0.89 to +3.11 |
| Hindi greedy | 1 / 26 / 5 | +4 | 0.00 to +1.21 |
| Hindi width 12 | 3 / 25 / 4 | +1 | −0.53 to +0.83 |
| Hindi wide | 3 / 25 / 4 | +1 | −0.53 to +0.83 |

Widening the search and combining alternate spellings changed Tamil counts more than the primary agreement rule helped. Hindi agreement reduced code point errors relative to the wide control while adding word errors. The secondary rules still miss both targets. None establish natural cooking speech performance or justify an extra recognizer in the product.

[Enrollment and 26 tests](../../../evidence/0a919e696491c598ff455c657238b100639f44b7b4ee80abb0479723fb69698c.txt) · [First score](../../../evidence/531b9cfe722a16acbf43a6635c185640d480f3160306bc4f8929526e3f792c8e.txt) · [Exact replay](../../../evidence/840ebcc380a7b32b7d04fe4cfae70fea1c912369e58ebb027d2e6dc196da1af9.txt). Use `make agreement-replay` with the recorded inputs. The first decoding took 26.130 s, excluding verification and scoring. Earlier recognizer costs are separate. No new inference or external requests.
