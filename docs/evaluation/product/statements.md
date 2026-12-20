# Source-linked quantities · 20 December 2026 UTC

## Owner workflow

After preparing a private recording, run one of these commands from the project root.
The commands verify the current permission and existing media. They never transcribe,
contact a provider, publish the result or read an arbitrary path.

| Command | Required source |
|---|---|
| `make statements-manual` | A timed human transcript from the manual workflow |
| `make statements-edition` | A timed human edition or a new English job with its speech runtime receipt |
| `make statements-small-auto` | An existing multilingual draft. Replace `small` with `large-v3` or `auto` with `ta`, `hi` or `en` to match the saved choice |

The two files in `data/jobs/statements/<recording hash>/` share a job and run prefix.
The transcript records the proxy, original words, language, word clocks, model and
runtime where applicable. The candidates file identifies the exact source span for
each measured phrase. Read offsets as Unicode code points with an exclusive end.
Use the same command to check the saved pair against the authorized revision.
It refuses altered, duplicate or incomplete pairs. A different transcript revision
creates a new pair. Withdrawal preview includes these files and the English speech
receipt. Downloaded copies outside the workspace remain the owner's responsibility.

In a newly built private library, **Recipe guide** displays normalized human
measurements beside the source wording. **Save guide JSON** and **Save JSON** include
`statements[].normalized` when available. Each entry carries the v1 amount and
a separate, bound citation. The ingredient list can summarize a single matching
mention. Repetitions, notes and owner decisions remain separate. Existing standalone
copies keep their original behavior.

## Acceptance evidence

- [Initial failed import](../../../evidence/e0c3a3fc1ff5b90f9ecc18a7240467854f2f534c83348afbf135369cdea4ed49.txt)
  preceded the implementation. [make statements-test](../../../evidence/69d893a90a2b07afac552b2c8ecb75be10bdc7dbc2c4e6be37210e2f6153bf16.txt)
  passed 174 Python and seven reader tests. Cases include Tamil and Hindi digits,
  mixed scripts, punctuation, fractions, correction provenance, edited source spans,
  ASR thresholds, duplicate fields, signed numbers, alternative ingredients, prompt-like
  speech and a changed timing receipt.
- [make statements-check](../../../evidence/c1997ed851c8354473c21c4e8ba4aac76583a6c89b5099adc7a6802e2aba47b7.txt)
  replayed the licensed [pasta development source](../../../scripts/product/draft_smoke.py).
  Nine segments, 145 word anchors and five cues reproduced with no new inference and
  zero structured draft amounts. A separate generated test pattern, tone and
  synthetic transcript exercised the owner workflow. At 360 and 1280 px, the
  downloaded guide and excerpt matched `two spoons ghee` at `s0001:0-15` and a
  mixed-script teaspoon revision. Both are software fixtures. A unit substitution
  failed. Withdrawal was checked on the disposable copy alone.
- [make recipe-check](../../../evidence/747c25e5fbedae2a99e6912fd644914de9a803c253a6254b4b9a8323dc85dd14.txt) retained all 45 lines, 43 action
  links and 43 distinct ingredient-line jumps on both widths. Six print PDFs,
  keyboard interaction, offline operation and the existing axe checks passed.

## Scope

A generic spoon stays a spoon. Positive decimals use exact arithmetic with up to
six decimal places. The parser declines a third instead of rounding it. It
recognizes a bounded set of complete clauses. It never adds values or uses a
gesture to infer a unit. Unreliable or absent confidence metadata blocks structured
amounts. The private reader requires a human transcript for normalization even if
a draft has strong scores. English jobs made before timing capture still open
normally, but the automatic v1 exporter cannot invent their runtime. Timing cues
quote the entire segment. The speech detector retains twelve cues by category
and time, with an omitted count. The original transcript remains available.

These are contract and regression results. Independent quantity recall, natural
multilingual accuracy and visual selection need separate evidence. The v1 formats
also support `make contract-check CONTRACT=transcript` (or `amount`, `cue_candidate`,
`candidates`) with a single offline document on stdin. A standalone structure check
cannot establish the original recording or justify a claim.
