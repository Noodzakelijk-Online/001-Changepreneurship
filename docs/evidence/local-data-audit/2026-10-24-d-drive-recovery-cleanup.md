# D-drive recovery and cleanup checkpoint - 24 October 2026

This is a completed, narrowly scoped preservation/cleanup checkpoint, not a
claim that the whole PC is clean or that the application passed release gates.

## Preserved and removed

Seven exact temporary Changepreneurship roots contained three different built
frontends and four synthetic test fixtures: 346 files, 33 directories and
28,513,644 logical file bytes. The frontend variants were not byte-identical
duplicates; all three exact variants were retained in the recovery archive.

The fixture-producing tests are already present on `inspection`. Fresh GitHub
blob readback matched the local source exactly:

- `changepreneurship-backend/tests/test_api_usage_audit.py`:
  `058bcf584b2ec3758c22ec58445738630c71e10f`.
- `changepreneurship-backend/tests/test_support_bundle.py`:
  `85ad4dee42844c7227d79799c0e280840ae7f6f4`.

The 383-member ZIP preserves every original file, directory entry and recovery
metadata, including full-precision creation/last-write times, attributes and
security-descriptor SDDL. All 346 files were restored to a disposable copy and
independently SHA-256 checked; a separate complete ZIP CRC check passed. The
restore test did not replay security descriptors at another location, rerun
the app, or establish browser/provider acceptance.

The complete archive passed an authenticated portable `age` encryption/decryption
roundtrip. Its ciphertext and two supporting receipts were verified against
private draft GitHub release digests and complete owner-only Google Drive
downloads. No raw build/configuration payload, credentials, machine ACLs or
database data were added to ordinary Git.

After fresh source/consumer checks and read-only specialist review, the seven
original roots were removed at 03:17:24 UTC. The shared pytest parent was kept.
The disposable restore copy and local plaintext/encrypted archive replicas
were subsequently removed at 03:20:27 UTC: another 348 generated files,
35 directories and 77,575,956 logical bytes. These are logical payload counts,
not an attribution of host free-space changes during concurrent activity.

## Deletion safeguards

- Exact root/path/type inventories; no global or recursive directory cleanup.
- Process/service paths and bind mounts of all 34 Docker containers checked for
  consumers; no unrelated process was stopped.
- Native handles pin files and every ancestor, deny replacement/rename sharing,
  and verify resolved paths, content identities and metadata before deletion.
- Removal is bound to the verified native handle. Nonempty directories and
  unexpected named streams are retained rather than swept into cleanup.
- Eleven Windows-native synthetic regressions passed, covering content writers,
  file/parent replacement, preflight closes, exact file/empty-directory removal,
  nonempty-directory refusal, a retained sentinel and junction rejection.
- The final generated-copy preflight uses read-only GitHub assertions; it does
  not silently upload a missing asset or overwrite publication evidence.

The native semantics were checked against Microsoft's
[CreateFileW documentation](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-createfilew)
and [handle-bound disposition documentation](https://learn.microsoft.com/en-us/windows/win32/api/fileapi/nf-fileapi-setfileinformationbyhandle).

## Private recovery references

All assets remain in private draft release `local-data-archive-20261018` and the
owner-controlled recovery folder. Encryption shares remain separated; their
values are not in this document. This is not provider-loss-independent recovery:
both existing shares are needed.

- Payload: `changepreneurship-d-project-preservation-20261024.zip.age`,
  24,534,239 bytes, SHA-256
  `63bad185066679a7dc42baa59d2a18d6c44301a3331019f22a30472154e2d3bb`.
- Plaintext ZIP SHA-256:
  `76e8f1bac64680f209c29c65db9877d274d1568dbbfd99b852020a7b80356f7e`.
- Completed-action audit: the separate encrypted 20-entry
  `changepreneurship-d-project-cleanup-proof-20261024.zip.age`, with the
  original/generated deletion journals, manifests, provenance, native helper,
  regression evidence and exact recovery/publication tools.

## Still open

The C:/D: whole-device inventory is unfinished. At 03:20:24 UTC the combined
pass was still on C:, with 1,279,672 files enumerated and 1,277,583 opened or
binary-probed. The separate D: regular-file pass enumerated 608,159 files;
supplemental archive checks remain active. The original archive pass's zero
reference result is not absence proof because it had known coverage failures.

Discovery does not decode encrypted data, binary databases, nested archives,
PDF/OCR, cloud placeholders or reparse targets, and records byte/time/read
limits. Remaining checkouts/dependencies, recovery staging/keys, unresolved
build-cache ownership and shared multi-project histories still require their
own disposition. Shared history has not been deleted.

`main` remains `693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`. This additive
`inspection` evidence does not merge PR #140, promote to main, deploy the app,
activate paid providers or reactivate the paused update automation.
