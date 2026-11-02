# Local-data recovery and runtime-copy cleanup — 24 October 2026

This is a verified preservation/cleanup checkpoint, not completion of the whole-device audit, application acceptance, or deployment. `main` was not changed.

## Preserved before removal

Two standalone source copies were inventoried, including dirty, untracked and ignored files. Their 12,047 physical files totalled 3,605,615,346 logical bytes. Full before/after hashes, recorded security descriptors, attributes, timestamps, named-stream checks and physical hardlink counts matched.

All 8,133 non-object files were restored and hash-checked (447,578,013 bytes). The archive stores 7,333 distinct payloads and 12 recovery members. A separate complete archive readback used the archived source map to verify every payload hash. Original ACL metadata is recorded, not applied to synthetic restoration paths; external hardlink topology is not recreated.

Git object compression/index bytes are regenerated semantically, not byte-identically. The runtime copy's 10,705 physical objects are covered by the previously independently recovered baseline. The other source copy required 773 supplementary objects: those were independently imported into an empty object store and their complete object-ID/type/size catalogue matched. Both original sources passed strict Git integrity checks; this does not claim a new independent restoration of the complete combined graph.

The working-file archive passed authenticated portable encryption/decryption and complete decrypted SHA-256. Three encrypted parts and four support assets were verified against private draft GitHub server digests and complete owner-only Google Drive streamed downloads. Reassembling the remote parts reproduced the entire authenticated cipher hash:

`6c135b59ea71252ed6173455046a5be97bd74e377ae6fcee14e29fae13fa9d72`

The separate supplementary Git/native-safety package was also dual-private verified. Existing provider-separated recovery shares remain unchanged; they are a two-of-two arrangement, not provider-loss-independent recovery.

## Exact completed removal

Only the standalone `changepreneurship-main-runtime-sync-20261019` copy was removed: **1,034 files, 103 directories and 2,121,587,555 logical bytes**. All its files had one physical hardlink.

A non-deleting preflight passed, then a separate execution repeated native identity pinning, complete file hashes and metadata/stream checks, exact inventories, current recovery-ref ancestry, preservation availability and checked consumers. The checks covered process command/executable paths, registered services, bind sets of all 34 containers and 13 known Git-root alternate mappings. They do not enumerate every kernel handle or unknown repository.

Removal completed at 05:15:25 UTC. Every pending action was durably journalled before its handle-bound removal; all 1,137 pending/completed identities reconciled, and the selected root is absent. No process was stopped, ACL/attribute changed, Docker resource pruned or branch promoted. Concurrent free-space readings rose from 6,394,806,272 to 8,518,832,128 bytes; exact physical-space attribution is not claimed.

The 32-member completed-action proof passed every member hash and authenticated encryption roundtrip. Its ciphertext and two support receipts passed private GitHub digests and full owner-only Drive raw readback. Cipher SHA-256:

`0a852a8262897b479f27b1d8d34864f356f9a86044a3a0c9865434d9ed022fbb`

## Still open

The other dirty source copy is retained. It includes package hardlinks shared with unrelated projects and the shared package store; their bytes, attributes, permissions and outside paths must not be modified. Synthetic tests now verify multiple selected aliases can be pinned/unlinked while preserving the outside file. External aliases must not be assumed rename-locked. No real grouped-source cleanup has yet been executed.

C: content traversal, D: archive supplementation and the queued ZIP fallback remain unfinished. Binary/database decoding, encrypted/nested archives, PDF/OCR and inaccessible/special paths are not covered by a claim of complete absence. Remaining source environments, generated restoration/staging files, keys, Program Files permissions, shared histories and ownership-unresolved Docker cache records remain separate gates.

The complete local-data cleanup objective and application release gates remain open. There is no deployment or complete test-suite pass claim.
