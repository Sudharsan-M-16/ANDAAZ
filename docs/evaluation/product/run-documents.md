# Checking private run documents

Use `make contract-check CONTRACT=job < job.json`. Supported kinds for this group are `consent`, `job`, `manifest`, `trace` and `result`. The command checks a single document and prints a generic outcome. [General limits](interchange.md) apply.

A valid consent document can record a refusal. The [separate local check](../../../src/andaaz/v1_run.py) requires adult confirmation, local permission, current consent reference, asset digest and no withdrawal. Parsing grants no right to process, publish, invoke a model or make a purchase. There is no conversion of existing permission records to new attestations.

The job identifies the current run. Assets use an exact private job and run prefix. Traces distinguish successful attempts, repairs, errors and unresolved timeouts. Unobserved token counts can remain null. A repair requires a preceding rejected response. Timeouts and denial cannot justify another slot. A result must account for its cards, references, ingredient summaries, unknowns, rejections and trace. `validate_run` checks that the final records agree and recomputes each asset digest and size from supplied bytes. Claim validation against the underlying speech and observations still requires the [separate evidence path](cards.md).

[93 tests](../../../evidence/c023465f715517884cd2f2146c9aa7cd654aa96343ed03215d2797dbcc3e5cd0.txt) include synthetic documents, changed scope and bytes, omitted and duplicate fields, forged summaries and inconsistent provider history. Counts include existing interchange tests. This evidence covers the offline contracts only. It does not establish human authority, semantic truth, live service availability or release eligibility.
