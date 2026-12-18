# What changed when the model could see?

On one Jollof rice excerpt, the nearest timestamp hit **3 of 6** reference
intervals. ANDAAZ hit **2 of 6**. Both hit **4 of 6** with two seconds of
slack. ANDAAZ did not beat the midpoint rule on the primary measure. A
correct time alone cannot establish whether an image description is true.

## Evidence and limits

The [AfricaRice recording](../../data/sources/jollof.json) contributed one
two-minute excerpt, 119–239 s. [Shaai Sattar's development recording](development.md)
was used to build the feature. No development scores are pooled with the
holdout. [The protocol](protocol.md) and inference code were committed
at `68bf0d1`. The [freeze](freeze.json) at `595e761` records the exact
inputs, code, weights and reference file hash. The first and only
[trial](../../evidence/67b469dd370656565730829caab5c1e5cc2b6357de8ed9a178036a9d1e0b6f78.txt)
ran from that commit.

**Provisional, AI-assisted references.** Codex listened to the original sound
in overlapping sections and reviewed numbered source frames at one and two
frames per second before running ASR or either model path. Fourteen spoken
instructions were marked, thirteen with visual targets. The resulting windows
are approximate. They have no independent human review. An interval ending at
32.500 s excludes the picture at exactly 32.500 s, a one-millisecond miss
under the predeclared half-open convention. This is an example of sensitivity
to the reference boundary. There is no statistical claim across dishes,
languages or people.

## Measured outcomes

[Machine summary](../../evals/results/summary.json) ·
[Every case](../../evals/results/per_case.csv) ·
[Retained lesson](../../evals/results/result.json) ·
[SDK and stage trace](../../evals/results/run.json)

The same six detected utterances from one English transcript went to all
systems. Each visual method used the same three candidate JPEGs per cue.
The text control used the same model with a different, text-only structured
extraction prompt. Nearest shares the deterministic measure extraction with
ANDAAZ. Neither visual method converts pictures to amounts.

| Shared measurement | Result |
| --- | ---: |
| Matched / predicted cues | 6/6 |
| Matched / reference instructions | 6/14 |
| Detector F1 | 0.60 |
| Misses / unmatched predictions | 8 / 0 |
| Candidate set includes a time in the target, matched visible cues | 3/6 |
| Candidate coverage with 2 s slack | 6/6 |
| Candidate references checked against source, decoded times and image hashes | 18/18 |

| Measurement | Text only | Nearest | ANDAAZ |
| --- | ---: | ---: | ---: |
| Frame selected | N/A | 6/6 | 6/6 |
| Inside target / matched visible | N/A | 3/6 | 2/6 |
| Inside target / all selections | N/A | 3/6 | 2/6 |
| Inside or within 2 s / matched visible | N/A | 4/6 | 4/6 |
| Median distance among selected matches | N/A | 637.5 ms | 288.5 ms |
| Explicit visual abstentions | N/A | 0/6 | 0/6 |
| Correct abstention / all references without a target | N/A | 0/1 | 0/1 |
| Relevant missing ingredient amount left unknown / all labelled missing | 5/11 | 5/11 | 5/11 |
| Phrases absent from the linked ASR line / all emitted measures | 0/3 | 0/1 | 0/1 |
| Outside the conservative measure grammar / emitted | 2/3 | 0/1 | 0/1 |
| Exact reference measure wording recovered | 0/4 | 0/4 | 0/4 |
| Provider failures | 0/6 | N/A | 0/6 |

These small denominators matter. The two rejected text phrases were ranges,
present in speech but outside the product grammar. The one retained product
measure was a duration. ASR rendered “two” as “2”, which the lexical reference
comparison deliberately does not normalize. The measure check counts source
agreement only. Independent frame relevance, factual accuracy, WER, and
usability remain unmeasured.

## Failure record

- The first transcript line joins heating oil and frying beef. Matching links
  the grouped prediction to the earlier speech, leaving reference 2 unmatched.
  The first selected image is 5,251 ms from the oil interval. The removal cue
  is 2,025 ms early. Neither candidate set includes an exact target.
- The onion and tomato paste cues hit their times. On tomato paste the model
  described grains. The picture shows a red paste on a utensil. A closed
  vocabulary and a valid candidate letter can still give a poor description.
  This is a post-run inspection, outside the reference scores. The evaluation
  player flags the original model text and keeps the picture available.
- The chili and garlic cue missed by one millisecond. The blended tomato
  cue missed by 576 ms, while nearest missed by 4,326 ms. The following
  speech-only timing instruction (reference 8) shared its ASR line and was
  missed. A miss earns no abstention credit.
- References 9–14 fell inside two long ASR segments (17.70 and 17.00 s).
  The 12 s detector rule excluded both. No cues were dropped by the nine-cue
  cap. Review the complete transcript for instructions outside the cards.
  The original pipeline and labels remain frozen. A future word-timed
  sentence splitter needs a new independent recording for assessment.

## Local resources and reproduction

The verified proxy was already cached. This comparison measured 37,516 ms
including input checks (311 ms), decoded-frame audit (3,570 ms), fresh ASR
(7,600 ms), cue detection (below 1 ms), extraction (2,123 ms), visual alignment
(21,686 ms), text control (2,186 ms) and assembly/export (25 ms).
Subtotals omit small bookkeeping intervals. Original download and encoding are
excluded. Python used 43,217 ms CPU and 870,224 KiB peak RSS, excluding the
separate Ollama process, FFmpeg and GPU. SDK counts were 20,545 in / 226 out
for vision and 547 in / 79 out for text, six turns each. Additional service
spend was **$0** using local compute. No invoice or hardware cost is estimated.

On a source checkout, `make study-check` checks the saved run with no models
or private labels. `make verify` checks receipts, frozen file hashes, counts
and the published case arithmetic. `make score` recomputes scores locally
with the exact private file. An outside reviewer can inspect the case table
and use `make worksheet` to collect new labels but cannot reproduce private
annotation choices from hashes. `make archive` replays both licensed lessons
after `make sources`. Never present that replay as new inference.
