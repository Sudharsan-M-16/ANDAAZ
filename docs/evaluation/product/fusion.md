# Did short sound changes help choose the right view?

The [registered comparison](fusion-protocol.md) at `7af81af` reproduced all 43 previous choices, then predicted one recording at a time using the other two. Each ranking used the same six source times. A relevant picture has a positive grade for the depicted operation. A joint hit must also land inside the annotated time interval. The 31 visible operations, ten hidden operations and two unmatched proposals remain in every comparison.

| Method | Joint / 31 | Relevant / selected | In time / 31 | Within two seconds / 31 | Hidden declined / 10 | Extra selected / 2 | Lost / gained joint |
|---|---:|---:|---:|---:|---:|---:|---:|
| [Prior reranking](visibility.md) | 16 | 20/33 | 18 | 25 | 8 | 1 | 0 / 0 |
| Learned without sound | 14 | 18/38 | 18 | 26 | 5 | 2 | 3 / 1 |
| Learned with sound | 15 | 19/38 | 19 | 27 | 5 | 2 | 3 / 2 |
| With sound and two votes | 15 | 19/37 | 19 | 26 | 6 | 2 | 3 / 2 |

Sound changed one timestamp in each recording. One change, noodles word 89, gained a joint hit compared with the silent arm. No other joint result changed between the two learned arms. The primary arm had 3, 9 and 3 joint hits across pasta, eggplant and noodles. Earlier reranking had 3, 11 and 2. Both learned arms displaced pasta word 4 and eggplant words 69 and 82. All three challengers selected both unmatched proposals. No input failed and no invalid time was credited.

**Decision** · Reject the change. Better timing alone would hide a loss in relevance and more offscreen selections. Retain manual inspection. These three English development clips use provisional grades, with only 20/31 jointly attainable at the six centers. The sound measurements cannot identify the cause of a change. New evidence would need a different observation of the action or independent labels. Avoid fitting these same combinations again.

[Inputs](fusion-inputs.json) · [All choices, scores and changes](fusion-scores.json) · [53 tests and enrollment](../../../evidence/0b120ca30d9d78e15044d8ebcd43c9072c5c7622079550c1f32981c04c11901c.txt) · [Scoring and exact replay](../../../evidence/8ef63dd75a3e9c269619082585ff40eeaad2e468ac4a8c2107e9c17fab0357cd.txt). Run `make fusion-test fusion-replay` with the licensed development cache. Scoring took 133 ms and replay took 136 ms, excluding earlier model work. Zero new model requests. No held-out, private owner or cloud inputs.
