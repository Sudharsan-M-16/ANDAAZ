# What a timed word can recover

**Keep both the word and the whole line. Reject the proposed redistribution of pictures.** In a pasta demonstration the visible action ended 2.38 seconds before the indexed word. A learner who jumps straight to that word can miss the action even with a perfect seek. The full line contains 3.08 seconds of it.

[Protocol at 8661bf3](navigation-protocol.md) · [Numeric clocks](navigation-clocks.json) · [All cases](navigation-results.json) · [Scorer](../../../scripts/product/navigation.py) · [Verification](../../../tests/test_navigation.py)

## Scope

The three English development excerpts contain 41 provisional AI-assisted references. Thirty-one have a visible target and ten have none. This is exploratory analysis on known data. A hit below means a timestamp falls in a marked interval. It cannot establish that the frame shows the right detail or that a model can recognize it. The [protected trial](../rc2/timing.md) used different speech matching and had 14/31 candidate hits. Its result, Jollof, the two reserves, the private player, RC1 and both films are unchanged. No inference, uploads or additional service expenditure.

[Clock extraction](../../../evidence/c593206df555c174b0fa534e843f6269a940884c1d4f48ab6666a961e11e9872.txt) verified all 2,104 eighth-second ticks against the decoded 24 fps excerpts and matched the stored word and clause indices. Time is in milliseconds relative to each proxy. The original slot limits come from the three JPEG positions per request in [the previous trial](../rc2/trial-inputs.json). Only the registered development clips enter scoring. The secondary limit of 27 positions per recording is a diagnostic ceiling. No additional frames were sent or added to the player.

## Where the exact hits went

The control gives the earliest words up to three samples each. Spread distributes the same budget across more words. The primary comparison uses all 51 words with ordinary bin centers. All fractions keep their actual denominators, including missed actions. References use zero-based indices within recordings.

| Recording | Position budget | Exact, control → spread | Within 2 s, control → spread | Exact gains | Exact losses |
| --- | ---: | --- | --- | --- | --- |
| Pasta | 12 | 2/7 → 2/7 | 2/7 → 3/7 | 6 | 2 |
| Eggplant | 27 | 8/14 → 11/14 | 8/14 → 13/14 | 8, 12, 13 | None |
| Noodles | 12 | 2/10 → 5/10 | 2/10 → 6/10 | 8, 11, 12 | None |
| Pooled | 51 | 12/31 → 18/31 | 12/31 → 22/31 | 7 gained, 11 kept | 1 lost |

**Why this fails the gate.** For pasta reference 2 the target was [12.500, 16.500) seconds. Word 34 had three positions at 10.375, 11.750 and 13.125 seconds. Only the last reached the action. Spread left 11.750 seconds, 750 ms early. The pasta totals hide this loss because a different reference gained a hit. The protocol required every exact hit to survive. The higher ceiling and clause runs cannot override that decision.

A separate [post hoc diagnostic](../../../evidence/59daedf8c9aab1ba648770eeb2f3626ea6fe3d7c013cade327f4cc3e4bd9be2b.txt) counted every possible grid point inside each boundary. Of the 31 visible references, 27 had a target tick in their parent line. Starting from the word kept 26. Stopping at the next marker, four seconds or the line end kept 21. At the primary budget 19 of those were actually scheduled and 18 sampled exactly. Even perfect sampling inside the full-index windows could reach at most 21/31 here. A better picker cannot restore the ten unreachable targets under those constraints.

## All allocations

Across the complete index, the earliest eligible word overlapped its own marked speech for 39/51 proposals and 39/41 references, F1 78/92. The first word per clause had 39/44 precision and 39/41 recall, F1 78/85. Those matches use [operation groups](anchor-grades.json), which admit several word IDs. The [stricter literal match](retrieval.md) yields 37/51. Neither measure scores complete instructions. Duplicates and out-of-scope words consume slots when scheduled. The same owner is retained even if a later duplicate has a better picture.

The table reports pointer metrics for words actually given at least one position. “Hidden” counts scheduled words matching off-camera references. Those ten actions have no valid target. Scheduling cannot earn abstention credit. All controls and variants had zero repeated or invalid positions within a recording.

| Budget and index | Policy | Used | Pointer precision | Recall | F1 | Visible scheduled | Hidden | Exact of scheduled visible | Within 2 s of scheduled visible | Exact / 31 | Within 2 s / 31 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Primary full | Triples | 49/51 | 15/17 | 15/41 | 30/58 | 14/31 | 1/10 | 12/14 | 12/14 | 12 | 12 |
| Primary full | Spread | 51/51 | 34/43 | 34/41 | 68/84 | 28/31 | 6/10 | 18/28 | 22/28 | 18 | 22 |
| Primary full | Spread, first tick | 51/51 | 34/43 | 34/41 | 68/84 | 28/31 | 6/10 | 14/28 | 20/28 | 14 | 20 |
| Primary clause | Triples | 50/51 | 15/17 | 15/41 | 30/58 | 14/31 | 1/10 | 12/14 | 12/14 | 12 | 12 |
| Primary clause | Spread | 51/51 | 35/40 | 35/41 | 70/81 | 28/31 | 7/10 | 18/28 | 23/28 | 18 | 23 |
| Primary clause | Spread, first tick | 51/51 | 35/40 | 35/41 | 70/81 | 28/31 | 7/10 | 14/28 | 19/28 | 14 | 19 |
| Ceiling full | Triples | 79/81 | 23/27 | 23/41 | 46/68 | 20/31 | 3/10 | 16/20 | 18/20 | 16 | 18 |
| Ceiling full | Spread | 81/81 | 39/51 | 39/41 | 78/92 | 31/31 | 8/10 | 21/31 | 27/31 | 21 | 27 |
| Ceiling full | Spread, first tick | 81/81 | 39/51 | 39/41 | 78/92 | 31/31 | 8/10 | 18/31 | 25/31 | 18 | 25 |
| Ceiling clause | Triples | 80/81 | 24/27 | 24/41 | 48/68 | 21/31 | 3/10 | 16/21 | 19/21 | 16 | 19 |
| Ceiling clause | Spread | 81/81 | 39/44 | 39/41 | 78/85 | 31/31 | 8/10 | 22/31 | 28/31 | 22 | 28 |
| Ceiling clause | Spread, first tick | 81/81 | 39/44 | 39/41 | 78/85 | 31/31 | 8/10 | 19/31 | 25/31 | 19 | 25 |

## Guided replay

Aggregate time counts one playback per shortcut, including the 12 extras. Repeated lines therefore count repeatedly. The times describe potential playback, with no inference about learner behavior. Each visible target counts at most once. The half-second check uses one continuous overlap.

| Source | All shortcuts | Sum from line start → word start | Any overlap | At least 500 ms |
| --- | ---: | --- | --- | --- |
| Pasta | 12 | 124.740 → 73.260 s | 7/7 → 6/7 | 7/7 → 6/7 |
| Eggplant | 19 | 73.920 → 43.900 s | 12/14 → 12/14 | 11/14 → 10/14 |
| Noodles | 20 | 108.680 → 62.960 s | 8/10 → 8/10 | 8/10 → 8/10 |
| Total | 51 | 307.340 → 180.120 s | 27/31 → 26/31 | 26/31 → 24/31 |

Pasta reference 9 ended at 51.500 s and word 139 started at 53.880 s. Eggplant reference 2 retained only 300 ms of an original 2,640 ms overlap. A line jump cannot reach eggplant references 10 and 14 or noodles references 2 and 3. Full video controls remain important. Preserve the neutral word jump and the transcript row above any attempt to derive new culinary claims.

## What played in Chromium

[Playwright check](../../../scripts/product/navigation.mjs) · [Word jumps](../../../evidence/81cdd2be9da274fce98f14453785bc30d53a68addd37cef40fd54c9b19aee7be.txt) · [Full lines](../../../evidence/c428142dfc097882ec2e7490f665af26d5d945a498301aaa7c38d107fa02f970.txt) · [Follow-up frame times](../../../evidence/05a41b38ddea7aeae64a446e58cabe2f592f5d7b47f4cfea302e5a24332a576d.txt)

The separate local pasta export is **59.125 s** and has nine transcript lines. The research excerpt above is **59.000 s**. They share the original source but have different speech boundaries. The browser test pins the exact private HTML digest and checks the embedded source and excerpt duration. No timestamps are exchanged between the two.

With the 360 px offline player muted, the keyboard activated 12/12 shortcuts and 9/9 full lines at normal speed. All 21 seek event times matched the requested millisecond after rounding. All paused on the parent line within 2 ms of the last in-range millisecond. No HTTP request or page error was observed.

A first pass on lines saw 12 of 1,213 video frame callbacks outside the chosen interval. The follow-up recorded which side each landed on. For word replays, 1,167 callbacks were inside, eight started before the word by up to 35 ms and nine were at or past the end by up to 17 ms. For full lines, 1,200 were inside, four before by up to 38 ms and four at or past the end by up to 15 ms. A video frame can straddle the start. The browser can present a later frame before the pause handler seeks back. Callbacks can be skipped or delayed. These are frame timestamps in one browser session, not measured display or audio latency. Guided playback must not be described as frame-exact clipping or used to redact private material.

## Reproduce and audit

* `make product-navigation-score product-navigation-test` uses only tracked records in the installed Python environment. [Final scorer output](../../../evidence/4b554c8fdf0205563eba8b9c7dadbbb668ed933fdd09a69fdb5be2786399f7c3.txt) includes both rejection decisions. The [checks](../../../evidence/59daedf8c9aab1ba648770eeb2f3626ea6fe3d7c013cade327f4cc3e4bd9be2b.txt) cover half-open endpoints, tie rules, empty bins, duplicate words, wrong owners, missing and out-of-window ticks, all 41 records for every arm and the attainable bounds. The 12 allocations reuse the same small sample.
* On the original workstation, `make product-navigation-clocks` additionally requires all three locked development decodes and their proxy and audio files. It checks the snapshot without overwriting any differing file. `make product-navigation-browser product-navigation-lines` needs the pinned, previously authorized private export and Chromium. The local export is excluded from Git.
* The [first export](../../../evidence/d9f88182ac7da2fdb0432f71b77f31c08a5add8603a84b56cc48167c6bbcd06c.txt) had a field collision. Playback overlap in milliseconds replaced the per-case word identifier. A [failing regression](../../../evidence/aacf9ab3462076f2a213b4da5a0db1f3eb77d99de3872b143c0bd577545c8e6e.txt) caught it. The initial file is retained privately as `artifacts/product/navigation-a9a4013c-invalid.json`. Use the corrected digest `91cb9aa766891e4a80bbf0fd4b932fe98016636bd908b7a6aed48a4b76b67846`. All replay identifiers now match the independently stored full-index assignments. Comparing the two after restoring IDs and naming the two overlap fields explicitly gave identical timing records, totals and decisions.
