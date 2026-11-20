# Feature checklist · 001-Changepreneurship

Record new features and update delivery status here. Add implementation and acceptance evidence when closing work. Record test runs in [TEST-RESULTS.md](TEST-RESULTS.md).

Baseline reviewed 2026-11-20: [main at ed0702dfa60f](https://github.com/Noodzakelijk-Online/001-Changepreneurship/tree/ed0702dfa60ff49a027cffa22b759d1ec493be45).

- **Code present** means a matching implementation path exists in the baseline. End-to-end operation requires test or acceptance evidence.
- **Reported implemented** means an existing project document reports delivery. Follow its source for scope and verification.
- **Open**, **Proposed** and **Review** identify documented gaps, design intent and delivery that still needs confirmation.

## Product capabilities


### Implementation and repository evidence

- [x] **Code present** · Founder assessment and guided progress · [assessment.py](../changepreneurship-backend/src/routes/assessment.py)
- [x] **Code present** · Equity, runway and operating toolkit · [StartupToolkitPage.jsx](../changepreneurship-enhanced/src/pages/StartupToolkitPage.jsx)
- [x] **Code present** · Stripe metering and billing routes · [billing.py](../changepreneurship-backend/src/routes/billing.py)

### Keep the bigger picture in view

- [ ] **Review** · Keep the bigger picture in view · Founders should be able to focus on building a coherent venture—not on learning · [README.md](../README.md)

### A guided journey from idea to evidence

- [ ] **Review** · A guided journey from idea to evidence · The seven-part journey gives founders a route through the work. It is designed · [README.md](../README.md)

### Founder Startup Blueprint, Toolkit & Multi-Audience Export Suite

- [ ] **Review** · Founder Startup Blueprint, Toolkit & Multi-Audience Export Suite · Beyond the 7-phase assessment and Venture Brain (`44 persisted venture components`), Changepreneurship includes a complete operational suite for founders ready to incorporate and launch: · [README.md](../README.md)
- [ ] **Review** · Multi-Audience Startup Blueprint Export (`/startup-blueprint`, `/api/v1/export/*`) · [README.md](../README.md)
- [ ] **Review** · Generates tailored, evidence-backed blueprints for 6 distinct stakeholders: · [README.md](../README.md)
- [ ] **Review** · `founder` (30/60/90-day execution roadmap & risk register) · [README.md](../README.md)
- [ ] **Review** · `investor` (problem/solution thesis, traction, unit economics & funding ask) · [README.md](../README.md)
- [ ] **Review** · `bank_lender` (cashflow stability, collateral, debt-service coverage & KvK profile) · [README.md](../README.md)
- [ ] **Review** · `subsidy_innovatie` (WBSO, MIT, Horizon Europe R&D novelty & economic impact) · [README.md](../README.md)
- [ ] **Review** · `cofounder_talent` (mission, product architecture, role ownership & equity/vesting structure) · [README.md](../README.md)
- [ ] **Review** · `customer_pilot` (value proposition, ROI business case & pilot rollout SLA) · [README.md](../README.md)
- [ ] **Review** · Evaluates Startup Launch Readiness (`0–100`) across 8 pillars with stage classification (`IDEA_STAGE`, `VALIDATION_STAGE`, `INCORPORATION_READY`, `INVESTOR_READY`). · [README.md](../README.md)
- [ ] **Review** · Founder Startup Toolkit (`/startup-toolkit`, `/api/v1/venture/*`, `/api/v1/vos/*`) · [README.md](../README.md)
- [ ] **Review** · Legal Entity & KvK Formation Engine: Compares Dutch corporate vehicles (*Eenmanszaak*, *BV*, *VOF*, *Stichting*) based on founder count, projected annual profit (including the ~€80k–€90k BV tax crossover threshold), liability risk, and external equity plans, paired with an interactive 7-step KvK & tax registration checklist. · [README.md](../README.md)
- [ ] **Review** · Co-Founder Equity Split & 48-Month Vesting Simulator: Contribution-weighted equity calculator (hours/week, cash invested, IP creation, idea origination, commercial network) with a 4-year reverse vesting schedule and 12-month cliff. · [README.md](../README.md)
- [ ] **Review** · Cash Runway, Burn Rate & Unit Economics Simulator: Computes net monthly burn, cash runway months, `LTV:CAC` ratio, CAC payback period, 24-month cashflow projections, 3-scenario sensitivity matrix (Baseline, Stress, Hypergrowth), and growth strategy evaluation. · [README.md](../README.md)
- [ ] **Review** · VOS Contacts & Launch Tasks: Owner-scoped relationship tracking (early customers, mentors, investors, partners), outreach logging, and prioritized 30/60/90-day execution tasks. · [README.md](../README.md)
- [ ] **Review** · Autonomous VA Quality, Speed, Resource & Security Engine (`/va-dashboard`, `/api/v1/system/diagnostics/*`) · [README.md](../README.md)
- [ ] **Review** · Built-in Self-Check, Self-Heal & Self-Improve diagnostics across the 4-pillar engineering catalog: · [README.md](../README.md)
- [ ] **Review** · Pillar 2 — Speed & Responsiveness: `pprof`, `fgprof`, `benchstat`, `Go PGO`, `OpenTelemetry`, `Jaeger`, `k6`, `Playwright`, `Lighthouse CI`, `web-vitals`, `source-map-explorer`, `pg_stat_statements`, `auto_explain`, `pgBadger`, `HypoPG`, `pgbench`. · [README.md](../README.md)
- [ ] **Review** · Pillar 4 — Safety, Security & Privacy: `gosec`, `Semgrep`, `bandit`, `gitleaks`, `trufflehog`, `govulncheck`, `OSV-Scanner`, `npm audit`, `pip-audit`, `Trivy`, `syft`, `Dockle`, `OWASP ZAP`, `Nuclei`, `promptfoo`, `garak`, `PyRIT`, `go-licenses`, `license-checker`. · [README.md](../README.md)
- [ ] **Review** · 4-Tier Hybrid AI Routing Architecture: · [README.md](../README.md)
- [ ] **Review** · *Tier 0 (Sub-15ms embeddings/classification)*: `ONNX Runtime` / `Windows ML` (`all-MiniLM-L6-v2`). · [README.md](../README.md)
- [ ] **Review** · *Tier 1 (Local privacy & zero-marginal-cost drafts)*: `Ollama for Windows` / `llama.cpp` (`Qwen2.5-Coder-7B` / `Llama-3.2-3B`). · [README.md](../README.md)
- [ ] **Review** · *Tier 2 (Dynamic complexity router)*: `RouteLLM` / `LiteLLM` threshold routing (`score < 0.65` local vs cloud). · [README.md](../README.md)
- [ ] **Review** · *Tier 3 (Frontier cloud synthesis)*: `OpenRouter` / `Groq` / `Anthropic` / `OpenAI` with strict consent, rate-limit, and prepaid credit guards. · [README.md](../README.md)

### The Venture Brain, kept in the background

- [ ] **Review** · The Venture Brain, kept in the background · The Brain connects 44 persisted venture components with relevant context, · [README.md](../README.md)

### Run locally with Docker Compose

- [ ] **Review** · Data, billing, and release boundaries · uses the established session-storage flow. · [README.md](../README.md)
- [ ] **Review** · Assessment and venture state are persistent and owner-scoped. Authentication · [README.md](../README.md)
- [ ] **Review** · Optional AI insights require current consent, configured provider pricing, · [README.md](../README.md)
- [ ] **Review** · The platform's usage tariff is attributable provider cost × 2.5. It is not a · [README.md](../README.md)
- [ ] **Review** · A queued external action remains pending until delivery is evidenced. Live · [README.md](../README.md)
- [ ] **Review** · Run `python migrate_upgrade.py` for the supported migration bootstrap. Do not · [README.md](../README.md)

### REQUIREMENTS_TRACEABILITY.md

- [ ] **Review** · Branch · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · PR state · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Latest pre-closeout pushed baseline · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Current tracked candidate · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Current verification · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Exact-candidate gates · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Runtime artifacts · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Register, authenticate, and restore the correct founder session · auth, cookie, CSRF, route-map, and browser tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Complete onboarding without treating outage/uncertainty as safe · taxonomy parity, first snapshot, first-run, localization, browser tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Save/resume owner-scoped assessment work and complete only exact required answers · assessment, collection, stale-save, response-completion, E2E tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Keep recommendation behavior truthful · provider/config/context/failure/rate-limit/credit/browser tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Code present** · Sanitize provider-authored insight output · `playwright/tests/insight-sanitizer.spec.js` · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md) · [insight-sanitizer.spec.js](../playwright/tests/insight-sanitizer.spec.js)
- [x] **Code present** · Keep every critical founder browser suite in the CI selection and fail on unexpected prerequisites · static selection contracts and Playwright runtime · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md) · [package.json](../playwright/package.json)
- [ ] **Review** · Keep evidence/confidence/progression provenance-based · evidence, provenance, PostgreSQL concurrency, source-of-truth browser tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Authenticate every non-public API method and inventory route use · route-map probes, usage-audit and executable-manifest tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Keep dashboard failure/retry/stale/export states truthful · loader, stale-request, partial/full failure, export, browser tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Keep actions reviewed, queue-only, owner/workspace scoped, idempotent, recoverable, atomic, and stoppable · authorization, worker, recovery, review, callback, E2E tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Deliver durable notifications/reminders with independent worker health · notification/reminder/health/Compose/operator-readiness tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Export/delete founder data and enforce consent, retention, and recovery · privacy, legal-hold, support, deletion-race, frontend/browser tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Keep uploads bounded and fail closed · resume/file-safety/scanner tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Preserve optional prepaid billing without forced subscription · credit, billing, route, frontend/browser tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Create durable hosted Checkout before provider contact · Stripe checkout tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Preserve liability after already-spent reversal · credit/Stripe tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Support erased owners safely · privacy/Stripe tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Gate legacy purchase identity before service startup · identity-backfill, deployment, release tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Migrate the billing schema safely · unit and PostgreSQL migration tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Reject ambiguous PostgreSQL test routing · URL guard and CI static tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Diagnose production readiness without exposing secrets · config/readiness/doctor/evidence tests and final operator record · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Recover a disposable PostgreSQL copy truthfully · `tests/test_backup_restore_runbook.py` · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Review** · Prove a retained backup · real artifact evidence only · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Code present** · Build and test the documented stack · backend/frontend/PostgreSQL/browser/dependency/compliance/operator gates · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md) · [run-e2e.ps1](../run-e2e.ps1)
- [x] **Code present** · Version and release one coherent candidate · release metadata/release guard tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md) · [VERSION](../VERSION)
- [ ] **Review** · Keep external proof truthful · external-evidence tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [x] **Reported implemented** · Complete the PDF response contract · link/marker/staleness scans · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)

## Acceptance and open work

- [ ] **Open** · Release/workflow/tooling · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Open** · Reconcile payment/refund/dispute exactly once · Stripe, reconciliation, credit, privacy, operator, PostgreSQL tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
- [ ] **Open** · Prevent incomplete required CI from appearing green · workflow parse and governance tests · [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)

## Source documents

The original documents retain design rationale and prior evidence. Track future status changes in this checklist.

- [README.md](../README.md)
- [assessment.py](../changepreneurship-backend/src/routes/assessment.py)
- [billing.py](../changepreneurship-backend/src/routes/billing.py)
- [StartupToolkitPage.jsx](../changepreneurship-enhanced/src/pages/StartupToolkitPage.jsx)
- [REQUIREMENTS_TRACEABILITY.md](../docs/REQUIREMENTS_TRACEABILITY.md)
