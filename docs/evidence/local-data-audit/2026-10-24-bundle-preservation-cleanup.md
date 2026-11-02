# Private Git-bundle preservation and bounded local cleanup

Date: 24 October 2026, Europe/Amsterdam. This is a preservation checkpoint,
not completion of the whole-device cleanup or application acceptance.

## Completed preservation

The original pre-consolidation Git bundle contained 1,042,894,789 bytes:

```text
SHA-256 b10a90dbca698347893bf6498d6a99233513282ac7acdf3183f60d0bd574e92a
```

An independent mirror restored from that bundle in a new empty directory.
All eight ref tips matched, and `git fsck --full --strict` exited zero.
The generated mirror was subsequently removed; its restore logs and receipt
were retained.

The bundle was encrypted using standard age 1.3.2 and its official batchpass
plugin. A full authenticated decryption reproduced the original SHA-256.
The encrypted archive has 1,043,149,579 bytes:

```text
SHA-256 2497521ed74fb85e0a348fe765e9ff204150cd50c944b3ae88e13a5e8d51a745
```

Two independently stored private copies were verified before original deletion:

- Private GitHub draft release `local-data-archive-20261018`: four encrypted
  parts, each at most 256 MiB; fresh server-computed SHA-256 and size matched.
- Owner-only [Drive recovery folder](https://drive.google.com/drive/folders/13S89jZHUvjiJJ8Hvd08Qvm_abo17_qbq):
  sixteen parts, each at most 64 MiB. All sixteen parts and five supporting
  files were fully downloaded and SHA-256 checked. Concatenating the parts
  reproduced the exact encrypted archive above.

The layouts, standard-age recovery instructions, verified encryption helper
and pre-deletion proof are stored beside both copies. Existing recovery share A
remains in the private draft release; share B remains separately owner-only in
Drive. No key values are in this commit. Do not publish the draft or broaden
the recovery folder's sharing.

## Completed local removals

Only the exact proved files were removed:

1. Original Git bundle: 1,042,894,789 logical bytes.
2. Generated independent restore mirror: 1,043,219,384 logical bytes.
3. Forty-two generated encrypted upload/download staging copies:
   4,172,624,256 logical bytes.

Items 2 and 3 were temporary work products created for preservation and
verification; they are not additional net savings against the initial device
state. Free-space measurements are in the receipts and may include concurrent
activity by other projects.

The original bundle and staging files were moved individually into an
ACL-checked restricted parent, then their size, SHA-256, alternate streams
and regular-file identity were rechecked before exact-path removal. No ACLs
were changed. The four completion/publication receipts were uploaded to both
private providers; GitHub server digests and the raw Drive download hashes
were checked after upload.

Authoritative receipt assets:

- `changepreneurship-original-bundle-deletion-receipt-20261024.json`
- `changepreneurship-bundle-staging-cleanup-receipt-20261024.json`
- `generated-restore-copy-cleanup-receipt.json`
- `source-publication-receipt.json`

## Still outstanding

- The whole C:/D: directory, name and content inventory is running. The earlier
  interrupted name pass reached 8,246,571 paths, with 121 error lines; it is
  explicitly not proof of complete coverage.
- The regular-file pass does not hydrate cloud placeholders, follow reparse
  points, or decode binary databases/disk images. A bounded archive pass follows.
  Its per-file time guard is cooperative and cannot interrupt a blocked
  synchronous read. Unsupported, unreadable and limited files require explicit
  coverage reporting.
- Unique later local refs, database volumes and remaining Docker artifacts
  still require their own fresh preservation and restore gates. This historical
  bundle does not prove preservation of every later checkout or volume.
- Raw Docker logs and build evidence must remain private and need encrypted
  remote preservation before their local deletion. They are not ordinary Git
  source files.

The prior additive preservation commit
`db5dbf71b74b12811d50f678762d68e61d832865` stores thirty reviewed historical
source/configuration snapshots and their manifest. Those are historical inputs,
not replacement runtime configuration or proof of passing application tests.

`main` was not changed by these operations. No deployment, main promotion,
database-volume deletion or new application test result is claimed here.
