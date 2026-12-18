# Private corrections stay with the owner

Use the owner's Linux or WSL account. Run `make review` for Mugu Bondibai, or
`make review-jollof` for Jollof rice. These commands show the original transcript,
one-based cue numbers, history and current revision. Times use the original
recording. Both commands work without downloading any media.

Use `make review-edit` or `make review-edit-jollof` only with a genuine reason
to confirm a missing ingredient amount. Choose `confirm` or `unknown`. For
confirmation, enter the ingredient as transcribed, a positive decimal with
up to six places and one of cup, tablespoon, teaspoon, spoon, gram, kg, ml,
litre, piece or pinch. Use an alias, record the basis for the decision and
review the displayed request. Only typing `yes` saves it. To retract an
interpretation, append another decision. Read the history in revision order.
The last entry for a cue is the current private decision.

Each [entry](../../schemas/owner-entry.schema.json) binds the canonical
result hash, original recording hash, zero-based utterance index, revision,
request identifier, timestamp and previous checksum. Unknown includes a cue
with just a duration. The owner chooses the ingredient. A textual match is
only a guard against selecting the wrong line, never verification of the
value. An amount already spoken cannot be replaced by this workflow.

A Linux file lock serializes changes under `data/jobs/reviews/`. A stale
request fails. On an interrupted save, inspect the history before retrying.
Each request ID can append once. The reader refuses incomplete, malformed
or inconsistent entries. A checksum chain detects incidental damage. Anyone
who controls the owner account can rewrite or truncate a local file. Keep
the folder private and back it up with the source if needed.

No original, benchmark, ASR line, model choice or static site file changes.
No review endpoint, analytics, upload or public correction is provided.
Do not record these terminal commands in the execution ledger or commit
a review file. All append tests use isolated temporary directories.
