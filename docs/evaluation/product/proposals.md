# Optional actions in the review pool

All 15 controls and all 41 development references replayed under the [registered comparison](proposals-protocol.md). We reused 12 earlier calls. All 18 deterministic cues survived every arm. The rule spans already touched nine references. No protected inputs, new labels or inference.

| Additions to rules | Proposed | Beyond input | Already overlaps within input | Over pool limit | New references / added | Redundant | Unmatched | Covered / 41 | Failed calls | Prior time in ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| None | 0 | 0 | 0 | 0 | — | 0 | 0 | 9 | 0 | 0 |
| Lexical | 51 | 15 | 6 | 12 | 15/18 | 1 | 2 | 24 | 0 | 0 |
| 4B lexical | 48 | 12 | 7 | 11 | 16/18 | 1 | 1 | 25 | 0 | 11,580 |
| 4B open | 0 | 0 | 0 | 0 | — | 0 | 0 | 9 | 3 | 5,856 |
| 8B lexical | 49 | 13 | 6 | 12 | 16/18 | 1 | 1 | 25 | 0 | 25,230 |
| 8B open | 38 | 3 | 6 | 11 | 10/18 | 1 | 7 | 19 | 0 | 9,698 |

Both lexical model arms gained the same single eggplant reference (index 7) over the lexical union without losing another. Both spent two slots on additions that yielded no new reference. Open 8B gained three and lost eight. All three open 4B calls failed. **Keep learned additions disabled.** No arm passed the zero-false-addition condition. Text overlap cannot validate a visual state, a quantity, or a cooking instruction. Independent yield is unknown.

See [per-recording decisions and misses](proposals-scores.json) and [score and replay](../../../evidence/834d094f33750ddd6d00977d2dbea59e909b151dd9788eb65d101182c3417074.txt). Use `make proposals-test proposals-replay` with the original licensed development cache. Replaying does not modify the registration or predictions.
