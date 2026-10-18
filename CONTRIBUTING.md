# Contributing

`main` is the canonical production branch. Submit feature branches to
`inspection` for review and consolidation. Only Nicolai may promote the
reviewed `inspection` branch to `main`; do not push directly to `main`.
Keep `inspection` until its contents are accepted or superseded; feature
branches can be removed after their changes are represented there and reviewed.

## Branch names

Use a short, descriptive name with one of these prefixes:

- `feat/` for product capabilities
- `fix/` for bug fixes
- `chore/` for maintenance, dependencies, or tooling
- `docs/` for documentation-only work

## Commits

Use [Conventional Commits](https://www.conventionalcommits.org/), for example:

- `feat: add sector selection to venture setup`
- `fix: require consent before benchmark contribution`
- `chore: refresh container scan workflow`
- `docs: clarify local setup`

Keep each commit focused. Include tests with behavior changes and explain in
the pull request what concrete regression each new test would catch.
Release Please reads the commit history on `main`: use the PR's Conventional
Commit title as the squash-merge commit title, or ensure every commit in a
non-squash merge follows the convention. The PR checklist is a review aid; it
does not replace required repository rules.

## Pull requests

- Link the issue being addressed, or explain why the change has no issue.
- Describe what changed, why it changed, and how it was tested.
- Disclose whether AI generated or assisted the change.
- Before adding a service, policy, model, route, or UI system, check whether an
  existing implementation should be extended instead.
- Document security, privacy, billing, migrations, rollback, and external
  provider implications where relevant.
- Do not include secrets, local databases, generated build output, or real
  founder/customer data.

## Verification

Run the smallest relevant checks during development. Before requesting review,
run the applicable frontend lint/tests/build or backend tests and report any
check that could not run. Use only a seeded non-production stack for E2E tests.

GitHub branch-protection enforcement is managed separately from this document;
this contribution policy does not itself prove that direct pushes are blocked.
