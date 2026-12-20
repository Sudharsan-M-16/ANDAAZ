# Original decision and test definitions

**First reconciled snapshot** · The 12 December consolidated edition supplied by the owner resolves the 40 placeholders at `e0c8c9c` on the private product branch. D26–39 account for 14. TM01–06, TM11–18, TM20–21 and TM23–32 account for 26. The remaining six TM07–10, TM19 and TM22 had indirect summaries, also reconciled. No registry ID was added or removed. [Latest counts, gaps and all 35 measures](ultimate-distances.md).

## Reading the records

The [registry](../../requirements.jsonl) stores the source file and ID, original decision or scenario in `description`, and the original trigger or expected outcome in `target`. TM24–32 keep the full Given text and repeat the required outcome in the target. [Context](../../criteria.json) adds the original test level, historical task graph and relevant constraints. Only those recovered cells are verbatim. Constraint explanations and the association of current implementations are interpretations. The superseded planning status has no effect on the running system.

* `cited_by` links explicit historical task or audit references. `associated_with` connects related work by function without asserting an explicit citation. `dependencies` follows docs/07 as amended by docs/12 for the applicable branches of this graph. H01–05 were owner or event gates. H04 precedes H05. T14 uses configuration and precedes every real inference, including G1. T13 needs T12 and T14. G1 requires a checked genuine selection, usage and approval. For G2 require a real READY result and AWS evidence on the chosen route. T18 applies only on the workflow branch. T25 needs T13 and T22. T29 needs T02 and T12. T31 additionally requires real ready outputs. T33 hosting is conditional. T34 and T35 audit all nine added scenarios.
* The current `depends_on` and `tasks` point to today's executable prerequisites and [work log](../../tasks.json). A small test can verify one behavior of an incomplete feature. For example, the ghee association test requires the lexicon case, while full R-CUE-03 stays open. Unit tests do not establish multilingual cooking accuracy. Only a successful receipt for the named `accepted_by` command can support a verified recovered row, in addition to verified tasks and prerequisites.
* [Checker](../../../scripts/requirements.py) reconstructs tab-separated ID, description, trigger/expectation and optional level, ordered D26–39 then TM01–32. TM24–32 use ID and full description only. UTF-8 with LF after every row gives SHA-256 `d322bf9fa76faccb8616270ca1362452ca775eca6139b8acab1de0bdfc328797`. This pins the transcribed cells, not the entire original attachment. `make requirements` checks drift, both graphs, IDs, evidence and file references. [Mutation cases](../../../tests/test_requirements.py) reject a changed definition and a receipt from the wrong command.

## Initial disposition

| Original 40 | Count | IDs |
|---|---|---|
| Verified in the indicated scope | 7 | D34, TM03, TM04, TM16, TM18, TM20, TM21 |
| Partial | 29 | D26–33, D35–38, TM01–02, TM05–06, TM11–12, TM15, TM17, TM23, TM25–32 |
| Historical failure | 1 | D39 |
| Inapplicable for this architecture | 3 | TM13, TM14, TM24 |

[158 Python checks and 53 reader checks](../../../evidence/70cd71e9ec2ccb5517a84a356f40b029898181e6dfbfcd7db1be362a55b5b0ca.txt) covered timing, deterministic matching, attribution, local partial withdrawal and undefined ratios. The [first run](../../../evidence/172a0227f4fe0f08e7527a0cb438a841110b04dd04a895b5b1eb854c6135c78e.txt) recorded six failures before the fixes. [Browser proof](../../../evidence/d1aab8140dae04bdf6e76e7e421c688db9fe48e78f26470551a8daf934ea16cc.txt) covers keyboard and seek. [Clean clone](../../../evidence/db33bf4da5a91a9675b060af164d7c0edb54f3641f81f3ab52553cc48e75e4fd.txt) at e0c8c9c used primed local dependency caches without media, 582 Python and 80 frontend tests. [Lock history](../../../evidence/a3aee3e31f87290bb2177f62c552a77d549893808bea0735fc2dc66c09da2633.txt) shows frontend pinning on day two. No retroactive day-one credit.

Under §4 and [ADR 0004](../../decisions/0004-local-strands-proof.md), D34 uses the [real Strands fallback](../../../evidence/5425ce2ef0f4f27f4e4870da73d94ba1d03d1994a7955a8940696393dd55f0a4.txt). Cloud-only A/B gates stay listed as inapplicable on C, excluded from the pass count and retained in the coverage denominator. The separate Ultimate cloud objective stays blocked pending authorization and zero expenditure. [ADR 0005](../../decisions/0005-owner-review.md) keeps owner actions under the OS account. No HTTP status-code credit applies. [Local withdrawal](../../decisions/0014-withdrawal.md) now reports DELETE_PARTIAL with counts on a disposable failure and keeps its established exit 3. Nothing authorizes deleting owner files or remote data.

RC1 release evidence remains scoped to its own tag. Its earlier public verification and hosted CI do not establish publication or CI of this private branch. Keep the frozen Jollof result, independent reviewer requirements and sealed sources separate from all development evidence.
