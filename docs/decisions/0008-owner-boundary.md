# Pin the private job and journal directory

A regression using only a test directory redirected an owner append through a symbolic link in a parent directory. A separate regression reached an existing shared writable destination. Limiting the final filename with `O_NOFOLLOW` did not cover its parents. The same issue affected private metadata reads. A private log must remain on the local owner's account.

## Product branch

On Linux and WSL, walk directory components with directory descriptors and refuse links, parent traversal and a final directory the owner cannot exclusively control. Check the opened regular file's owner, link count and limits before use. Validate duplicate keys. Keep nonblocking job locking and atomic checkpoint replacement, using the pinned directory. Bound the inventory to 100 files of at most 100,000,000 bytes apiece. A journal with shared file permissions cannot be returned or extended. Keep checksum, revision, idempotency and explicit approval checks.

[Redirection, FIFO, revision and permission regressions](../../tests/test_review.py) and [private state tests](../../tests/test_ingest_product.py) · [24 checks](../../evidence/c6b3e7593768202af9bf2f5b5e9aae1fc2b099d1f5ea3e0e52731812fcc17e12.txt) · [completed job replay](../../evidence/cfebf434111a96ca966ed4e02eac6f4ef93b9c6641de0ff140c1f1a86c1ea88b.txt). Both status and a second process invocation closed without new inference. No real journal was modified.

## Limits

Local account trust still matters. A privileged process, the owner, an attacker with the same UID or an untrusted writable workspace can replace input, generated media, the program or all receipts. Decoders and viewers still consume path-based assets. This design does not authenticate an arbitrary HTML file received from someone else. An offline copy cannot revoke itself. Store all copies privately and rebuild from the owner's original journal to inspect its latest revision.
