# Recovery And Resume Behavior

Date: 2026-07-23
PDF phase: 088 — Context-loss resume safety
Status: Implemented — repository-controlled recovery behavior is implemented.
Current local automated evidence is tracked under Phase 116; it is not hosted
CI, freeze/final-review, Oracle, deployed-service, or independent-user proof.
Phase 081 is Not applicable solely under the approved independent non-
technical-user exclusion. Phase 115 is Implemented by the disposable
production-mode operator rehearsal; Phase 068 alone is Partial pending
administrator-enforced `main` protection. Independent-user, real
provider-account/call, real Stripe-event, and real deployed-environment proof
remain exactly four unperformed and unclaimed exclusions; they create no
Blocked phase.

## Founder-Facing Recovery Contract

| Situation | What the product shows or preserves | Safe next step | Evidence |
| --- | --- | --- | --- |
| Session ends after a partial assessment | Answers and progress are persisted under the authenticated founder; a new session can retrieve the same progress. | Sign in again and resume the assessment. | [`changepreneurship-backend/tests/test_e2e.py`](../changepreneurship-backend/tests/test_e2e.py) (`TestPartialCompletion::test_save_and_resume`) |
| AI report cannot be generated | The response is `NO_AI_RESULT`, is explicitly retryable, and states that any reservation was refunded. The UI says the fallback is not an AI assessment. | Retry later; do not use the placeholder for a decision. | [`changepreneurship-backend/tests/test_insights_provider_failure.py`](../changepreneurship-backend/tests/test_insights_provider_failure.py); [`changepreneurship-enhanced/src/pages/AIInsightsPage.jsx`](../changepreneurship-enhanced/src/pages/AIInsightsPage.jsx) |
| AI request needs consent, credits, or has a temporary provider/rate-limit failure | Consent-required, billing, retry, and fallback states retain a named reason; the error state provides Retry and a route back to assessment. | Review consent/credits or retry once later, as [the troubleshooting guide](TROUBLESHOOTING.md) specifies. | [`changepreneurship-enhanced/src/pages/AIInsightsPage.jsx`](../changepreneurship-enhanced/src/pages/AIInsightsPage.jsx); [troubleshooting guide](TROUBLESHOOTING.md) |
| Recommended action cannot safely execute | The action status identifies approval, stale, connection, and manual-send states; manual work remains visibly manual. | Review Action Center status and complete only the indicated manual work. | [`changepreneurship-enhanced/src/pages/ActionCenterPage.jsx`](../changepreneurship-enhanced/src/pages/ActionCenterPage.jsx); [action state machine](ACTION_STATE_MACHINE.md) |
| Privacy deletion is blocked or fails | The privacy path fails closed while a nonterminal Checkout, refund, dispute, or other retained billing obligation is unresolved; this product has no subscription to cancel. | Resolve the named obligation through signed Stripe reconciliation or the approved refund/support procedure; do not repeat a destructive request blindly. | [`changepreneurship-backend/tests/test_privacy.py`](../changepreneurship-backend/tests/test_privacy.py); [troubleshooting guide](TROUBLESHOOTING.md) |

## Agent-Context Recovery

The agent handoff sequence is in [CODEX_CHECKPOINTS.md](CODEX_CHECKPOINTS.md),
checkpoint 7. It requires inspection of the actual git state, traceability map,
task graph, and worklog before any changes; it also preserves the dirty tree and
forbids unapproved `.env` reads. Any available task/Graphify graph is historical
pre-freeze context only, not an exact graph of the current candidate. Its path
and graph/inventory counts are non-durable. Exact-commit Graphify is pending
after push; this resume procedure is not graph-generation or graph-validation
evidence.

## Phase-088 Verification

Expected: a founder can tell what happened, what to do next, whether retry is safe, and whether a manual/external step remains; an interrupted implementation task can resume from current evidence rather than assumptions.

Actual: the referenced source and test paths record persisted assessment
progress across a new session, a retryable/refunded non-AI provider-failure
result, and UI retry/manual-action affordances. Current run counts and browser
evidence belong in the Phase 116 evidence record; this document does not claim
hosted CI or current-graph proof. Deployed-provider recovery remains external
proof and is not claimed. Phase 081 remains Not applicable under the approved
independent-human exclusion; Phase 115 is Implemented by the recorded
seven-service production-mode rehearsal, including migration, liveness,
diagnostics, synchronized safety stops, and cleanup. Phase 068 alone remains
Partial until an administrator applies the declared `main` protection and the
live verifier exits `0`. Merge/tag/release/deployment/rollout authority remains
separate workflow authority, not additional exclusions or Blocked rows.
