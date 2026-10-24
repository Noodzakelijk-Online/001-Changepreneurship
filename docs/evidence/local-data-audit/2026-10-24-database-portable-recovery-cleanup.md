# Verified portable database recovery and local cleanup

Date: 24 October 2026. This is a recovery/cleanup checkpoint, not a production-readiness or release-acceptance claim. All source and documentation publication remains on `inspection`; `main` is unchanged.

## Recovery verification

Three pre-existing portable AES-256-GCM archives were fully authenticated using the two recovery shares, with Windows DPAPI explicitly disabled. All 3,247 tar members were checked, regular-file payloads were SHA-256 hashed, and the gzip streams were consumed through their trailers. No plaintext database export was written to the host filesystem.

Fresh read-only comparisons found that the current original volumes exactly matched the archives: no added or missing paths and no changed file bytes or recorded metadata. The combined regular-file payload was 189,193,726 bytes.

Each archive was restored into a newly named, labeled disposable volume. Both PostgreSQL instances became ready; Redis became ready with AOF enabled and loading complete. Before startup, all restored file contents and recorded metadata were independently compared to the authenticated archive. BusyBox tar changed some directory timestamps during extraction; only those authenticated directory headers were reapplied, followed by another complete comparison.

Tests ran one at a time, without network access, with one CPU, read-only container roots and a maximum service-memory allocation of 192 MiB. Original source volumes were never started by the recovery test. Disposable services and volumes were removed after clean shutdown. These are actual Linux-container restore/readiness results, not a test of decryption on a separate Linux host, a SQL/customer-record audit, an application acceptance test or a deployment.

## External preservation

Immediately before cleanup, all three original ciphertexts were reverified against GitHub's SHA-256 asset digests and complete raw Google Drive downloads. Actual Drive metadata confirmed owner-only access. The GitHub repository remained private and the archive release remained a draft.

The one remaining database container was in `created`, not running, state, had no writable-layer changes and used an exact image already covered by the preserved Docker-image archive. Its full private runtime configuration and the original volume metadata were packaged with twelve verification/tool entries. All ZIP members were read back and hashed, then encrypted with the existing portable recovery scheme and fully authentication-roundtrip checked.

Runtime ciphertext SHA-256: `349827c6dec592cccaf595ce48c00bc2709510fd3c3b302faba608aa0e67a9d9`.

The runtime ciphertext, encryption receipt and archive-member receipt were verified on both the private GitHub draft release and owner-only Drive by raw-byte SHA-256. Recovery share A was confirmed available in the private release and share B was re-read from its owner-only document and matched the share used in the successful tests. This is a two-of-two arrangement: access to both providers is required. It is not a claim of recovery after permanent loss of either provider account.

Raw databases, configuration secrets, test logs and recovery key values are not committed to normal Git. Private release tag: `local-data-archive-20261018`.

## Completed exact deletion

After a successful read-only preflight and independent review of the cleanup guard, Docker's native commands removed only:

- Container `0e162329cd03a603b920bcd09c99dcad062193ad51426b4341e2cef463653a75`.
- Volume `changepreneurship_pgdata`.
- Volume `changepreneurship-ux-20260912-7bdc86_e2e_postgres_data`.
- Volume `changepreneurship-ux-20260912-7bdc86_e2e_redis_data`.

Successful Docker listings proved absence after removal. A journal was persisted before mutation and after each exact operation. The four previously running, unrelated containers were unchanged. The journal and its publication/privacy proofs were subsequently SHA-256 verified on both private providers.

No force removal, global prune, Docker VHDX deletion or unrelated resource deletion was used. The 189,193,726 bytes describe removed regular-file payload inside Docker, not measured host-disk reclamation. The Docker virtual disk was not compacted.

## Still open

Full C:/D: discovery remains unfinished. Eleven other created Changepreneurship test containers, the preserved original Docker images, three additional candidate volumes, checkout/dependency trees and uncertain/shared references still require individual disposition. Local ciphertexts, keys and audit working files also remain pending the final recovery-preservation gate. This checkpoint does not mean all local Changepreneurship data has been removed.
