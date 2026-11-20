# Test reports · 001-Changepreneurship

Evidence collected 2026-11-20 for [main at ed0702dfa60f](https://github.com/Noodzakelijk-Online/001-Changepreneurship/tree/ed0702dfa60ff49a027cffa22b759d1ec493be45). This report records observed GitHub Actions results and checked-in evidence. Product suites were not rerun for this documentation change.

Record future runs here with the tested revision, environment, test or workflow link, observed result, and any skipped or outstanding acceptance checks.

## Runs for the reviewed revision

No relevant workflow run surfaced in the GitHub Actions history reviewed.

## Earlier runs on the default branch

- [CI](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/43614024336) · **failure** · 2026-11-14 UTC · [fd8d8dff3c46](https://github.com/Noodzakelijk-Online/001-Changepreneurship/commit/fd8d8dff3c4656c5feb6b77d73faae00cbb1f9c5)
  - [e2e-smoke](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/43614024336/job/132505036660) · failure

These results apply to the revisions shown.

## Checked-in verification evidence

- [Full-inventory offline container evidence](../docs/OFFLINE_CONTAINER_VERIFICATION.md)
- [Authorized External Deployment Verification Runbook](../docs/DEPLOYMENT_VERIFICATION_RUNBOOK.md)
- [Authorized Provider Verification Runbook](../docs/PROVIDER_VERIFICATION_RUNBOOK.md)
- [Authorized Stripe Real-Event Verification Runbook](../docs/STRIPE_VERIFICATION_RUNBOOK.md)

## Test and check entry points

- [ci.yml](../.github/workflows/ci.yml)
- [compliance.yml](../.github/workflows/compliance.yml)
- [docker-publish.yml](../.github/workflows/docker-publish.yml)
- [mvp-infra-checks.yml](../.github/workflows/mvp-infra-checks.yml)
- [release-please.yml](../.github/workflows/release-please.yml)
- 585 tracked files matched the test-source naming scan. Examples: [test_helpers.py](../changepreneurship-backend/src/routes/test_helpers.py), [test_data_generator.py](../changepreneurship-backend/src/services/test_data_generator.py), [__init__.py](../changepreneurship-backend/tests/__init__.py), [assessment_test_data.py](../changepreneurship-backend/tests/assessment_test_data.py), [concurrency_probe.py](../changepreneurship-backend/tests/concurrency_probe.py), [conftest.py](../changepreneurship-backend/tests/conftest.py).

## Documentation checks

The generated documents passed checks for relative links to tracked paths, Markdown checklist structure, and references from the repository README.

## Acceptance still to verify

Use the open entries in [FEATURES.md](FEATURES.md) to track provider, device, deployment and user acceptance where required. CI evidence applies to its recorded revision and environment.
