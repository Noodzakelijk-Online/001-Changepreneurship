# Whole-device discovery and temporary recovery-copy cleanup

Checkpoint: 24 October 2026. This is a scoped preservation and cleanup record, not a declaration that all local Changepreneurship data is gone.

## Completed temporary-copy cleanup

Two generated verification scopes were removed at 06:39:05 UTC: the earlier working-file restore and the component snapshot's unique-payload restore. Actual removal covered **10,420 files, 577 directories and 491,300,507 logical bytes**. Independent readback found both selected roots absent and both unselected parent directories present.

These were disposable verification copies, not the original recovery archives. Every file was matched to its archived payload; all 9,620 upstream archive payload entries were fully read and SHA-256 checked. The generated trees had identical complete before/after inventories, including native file and directory IDs, single-link file counts, timestamps, attributes, security descriptors and absence of named streams or special paths. Original ACLs or external hardlink topology were not recreated.

The first review stopped safely because 276 expected Git-encoding-only directories were already absent. Diagnosis found zero missing payload files; every absent directory mapped only to Git physical encodings intentionally omitted from byte restoration. The corrected review excludes only that exact diagnosed, still-absent directory set. The disappearance cause was not established. Git object recovery remains semantic, not byte-identical pack/loose-object encoding restoration.

Before removal, the guard rechecked complete hashes, native identities, metadata and exact path sets. Known consumer checks covered 658 processes, 292 services, all 34 observed container mount sets and 13 known Git roots. These are bounded consumer checks, not proof about every kernel handle or unknown consumer. Strict native handles separately blocked conflicting writes and renames. No unrelated process was stopped; no ACL, attribute, Docker resource or branch was changed by deletion.

All 10,997 pending/completed action pairs were reconciled to the frozen file **and directory** identity map. Free-space observations were concurrent and are not presented as an exact attribution of physical space reclaimed.

## Recovery and completed-action evidence

Original complete archives, encrypted parts, separated recovery shares and other source roots remain outside this deletion scope. Eleven existing recovery assets were bound to private draft GitHub assets and owner-only Drive IDs, sizes and exact unchanged modification times. The seven older source assets received fresh complete raw-byte readback; the four component assets retained their earlier precise raw-byte proof and received fresh unchanged metadata checks. This is point-in-time verification, not a perpetual cloud lock.

The completed-action evidence contains 37 verified ZIP members, including original maps, review results, exact guard and helper sources, regression receipts, fresh cloud bindings and reconciled deletion journals.

| Evidence | SHA-256 |
| --- | --- |
| Generated-copy manifest | `225a067e3f48865d330545a8e51b80625a500e9ceb4545b8cf75861b98bd2af0` |
| Original generated-copy member inventory | `89bd898e5b11415012d5f6e3611d45fe5414f0bde71dbaa61b7342ff12435bfc` |
| Completed-action ZIP, 3,322,342 bytes | `f4191ef068d4c4212c8914f5cac3e91f38a07c642357f96a829717c800d1ea89` |
| Authenticated age ciphertext, 3,323,324 bytes | `b56b8356fd528be493096be0cdb288572358173686a34e67500393cf4faa270d` |

The ciphertext and two supporting receipts passed GitHub server digests and complete owner-only Drive raw-byte SHA-256 readback at 06:40:39 UTC. GitHub retains them in private draft release `local-data-archive-20261018`; its draft state was not published. Drive IDs in ciphertext / age receipt / proof receipt order:

- `1iITkmSFSmeH0yxrUdDYhOe-1QADs-So6`
- `1dmRF9dhdVobMJETwCrRiulrYxNXs9Aeu`
- `1nCRvVztmu_bTFEiooyrJtRuLJudWWtZx`

Recovery uses the already established two-share arrangement; neither key values nor transient authenticated download URLs belong in Git. This is not independence from loss of either key provider.

## C: and D: coverage remains explicit

The D: regular-file pass completed: 608,159 enumerated files, 541,052 opened or probed, and 78,145 directories. Its one read error and five timeouts received a separate exact retry; this does not decode binary/database contents.

The three terminal D: archive/Office/PDF passes were reconciled **by exact path**, not by subtracting aggregate totals. Of 67,106 original candidate paths:

- 64,999 have successful corrected bounded payload-reader outcomes.
- 148 remain limited, failed or unsupported in the corrected readers.
- 1,959 retain original-reader-only outcomes, deliberately not upgraded to corrected proof; these include 233 PDFs.

No latest archive outcome reported a literal project reference. This is not proof of semantic ownership or absence in nested archives, encrypted members, PDF/OCR, binary data or databases. Per-path proof SHA-256: `eefd5e1b4ff540155bc71a6e8c17f5409b4b9c12e68b8ac93f7631a6d3b8ae60`; gap report: `af5fbf6dcc6211451af025e0142ca6938066be2b6d882b35f2b9745c7d16f576`.

At **06:41:08 UTC**, the same combined walker was still on C:, with 2,355,269 files enumerated, 2,347,478 opened or probed, 477,147 directories and 135 literal-reference files. Those are interim observations, not completed C: coverage, additional independent files, or a coherent filesystem snapshot. The preliminary names-only traversal was partial and must not be added to these counts.

## Remaining work and branch boundary

The primary source checkout and its special paths, remaining report/test environments, local backup and tool staging, small database/fixture candidates, installed-app rights limits, unresolved Docker cache ownership and shared-history references still require their own preservation or authority decisions. A literal reference alone does not authorize deleting another project's folder or shared conversation history. Discovery output itself remains local pending final preservation and cleanup.

This documentation checkpoint changes no application code. `main` remains separate; product tests, runtime acceptance, deployment and whole-device absence are not established by these cleanup checks. Work continues on `inspection` under the existing promotion gate.
