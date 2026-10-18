# Contributing to Changepreneurship

Thank you for helping improve Changepreneurship. Contributions should preserve founder privacy, keep the product's claims evidence-based, and follow the repository guidance in `AGENTS.md`.

## Before you start

- For substantial changes, open an issue or discussion first so scope and acceptance criteria are clear.
- Keep changes focused and explain the user or operational problem they address.
- Do not include real founder, customer, employee, or partner data in issues, commits, screenshots, fixtures, logs, or test reports. Use synthetic examples.
- Never commit `.env` files, credentials, provider keys, databases, uploads, production logs, or Playwright reports.
- For a suspected security vulnerability, follow `SECURITY.md` and use GitHub's private vulnerability reporting. Do not open a public issue.

## Development and checks

Follow the setup instructions in `README.md`. Run the narrowest relevant checks and report exact commands and outcomes in your pull request. The repository guidance lists the current frontend, backend, and end-to-end commands; do not claim a check passed unless it ran successfully.

For documentation-only changes, state that explicitly. For code or infrastructure changes, describe relevant privacy, authorization, billing, data-retention, migration, and deployment effects. Do not use production accounts or real user data to validate a contribution.

## Pull requests

- Use a clear title and describe the change, motivation, and observable outcome.
- Link related issues where appropriate.
- Include tests or checks, or explain why none were needed.
- Call out database migrations, configuration changes, external services, operational steps, and rollback considerations.
- Keep generated files and unrelated formatting changes out of the diff.
- Be responsive to review feedback and update the pull request description when the scope changes.

By submitting a contribution, you agree that it is offered under the repository's GNU Affero General Public License v3.0, subject to the license terms and any applicable contributor agreement.
