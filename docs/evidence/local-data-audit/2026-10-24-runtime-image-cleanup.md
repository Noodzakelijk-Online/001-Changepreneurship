# Preserved runtime and image cleanup — 24 October 2026

This follows [the portable database recovery checkpoint](2026-10-24-database-portable-recovery-cleanup.md). It records exact completed cleanup, not completion of the full-device cleanup or production acceptance. Publication is limited to `inspection`; `main` is unchanged.

## Eleven remaining test containers

All eleven exact labeled Changepreneurship containers were in `created`, not running, state. Their writable-layer diffs were empty and their exact image identities were included in the previously preserved binary image archive.

Full private runtime configurations, storage bindings, sanitized consumer identities and recovery evidence were packaged as 26 entries. Every ZIP member was read back and SHA-256 verified, then the package was encrypted and fully authentication-roundtrip verified. The ciphertext and recovery receipts were verified on private GitHub and owner-only Google Drive by exact raw-byte SHA-256.

Runtime-configuration ciphertext SHA-256: `885560acbd1a62128bbb57a9c9ba7d26b21224214388d8147293d16ea89fbbe4`.

Before each native removal, the original configuration, created state, image and empty writable layer were rechecked. Docker changes the order of its top-level `Mounts` array between reads. The comparison therefore ignores only JSON object-key order and that one array's order; all values, duplicate counts and all other array ordering remain strict. Eight synthetic regression tests and a separate read-only review checked that boundary.

Exactly eleven full container IDs were removed using plain `docker rm`. Final successful listings confirmed zero containers with the exact project label. No force, volume-removing flag, bind-source deletion or image deletion was used in this container step. Previously running containers were unchanged. Mounted source, test and report directories remain separate cleanup items.

## Thirty-four original images and 56 tags

The existing 34-image Docker export was preserved as a standard-age encrypted archive split into 41 ordered parts. Prior verification covered all 284 content-addressed blobs, 728 OCI descriptors and 132 ordered RootFS layer references, full gzip roundtrip and complete authenticated encryption roundtrip. All ciphertext parts and eight supporting recovery files were previously raw-hash verified on both private providers.

Before original-image deletion, GitHub asset digests were re-read for every part and supporting file. Actual metadata was freshly read for all 49 Drive objects: owner-only permissions, exact names, lengths, parent IDs, and modification times no later than their earlier complete raw-hash verification. This metadata refresh did not download and rehash the entire 2.74 GB ciphertext again.

Each current image's full ID, OS/architecture, ordered RootFS layers and exact tag set matched the preserved inventory. No container from any project referenced those images or their descendants. A read-only preflight and separate review preceded deletion.

Native `docker image rm --no-prune` operations removed exactly the 56 preserved tags and 34 original image IDs, without force or global prune. Inventory checks used `image ls --all --no-trunc`, including hidden intermediate images. Final successful listings proved all 34 target IDs absent, all 144 image IDs outside this whitelist still present, and the running-container set unchanged. The 144 retained IDs are outside this operation's target set; they are not all independently classified as unrelated projects.

No fresh-engine Docker image-load test or independent rehash of uncompressed layer DiffIDs was performed. Those limitations remain explicit; archive integrity is not application/runtime acceptance. No Docker VHDX compaction or attributable host-disk-space gain is claimed.

## Preserved deletion proof and open scope

The completed journals, fresh privacy readbacks, comparator tests and operational source helpers were packaged as 18 entries, fully ZIP-hash verified, encrypted and authentication-roundtrip checked. The resulting ciphertext and receipts were raw-hash verified on both private providers.

Cleanup-proof ciphertext SHA-256: `1c6e13eeac1ff700f899666193b982833dd72f1705f25c435f6f30330585c2b3`.

All binary/private evidence remains in the private draft release `local-data-archive-20261018` and the approved owner-only Drive folder. Secret configurations, raw reports and recovery key values are not added to normal Git.

The broad post-cleanup check found two additional project-namespace image aliases pointing to generic Confluent Kafka/ZooKeeper images. They are outside the deleted 34-image whitelist and remain pending disposition. Three additional candidate volumes and four candidate build-cache records also remain intact pending payload/provenance review. Full C:/D: discovery, filesystem checkouts, dependency trees, raw reports, local encrypted staging files/keys and shared-reference classification are still open. This is not a claim that no Changepreneurship data remains locally.
