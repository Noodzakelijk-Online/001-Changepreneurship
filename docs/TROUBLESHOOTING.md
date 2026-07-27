# Troubleshooting And Error Catalog

| Symptom / response | Meaning | Safe next step |
| --- | --- | --- |
| `401` / sign-in prompt | The session is missing, expired, or invalid. | Sign in again. Do not share a token or browser storage with support. |
| `403` consent required | The requested optional processing requires active consent. | Review the named category in Privacy & Consent; grant only if you understand the transfer. |
| `402` insufficient credits | A live provider request could not reserve its quoted usage. | Review Billing and replenish only through hosted Checkout if available. |
| `429` rate limited | Too many requests were made in the endpoint’s window. | Wait and retry once; do not script repeated requests. |
| `503` provider/pricing unavailable | A provider request cannot safely run. | Retry later; no AI result should be treated as a completed analysis. |
| `413` resume too large | Resume upload exceeds the 5 MB request/file limit. | Upload a smaller PDF/TXT; do not split sensitive content into repeated retries. |
| `400` malformed/unsupported resume | The file did not pass PDF/TXT validation or text extraction. | Export a standard PDF or plain UTF-8 text file and retry. |
| Action cannot execute | Action is unapproved, stale, owner-inaccessible, lacks a connection/permission, or needs manual completion. | Review Action Center rationale/status; do not bypass approval or claim manual completion early. |
| Privacy deletion is blocked | An active recurring billing agreement must be cancelled first, or deletion failed closed. | Cancel the agreement through the supported billing process; retry only after confirmation. |
| Readiness fails after deployment | The process cannot reach a required dependency. | Operator: stop promotion, check database/Redis/production config, then follow the rollback procedure. |

## Operator Escalation

For security, privacy, payment, credential, or external-action concerns: stop
the affected workflow, preserve redacted evidence, and follow the
[operator runbook](OPERATOR_RUNBOOK.md) and
[release rollback procedure](RELEASE_CANARY_ROLLBACK.md). Never ask a founder
to send a password, session token, API key, payment credential, or full private
assessment response.
