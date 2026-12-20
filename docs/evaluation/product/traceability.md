# What the task and requirement links establish

The [offline report](../../../scripts/product/traceability.py) checks the [requirements](../../requirements.jsonl) and [tasks](../../tasks.json) in both directions. It uses the twelve groups from the original requirements table. Three later rows for claims, temporal comparisons and questions belong to the expanded set of 71. The eight acceptance scenarios and 28 Ultimate features have their own identifiers. Each requirement counts once.

## Reproduce

Run from the project root with the locked environment.

```sh
make requirements receipt-check submission-check
.venv/bin/pytest -q tests/test_traceability.py tests/test_requirements.py
.venv/bin/python -m scripts.product.traceability --strict
```

The existing requirements gate checks the inventory, dependency graphs, file references, evidence identities and verification prerequisites. The receipt check additionally verifies the complete chain and archive. The submission check connects the judging criteria to the filmed release. All commands above run offline.

The report starts with the requirement links to tasks and follows each task's prerequisites. A later task that depends on an already mapped task still needs its own path from a requirement. A task referenced by multiple rows counts once. Run without `--strict` to list uncovered tasks while updating a checkpoint. Strict mode rejects uncovered tasks and missing links on partial, passed or failed rows in the twelve original groups.

A complete row has implementation, test, receipt and task links. A verified task also needs recorded acceptance, a result, verified prerequisites and a receipt in the ledger with a successful exit and matching file digest. A report can supply the receipt through one relative Markdown link. Failed commands remain part of the history. A directory alone earns no credit. Local generated media directories named by historical tasks are skipped.

## First check on 20 December UTC

At the checkpoint containing `up-entry-check` with `up-release-scope` in progress, the original groups contained 68 rows. All 59 applicable rows without an external block had all four links. Eight rows were inapplicable on this route and independent usability remained blocked. One inapplicable row retained all four links.

| Set | Passed | Partial | Failed | Blocked | Inapplicable |
|---|---:|---:|---:|---:|---:|
| Original twelve groups | 48 | 10 | 1 | 1 | 8 |
| Expanded R rows | 49 | 12 | 1 | 1 | 8 |
| Ultimate features | 12 | 9 | 2 | 5 | 0 |

Of 124 tasks, 93 were linked directly and 31 appeared as prerequisites. All 120 verified tasks linked to successful receipts, 113 directly and seven through reports. The remaining tasks covered owner submission, two independent assessments and release permissions. Rerun the report for later checkpoints.

The [tampering checks](../../../tests/test_traceability.py) cover omitted or duplicate rows, altered source groups, unmapped dependents, cycles, broken reports, failed commands and replaced or unregistered receipts. A valid link establishes provenance. Judging the sufficiency of a test for a particular claim still requires reviewing the linked evidence. Independent evaluation and owner authorization remain separate.
