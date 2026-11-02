# Linked-worktree recovery and scoped cleanup

Date: 24 October 2026. This resolves the linked-owner hold recorded in the
[preceding C-drive checkpoint](2026-10-24-c-drive-checkout-recovery-cleanup.md).
It is not a completed whole-device audit, production acceptance, or a passing
full application gate. Main remains unchanged.

## Exact pair preserved

The deploy-scan Git repository and its only registered community-health linked
worktree were reviewed together. Both were clean with no ignored files, at
heads `392dacbfbc08c716d438b22afd775fc744e360b4` and
`af5083b8bca20389f96cea97cfaf695a83036cb6`. Their registry listed exactly those
two roots; an additional worktree would have stopped this cleanup.

All 2,054 physical files and recorded metadata were preserved, including all
56 raw Git object-encoding files, the linked `.git` pointer and all worktree
administration files. Source content/metadata and named-stream absence matched
before/after packaging. The source scope was 203 directories and 89,287,850
logical bytes. SDDL, attributes and timestamps are retained as recovery metadata;
security descriptors were not applied at the generated test location.

The 1,075-member ZIP contains 1,070 unique deduplicated payloads. Every restored
file was individually SHA-256 checked. All five support entries were also read
back and hash-bound to their sources; all restored files were checked again
using the archived source mapping rather than only in-memory metadata.

## Assembled recovery test

Both restored checkouts passed clean/index/no-ignored and strict full Git
integrity checks. Explicit generated `--git-dir` and `--work-tree` paths were
used because the exactly preserved pointer files contain original absolute
paths. Common and object directories resolved only inside the generated Git
owner, with no original object store or alternates used. All 2,054 raw restored
file hashes remained unchanged after these checks.

The original clone's shallow boundary was preserved. This is exact raw-state
recovery, not a claim that the original clone contained full history. The prior
independent full GitHub plus preserved-delta graph proof supplements it. Moving
the pair elsewhere requires relocation of its absolute worktree pointers; that
automatic pointer-repair flow was not tested or claimed here.

## Private external preservation

Portable-key authentication, authenticated encryption and a complete decrypted
SHA-256 roundtrip passed. The ciphertext and four recovery receipts were
verified against the private draft GitHub release's server digests and full
owner-only Google Drive raw downloads. Sharing was not widened. Recovery still
requires both separated shares; two provider copies do not make either share
optional. No key value or raw source/configuration payload is included here.

| Item | SHA-256 |
| --- | --- |
| Source ZIP | `597890e790c1736c49126227441c31953176a2ea29c63b0388afbe073c73fb93` |
| Encrypted source archive | `e3113f8b131452d08a0a21b035656ba3868e686ed40b9e6cd0f8b888fe2439fd` |
| Source mapping | `9d13df53d2013b6b2db8b34f921a204d1d8906b5be4582d91550969853011a2d` |
| Encrypted completed-action proof | `7bb75b9b05e7fab165382bf266bb38d93194f85d17f0c42e9bb4766ef64e6e0a` |

The source ciphertext is 24,184,944 bytes. Actual Drive source ciphertext ID:
`1qQIQt3pkPjXwglHhbnFhq4Mg6a6lMMlX`. A separate 25-member completed-action,
source and recovery-evidence package was member-hash verified, authenticated/
encrypted and verified on both private providers. Its actual Drive ciphertext
ID is `1a3-ZRi429Dd6h5Qpvox-LunUrJtKJP4g`. GitHub assets remain in the existing
private draft release `local-data-archive-20261018`.

## Completed original removal

VerifyOnly passed at 04:08:47 UTC. The separate execution repeated the gates and
completed at 04:09:49 UTC: exactly both original roots, 2,054 files and 203
directories were removed, totaling 89,287,850 logical bytes. A fresh read-only
check confirmed both roots absent. The action journal independently reconciles
2,257 pending and 2,257 completed events with matching prior native identities.

The existing sixteen-case tested native guard pinned file/ancestor identities,
checked hashes/metadata/named streams, and deleted through the verified handles.
Pending events were flushed before deletion, and completion followed verified
absence. Consumer checks covered process executable/command paths, services,
bind mounts for all 34 Docker containers, and known Git alternate/worktree
registries. These checks are not exhaustive kernel-handle or inaccessible
process-working-directory inspection. No process was stopped, no Windows ACL or
attribute changed, and no Git branch, deployment or global prune was performed.

Observed C-drive free space moved from 7,049,154,560 to 7,141,031,936 bytes during
the action. Other workloads were active; exact physical-space attribution is
not claimed.

## Remaining scope

The Windows-protected Program Files copy remains intact (DELETE access denied,
error 5). Other changed environments, generated recovery copies/object mirrors,
encrypted local staging/keys, remaining D-drive fixtures/references, small
evidence files and shared multi-project histories still need their own gates.
Four historical Docker build-cache candidates remain ownership-unresolved.

A read-only size inventory found four generated recovery/test roots totaling
1,426,411,016 logical bytes; that size inventory is not content, provenance,
consumer or deletion approval evidence. They were not removed by this action.

C-drive regular-file discovery and D-drive supplemental archive/queued ZIP
review remain unfinished, with recorded format, reparse/cloud-placeholder,
file-error and time/byte-bound limitations. The full local-data cleanup goal is
not complete. The separately scoped PostgreSQL proposal and all application
promotion/production gates remain distinct and open.
