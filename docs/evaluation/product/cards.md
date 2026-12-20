# Verified private cue cards · 20 December 2026 UTC

## Check a recording

Run `make cards-manual`, `make cards-edition` or `make cards-small-auto` for the respective [frame source](frames.md). Use the exact language, model and extension option of the intended draft. These offline commands validate permission, the transcript revision, proxy bytes, JPEG pairs and candidate records before assembling speech cards. They make no inference requests. Their output is private and is never copied into the public gallery.

The first run saves a file under `data/jobs/cards/<recording hash>/` using the verified candidate job and run. Each card includes the source type, exact original phrase, code-point and time references, candidate IDs, applicable unknowns and supported measurements. A list of known ingredient mentions links back to the transcript. Conflicting units or amounts remain separate and are never added. Vocabulary coverage is finite. A mention need not describe an ingredient used in the dish.

Run the same command before relying on a saved file. Exit zero means the card set matches the evidence. After an individual claim changes, exit 6 means use the separate `quarantine-<digest>.json` report. It contains only the regenerated survivors and rejection codes, with the amounts recomputed from those survivors. The changed file remains untouched. Invalid run identity, source or proxy digest, incomplete envelope, ambiguous keys, withdrawal or a changed ingredient index stops the entire check. Managed withdrawal covers these files. The owner controls external copies.

## What the checks establish

| Codes | Decision |
|---|---|
| V01–V04 | Reject malformed responses, different cue IDs, ineligible frame IDs and out-of-window times. Look up time from the verified sample. |
| V05–V06, V15 | Check both the reason and description. Withhold numeric, measurement, instruction-like, safety or other unsupported wording. Only the reviewed observation vocabulary is eligible. |
| V07–V10 | Rebuild speech and amounts, preserve unknowns, require consistent evidence and reject invented corrections. A valid speech quote can survive an invalid model turn. |
| V11–V13 | Withhold unverified translations, duplicate references and altered ranges. No automated translation claims or independent bilingual results. |
| V14 | Mismatched source identity or run stops all cards. |

The v1 structural checker accepts `alignment_result` and `cue_card` via `make contract-check CONTRACT=cue_card < file.json`. It does not authenticate a source. The private check compares with regenerated evidence. Provider responses were exercised with explicit test inputs. No image selection or provider attribution was invented for the saved recording. The private export is a card collection, not the full v1 result or public release format.

- [Original targeted tests](../../../evidence/ef17c41c18b4a51b3ec132e772edcc323b60df9a47a7c92e24ea61def26ffa2d.txt) passed 237 cases, including 74 claim cases. The earlier count of 70 preceded four additional cases.
- [Final validation tests](../../../evidence/48b485cf2adea7428eb5364cf684603974cd3d939999837928e04f02ba7e9b76.txt) passed 111 cases, including 77 claim tests, bounded selector failures and owner review. These overlap the original suite. Coverage of the three new validation modules is separate from whole-package coverage.
- [Offline SDK check](../../../evidence/37655a4b9cd5ccd082fc06f42d228b0b7f70fc2b20dff64c84a81fc098addc88.txt) passed through the isolated Make target after a combined test invocation refused the non-isolated environment. All requests stopped before connection.
- [Owner and development check](../../../evidence/5a0957eb7fa6a839469da2dbda00e948a1a35f9837d2b33605c16737ee361f1b.txt) reproduced five transcript-only draft cards on the licensed pasta input. A disposable owner test altered one span, received V07, retained the next stated measurement and then verified withdrawal. Tests include desktop and mobile guide exports, with no change to the original release.

Independent interpretation quality, automated translation, and new visual accuracy are unverified. No sealed recordings, cloud calls or additional expenditure.

[Full offline gates and release protection](../../../evidence/b2a96f1f06ab6b16f02a9538d63ba2a2b20a5b19290cd31bf0052d30c8302775.txt) passed 826 Python and 84 frontend tests. All four frozen submission hashes matched.
