# Changepreneurship live-launch runbook

This runbook activates the already-tested production code. Do not use copied
`CHANGE_ME` values or enable a live provider/payment flow until every relevant
item below is complete.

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

The backend applies the Alembic head at startup. Confirm the current revision
in the backend logs and make a tested database backup before accepting users.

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
4. Also subscribe to `checkout.session.expired`. The service closes the local
   payable obligation on expiration so account deletion can proceed. Expiry
   does not prove that a delayed payment can never settle: a later signed paid
   event credits an active account exactly once, while an erased account keeps
   only a reconciliation liability and is never credited or recreated.
5. Put the endpoint's signing secret in `STRIPE_WEBHOOK_SECRET`.
6. Use Stripe test mode to complete an immediate-payment checkout and a delayed
   payment checkout. Confirm exactly one
   `CREDITED` ledger receipt is created even if Stripe retries the event.
7. Move keys and endpoint to live mode only after the test receipt, customer
   communication, and refund/support procedure have been approved.

Never grant credits from the browser redirect. The signed webhook is the only
fulfilment path.

The billing on-call owns alerts for `CREATING` intents older than the hosted
Session lifetime and every `RECONCILIATION_REQUIRED` intent. Investigate using
the Stripe Session, its signed events, and the immutable checkout metadata
(owner ID, credit quantity, currency, and amount). Never recreate an erased
account or directly credit it during reconciliation; resolve that retained
liability through the approved refund/support procedure.

## 4. Operational acceptance checks

- Complete registration, a Venture Builder component update, and a live LLM
  action using a non-production test account.
- Verify the receipt shows provider token usage, direct cost, the 2.5 markup,
  and the new balance.
- Verify Caddy serves the expected certificate and no service port except 80/443
  is publicly reachable.
- Verify database restore, health monitoring, certificate-expiry monitoring,
  and alert ownership.
- Complete privacy, legal, and customer-support ownership review for the
  selected operating jurisdiction.

Follow the [release, canary, and rollback procedure](RELEASE_CANARY_ROLLBACK.md)
for promotion criteria, abort thresholds, rollback safety, and evidence.
