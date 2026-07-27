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
docker compose config --quiet
```

## 2. Deploy and verify the stack

```bash
docker compose build
docker compose up -d
docker compose ps
curl --fail https://YOUR_DOMAIN/api/readiness
```

The backend applies the Alembic head at startup. Confirm the current revision
in the backend logs and make a tested database backup before accepting users.

## 3. Enable prepaid credits only when Stripe is ready

The product has one-time prepaid credit replenishment, not subscriptions.

1. Set `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, and `PUBLIC_BASE_URL`.
2. In Stripe Workbench/Dashboard, create an HTTPS webhook endpoint:
   `https://YOUR_DOMAIN/api/v1/billing/stripe/webhook`.
3. Subscribe it to `checkout.session.completed`.
4. Put the endpoint's signing secret in `STRIPE_WEBHOOK_SECRET`.
5. Use Stripe test mode to complete a checkout. Confirm exactly one
   `CREDITED` ledger receipt is created even if Stripe retries the event.
6. Move keys and endpoint to live mode only after the test receipt, customer
   communication, and refund/support procedure have been approved.

Never grant credits from the browser redirect. The signed webhook is the only
fulfilment path.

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
