# Contributing to Changepreneurship

Thank you for helping improve Changepreneurship. Contributions should preserve founder privacy, keep the product's claims evidence-based, and follow the repository guidance in `AGENTS.md`.

`main` is the canonical production branch. Submit feature branches to `inspection` for review and consolidation. Only Nicolai may promote the reviewed `inspection` branch to `main`; do not push directly to `main`. Keep `inspection` as the review branch; feature branches can be removed after their changes are represented there and reviewed.

This is a governance policy, not a technically enforced restriction yet. As of
2026-10-19, GitHub reports that Nicolai has no repository permission, and this
private repository's current plan rejects branch-protection/ruleset access.
Do not treat CODEOWNERS or this document as proof that `main` is locked.

## Before you start

- For substantial changes, open an issue or discussion first so scope and acceptance criteria are clear.
- Keep changes focused and explain the user or operational problem they address.
- Do not include real founder, customer, employee, or partner data in issues, commits, screenshots, fixtures, logs, or test reports. Use synthetic examples.
- Never commit `.env` files, credentials, provider keys, databases, uploads, production logs, or Playwright reports.
- For a suspected security vulnerability, follow `SECURITY.md` and use GitHub's private vulnerability reporting. Do not open a public issue.

## Branch names and commits

Use a short descriptive branch name with `feat/`, `fix/`, `chore/`, or `docs/` prefixes. Use [Conventional Commits](https://www.conventionalcommits.org/). Keep each commit focused, include tests with behavior changes, and explain the regression each new test would catch. Release Please reads the commit history on `main`: use the PR's Conventional Commit title as the squash-merge commit title, or ensure every commit in a non-squash merge follows the convention.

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

By submitting a contribution, you agree that it is offered under the repository's GNU Affero General Public License v3.0, subject to the license terms and any applicable contributor agreement.
