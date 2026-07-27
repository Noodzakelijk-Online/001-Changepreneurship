# Maintenance Plan

PDF phase: 098 — Post-completion maintenance plan

| Cadence | Required work | Evidence |
| --- | --- | --- |
| Each change | Apply the feature DoD, run focused verification, refresh the graph, and update evidence/gaps. | `REQUIREMENTS_TRACEABILITY.md` and worklog. |
| Each release candidate | Run stabilization gates in order; do not bypass missing runtime/provider/deployment proof. | `STABILIZATION_GATES.md`. |
| Monthly | Review dependencies, security/debt register, provider pricing/consent boundaries, and backup/retention obligations. | `SUPPLY_CHAIN_REVIEW.md`, `TECHNICAL_DEBT_REGISTER.md`, privacy/security docs. |
| Incident or failed gate | Stop promotion, preserve redacted evidence, follow rollback/credential procedures, and add a bug/debt item. | `RELEASE_CANARY_ROLLBACK.md`, `CREDENTIAL_ROTATION_RUNBOOK.md`, `BUG_HUNT_LOG.md`. |

This is a plan, not evidence that the listed recurring activities have happened.
