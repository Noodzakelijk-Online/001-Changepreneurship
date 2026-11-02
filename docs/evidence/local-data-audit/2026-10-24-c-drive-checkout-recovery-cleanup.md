# C-drive checkout recovery and scoped cleanup

Date: 24 October 2026. This is a preservation/cleanup checkpoint, not product
acceptance, a passing full application gate, or a completed whole-device audit.
Main is not promoted or changed by this work.

## Verified preservation

Eight clean local checkouts contained 8,193 files and 2,449,590,812 logical bytes.
Their physical Git object inventories exposed 680 distinct objects outside the
previously tested primary recovery catalogue. This did not mean those objects
were necessarily absent from GitHub. Three self-contained packs preserved the
additional objects and passed an empty-store OID/type/size restoration check.

A fresh empty bare repository fetched only GitHub heads and tags, then imported
the previously preserved 109-object pack and the new 680-object delta. Strict
full Git integrity checking passed with 13,207 distinct objects, no borrowed
source object store, no shallow boundary and no partial/promisor repository.
Every physical object from the eight original sources was verified present.

Exact working files and non-object Git metadata were separately archived,
including local configuration, refs, reflogs, index and shallow/promisor metadata.
All original file hashes and recorded metadata matched before/after packaging.
Deduplication retained 2,331 unique payloads; all 8,004 corresponding files were
restored and SHA-256 checked against the archived path-to-payload manifest.
All five recovery/support entries were separately read back and hash-verified.

All eight assembled restored checkouts were clean, had no ignored files and
passed strict full Git integrity checks using only the independently recreated
object store. Temporary test alternates were removed and preserved file bytes
were checked again. Git object contents are recoverable semantically; original
pack compression/index bytes are not reproduced identically. Original SDDL,
attributes and timestamps are recorded; ACLs were not applied to test locations.

The encrypted working-file archive and four supporting receipts were verified
against the private GitHub draft release's server digests and full owner-only
Google Drive raw downloads. Sharing was not widened. Recovery shares remain
separate; values are not included here. Both shares are required, so two provider
copies do not imply recovery after losing access to either share.

| Recovery item | SHA-256 |
| --- | --- |
| Encrypted 680-object delta | `4c23cf753e9c3b8c708a9cc3ceb7ba6cf634f4a72fb61f6ea9eb69e9de607c12` |
| Working-file ZIP | `f2aa7e3c27d0382c18553f4618b48008b120693f76661b23d95d523d08652787` |
| Encrypted working-file archive | `290337df875bd7afdea70f6f17b79a2ad8e227c6a44ef24f975e59afda9a3c68` |
| Source mapping manifest | `4d87442a2c98a268ae6efe3a3abe183c89e58c2591291ef41b0a7da1a58997b8` |

Private recovery assets are in the existing draft GitHub release
`local-data-archive-20261018`. The actual Drive working-file ciphertext ID is
`1XkUzgqw0cgDOjn89wUU9ARjlzUkWSzi3`; the object-delta ciphertext ID is
`1WZook0LkgMY9qPWtXH6c_zBy4Hu_jOIr`. These identifiers grant no access.

## Completed original cleanup

After successful no-deletion preflight and a repeated execution preflight,
exactly six reviewed standalone checkout roots were removed at 03:57:31 UTC:

- 6,880 files and 591 directories;
- 2,393,052,721 logical bytes;
- all selected original roots subsequently absent.

The guard pinned native file/directory and ancestor identities, verified content,
metadata and named-stream absence, refused replacement/reparse/hard-linked files,
and deleted through the verified handles. Pending action records were flushed
before deletion; completion records followed verified absence. Sixteen synthetic
native regressions passed, including preserved read-only opt-in and unrelated
sentinel retention. No ACL/attribute change, force prune or process stop was used.

Consumer checks covered process executable/command paths, registered services,
all 34 Docker container bind sets, source worktree registries and previously
discovered external Git alternates. Git reads its registry before native DELETE
pins; after pinning the complete inventory/registry absence is rechecked without
an incompatible Git chdir invocation. This is not exhaustive kernel-handle or
inaccessible process-working-directory inspection.

Observed C-drive free-space readings rose from 4,361,433,088 to 6,750,257,152 bytes
during the action. Other workloads were active; exact physical-space attribution
is not claimed.

A separate 25-member completed-action/source/evidence package was member-hash
verified, authenticated/encrypted and verified on both private providers. Its
ciphertext SHA-256 is
`5cb061e51c2bee8a85fb818abebf085acc29ace305cb432ea4182416fc92365d`;
actual Drive ciphertext ID: `1uZvDXMYbj4gLhiVMgODbjvD-RvJ3g1Ag`. The package
includes both successful preflights, pending/completed native action records,
the completed receipt, source mapping, restoration/private-publication proofs,
the native helper/test and the executed preservation/deletion scripts.

## Retained and still open

- The Program Files copy is preserved but Windows refuses DELETE access (error
  5). Windows rights were not changed.
- A separate checkout owns an additional linked worktree. Its owner and working
  tree remain intact until the latter's separate physical files are preserved.
- Other changed checkouts/environments, generated restoration copies, the
  independent object mirror, local encrypted staging and small evidence files
  still require their own disposition gates.
- C-drive regular-file discovery, D-drive supplemental archive review and its
  queued ZIP fallback remain unfinished. Ordinary-file errors/time limits,
  encrypted/binary databases, nested archives, PDF/OCR, reparse targets and cloud
  placeholders remain explicit coverage limitations.
- Shared multi-project conversation/history references are retained. A text or
  filename match alone does not authorize deleting another project's data.
- Four historical Docker build-cache candidates still lack sufficient exclusive
  ownership proof. No global prune or direct Docker VHDX deletion was performed.

The inspection-only source review and the separately scoped PostgreSQL proposal
remain distinct from this cleanup. Nothing here satisfies the still-open full
application verification condition for promotion to main.
