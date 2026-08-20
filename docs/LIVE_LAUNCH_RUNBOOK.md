# Changepreneurship live-launch runbook

This runbook activates a pinned release candidate only after its required
repository checks, hosted CI, freeze/final review, and any required Oracle
consultation have been recorded separately. This runbook does not prove those
gates. Do not use copied `CHANGE_ME` values or enable a live provider/payment
flow until every relevant item below is complete.

## 1. Configure the production environment

Copy `.env.example` to the server's protected `.env` file and set:

- `POSTGRES_PASSWORD`, `REDIS_PASSWORD`, `SECRET_KEY`, and `CADDY_ADMIN_HASH`
  to newly generated secrets.
- `ALLOWED_ORIGINS` and `PUBLIC_BASE_URL` to the one real HTTPS application
  origin, without a path or trailing slash.
- `CADDY_SITE_ADDRESS` to that application's DNS hostname, without a scheme
  or path. It defaults to `changepreneurship.duckdns.org` for the existing
  deployment.
- Current `LLM_INPUT_EUR_PER_M_TOKEN` and `LLM_OUTPUT_EUR_PER_M_TOKEN` values
  before setting any live LLM provider key. The app refuses metered live calls
  without both values.
- An initial `OPERATOR_SAFETY_STOP` set containing both `ai_provider` and
  `stripe_checkout` on the backend, action worker, and
  notification-reminder worker. Preserve `external_actions` when it is already
  active; never replace the complete set with a one-token example.

Validate interpolation before starting containers:

```bash
docker compose -f docker-compose.yml config --quiet
```

The explicit file selection prevents Compose from auto-merging a local
`docker-compose.override.yml` into production commands.

## 2. Deploy and verify the stack

```bash
docker compose -f docker-compose.yml build
docker compose -f docker-compose.yml up -d
docker compose -f docker-compose.yml ps
curl --fail https://YOUR_DOMAIN/api/readiness
```

Record exactly eight deployed artifact identifiers—`postgres`, `redis`,
`clamav`, `backend`, `action-worker`, `notification-reminder-worker`,
`frontend`, and `caddy`—as `sha256:<64 lowercase hex>`. Use an image digest or
the SHA-256 of an exact immutable platform revision. A mutable tag, branch,
environment alias, or plain revision is not release evidence. After startup,
run `flask operator-safety-stop-status` (or the equivalent Python module
invocation) from every affected application runtime and confirm the same valid
initial stop set before accepting traffic.

The backend applies the Alembic head at startup. Confirm the current revision
in the backend logs and make a tested database backup before accepting users.
Startup also runs the read-only legacy Stripe identity gate and fails closed if
a settled pre-migration purchase cannot route a later refund or dispute. If it
blocks, follow the explicitly confirmed repair procedure in
[`STRIPE_VERIFICATION_RUNBOOK.md`](STRIPE_VERIFICATION_RUNBOOK.md); do not
bypass the gate or edit provider identities directly.

## 3. Enable prepaid credits only when Stripe is ready

The product has one-time prepaid credit replenishment, not subscriptions.

1. Set `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and `PUBLIC_BASE_URL`.
2. In Stripe Workbench/Dashboard, create an HTTPS webhook endpoint:
   `https://YOUR_DOMAIN/api/v1/billing/stripe/webhook`.
3. Subscribe it to `checkout.session.completed`,
   `checkout.session.async_payment_succeeded`, and
   `checkout.session.async_payment_failed`. The asynchronous events are
   required for delayed payment methods that complete Checkout before payment
   settles. A signed failure closes a nonterminal local obligation; a later
   signed success is still stronger evidence and reconciles monotonically.
4. Also subscribe to `checkout.session.expired`, `refund.created`,
   `refund.updated`, `refund.failed`, `charge.refunded`,
   `charge.dispute.created`, `charge.dispute.updated`,
   `charge.dispute.closed`, `charge.dispute.funds_withdrawn`, and
   `charge.dispute.funds_reinstated`. The service closes the local
   payable obligation on expiration so account deletion can proceed. Expiry
   does not prove that a delayed payment can never settle: a later signed paid
   event credits an active account exactly once, while an erased account keeps
   only a reconciliation liability and is never credited or recreated.
5. Put the endpoint's signing secret in `STRIPE_WEBHOOK_SECRET`.
6. Follow the complete authorized test-mode procedure in
   [`STRIPE_VERIFICATION_RUNBOOK.md`](STRIPE_VERIFICATION_RUNBOOK.md). The
   top-level purchase proof must use a canonical paid event, record the expected
   purchased credits, and prove exactly one `CREDITED` effect. The structured
   case evidence must cover idempotency replay, delayed/out-of-order behavior,
   refund lifecycle, and dispute-funds behavior without raw Stripe identifiers.
7. Do not move keys or the endpoint to live mode merely because one receipt
   exists. Activation requires evidence for the exact deployed SHA-256
   artifact, no case with `outcome: FAIL`, `outcome: PASS` for every mandatory
   case, and `outcome: NOT_PERFORMED_WITH_APPROVED_RISK` only for a genuinely
   unavailable conditional case with a separately approved hashed risk
   reference. Customer communication and refund/support ownership must also be
   approved, and a separate live-activation approval must be recorded.
8. When activation is approved, remove only `stripe_checkout` from the existing
   safety-stop set on every affected service, preserve every other token,
   restart the services, and verify the resulting identical set with
   `flask operator-safety-stop-status` before opening checkout traffic.

Never grant credits from the browser redirect. The signed webhook is the only
fulfilment path.

The billing on-call owns alerts for `CREATING` intents older than the hosted
Session lifetime and every `RECONCILIATION_REQUIRED` intent. Investigate using
the Stripe Session, PaymentIntent, Charge, signed events, and the immutable
opaque purchase metadata (credit quantity, currency, and amount). Never
recreate an erased
account or directly credit it during reconciliation; resolve that retained
liability through the approved refund/support procedure.

## 4. Operational acceptance checks

- Complete registration and a Venture Builder component update using a
  non-production test account. Perform a live LLM action only inside the
  separately authorized provider-verification or activation window for the
  exact deployed SHA-256 artifact.
- Verify the receipt shows provider token usage, direct cost, the 2.5 markup,
  and the new balance.
- Verify Caddy serves the expected certificate and no service port except 80/443
  is publicly reachable.
- Complete an authorized retained-backup rehearsal that proves artifact
  retrieval, decryption, retention age/ACL, and restoration under the
  application role. The local logical-stream
  [PostgreSQL backup and restore drill](OPERATOR_RUNBOOK.md#postgresql-backup-and-restore-drill)
  does not satisfy this launch gate.
- Verify health monitoring, certificate-expiry monitoring, and alert ownership.
- Complete privacy, legal, and customer-support ownership review for the
  selected operating jurisdiction.

Follow the [release, canary, and rollback procedure](RELEASE_CANARY_ROLLBACK.md)
for promotion criteria, abort thresholds, rollback safety, and evidence.

The complete external proof procedure is
[`DEPLOYMENT_VERIFICATION_RUNBOOK.md`](DEPLOYMENT_VERIFICATION_RUNBOOK.md).
Provider and Stripe activation must additionally follow
[`PROVIDER_VERIFICATION_RUNBOOK.md`](PROVIDER_VERIFICATION_RUNBOOK.md) and
[`STRIPE_VERIFICATION_RUNBOOK.md`](STRIPE_VERIFICATION_RUNBOOK.md). Local
readiness or a runbook's existence must never be recorded as a real external
event.
