# Recovery And Resume Behavior

Date: 2026-07-23
PDF phase: 088 — Context-loss resume safety
Status: Partial — source and automated evidence exists; browser and deployed-service recovery proof remains open.

## Founder-Facing Recovery Contract

| Situation | What the product shows or preserves | Safe next step | Evidence |
| --- | --- | --- | --- |
| Session ends after a partial assessment | Answers and progress are persisted under the authenticated founder; a new session can retrieve the same progress. | Sign in again and resume the assessment. | `changepreneurship-backend/tests/test_e2e.py::TestPartialCompletion::test_save_and_resume` |
| AI report cannot be generated | The response is `NO_AI_RESULT`, is explicitly retryable, and states that any reservation was refunded. The UI says the fallback is not an AI assessment. | Retry later; do not use the placeholder for a decision. | `tests/test_insights_provider_failure.py`; `changepreneurship-enhanced/src/pages/AIInsightsPage.jsx` |
| AI request needs consent, credits, or has a temporary provider/rate-limit failure | Consent-required, billing, retry, and fallback states retain a named reason; the error state provides Retry and a route back to assessment. | Review consent/credits or retry once later, as `TROUBLESHOOTING.md` specifies. | `AIInsightsPage.jsx`; `TROUBLESHOOTING.md` |
| Recommended action cannot safely execute | The action status identifies approval, stale, connection, and manual-send states; manual work remains visibly manual. | Review Action Center status and complete only the indicated manual work. | `changepreneurship-enhanced/src/pages/ActionCenterPage.jsx`; `ACTION_STATE_MACHINE.md` |
| Privacy deletion is blocked or fails | The privacy path fails closed; active billing must be cancelled before a deletion can proceed. | Resolve the named billing condition; do not repeat a destructive request blindly. | `tests/test_privacy.py`; `TROUBLESHOOTING.md` |

## Agent-Context Recovery

The agent handoff sequence is in `CODEX_CHECKPOINTS.md` checkpoint 7. It requires inspection of the actual git state, traceability map, task graph, and worklog before any changes; it also preserves the dirty tree and forbids unapproved `.env` reads.

## Phase-088 Verification

Expected: a founder can tell what happened, what to do next, whether retry is safe, and whether a manual/external step remains; an interrupted implementation task can resume from current evidence rather than assumptions.

Actual: the source/test/doc paths above were checked in the workspace. The backend test records persisted assessment progress across a new session; provider-failure coverage records a retryable, refunded, non-AI result; UI source contains both the retry affordance and manual-action labels. Browser/device and deployed-provider recovery remain unverified.
