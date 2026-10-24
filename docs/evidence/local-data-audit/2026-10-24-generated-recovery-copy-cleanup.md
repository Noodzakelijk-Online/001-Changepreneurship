# Generated recovery copies: verified cleanup

Recorded 24 October 2026. This checkpoint concerns four disposable recovery/test roots, not completion of the full-device cleanup or product release.

## Completed scope

Removed **10,111 files and 1,013 directories**, totaling **1,426,411,016 logical bytes**. All four roots were independently confirmed absent:

- Eight-checkout restored working-file test copies.
- The restored shared-owner/linked-worktree pair used for recovery testing.
- The independently reconstructed full Git recovery mirror.
- The generated 680-object delta-pack verification store.

Original-source recovery archives remain preserved. This action did not remove other source checkouts, databases, installed applications, Docker resources, shared histories or recovery keys.

## Preservation and verification

All 10,058 restored working-file/metadata payloads matched their archived source mappings. The independent mirror passed strict full Git integrity checks with 13,207 physical objects. Of these, 13,107 were reachable through the recorded GitHub heads/tags; the other 100 were covered by the separately preserved 109/680-object recovery archives. The delta store matched all 680 expected object tuples and all three preserved raw pack hashes.

The source recovery set's seventeen private-cloud assets were freshly verified against GitHub server SHA-256 digests and complete owner-only Drive downloads. All 45 generated non-pack Git files, including configuration, indexes and refs, were additionally captured with current provenance and source mappings in a 92-member authenticated encrypted archive. Git mirror pack compression is recoverable semantically, not promised byte-identical.

Before identity pinning and again at the final deletion gate, current GitHub refs were checked: tags had to remain exact, while advanced branches had to retain the original head as an ancestor. Current recovery lookup covered all 25 original refs. Missing refs, changed tags or lost ancestry blocked removal.

The native helper's sixteen synthetic regressions passed. A non-deleting preflight passed at 04:44:19 UTC. A separate execution repeated full SHA-256, metadata, named-stream, complete-inventory and consumer checks, with final GitHub graph confirmation at 04:45:36 UTC. The checked consumer scope included process command/executable paths, registered services, all 34 container bind sets and thirteen known Git-root alternate mappings. This is not an inventory of every kernel handle or unknown repository.

Removal completed at **04:46:05 UTC** through the verified native handles. Its durable journal reconciled **11,124 pending and 11,124 completed actions**, with matching identities and no unmatched action. No process stop, ACL/attribute change, broad prune or branch mutation was performed by the removal action.

## Private recovery evidence

Both encrypted packages and their supporting receipts are verified in the private draft release `local-data-archive-20261018` and the existing owner-only Drive archive folder. Neither keys nor private file contents are committed here.

- Pre-removal preservation proof: ciphertext SHA-256 `6e92b831b09427e665eaa55d7d3471c099b1721da9a65b537c5d21db53d2d44f`.
- Completed-action proof: 27 verified ZIP members; ciphertext SHA-256 `ca15c2a4eeda6d5b3c708c7f908835f7fee2e68e902076ae41690bac96828312`.

Portable recovery shares authenticated successfully and each package passed a complete decrypted SHA-256 roundtrip. The two shares remain separated across providers; this is not provider-loss-independent key recovery. Metadata/SDDL are retained as recovery records, not automatically applied at another restore location.

## Remaining limits

The full C:/D: scan and archive supplementation are still running. Access-denied, offline/reparse, binary/database, nested/encrypted archive and PDF/OCR limits remain explicit. Other original environments/checkouts, local encrypted staging and small evidence files, protected installed files, shared-history decisions and unresolved shared Docker build-cache ownership still require their own gates.

Free C: readings during this action rose from 6,951,923,712 to 8,390,406,144 bytes. Concurrent workloads prevent exact physical-space attribution. No secure erasure of filesystem free space is claimed.

This document-only checkpoint is for `inspection`. It does not claim application tests passed, a deployment occurred, `main` was promoted, or all Changepreneurship data has left the local device.
