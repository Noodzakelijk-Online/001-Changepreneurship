# Contributing to Changepreneurship

Thank you for helping improve Changepreneurship. Contributions should preserve founder privacy, keep the product's claims evidence-based, and follow the repository guidance in `AGENTS.md`.

`main` is the canonical production branch. All routine work and consolidation
go to `inspection`; keep `main` separate. Normally only Nicolai (`@nikolaops`)
may authorize and perform promotion from `inspection` to `main`; the dated,
one-time delegation below is the sole current exception. Do not push
directly to `main`. Keep `inspection` as the review branch; feature branches
can be removed after their changes are represented there and reviewed.

## Manual promotion gate for `main`

The repository remains private. Until GitHub branch rules are available and
verified, this is a procedural gate, not technical access control: both
branches are currently unprotected, and a user with write access could bypass
it. CODEOWNERS and this document do not lock `main`.

For each promotion:

1. Open a pull request from `inspection` to `main`; do not promote a feature
   branch directly to `main`.
2. Record the exact `inspection` head SHA in the pull request. Review the
   complete diff against `main`, confirm the intended candidate, and check the
   relevant tests, security/privacy implications, and available CI results.
   A failed or unavailable check is not a pass; document any accepted
   exception before promotion.
3. Nicolai (`@nikolaops`) independently reviews that exact SHA and the release
   evidence, then records explicit authorization in the pull request.
4. Only Nicolai merges the pull request. If `inspection` advances after review,
   repeat the review and authorization for the new head SHA before merging.
5. Record the resulting `main` merge SHA and any remaining release limitations
   in the pull request. Keep the repository private; do not change visibility
   or plan as part of this procedure.

The current GitHub collaborator API reports `@nikolaops` has `maintain`
permission. GitHub's branch-protection and ruleset controls are unavailable on
the current plan for this private repository. Recheck both facts before any
future governance change; this manual process relies on every writer honoring
the policy.

### One-time conditional delegation — 2026-10-20

Robert relayed Nicolai's approval for the current `inspection` candidate to be
squash-merged into `main` **if it passes all tests**. This is a one-time
exception to who may perform that promotion, not permission to skip checks or
to promote future candidates automatically. Record the exact tested head and
this approval in the promotion PR. Failed, skipped-required or unavailable
checks do not satisfy the condition. Robert subsequently authorized a complete
equivalent **local** verification run in place of hosted CI while GitHub's
account billing restriction prevents jobs from starting. Record the exact local
commands, runtimes, required fixtures, outcomes and any genuinely inapplicable
skips in the promotion PR; do not describe hosted CI as passing. Until that
local gate is complete, continue on `inspection` and leave `main` unchanged.
The normal manual gate above continues to apply to subsequent promotions.

## Before you start

- For substantial changes, open an issue or discussion first so scope and acceptance criteria are clear.
- Keep changes focused and explain the user or operational problem they address.
- Do not include real founder, customer, employee, or partner data in issues, commits, screenshots, fixtures, logs, or test reports. Use synthetic examples.
- Never commit `.env` files, credentials, provider keys, databases, uploads, production logs, or Playwright reports.
- For a suspected security vulnerability, follow `SECURITY.md` and use GitHub's private vulnerability reporting. Do not open a public issue.

## Branch names and commits

Use a short descriptive branch name with `feat/`, `fix/`, `chore/`, or `docs/` prefixes. Use [Conventional Commits](https://www.conventionalcommits.org/). Keep each commit focused, include tests with behavior changes, and explain the regression each new test would catch. Release Please reads the commit history on `main`: use the PR's Conventional Commit title as the squash-merge commit title, or ensure every commit in a non-squash merge follows the convention.

## Release automation

Release Please uses `release-please-config.json` and `.release-please-manifest.json` to prepare a draft release pull request after changes reach `main`. The workflow reads `RELEASE_PLEASE_TOKEN` from the repository's Actions secrets. Use a token authorized to write repository contents and pull requests in this repository. When the secret is absent, the workflow records that release automation is dormant.

Run `python scripts/check_release_metadata.py` from the repository root to verify the release metadata locally.

## Development and checks

Follow the setup instructions in `README.md`. Run the narrowest relevant checks and report exact commands and outcomes in your pull request. The repository guidance lists the current frontend, backend, and end-to-end commands; do not claim a check passed unless it ran successfully.

For documentation-only changes, state that explicitly. For code or infrastructure changes, describe relevant privacy, authorization, billing, data-retention, migration, and deployment effects. Do not use production accounts or real user data to validate a contribution.

## Pull requests

- Link the issue being addressed, or explain why the change has no issue.
- Describe what changed, why it changed, and how it was tested.
- Disclose whether AI generated or assisted the change.
- Before adding a service, policy, model, route, or UI system, check whether an existing implementation should be extended instead.
- Document security, privacy, billing, migrations, rollback, and external provider implications where relevant.
- Do not include secrets, local databases, generated build output, or real founder/customer data.
- Keep generated files and unrelated formatting changes out of the diff.
- Be responsive to review feedback and update the pull request description when the scope changes.

## Test quality

Every new or materially changed test must identify the observable behavior or
failure it is meant to catch and must fail when that behavior regresses. A test
that only repeats implementation details, asserts a constant, or cannot
distinguish correct from broken behavior must not be counted as coverage. Review
the test itself as part of the change, not only the implementation it exercises.

## Verification

Run the smallest relevant checks during development. Before requesting review, run the applicable frontend lint/tests/build or backend tests and report any check that could not run. Use only a seeded non-production stack for E2E tests.

GitHub branch-protection enforcement is managed separately from this document; this contribution policy does not itself prove that direct pushes are blocked. The PR checklist is a review aid and does not replace required repository rules.

By submitting a contribution, you agree that it is governed by the repository's root `LICENSE` ("Proprietary material — all rights reserved") and any applicable contributor or rights-holder agreement, and that no general permission or license is granted except as explicitly authorized in writing by the applicable rights holder or permitted by applicable law.
