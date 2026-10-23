# Docker evidence: private preservation and local removal

Date: 24 October 2026, Europe/Amsterdam. Follow-up to the
[Git-bundle preservation checkpoint](2026-10-24-bundle-preservation-cleanup.md).

## Completed

The closed Docker cleanup audit contained 1,308 files, totalling 8,545,487
logical bytes: preserved container logs, the complete exported build-history
archive, inventory snapshots and cleanup receipts. Raw logs and machine metadata
were not added to ordinary Git source history.

Every file was archived in a standard ZIP with a per-file SHA-256 manifest.
Every archive member was read back and checked; the originals were rechecked
unchanged. Standard age 1.3.2 encryption and a complete authenticated decryption
then verified this exact ZIP:

```text
ZIP SHA-256 9d5a3fc104eb95d339d89d5ecdc2b2fc2770e065155d03a39d0564c710e61e93
age SHA-256 ff62b6a784b6a6e66f6463ba48dd8ee31c2b2e0e170d5cbd00a755385c01b4f9
```

The 5,154,410-byte encrypted asset is named
`changepreneurship-docker-cleanup-evidence-20261024.zip.age`. It and its two
supporting receipts are stored in the private GitHub draft release
`local-data-archive-20261018` and the owner-only
[Drive recovery folder](https://drive.google.com/drive/folders/13S89jZHUvjiJJ8Hvd08Qvm_abo17_qbq).
GitHub server-computed hashes and full raw Drive download hashes matched for all
three assets. Existing separately stored recovery shares and the standard-age
helper/recovery instructions apply; no key values are in this commit.

Only after both remote copies were verified were all 1,308 original evidence
files, their empty source folders, and the two generated ZIP/age staging files
removed locally. Each file was moved into the ACL-checked restricted quarantine
parent and rechecked there before removal. No ACLs were changed.

The completion receipt is
`docker-evidence-local-cleanup-receipt-20261024.json`, separately preserved in
both private locations. This proves restoration of the archived file bytes,
not import of Docker build history into a fresh Docker installation.

## Remaining boundaries

No Docker object, database volume or active service was changed by this
evidence-file cleanup. Remaining Docker data, unique later Git history and the
ongoing whole C:/D: content/archive search retain their separate review and
restore gates. This is not completion of the full local-data removal request.
`main` remains unchanged; no application testing or deployment is claimed.
