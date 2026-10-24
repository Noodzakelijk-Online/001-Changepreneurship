# Verified recovery and removal of 36 component snapshots

Recorded: 24 October 2026. This is a bounded local-data cleanup checkpoint, not a product release or a whole-device completion claim.

## Completed action

The 36 explicitly inventoried temporary frontend/backend child directories were removed after preservation and fresh native-handle verification. Their parent directories, other projects, cloud archives and shared-package aliases outside the selected roots were not selected for deletion.

| Item | Verified result |
| --- | ---: |
| Original component directories removed | 36 |
| Files removed | 21,625 |
| Directories removed, including selected roots | 703 |
| Logical source bytes removed | 674,956,646 |
| Pending/completed journal identities reconciled | 22,328 pairs |
| Original selected roots still present after cleanup | 0 |

The completed action ended at 06:16:15 UTC. The guard repeated all content, native file identity, hardlink-count, security, timestamp, unnamed-stream and complete-path-set checks before removal. Each selected shared alias was independently pinned; only confirmed own unlinks reduced expected link counts. No ACL/attribute changes, process termination or Docker deletion was performed by this action.

Free C: observations changed from 11,802,574,848 to 12,507,353,088 bytes. This is not an exact physical-space attribution: other workloads and hardlinks can affect those measurements.

## Recovery evidence

All ordinary source files, including local changes, test material and generated files inside the selected child scopes, are preserved byte-for-byte in a self-contained archive with a complete path and metadata map. It requires no older payload archive. Identical bytes are stored once: 2,287 unique payloads represent all 21,625 mapped files.

The archive contains 2,293 members; every member was fully read and SHA-256 verified. Complete original-source before/after content and metadata inventories were identical. A separate physical restoration recovered each unique payload once (43,722,494 bytes) and validated every source mapping as unique and confined. This was not 36 assembled-tree restorations. Original ACLs, native identities and link counts were recorded; ACLs and external hardlink topology were not applied or recreated in test locations.

| Artifact | SHA-256 |
| --- | --- |
| Complete source ZIP | `a9c3f01df27b10b1ea12b0634acd160c4beacbe0dbbb3ef9c120e2d3bf1030cc` |
| Portable authenticated source cipher | `6151708c2223b1a8ed1944496528e4ed6017ed7a50051f78e7c9eab75ceff1bb` |
| Source-member map | `692ce8bec9dfe67b482b6ed2645c2ca0e9e86cba2912d3b358d9be14accda8f5` |
| Completed-action ZIP, 37 members | `e464e95ef822d09773215c8f29398e042e222fe09782506c52409246dc3f6824` |
| Portable authenticated completed-action cipher | `59f22fb064912fc18c003618a845b0761525506aafd5e77e01220a9dca1623bd` |

Source and completed-action ciphers and supporting receipts were verified in the private draft GitHub release `local-data-archive-20261018` and an owner-only Drive folder. GitHub server digests and complete Drive raw-byte hashes matched. Recovery uses the existing separated key shares; both shares are required. Two artifact copies do not make recovery independent of losing access to a key-share provider.

Before deletion, an additional full Drive readback was bound to exact before/after millisecond modification timestamps, asset identities, sizes, owner-only permissions and parent-folder identity. A Drive version identifier was not exposed by the connector and is not claimed. This is observed consistency, not a permanent remote lock.

## Verification and limits

- Native deletion helper: 28 safety regressions plus 10 shared-alias regressions; separate 1,024-pin managed-memory check.
- Read-only preservation helper: 17 regressions, including long paths, Unicode, read-only aliases, exact copying and retained metadata.
- Non-deleting source verification passed first; execute repeated the source and consumer gates. Processes, registered services, all 34 container bind sets and 13 known Git roots were checked. This is not every kernel handle or unknown consumer.
- Completed-action reconciliation matched every journal event to the original preserved path, file identity and payload map. All 36 roots were independently absent; the 22 distinct unselected parents remained.

The broader C:/D: discovery and cleanup is unfinished. Primary source, some environments and recovery staging, installed copies, access-denied/ambiguous candidates and shared-history decisions remain separate gates. D: regular-file and supplemental archive passes have completed, with explicit decoding/time/format coverage limits; C: content discovery continues. No scan is a coherent whole-device snapshot or proof that encrypted, binary, nested, inaccessible or cloud-only content is absent.

No application code was changed by this checkpoint. `main` remains at `693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`. Full application, migration, provider, deployment and main-promotion acceptance is not implied.
