# Deployment and Operations

Per `DEPLOYMENT_TARGET.md`, **Hetzner EU** is the authoritative production hosting target for `001-Changepreneurship`. Any legacy external hosting references (such as historical `changepreneurship-backend/render.yaml`) are superseded for production and must not be used for new deployments.

## Production Container Topology (`docker-compose.yml`)

A full production deployment runs **8 core services** plus an optional admin tool (`redisinsight`) on an internal bridge network (`changepreneurship-network`):

| Service | Container / Image Basis | Resource Limit (`docker-compose.yml`) | Responsibility |
| --- | --- | --- | --- |
| `postgres` | Custom `./postgres` (`PostgreSQL 18.6`) | `1.0` CPU / `512m` RAM | Primary relational store (`127.0.0.1:5432` loopback-only). |
| `redis` | `redis:8.10.2-alpine` (digest-pinned) | `0.5` CPU / `384m` RAM | Rate limiting (`Flask-Limiter`) and worker heartbeats (`maxmemory 256mb`, `volatile-lru`). |
| `clamav` | Custom `./clamav/Dockerfile` | `1.0` CPU / `1536m` RAM | Hardened upload scanner (`cap_drop: ALL`, `no-new-privileges:true`, port `3310`). |
| `backend` | `./changepreneurship-backend/Dockerfile` (`Python 3.15.2` on Alpine 3.24.4) | `1.0` CPU / `1g` RAM | Gunicorn + Flask 3 API (`127.0.0.1:5000`), runs `migrate_upgrade.py` on boot. |
| `action-worker` | Same backend image | `0.5` CPU / `512m` RAM | Executes `python -m src.services.action_queue_worker` asynchronously. |
| `notification-reminder-worker` | Same backend image | `0.5` CPU / `512m` RAM | Executes `python -m src.services.notification_reminder_worker` on schedule. |
| `frontend` | `./changepreneurship-enhanced/Dockerfile` (`nginx`) | `0.5` CPU / `256m` RAM | Serves compiled React 19 SPA static bundle (`127.0.0.1:3000` -> `:80`). |
| `caddy` | `./caddy/Dockerfile` (`Caddy v2.11.9`) | Configured in Compose | Public TLS termination (`80/443`), security headers, compression, reverse proxy. |

## Edge Proxy Configuration (`Caddyfile`)

`Caddyfile` terminates TLS for `{$CADDY_SITE_ADDRESS:changepreneurship.duckdns.org}` using HTTP/1.1, HTTP/2, and HTTP/3 (`protocols h1 h2 h3`), `encode zstd gzip`, and strict browser protections (`X-Frame-Options: DENY`, `X-Content-Type-Options: nosniff`, 1-year HSTS preload, strict `Content-Security-Policy`, and stripped `Server`/`X-Powered-By` headers):

- `/api/*/stream`, `/api/*/stream/*`, `/api/events*` -> proxied to `backend:5000` with `flush_interval -1` for zero-buffering SSE.
- `/api/*` -> proxied to `backend:5000` using a persistent keep-alive pool (`64s`).
- `/assets/*` -> served with `Cache-Control: public, max-age=31536000, immutable`.
- `/redis-ui/*` -> gated behind Caddy `basicauth` (`CADDY_ADMIN_HASH`) and proxied to `redisinsight:5540`.
- All other routes -> proxied to `frontend:80` for React Router SPA handling.

## Database Migrations & PostgreSQL 18.6 Guardrails

1. **Volume Preflight (`scripts/postgres18-volume-preflight.sh`)**: Runs as `postgres` entrypoint before PostgreSQL starts, preventing accidental startup against an unmigrated PostgreSQL 16 data directory.
2. **Idempotent Schema Bootstrap (`changepreneurship-backend/migrate_upgrade.py`)**: The **only** supported production migration entry point (executed automatically by `entrypoint.sh` or manually via `docker compose exec backend python migrate_upgrade.py`). It acquires a PostgreSQL advisory lock, atomically initializes and stamps an empty database, or upgrades schemas already at `workspace_action_review_queue` or later—failing closed on unversioned non-empty schemas.
3. **Legacy Stripe Purchase Identity Gate**: Before accepting traffic, operators verify that settled pre-migration Stripe purchases have routing identities:
   ```powershell
   docker compose exec backend python -m flask --app src.main backfill-stripe-purchase-identities
   ```
   Exit `0` requires `stripe_identity_missing_after: 0`.

## Backup, Restore Drills, and Operator CLI Runbooks

### Encrypted Backup & Disposable Restore Drill (`scripts/postgres_backup_restore_drill.py`)

Never copy production founder data onto developer workstations. `docs/OPERATOR_RUNBOOK.md` defines a read-only maintenance drill using `scripts/postgres_backup_restore_drill.py`, which streams `pg_dump` directly into a confirmed disposable target cluster/database, computes SHA-256 checksums, verifies row/Unicode integrity, and drops the disposable target afterward.

### Operator Safety Stops (`OPERATOR_SAFETY_STOP`)

During live cutover (`docs/LIVE_LAUNCH_RUNBOOK.md`), start with `OPERATOR_SAFETY_STOP=ai_provider,stripe_checkout` (plus `external_actions` if active) across `backend`, `action-worker`, and `notification-reminder-worker`, and verify consistency from each runtime:

```bash
docker compose exec backend python -m flask --app src.main operator-safety-stop-status
```

### Health, Integrity, and Retention CLI Commands (`changepreneurship-backend/src/main.py`)

- **Liveness**: `GET /api/health` returns `{"status": "ok"}` (exempt from rate limits).
- **Readiness**: `GET /api/readiness` verifies PostgreSQL (`SELECT 1`), Redis (`PING`), ClamAV (`UploadMalwareScanner.ping()` in production), and reports `degraded` if `OPERATOR_SAFETY_STOP` is active.
- **Read-only Data Integrity Audit**: `python -m flask --app src.main audit-data-integrity` checks assessment timestamps, workspace owner memberships, and `UserAction` state invariants without mutating data.
- **Transient Retention Cleanup**: `python -m flask --app src.main retention-cleanup` previews eligible expired transient rows; applying deletion requires `--apply --confirm DELETE-EXPIRED-TRANSIENT-DATA`.

### Canonical Operational Runbooks

- `docs/LIVE_LAUNCH_RUNBOOK.md` — 8-artifact SHA-256 digest pinning, `OPERATOR_SAFETY_STOP` cutover sequence, and live activation gates.
- `docs/OPERATOR_RUNBOOK.md` — Migrations, Stripe identity backfill, and PostgreSQL backup/restore procedures.
- `docs/RELEASE_CANARY_ROLLBACK.md` — Canary validation and rollback procedures.
- `docs/DEPLOYMENT_VERIFICATION_RUNBOOK.md`, `docs/PROVIDER_VERIFICATION_RUNBOOK.md`, and `docs/STRIPE_VERIFICATION_RUNBOOK.md` — External verification evidence checklists.

## Public GitHub Pages Landing Site (`main` → `/docs`)

While the full application targets **Hetzner EU**, the repository also publishes its standalone bilingual (`EN` / `NL`) landing page via **GitHub Pages** directly from `Noodzakelijk-Online/001-Changepreneurship`:

- **Live URL**: `https://noodzakelijk-online.github.io/001-Changepreneurship/`
- **Pages Source**: Branch `main`, folder `/docs` (`legacy` Jekyll disabled via `docs/.nojekyll`).
- **Static Assets**: `docs/index.html`, `docs/styles.css`, `docs/app.js`, `docs/favicon.ico`, `docs/favicon-32.png`, `docs/logo-192.png` (no backend `/api/*` calls or secrets).
- **Cache Busting**: GitHub Pages enforces `Cache-Control: max-age=600` on static files; increment query suffixes (`./styles.css?v=N`, `./app.js?v=N`) in `docs/index.html` whenever pushing visual or behavioral changes.
