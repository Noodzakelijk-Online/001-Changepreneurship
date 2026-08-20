# Operator Safety Stop

PDF phase: 104 — Operator safety stop and emergency controls.

`OPERATOR_SAFETY_STOP` is a deployment-controlled, comma-separated set:

- `ai_provider` — blocks new live LLM/provider requests.
- `external_actions` — blocks SMTP and other live action dispatch.
- `stripe_checkout` — blocks creation of new Stripe Checkout sessions.
- `all` — enables every stop and must be used alone.

Blank means no capability is stopped. Whitespace and case are normalized.
Unknown tokens, empty tokens, and `all` combined with another token reject
production startup. If invalid configuration reaches a running non-production
process, all three capabilities fail closed.

## Incident activation

1. Stop promotion and identify the smallest affected capability set.
2. Change `OPERATOR_SAFETY_STOP` in the protected deployment configuration. On
   Render this is a service-local protected value: set the same intended value
   on the backend, action worker, and notification reminder worker. Do not
   store the change in a repository `.env` file.
3. Verify all three Render service values, then roll every process. Deployment
   environment changes do not alter an already running process. Treat a
   partial rollout as unsafe because a worker with the old value can continue
   outbound work.
4. Run `flask operator-safety-stop-status`. It reports only configuration
   validity and known active capability identifiers.
5. Check `/api/readiness`. A scoped stop returns HTTP 200 with
   `status: degraded` and the same safe identifiers. This intentionally avoids
   container restart loops while database, assessment, and storage access stay
   available.
6. Preserve redacted incident evidence and verify that no affected provider
   received a new request.

External actions return manual-or-retry guidance and are never recorded as a
successful live send while stopped. AI requests return the existing truthful
provider-unavailable fallback without charging for a provider call. Checkout
creation returns a temporary-unavailability error.

Signed Stripe webhooks remain enabled during `stripe_checkout` stops so
already-paid sessions can be verified and credited exactly once.

## Recovery

1. Correct the incident and rotate or revoke credentials when required.
2. Set `OPERATOR_SAFETY_STOP` to the remaining affected capability set, or
   blank when all capabilities are safe. On Render, update and verify the same
   value on all three services.
3. Roll the backend and both workers again.
4. Confirm `flask operator-safety-stop-status` reports the expected set.
5. Confirm readiness returns `ready` when the set is blank.
6. Perform the relevant local or staging smoke check before reopening traffic.

There is deliberately no mutable admin/UI switch: incident authority remains
in audited deployment configuration, while every provider boundary rechecks
the current process setting immediately before contact.
