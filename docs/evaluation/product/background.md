# Calibrating search against general speech

**Keep short passages.** The new gate declined eight of twelve unsupported searches and left thirteen of sixty genuine archive questions empty. It lost eleven previous targets and added one, so it fails the [registered acceptance tests](background-protocol.md). Grounded answers do not consume these suggestions.

| Method | Archive top five /60 | First /60 | Single top five /60 | Unsupported declined /12 | Archive gain / loss | Grouped 95% change interval (pp) |
|---|---:|---:|---:|---:|---:|---:|
| Short passages | 45 | 26 | 53 | 0 | 0 / 0 | Reference |
| Centered | 41 | 24 | 51 | 0 | 2 / 6 | −18.33 to +3.33 |
| Background | 40 | 22 | 50 | 0 | 1 / 6 | −18.33 to +1.67 |
| Selective | 35 | 18 | 42 | 8 | 1 / 11 | −30 to −5 |

Selection found 11 English, 11 Hindi, five Tamil and eight mixed targets out of 15 each. All methods kept 53/56 archive and 55/56 single-recording legacy targets. Reference centering had already reduced archive recall before the gate. These general-language sentences do not establish a reliable threshold for short culinary questions. The 15 shared developer-written intentions and three English source recordings limit interpretation. Resampling by intent describes this development set only.

[Enrollment at 801bbf7](background-inputs.json) · [33 tests and registration](../../../evidence/c0750b4d6ffe800a7b81d0f30285cd6949ec5d7539fbf536ab145e6abeb4d153.txt) · [Score and exact replay](../../../evidence/f8b88bcaa2768815806a35deb3842516a9c41edd3ecb1fc0457d19cbabd56c23.txt) · [All lists and paired outcomes](background-scores.json)

`make background-test background-freeze` verified all 196 existing rankings. The 126 common reference IDs split into 63 fit and 63 calibration IDs. Each ID kept all three languages together. No overlaps needed removal. `make background-score background-replay` reproduced the same output digest. Estimated warm p95 was 5.126 ms across both scopes including all three experimental rankings and cached historical query encoding. This excludes loading, the original concept lookup and source verification. The source verifier reads the approved development audio files for hash checks. The protocol restriction on audio reads applies to decoding and analysis. No audio was decoded for this study. No new model request, account access or independent evaluation.
