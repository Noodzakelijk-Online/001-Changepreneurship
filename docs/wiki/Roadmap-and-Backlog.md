# Roadmap and Backlog

Engineering and product work for `001-Changepreneurship` is tracked in GitHub Issues and Project Board `Noodzakelijk-Online#3` (**88** open issues across **8 active Epics** and **4 core milestones**, plus legacy audit issue `#117`).

## Active Epics & Milestone Structure

| Epic Issue | Scope & Focus | Milestone | Priority |
| --- | --- | --- | --- |
| `#230` **`[EPIC-CORE]`** | Venture Operating ERP kernel (`#239`–`#240`), first-class Dutch *Stichting*/ANBI track (`#226`, `#242`), bounded Agentic Build Mode (`#227`, `#243`, `#244`), deterministic Math Reality-Check (`#228`, `#245`, `#246`), and launch-readiness handover boundary (`#229`). | M1 — Core Features & Architecture Completeness | `P0` |
| `#231` **`[EPIC-CI]`** | Quota-resilient `local-ci` runner (`#247`), onboarding taxonomy parity, SQLAlchemy migration chain, and `scripts/verify_container_evidence.py` gating (`#248`). | M2 — Verified HEAD CI & Speed Sweep | `P0` |
| `#233` **`[EPIC-SPEED]`** | Flask OpenTelemetry + Jaeger instrumentation, Caddy latency validation (`#181`, `#250`), Playwright/k6/Lighthouse CI (`#251`), and PostgreSQL 18 query/index tuning across 67 Alembic tables (`#252`). | M2 — Verified HEAD CI & Speed Sweep | `P1` |
| `#234` **`[EPIC-RESOURCE]`** | Hardware/Docker profiling (`#253`, `#254`), Python leak hunting (`py-spy`, `Scalene`, `memray`, `#255`), Prometheus/Grafana stack (`#213`), and local Ollama/ONNX/RouteLLM benchmarking (`#257`). | M3 — 4-Pillar Checker Suite & Resource Sweep | `P2` |
| `#235` **`[EPIC-P1]`** | Quality enforcement across `caddy/go.mod` (`#258`), Vite React SPA (`#259`), 770+ Python modules (`ruff`/`mypy`/`pytest-cov`, `#260`), Alembic `squawk` SQL linting (`#261`), CI/shell/Dockerfile linters (`#262`), and `dependency-cruiser`/`typos`/`lychee` (`#263`). | M3 — 4-Pillar Checker Suite & Resource Sweep | `P1` |
| `#236` **`[EPIC-P4]`** | Security & compliance sweep: Semgrep/bandit (`#264`), gitleaks/trufflehog (`#265`), govulncheck/OSV/SBOM (`#266`), Dockle/Trivy (`#267`), OWASP ZAP/Nuclei (`#268`), LLM red-teaming (`#269`), and resolving the root `LICENSE` vs. `CONTRIBUTING.md`/`package.json` conflict (`#270`). | M3 — 4-Pillar Checker Suite & Resource Sweep | `P1` |
| `#237` **`[EPIC-LIVE]`** | Unstopped live verification of Groq consensus, Stripe Checkout webhooks & SMTP delivery (`#198`, `#271`), plus Hetzner Caddy TLS, ClamAV upload scanning, and PG 18 backup/restore DR (`#214`, `#272`). | M4 — Live E2E Verification, Hetzner Cutover & Hygiene | `P0` |
| `#238` **`[EPIC-HYG]`** | Remove root PDF/TXT/BAT clutter and superseded `render.yaml` (`#273`), prune archive Git tags and publish `v0.1.0`/GHCR packages (`#274`), and enforce branch protection via `scripts/verify_github_governance.py` (`#275`). | M4 — Live E2E Verification, Hetzner Cutover & Hygiene | `P1` |

Legacy issue `#117` (`[S8 audit] Complete legacy action migration gates before route retirement`) remains open under M2 until legacy action routes in `src/routes/actions.py` pass their retirement gate.

## Product Feature Tracks (`Product 1`–`Product 6`)

Alongside the 8 technical Epics, `dev/FEATURES.md` organizes user-facing roadmap items into 6 product tracks:
- **Product 1 — Wedge Onboarding & Governed Execution**: `#186` (15-min checkup + 1 email wedge), `#204` (25-sector risk triage), `#187` (Gmail/M365 OAuth 2.0), `#188` (bounce/reply tracking), `#212` (`AMBIGUOUS_DELIVERY` triage), `#189` (9-order blocker workbench), `#205` (cascade diff explorer), `#206` (persistent stabilization/pivot track), `#181` (SSE/WebSocket push).
- **Product 2 — Venture Brain Depth, Copilot & Localized Advice**: `#190` (44 component evaluators), `#207` (2,454 knowledge-index activation), `#191` (4-tier hybrid AI router), `#192` (Venture Copilot), `#193` (golden-case AI safety regression), `#194` (commission-free NL/EU mentor directory), `#209` (regulated-domain specialist sign-off).
- **Product 3 — Institutional Cohorts & Billing**: `#195`–`#198`, `#210`, `#215` (cohort admin, shared `2.5x` budgets, VAT invoices, deferred-liability accounting, GDPR Art. 22 safeguards).
- **Product 4 — Dutch Launch, Trust Center & Multi-Venture**: `#199`–`#203`, `#211`, `#225` (full NL/EN localization, Trust Center, GDPR console, multi-venture switcher, longitudinal outcomes).
- **Product 5 — Venture Finance, Discovery & Datarooms**: `#216`–`#217`, `#220`–`#221` (36-month scenario planner, Mom-Test interview recorder, watermarked investor/subsidy datarooms, competitor radar).
- **Product 6 — Dutch Statutory Readiness & Expansion**: `#208` (KvK/Belastingdienst/RVO WBSO/MIT), `#218` (persisted co-founder agreements), `#219` (weekly accountability ritual), `#222` (playbook library), `#224` (capability-gated EU expansion).

## Explicit Non-Goals & Direction Boundaries

Per `PROJECT_DIRECTION.md` and `docs/MASTER_PLAN.md`:
- **No Post-Launch Daily Bookkeeping/ERP**: `001` hands off cleanly at validated launch-readiness (`#229`, `[FEAT-VOS-03]`) and will not absorb ongoing operational bookkeeping or invoicing (`019-FAB`).
- **No Subscriptions or Referral Commissions**: Revenue stays strictly at `2.5x` metered AI compute via non-expiring Stripe prepaid wallets; advisor/mentor referrals remain 100% commission-free.
- **No Automated Governance Shortcuts**: AI may never clear deterministic blockers, send unapproved external messages, auto-charge wallets, or make GDPR Art. 22 decisions.
