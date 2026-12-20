# Six views per action · reject promotion

Development only at `74957f8`. [Frozen comparison](sequence-protocol.md) · [inputs](sequence-inputs.json) · [provisional AI grades](sequence-grades.json) · [redacted turns](sequence-turns.json) · [all outcomes and losses](sequence-scores.json).

All 43 proposals share their six candidates across the three selectors. The 31 visible references, 10 hidden actions and two extra proposals stay in the study. Transcript-only offers no picture on any of them. Joint means a relevant view inside the reference interval.

| Recording | Visible | Joint nearest word | Joint nearest line | Joint model | Model exact / within 2 s | Model relevant / selected | Supported / described | Joint with support |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Pasta | 7 | 1 | 2 | 3 | 3 / 4 | 5/10 | 1/3 | 0 |
| Eggplant | 14 | 9 | 8 | 10 | 10 / 13 | 12/14 | 9/9 | 7 |
| Noodles | 10 | 3 | 3 | 2 | 7 / 8 | 2/16 | 3/7 | 2 |
| All | 31 | 13 | 13 | 15 | 20 / 25 | 19/40 | 13/19 | 9 |

Word and line both hit 16/31 exact, and 22/31 and 23/31 within two seconds respectively. Four joint word successes and three joint line successes were lost. The model missed five of the 20 reachable joint cases. It correctly declined 3/10 hidden actions (3/3 abstentions), chose both extra proposals and produced zero invalid references. The closed output vocabulary cannot assert an amount. Only 9/31 visible cases had all three properties. Six descriptions were unsupported. Both promotion rules fail. Timely speech and even a nearby pan often fail to localize the action. Keep the six positions available for inspection without automatic labels. Three correlated recordings with developer grades cannot establish generalization.

**Resources.** [Fresh run](../../../evidence/c90f8bb159b1f95e50c7f5a210bd81a2a2a8a664aa9eb1f658d4787da7484b3d.txt) used local Strands with Ollama Qwen3-VL 4B, one call per proposal, 152645 input and 779 output tokens. Wall 99.762 s, client CPU 1.327 s and client peak RSS 100668 KiB exclude the provider process from CPU and RSS. Zero additional spend. The wrapper exited 143 after writing all 43 turns. The [93 device samples](sequence-gpu-partial.csv) reached 4477 MiB. The stream ended early and the full peak is unknown. [Offline scoring](../../../evidence/7805862e0482906229f2d895fbc6b6870e700d43c8f98f232b6c08f4e6df97ba.txt) checked all 43 cached turns with no retries or additional inference. Use `make sequence-replay` for the redacted evidence.
