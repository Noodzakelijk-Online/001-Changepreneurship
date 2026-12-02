# Configuration and Integrations

Changepreneurship uses a **fail-closed configuration model**: when `FLASK_ENV=production`, `changepreneurship-backend/src/utils/production_config.py` validates every required secret, origin, encryption key, and metering rate before Flask serves traffic.

> **Security rule:** Never place real API keys, passwords, or signing secrets in documentation or version control. Only variable **names** and structural formats are listed below.

## Environment Variable Reference (`.env.example` & `docker-compose.yml`)

### Database, Cache, and Edge Proxy

| Variable Name | Purpose |
| --- | --- |
| `POSTGRES_USER` | PostgreSQL role name (default `admin` in `docker-compose.yml`). |
| `POSTGRES_PASSWORD` | PostgreSQL password (required; rejected if placeholder in production). |
| `POSTGRES_DB` | PostgreSQL database name (default `changepreneurship`). |
| `DATABASE_URL` | SQLAlchemy connection string (`postgresql://...` in production; SQLite supported only for local tests). |
| `ALLOW_EMPTY_POSTGRES18_TARGET` | Controls `scripts/postgres18-volume-preflight.sh` empty-target handling during PG 18.6 startup. |
| `REDIS_PASSWORD` | Redis password embedded into `REDIS_URL` (must use RFC3986 unreserved characters). |
| `REDIS_URL` | Redis connection URL (`redis://:...@redis:6379/0`) for rate limiting and worker heartbeats. |
| `CADDY_SITE_ADDRESS` | Public DNS hostname served by `Caddyfile` (without scheme or path). |
| `CADDY_ADMIN_HASH` | Bcrypt hash generated via `caddy hash-password` protecting `/redis-ui/*` basic auth. |

### Flask Security, CORS, and Malware Scanning

| Variable Name | Purpose |
| --- | --- |
| `FLASK_APP` | WSGI entry point (`src.main:app`). |
| `FLASK_ENV` | `production` or `development`; controls strict fail-closed boot checks. |
| `SECRET_KEY` | Flask session and token signing secret (64+ URL-safe bytes recommended). |
| `ENCRYPTION_KEY` | 32-byte URL-safe Base64 Fernet key encrypting stored external credentials (`ExternalConnection`) and invitation lookups. |
| `PUBLIC_BASE_URL` | Canonical HTTPS application origin used for Stripe Checkout redirects and public links. |
| `ALLOWED_ORIGINS` | Comma-separated explicit HTTPS CORS origins (production fails closed if empty or non-HTTPS). |
| `RATELIMIT_ENABLED` | Enables `Flask-Limiter` protections (`true` in production). |
| `UPLOAD_MALWARE_SCANNER` | Set to `clamav` in production Compose (`disabled` only for isolated unit tests). |
| `UPLOAD_MALWARE_SCANNER_HOST` | Hostname of the `clamav` daemon (`clamav` on Docker network). |
| `UPLOAD_MALWARE_SCANNER_PORT` | ClamAV TCP port (`3310`). |
| `UPLOAD_MALWARE_SCANNER_TIMEOUT_SECONDS` | Upload scan timeout in seconds (default `5`). |
| `VITE_API_BASE_URL` | Optional frontend API override; leave empty in Docker so SPA uses same-origin `/api`. |

### AI Metering & LLM Provider Settings

| Variable Name | Purpose |
| --- | --- |
| `USE_LLM` | Feature flag enabling metered LLM narratives (`false` by default in backend if unset). |
| `LLM_PROVIDER` | Selected provider (`groq`, `openai`, `azure-openai`, `anthropic`, `ollama`). Production currently pins `groq` for metered insights. |
| `LLM_MODEL` | Provider model identifier (e.g., `llama-3.3-70b-versatile`). |
| `GROQ_API_KEY` | API key for Groq inference (paired with `LLM_INPUT_EUR_PER_M_TOKEN` / `LLM_OUTPUT_EUR_PER_M_TOKEN`). |
| `LLM_API_KEY` | Generic provider key when using OpenAI or Anthropic. |
| `AZURE_OPENAI_ENDPOINT` / `AZURE_OPENAI_API_KEY` | Endpoint and credential when `LLM_PROVIDER=azure-openai`. |
| `LLM_INPUT_EUR_PER_M_TOKEN` | Mandatory EUR cost per 1M input tokens before live metered calls are allowed. |
| `LLM_OUTPUT_EUR_PER_M_TOKEN` | Mandatory EUR cost per 1M output tokens before live metered calls are allowed. |
| `LLM_TIMEOUT_SECONDS` / `LLM_MAX_TOKENS` / `LLM_TEMPERATURE` | Runtime inference bounds (defaults `60`, `1200`, `0.2` in `.env.example`). |

### Stripe Billing, Safety Stops, and Access Control

| Variable Name | Purpose |
| --- | --- |
| `STRIPE_SECRET_KEY` | Stripe API secret for creating one-time Checkout Sessions (`stripe_checkout_service.py`). |
| `STRIPE_WEBHOOK_SECRET` | Signing secret validating `POST /api/v1/billing/stripe/webhook`. |
| `OPERATOR_SAFETY_STOP` | Comma-separated emergency stop tokens: `ai_provider`, `external_actions`, `stripe_checkout`, or `all`. Invalid syntax fails closed to `all`. |
| `EMAIL_EXECUTOR_ENABLED` | Opt-in gate for live `EmailSmtpExecutor` sends (`false` by default). |
| `SMTP_SUPPRESSION_LIST_SHA256` | Required SHA-256 hash verifying the SMTP suppression list when `EMAIL_EXECUTOR_ENABLED=true`. |
| `SMTP_RECIPIENT_DAILY_LIMIT` / `SMTP_CONNECTION_DAILY_LIMIT` | Mandatory daily outbound caps when live SMTP execution is enabled. |
| `INSTITUTIONAL_VERIFICATION_REVIEWER_USER_IDS` | Comma-separated positive user IDs authorized to review institutional verification requests (fail-closed when empty). |
| `OPERATOR_USER_IDS` | Positive user IDs permitted to view operator diagnostic surfaces. |
| `MAO_REPORT_USER_IDS` / `LONGITUDINAL_OUTCOME_REPORT_USER_IDS` | Positive user IDs authorized for consent-scoped aggregate impact reports. |
| `PROJECT_RESOURCES_ALLOWED_USERNAMES` / `PROJECT_RESOURCES_CATALOG_JSON` | Server-side allow-list and optional JSON catalog for the internal project resource library. |
| `ENABLE_TEST_HELPERS` / `SANDBOX_WEBHOOK_SECRET` | Enables `/api/v1/test/*` fixtures and sandbox signing; **strictly forbidden** when `FLASK_ENV=production`. |
| `E2E_POSTGRES_PASSWORD`, `E2E_REDIS_PASSWORD`, `E2E_SECRET_KEY`, `E2E_ENCRYPTION_KEY`, `E2E_SANDBOX_WEBHOOK_SECRET` | Credentials exclusively for the isolated `--profile e2e` stack. |

## Third-Party Integrations & Security Boundaries

### 1. Stripe Prepaid Wallet & 2.5x Metering (`src/services/stripe_checkout_service.py`, `token_pricing.py`)

- **Pricing Rule**: Founders pay **only** for metered AI usage at **actual aggregated provider token cost x 2.5** (plus VAT where applicable) from a non-expiring prepaid credit wallet. There are no monthly subscriptions or recurring auto-top-ups.
- **Webhook Security**: `/api/v1/billing/stripe/webhook` verifies Stripe signatures (`STRIPE_WEBHOOK_SECRET`), deduplicates replayed events idempotently, and supports delayed settlement (`checkout.session.async_payment_succeeded` / `failed`), expirations, refunds, and charge disputes.
- **Metered Guard**: `InsightsReportService` (`insights_report_service.py`) and `AICostManager` (`ai_cost_manager.py`) verify active GDPR/AI consent, check `OPERATOR_SAFETY_STOP`, estimate maximum cost from `LLM_INPUT_EUR_PER_M_TOKEN` / `LLM_OUTPUT_EUR_PER_M_TOKEN`, reserve credits atomically, and settle exact token usage afterward.

### 2. LLM Provider Boundary (`src/services/llm_client.py`)

- Currently, live metered LLM calls are scoped to `/api/ai/insights-report` (Groq). If provider keys or pricing rates are missing, or if `OPERATOR_SAFETY_STOP` includes `ai_provider`, the backend returns a truthful fallback/error rather than fabricating insights.
- Zero-credit deterministic recommendations (`ai_recommendations.py`) and interview extraction remain usable with `0` credits and without AI consent.

### 3. Outbound SMTP & Malware Scanning

- `EmailSmtpExecutor` (`src/services/email_smtp_executor.py`) remains disabled unless `EMAIL_EXECUTOR_ENABLED=true` and valid `SMTP_SUPPRESSION_LIST_SHA256`, `SMTP_RECIPIENT_DAILY_LIMIT`, and `SMTP_CONNECTION_DAILY_LIMIT` values are configured.
- Uploaded files (CVs, interview transcripts, evidence documents) are streamed to `clamav:3310` via `UploadMalwareScanner` (`src/services/upload_malware_scanner.py`); production readiness fails (`503`) if `clamd` is unreachable.

### 4. Authentication & Proxy Trust

- Client session tokens live in browser `sessionStorage` (`changepreneurship-enhanced/src/contexts/AuthContext.jsx`); all `/api` and `/api/v1` endpoints reject anonymous requests by default except documented public/health/auth/survey/share routes (`src/utils/api_auth_contract.py`).
- Flask trusts exactly one upstream hop via `ProxyFix(x_for=1, x_proto=1, x_host=1)` so rate limiting operates on real client IPs forwarded by Caddy.
