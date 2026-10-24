# Inspection source consolidation — 24 October 2026

This records source preservation and inspection-only consolidation, not release
acceptance or permission to delete an entire local checkout.

## Completed source consolidation

PR #136 was squash-merged into `inspection` as
`a581c6962e6cf7880e4c57b3e76fcb2dee1625e0`, with parent
`89726709f73476215b8835ac39fdf3b766e99685` and complete tree
`f42e0d4553e9702c9afa90d8c96eec7cbda2f270`.

The actual remote tree exactly matches the conflict-free prepared tree: all
candidate contents from `a5c9056a076bbab1a9a2643ad1bc05c648f30df5` plus the
54 existing inspection recovery/evidence additions, without altering or
discarding any of them. The original history is retained by the verified remote
tag `archive/cleanup-20261024/compiled-builder-a5c9056a`. Only after that tag and
the complete squash tree were verified was the exact source branch removed,
using an expected-head lease. The tracked local checkout was not reset.

`main` remains `693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`.

## Remaining proposal reconciliation

PRs #137–#141 were retargeted from `main` to `inspection`, with their original
head SHAs and draft status unchanged. Original snapshots and full histories are
retained separately from the active implementation:

| PR | Original snapshot tag | Review disposition |
| --- | --- | --- |
| #137 | `archive/cleanup-20261024/pr137-79b7a846` | pnpm 12.14 manifest/integrity and first lockfile document already match inspection. Current workflows derive the pin from the manifest; retain that stronger contract rather than older hard-coded workflow pins and generic fixture relabels. |
| #138 | `archive/cleanup-20261024/pr138-af5083b8` | Retain current manual inspection/main governance, privacy guidance and license. Port only the useful backup/recovery/operator checklist, directly verified acceptance checklist, and observable feature-acceptance prompt. Do not introduce duplicate case-variant templates or nonexistent issue labels. |
| #139 | `archive/cleanup-20261024/pr139-c565e1e0` | Python 3.15 workflow/Render consumers, constraints, Docker digest and PostgreSQL driver pins already exist. Keep the newer SDK/SQLAlchemy dependencies, stronger provenance/lock checks and intentional Python 3.12 diagnostic fallback. |
| #140 | `archive/cleanup-20261024/pr140-392dacbf` | Remains a distinct proposal requiring review. Its PostgreSQL 18 CI/client changes and separate-source-volume migration layout are not silently applied over the existing preflight/marker and retained-volume design. Preserve the proposal without claiming it is integrated or tested. |
| #141 | `archive/cleanup-20261024/pr141-35e18a42` | All five Node 26.12.1 changes, including the exact pinned base-image digest, already exist in inspection. |

These are content-based dispositions, not claims that squash ancestry proves
equivalence. Closing a represented proposal is not a new runtime upgrade.

## Verification and limits

- Independent read-only review confirmed the 54-file merge preservation and
  the represented/superseded changes in #137, #139 and #141.
- The three useful #138 prompts were selectively added to the existing PR
  template and feature form. YAML parsing, stable unique form-field identities,
  absence of ungrounded labels, the privacy safeguard and the new prompts were
  checked; `git diff --check` passed. No application behavior changed in that port.
- The hosted jobs in run `40010460021` did not start because of the account's
  billing/spending restriction, as confirmed by their actual annotations. Failed
  or unavailable hosted checks are not passing tests.
- Complete application, database, browser, provider and release gates remain
  open. No main promotion, deployment, paid provider call, permission change or
  maintenance-automation activation is authorized by this checkpoint.
- Local ignored files, dependencies, databases, test evidence, shared histories
  and other checkouts still require their own preservation/ownership checks.
  The whole-device scan and full local cleanup are not complete.
