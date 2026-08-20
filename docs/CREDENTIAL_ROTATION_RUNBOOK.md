# Credential Rotation Runbook

Use this procedure for production credentials only. Do not paste values into tickets, chat, shell history, committed files, or application logs.

## 1. Prepare

1. Schedule a maintenance window and identify the owner for the affected provider.
2. Generate replacement values in the approved deployment secret store. Keep the old values available only for rollback until verification completes.
3. Record the rotation date, credential category, operator, deployment revision, and verification result in the restricted operations log. Never record the secret value.

## 2. Deploy and verify

Update the protected deployment configuration with the replacement, then restart only the affected service or perform the normal rolling deployment. Confirm the service starts cleanly and run the health and diagnostic checks:

```bash
docker compose ps
curl -fsS http://127.0.0.1:5000/api/health
docker compose exec backend flask --app src.main doctor
```

For provider credentials, make one non-production or provider-approved verification request before restoring live traffic. For Stripe, send a signed test webhook and confirm exactly one `CREDITED` receipt. For database or Redis credentials, verify the new connection before decommissioning the old credential.

## 3. Revoke and close

After verification and the rollback window, revoke the old credential at its provider or secret store. Re-run the health check, review authentication/provider error rates, and update the restricted rotation record.

## Credential-specific notes

- Workspace invitation email lookups are domain-separated HMACs derived from the stable `ENCRYPTION_KEY`, not `SECRET_KEY`. Before the first `SECRET_KEY` rotation on an older deployment, run the owner-lifecycle migration while the previous `SECRET_KEY` and the intended stable `ENCRYPTION_KEY` are still loaded; it re-keys invitations that match retained users and expires/redacts unmatched legacy invitations. Verify invitation create/accept/revoke plus account erasure, then rotate `SECRET_KEY` without changing `ENCRYPTION_KEY` in the same release.
- Rotate `SECRET_KEY`, database, Redis, and Caddy credentials through the deployment secret store; restart the affected service after each change. Rotating `SECRET_KEY` no longer invalidates current invitation recipient lookups after the migration above.
- Treat `ENCRYPTION_KEY` replacement as a separately planned data migration, not an ordinary restart: changing it without migrating data makes retained external-account tokens unreadable and changes invitation lookup HMACs. Keep it stable, recoverable, and separate from routine `SECRET_KEY` rotation.
- Rotate LLM/provider keys one provider at a time. Keep configured price inputs current before enabling any live provider key.
- Rotate `STRIPE_SECRET_KEY` and `STRIPE_WEBHOOK_SECRET` together with a signed test event; never fulfil credits from a browser redirect.
- Rotate external connection OAuth tokens through the provider connection flow; revoke the old token once the replacement is verified.

## Rollback

If the replacement fails verification, restore the previous value from the protected secret store, restart the affected service, and confirm health before investigating. Do not re-enable a revoked credential; issue a new replacement instead.
