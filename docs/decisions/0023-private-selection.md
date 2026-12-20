# 0023 · Keep experimental image selections in a separate private run

The [speech reader](0021-private-card-review.md) can show images as candidates. Its saved claims remain independent of any model decision. The optional command adds a private record with a distinct input identity, UUID4 and a revision for each authorized run. It never modifies an existing card, candidate ZIP or lesson.

## Identity and replay

Hash a canonical description of the pipeline version, local permission, source, exact transcript, regenerated archive, reviewed model digest, prompt and configuration. The first 32 hex characters after the prefix `j` identify the job. The archive includes the immutable parent candidate revision. A new source or different pipeline input starts a different history. The trace includes the Git commit at start. It does not attest that the checkout had no edits.

The manifest uses a logical namespace under the job and run. Rebuild the transcript, run-specific candidate document and display and model JPEG bytes from the verified source. Retain the original candidate archive once. Recompute each referenced byte count and SHA-256 on replay. Read only regenerated ZIP members in memory. The compact run documents and receipts live beside a revision header and a final checksum. No duplicate media store or external object storage is involved.

## Settlement

One owner workspace lock, a source lock and the [shared local allowance](0022-local-allowance.md) serialize execution. The expected revision and run must still match before starting. Reserve each cue slot before dispatch. Reject any changed authority. A second call can correct a rejected response or retry throttling once. It gets fresh context, the original images and at most a validation code. Never pass through rejected prose. Retain hashes of invalid responses and canonical accepted answers. Provider failures carry fixed codes. Unknown timeouts retain reservations.

Reconstruct the cards, trace, manifest and result independently before marking a run ready. Compare the receipts to the durable attempt outcomes. Check permission, revision and active run again. Only the conditional ledger transition authorizes reopening the documents. A crash may leave incomplete files. A cancelled or failed run cannot disclose a result, restore a previous run as current or retry itself. New processing after settlement requires another owner decision.

These controls assume a trusted local workspace. Wholesale replacement or removal of the store and its checksums is outside this boundary. Withdrawal removes inventoried derivatives and prevents reuse. The source-free quota tally remains. Generated visual choices stay experimental even when the provider response passes every structural check.
