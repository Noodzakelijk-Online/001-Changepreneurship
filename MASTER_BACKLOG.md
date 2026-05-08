# CHANGEPRENEURSHIP - MASTER BACKLOG AND CEO ALIGNMENT
Last updated: 2026-05-08 (CEO Full Doc vs Codebase audit complete)
Branch audited: eco-system-wiring
Purpose: Current source of truth for actual codebase vs `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`.

This file intentionally supersedes older backlog notes. The previous backlog was useful, but several items are now stale: onboarding starting-point routing exists, Phase 4-7 lazy deliverable generation exists, runway endpoints exist, and the post-journey panel is no longer just a static card. The biggest current problem is not "nothing exists"; it is that backend capability and frontend wiring are inconsistent.

Status legend:
- LIVE = implemented and reachable in the current app flow.
- PARTIAL = implemented but incomplete, fragile, mocked, or inconsistently wired.
- DEAD = code exists but is not used by the live app.
- MISSING = not implemented.
- BROKEN = intended to be live but currently points at wrong routes, wrong API paths, or stale state.

---

## 1. Executive Summary

### 1.1 Actual Product State

The codebase is a real 7-phase venture assessment platform with a substantial backend:

- Flask backend with auth, assessment persistence, phase-specific routes, progress APIs, venture profile, action state machine, routing engine, evidence models, AI summary/insights, consent, connections, benchmarks, and post-journey endpoints.
- React/Vite frontend with landing, login, dashboard, 7 assessment phases, venture profile, action center, AI insights, strategy engine, connected accounts, consent, onboarding, and account settings.
- Docker Compose stack with PostgreSQL, Redis, backend, frontend, Caddy, and Playwright service.
- Playwright smoke and visual tests exist.

The app still feels broken because the frontend is not consistently wired to the backend:

- Some frontend calls omit `/v1`, so valid backend endpoints are called at invalid paths.
- Some internal links use old paths such as `/actions`, `/routing`, `/assessment/entrepreneur-discovery`.
- Some pages are redirect stubs rather than actual product pages.
- Assessment state is split between local `AssessmentContext`, `/api/assessment/*`, `/api/v1/progress/*`, and phase-specific deliverables.
- Phase gating is partly frontend-local and partly backend-derived, causing false locks.

### 1.2 CEO Alignment Snapshot

| Area | CEO Requirement | Current Status | Alignment |
|---|---|---|---|
| 7-phase journey | Guide users through Phase 1-7 | LIVE | High |
| Founder readiness and blockers | Diagnose readiness, financial/time/personal risks | PARTIAL | Medium |
| Dynamic starting point | User should not always start at Phase 1 | PARTIAL | Medium |
| Adaptive path | Route, questions, language, pacing adapt to user type | PARTIAL | Low-Medium |
| Real-world validation | Must enforce customer/beneficiary/expert evidence | PARTIAL/BROKEN | Low |
| Phase deliverables | Each phase produces concrete outputs | PARTIAL | Medium |
| Venture cockpit/dashboard | First screen after login answers what to do now | PARTIAL | Medium |
| Action loop | Propose, approve, execute, record outcome | PARTIAL/LIVE | Medium-High |
| External integrations | Connected accounts and MicroMentor are real | PARTIAL/MOCK | Low |
| AI trust layer | Confidence, evidence, cost, audit, limits visible | PARTIAL | Low-Medium |
| Post-journey operating modes | Operations/funding/accountability/new venture modes | PARTIAL | Medium |
| Subscription/commercial model | Plans, gating, billing/credits | MISSING | None |
| QA discipline | Every delivered slice has E2E and visual proof | PARTIAL | Low-Medium |

Overall: about 55-60% aligned as a technical skeleton, about 35-45% aligned as the CEO's full product vision.

---

## 2. Current Codebase Reality Map

### 2.1 Backend Routes

| Capability | Route(s) | Status | Notes |
|---|---|---|---|
| Auth | `/api/auth/register`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/verify`, `/api/auth/profile` | LIVE | Session-token auth exists. Smoke tests currently depend on seeded users being valid. |
| Account settings | `/api/v1/users/me`, `/api/v1/auth/change-password` | LIVE | Frontend page exists. |
| Assessment pipeline | `/api/assessment/phases`, `/api/assessment/start/<phase_id>`, `/api/assessment/<id>/response`, `/api/assessment/<id>/progress`, `/api/assessment/<id>/responses` | LIVE | This is the main UI pipeline. |
| Old phase submit pipeline | `/api/v1/phase1/submit` through `/api/v1/phase7/submit` | LIVE/PARTIAL | Exists but not the primary UI path for all phases. |
| Phase 3 evidence | `/api/v1/phase3/evidence`, `/api/v1/phase3/report` | LIVE | Backend exists. Frontend currently calls some of these without `/v1`. |
| Phase 4 deliverable | `/api/v1/phase4/blueprint` | PARTIAL | Lazy auto-generates from assessment responses if possible. Frontend Phase 4 gate calls wrong Phase 3 API path. |
| Phase 5 deliverable | `/api/v1/phase5/result` | PARTIAL | Lazy auto-generates from assessment responses if possible. Needs E2E verification. |
| Phase 6 deliverable | `/api/v1/phase6/environment` | PARTIAL | Lazy auto-generates from assessment responses if possible. Needs E2E verification. |
| Phase 7 deliverable | `/api/v1/phase7/report` | PARTIAL | Lazy auto-generates from assessment responses if possible. Needs E2E verification. |
| Progress/gates | `/api/v1/progress/phases`, `/api/v1/progress/current-phase`, `/api/v1/progress/next-action`, `/api/v1/progress/blockers` | LIVE | Should become the single frontend source of truth for gate status. |
| Routing engine | `/api/v1/routing/evaluate`, `/api/v1/routing/reentry`, `/api/v1/routing/change-impact`, `/api/v1/routing/contradictions` | LIVE/PARTIAL | Called in some UI places, not consistently used as gating authority. |
| Action center | `/api/v1/actions/pending`, `/history`, `/propose`, `/<id>/approve`, `/<id>/reject`, `/<id>/outcome`, `/mentors`, `/outreach/draft` | LIVE/PARTIAL | State machine exists. Mentor search is generated/mock, not real MicroMentor. |
| Venture profile | `/api/v1/ventures/active`, `/api/v1/ventures/profile` | LIVE/PARTIAL | Cross-phase data exists. Depends on lazy deliverable generation quality. |
| New venture/check-in | `/api/v1/ventures/new`, `/api/v1/ventures/checkin` | PARTIAL | Backend exists and PostJourneyPanel calls it. Needs E2E coverage. |
| Financial runway | `/api/v1/user/runway` GET/PATCH | PARTIAL | Backend exists. Frontend currently calls `/api/user/runway`, missing `/v1`. |
| Connections/consent | `/api/v1/connections`, `/api/v1/consent/*` | PARTIAL | Model and APIs exist. OAuth is not real end-to-end. |
| Benchmarking | `/api/v1/benchmark/outcome`, `/api/v1/benchmark/insight` | PARTIAL | Backend exists; limited frontend surface in dashboard intelligence panel. |
| Subscription/billing | none | MISSING | No plan model, no billing, no gating, no credit ledger. |

### 2.2 Frontend Routes

| Route | Component | Status | Notes |
|---|---|---|---|
| `/` | `LandingPage` | LIVE/PARTIAL | Public marketing/entry exists. Needs stronger CEO promise/warning and conversion path. |
| `/login` | `LoginPage` | LIVE/PARTIAL | Tests have previously shown seeded-user failures. |
| `/dashboard` | `UnifiedDashboard` | PARTIAL | Stronger than old backlog. Includes pending actions, platform intelligence, runway widget, post-journey panel. Some API paths are wrong. |
| `/assessment` | `AssessmentPage` picker | LIVE/PARTIAL | Shows all phases; dynamic path still shallow. |
| `/assessment/:slug` | 7 phase components | PARTIAL | Main journey exists. Phase 4 gate currently false-locks due wrong API path. |
| `/venture-profile` | `VentureProfilePage` | PARTIAL | Useful view. Contains stale path `/assessment/entrepreneur-discovery`. |
| `/strategy-engine` | `StrategyEnginePage` | PARTIAL | Real page, but narrow and Phase 3-centric. |
| `/action-center` | `ActionCenterPage` | LIVE/PARTIAL | Actual route. Many other components still link to `/actions`, which is not routed. |
| `/ai-insights` | `AIInsightsPage` | LIVE/PARTIAL | Shows AI report and some confidence. Needs consistent evidence/freshness/cost labels. |
| `/connected-accounts` | `ConnectedAccountsPage` | PARTIAL | API lists connections. OAuth workflows are incomplete. |
| `/account-settings` | `AccountSettingsPage` | LIVE/PARTIAL | Actual route. Old sidebar variant points to `/settings/account`. |
| `/consent-settings` | `ConsentSettingsPage` | LIVE/PARTIAL | Consent toggles exist. Needs end-to-end data deletion/account controls later. |
| `/value-zone` | `ValueZonePage` | BROKEN/STUB | Redirects to `/venture-profile`, not a real feature page. |
| `/mind-mapping` | `MindMappingPage` | BROKEN/STUB | Redirects to `/assessment/idea-discovery`, not a real feature page. |
| `/subscription` | none | MISSING | Needed for CEO commercial model. |

### 2.3 Live vs Dead Frontend Navigation

`SideNav.jsx` is the active sidebar used by `App.jsx`. It mostly points to correct app routes.

`AppSidebar.jsx` still exists but is not currently used by `App.jsx`; it contains stale paths:

- `/actions` instead of `/action-center`
- `/routing` instead of `/strategy-engine`
- `/profile/connections` instead of `/connected-accounts`
- `/settings/account` instead of `/account-settings`

Other live components also contain stale links:

- `PostJourneyPanel.jsx` links many actions to `/actions`.
- `PendingActionsWidget.jsx` links to `/actions`.
- `Phase1Form.jsx` links to `/actions`.
- `GlobalPlatformAlerts.jsx` links to `/actions`.
- `VentureProfilePage.jsx`, `StaleDataBanner.jsx`, and `PlatformIntelligencePanel.jsx` link to `/assessment/entrepreneur-discovery`, but the real slug is `/assessment/self-discovery-assessment`.

### 2.4 API Path Contract Problems

Current `apiService.request('/v1/...')` becomes `/api/v1/...`, which is correct.

Current shorthand calls such as `apiService.get('/phase3/report')` become `/api/phase3/report`, which is wrong for v1 backend endpoints.

Known broken calls:

| Frontend call | Actual backend route | Impact |
|---|---|---|
| `apiService.get('/phase3/report')` in `BusinessPillarsPlanning.jsx` | `/api/v1/phase3/report` | Phase 4 false-locks after Phase 3 completion. |
| `apiService.get('/phase3/evidence')` in `MarketResearchTools.jsx` | `/api/v1/phase3/evidence` | Evidence meter can silently show empty/no data. |
| `apiService.get('/user/runway')` in `UnifiedDashboard.jsx` | `/api/v1/user/runway` | Financial runway widget does not load real data. |
| `apiService.patch('/user/runway')` in `UnifiedDashboard.jsx` | `/api/v1/user/runway` | Runway update form cannot persist. |

This is P0 because it makes implemented backend features look nonexistent.

---

## 3. CEO Document vs Actual Codebase

### 3.1 CEO: "Not a generic chatbot; a guided venture-building system"

Current:
- Backend has phase engines, routing, action loop, venture profile, blockers, reentry, contradiction detection.
- Frontend still often behaves like static assessment pages.

Gap:
- Routing decisions are shown after completion but do not consistently control navigation, phase locks, next actions, or stabilization flows.
- The user experience does not yet feel like one coherent venture cockpit.

### 3.2 CEO: "Different users need different routes"

Current:
- Onboarding asks starting point.
- `AssessmentContext` has adaptive profile detection and question processing helpers.
- Phase components pass questions through adaptive logic in several places.

Gap:
- User type is not stored as durable backend state.
- Adaptation is only 5 broad profiles, not the richer CEO user-type matrix.
- Starting point is not consistently reflected in backend progress/gates.
- Fast-track, stabilization, previous-failure, paying-customer, deep-tech, social-mission paths are not complete product flows.

### 3.3 CEO: "Real-world validation is non-negotiable"

Current:
- Backend supports evidence items and evidence strength hierarchy.
- Phase 3 service scores evidence and distinguishes direct/behavioral signals.
- Frontend has an EvidenceMeter concept.

Gap:
- Frontend calls wrong evidence/report paths in some places.
- Phase 4 access is checked by "does a report exist", not a rigorous minimum direct/behavioral evidence threshold.
- Users can still complete forms without real interviews or external evidence.
- Evidence is not visible as a first-class object across dashboard, venture profile, and strategy engine.

### 3.4 CEO: "Every phase must produce a deliverable"

Current:
- Phase 3-7 GET endpoints can lazily generate deliverables.
- Venture profile shows phase deliverable cards.

Gap:
- Lazy generation quality depends on response mapping and is not covered by E2E tests.
- Deliverables are not yet approval/versioning-first.
- AI-generated outputs are not consistently marked as draft, confidence-rated, or evidence-backed.

### 3.5 CEO: "Dashboard should be a Venture Cockpit"

Current:
- `UnifiedDashboard` has meaningful widgets: pending actions, platform intelligence, progress, AI entry, runway, post-journey.

Gap:
- Some widgets call wrong API paths.
- Dashboard still mixes local analytics, backend progress, and static fallback logic.
- It does not yet consistently answer: what is blocked, what is allowed, what changed, what evidence is stale, what costs money, what needs approval.

### 3.6 CEO: "AI should be transparent, bounded, confidence-aware"

Current:
- Backend has audit logging, guardrails, AI confidence service, cost manager, consensus service.
- AI insights show some confidence.

Gap:
- Confidence labels are not universal.
- Cost/credit estimates are not visible before AI-heavy actions.
- AI outputs do not consistently show evidence basis, freshness, or whether they are safe to share externally.
- Professional-review boundary is not a strong UX pattern.

### 3.7 CEO: "External actions must be authorized, traceable, reversible where possible"

Current:
- UserAction state machine exists.
- Approval/reject/outcome UI exists.
- Connection and consent models exist.

Gap:
- External integrations are mostly not real.
- MicroMentor search generates/falls back to profiles, not a real connected MicroMentor account.
- No mature permission center for action scopes, revocation, logs, and costs.

### 3.10 CEO: "First experience must create immediate clarity and one concrete action"

Current:
- `OnboardingPage.jsx` exists with 4 steps, starting-point selection, and a `calcSnapshot()` algorithm.

Gap:
- No public landing page before signup. Users hit the app without understanding the platform promise or warning.
- Landing page must say: "This will challenge you, not flatter you" — not present anywhere.
- `calcSnapshot()` checks runway/time/evidence but misses: legal risks, burnout, health, debt pressure, family constraints, founder-idea mismatch.
- No text heuristics replaced with structured assessment for risk detection.

### 3.11 CEO: "Non-suitable users must be redirected, not served"

Current:
- No logic to identify or exclude: get-rich-quick seekers, passive validation seekers, people in immediate survival crisis, people building harmful ventures.

Gap:
- CEO Section 2.3 defines 15 explicit non-user categories with required platform responses (redirect, hard exclusion, pause).
- No early-exit paths with constructive redirect exist.
- No detection of: "user is only seeking agreement," "user refuses real-world action," "user is financially in survival mode."

### 3.12 CEO: "User graduation and post-journey modes are not optional"

Current:
- `PostJourneyPanel.jsx` shows operating modes after Phase 7.

Gap:
- No formal graduation criteria or graduation endpoint.
- CEO Section 2.4 defines 10 graduation criteria per venture type (for-profit, non-profit, side-hustle, deep-tech).
- No backend state for: Graduated, Paused, Archived, On Track, Pivoting.
- Post-journey modes (Operations, Growth, Funding, Optimization, Accountability, Monitoring, New Venture) are decorative panels, not functional workspaces.

### 3.13 CEO: "Measure what matters, not just what is easy"

Current:
- Some analytics routes exist (phase completion, milestones).

Gap:
- CEO's 5-year targets are completely unmeasured:
  - 100,000 weekly active users (meaningful action only, not just logins)
  - 65% Phase 1 completion rate
  - 50% Phase 2, 35% Phase 3, 25% Phase 4 completion
  - 80% hard-blocker compliance (blocked users don't proceed anyway)
  - 25% average readiness improvement at 90 days
  - €500K+ MRR
- No definition of "meaningful action" vs "logged in" in code.
- No readiness baseline at Phase 1 entry for later comparison.

### 3.14 CEO: "Deliverables must be exportable and shareable"

Current:
- Phase outputs exist in DB (reports, blueprints, concepts, test results).

Gap:
- No PDF generation for any deliverable.
- No export/download button anywhere in the app.
- No investor-ready materials export.
- CEO explicitly requires: Founder Readiness Profile, Market Validity Report, Business Pillars Blueprint, Concept Test Result, Venture Environment, Prototype Test Report — all as shareable documents.
- Users cannot share outputs with investors, mentors, banks, or partners.

### 3.8 CEO: "Post-completion is operating-system mode, not the end"

Current:
- PostJourneyPanel maps Phase 7 decisions to operating modes and calls check-in/new-venture endpoints.

Gap:
- Many post-journey action links point to `/actions`, a dead route.
- Modes are still a panel, not a full operating workspace with task boards, documents, monitoring, funding, accountability, and client/ops workflows.

### 3.9 CEO: "Commercial model matters"

Current:
- No subscription, billing, credits, wallet, paid action approval, usage ledger, or plan gating.

Gap:
- This blocks the CEO monetization vision entirely.

---

## 4. P0 Bugs and Product Blockers

### P0-1: Fix API v1 path contract

Problem:
Frontend shorthand calls hit `/api/...` while backend routes live under `/api/v1/...`.

Known files:
- `changepreneurship-enhanced/src/components/assessment/BusinessPillarsPlanning.jsx`
- `changepreneurship-enhanced/src/components/assessment/MarketResearchTools.jsx`
- `changepreneurship-enhanced/src/components/dashboard/UnifiedDashboard.jsx`

Acceptance:
- Phase 4 no longer false-locks after Phase 3.
- Evidence meter loads real evidence.
- Runway widget loads and PATCH persists.
- Playwright covers these calls via UI and/or route assertions.

QA:
- Unit/build: frontend build passes.
- E2E: login, complete/reach Phase 3, open Phase 4; no false "Phase 4 is Locked".
- API smoke: authenticated GET `/api/v1/phase3/report`, `/api/v1/phase3/evidence`, `/api/v1/user/runway`.

### P0-2: Fix stale internal links and route aliases

Problem:
Live components and dead/legacy nav variants reference routes that are not registered.

Wrong paths to eliminate or redirect:
- `/actions` -> `/action-center`
- `/routing` -> `/strategy-engine`
- `/profile/connections` -> `/connected-accounts`
- `/settings/account` -> `/account-settings`
- `/assessment/entrepreneur-discovery` -> `/assessment/self-discovery-assessment`

Acceptance:
- `rg` finds no live links to dead paths.
- App may keep legacy `<Route>` redirects for backward compatibility.
- Playwright clicks every sidebar/dashboard/post-journey/stale-alert link and asserts not redirected to `/`.

QA:
- E2E navigation test across all visible links.
- Visual screenshot after navigation to each primary page.

### P0-3: Single source of truth for phase gates

Problem:
Phase gate status is split between local `assessmentData`, `/api/assessment/phases`, `/api/v1/progress/phases`, and phase-specific report existence.

Acceptance:
- Frontend phase accessibility comes from `/api/v1/progress/phases` plus explicit backend gate checks.
- Phase 4 evidence gate checks real evidence threshold, not only report existence.
- Completing a phase updates backend and UI without refresh.

QA:
- E2E with fresh `test_user`: complete Phase 3 path and verify Phase 4 unlock/lock reason is accurate.
- E2E with `demo_full`: all phases accessible.

### P0-4: Stabilize test data and login smoke

Problem:
Existing Playwright artifacts show `demo_full` login can return Forbidden.
Current Docker Playwright run is blocked before real UI coverage: the browser runs from `http://frontend`, backend CSRF/origin protection rejects login with 403, while direct host API login to `http://127.0.0.1:5000/api/auth/login` succeeds for seeded users. This means credentials are not the first issue; E2E origin/config is.

Acceptance:
- Docker seed creates `test_user` and `demo_full`.
- Playwright login helper fails with clear backend error if seed missing.
- E2E config allows the Playwright origin used inside Docker, or Playwright runs against an allowed host origin.
- Smoke tests pass in Docker on `eco-system-wiring`.

QA:
- `docker compose ps`
- backend health
- seed command
- Playwright smoke
- Playwright visual

Last QA run, 2026-05-07:
- Docker stack was healthy: backend, frontend, postgres, redis.
- Host frontend checks could not run because `npm` is not available on the host PATH.
- Direct host auth API login succeeded for seeded users.
- Docker Playwright smoke failed: 14 failed tests, primarily because login is CSRF-blocked from Origin `http://frontend`; one protected-route test also clears `localStorage` before navigating to an origin.
- Docker Playwright visual failed: 5 failed tests, same auth/origin blocker.

Delivered after this audit, 2026-05-07:
- Docker backend now allows the Playwright origin `http://frontend`.
- Backend CORS allows `PATCH`, needed by endpoints such as `/api/v1/user/runway`.
- Backend supports `RATELIMIT_ENABLED=false` for E2E runs; `run-e2e.ps1` sets it so smoke/visual does not self-DOS on auth/API limits.
- Frontend wrong API paths fixed for Phase 3 report, Phase 3 evidence, and runway widget.
- Canonical frontend routes added or restored for `/action-center`, `/strategy-engine`, `/connected-accounts`, `/account-settings`, with legacy redirects for old paths.
- Live stale links updated from `/actions` and `/assessment/entrepreneur-discovery` to canonical routes.
- Phase slug aliases added for old links/tests: `self-discovery`, `entrepreneur-discovery`, and `business-pillars`.
- Sidebar logout now awaits backend logout before navigating, removing a real race.
- Playwright smoke helper now clears cookies/storage on a real origin and matches current landing CTA text.
- Visual snapshot directory is writable and first baselines were generated.
- Value Zone now checks the Phase 7 backend verdict before claiming a venture is inside the user's value zone. If Phase 7 returns `STOP`, `PIVOT`, or `PAUSE`, Value Zone shows a viability conflict instead of optimistic synthesis.
- Added a data-integrity Playwright test that compares `/api/v1/phase7/report`, Dashboard recommended mode, and Value Zone messaging.

Verified after fixes:
- Docker build passed through `docker compose ... up -d --build`.
- Docker Playwright smoke passed: 14/14.
- Docker Playwright visual passed after baseline generation: 5/5.
- Full Docker Playwright suite passed: 19/19.
- After Value Zone data-integrity fix, Docker Playwright smoke passed: 15/15.
- After Value Zone data-integrity fix, full Docker Playwright suite passed: 20/20.

### P0-5: Landing Page (CEO Section 3.1 — zero implementation)

Problem:
There is no public landing page explaining the platform mission, target user, promise, and warning before a user creates an account. The CEO document dedicates the entire Section 3.1 to the required first experience. Currently, the app has no homepage that filters users, sets expectations, or creates trust before onboarding.

Required:
- Plain-language platform promise: "Guided system to turn an idea into a serious venture."
- Explicit warning before signup: "This platform will not always tell you to move forward."
- Clear CTA: "Start your venture readiness check" (not a generic "Get Started").
- 5 questions answered on landing: What is this? Who is it for? What happens first? What will it cost? Is it right for me?
- At a minimum: static page at `/` that is not the current onboarding/login flow.

Acceptance:
- Landing page exists at `/` with mission, promise, warning, and CTA.
- Playwright E2E covers: landing → signup → onboarding → snapshot.
- Page uses dark design consistent with app.

QA:
- E2E: visit `/` as anonymous user, see landing, click CTA, reach signup.
- Visual screenshot of landing page.

### P0-6: Deliverable Export (CEO Section 2.4, 3.8 — zero implementation)

Problem:
All phase deliverables exist in the database but cannot be exported, downloaded, printed, or shared. Users cannot take their outputs to investors, mentors, banks, or advisors. This contradicts the CEO's explicit requirement for investor-ready materials and shareable venture documents.

Required:
- PDF export for at minimum: Founder Readiness Profile (Phase 1), Market Validity Report (Phase 3), Business Pillars Blueprint (Phase 4), Concept Test Result (Phase 5), Prototype Test Report (Phase 7).
- Export button visible on each deliverable page/card.
- PDF should include: confidence level, evidence basis, generation date, draft/approved status.
- Backend: POST `/api/v1/export/<deliverable_type>/<id>` → returns PDF stream.

Acceptance:
- User can download any completed phase deliverable as PDF.
- PDF includes confidence label and evidence count.
- Playwright E2E covers: load deliverable → click export → receive PDF response (status 200, content-type PDF).

QA:
- API smoke: authenticated POST to export endpoint.
- E2E: navigate to Venture Profile, click export on Phase 3 report.

---

## 5. Sprint Backlog

Redosled prati tačan put od input-output app do ekosistema.
Svaki sprint je preduslov za sledeći. Ne preskakati, ne menjati redosled bez jasnog razloga.

---
### LAYER 0 — DONE
---

### Sprint 1 — Frontend Wiring Rescue ✅ COMPLETE
Goal: Make existing backend functionality visible and reachable.

1. DONE — Fix v1 API path bugs (Phase 3 evidence/report, runway widget).
2. DONE — Route aliases for legacy paths; canonical routes in all live components.
3. DONE — `playwright/tests/nav-contract.spec.js`: 4 tests, 11 sidebar links, 4 aliases, 7 post-journey links. All 32 tests green.
4. DONE — Phase 4 false-lock fixed via correct Phase 3 API path.
5. DONE — Playwright smoke updated for Phase 3 → Phase 4 regression.

Verified: 32/32 Playwright tests pass on `eco-system-wiring`.

---
### LAYER 1 — ECOSYSTEM FOUNDATION
*Redosled je tačan i ne sme se menjati. Svaki sprint je preduslov za sledeći.*
---

### Sprint E1 — DB Schema for Ecosystem
**Preduslov za sve ostalo. Bez ovih kolona ništa od ekosistema ne može da postoji.**

Šta nedostaje u svakom deliverable modelu:
- Nema `deliverable_status` → ne možemo pratiti DRAFT/APPROVED/STALE/INVALIDATED
- Nema `confidence_score` na generisanim outputima → ne možemo pokazati AI trust level
- Nema `evidence_count_at_generation` → ne možemo detektovati da li se evidence promenio od poslednje generacije
- Nema `collected_at` / `expires_after_days` na EvidenceItem → ne možemo detektovati zastarele dokaze
- Nema `user_type` na User → adaptive routing ne preživljava sesije
- Nema `outcome_data` na UserAction → završene akcije ne mogu da updateuju venture state

**Alembic migracije:**

1. `EvidenceItem`: dodati `collected_at DATE`, `expires_after_days INT DEFAULT 180`, `stale_at DATETIME NULL`, `stale_reason VARCHAR(200) NULL`.
2. Svih 7 deliverable tabela: dodati `deliverable_status VARCHAR(20) DEFAULT 'DRAFT'` (DRAFT | APPROVED | STALE | INVALIDATED), `confidence_score INT NULL`, `evidence_count_at_generation INT NULL`, `invalidated_at DATETIME NULL`, `invalidated_reason VARCHAR(500) NULL`.
   - Tabele: `founder_readiness_profile`, `venture_record`, `market_validity_report`, `business_pillars_blueprint`, `concept_test_result`, `venture_environment`, `prototype_test_result`.
3. `UserAction`: dodati `outcome_data JSON NULL`, `outcome_summary TEXT NULL`, `venture_state_impact VARCHAR(100) NULL`.
4. `User`: dodati `user_type VARCHAR(50) NULL`, `user_type_detected_at DATETIME NULL`, `user_type_confirmed BOOL DEFAULT FALSE`.
5. Nova tabela `VentureStateSnapshot`: `id, user_id, venture_id, snapshot_data JSON, blockers JSON, stale_items JSON, invalidated_items JSON, next_action JSON, computed_at DATETIME`. Jedan red po useru, upsert na svakom state recompute.
6. Nova tabela `PhaseInvalidationLog`: `id, user_id, venture_id, source_phase INT, target_phase INT, reason TEXT, invalidated_at DATETIME`. Nepromenjivi audit trail za cross-phase invalidacije.
7. Nova tabela `EvidenceLedgerEntry`: `id, user_id, venture_id, phase INT, evidence_type VARCHAR(50), strength VARCHAR(20), description TEXT, source_url TEXT, collected_at DATE, externally_validated BOOL DEFAULT FALSE, validated_by VARCHAR(200) NULL, changes_decision BOOL NULL, decision_impact_note TEXT NULL, stale_at DATETIME NULL`.

Definition of done:
- Sve Alembic migracije rade na čistom DB i na postojećem seeded DB.
- `demo_full` user ima sve nove kolone popunjene (backfill script).
- Svih 32 Playwright testova i dalje prolaze.
- Backend se buildi bez grešaka.

---

### Sprint E2 — Venture State Engine (Jedna Istina)

**CEO zahtev**: Sve u frontu mora da pita jedan backend autoritet. Nema lokalnog nagađanja.

Problem koji rešavamo: Trenutno postoji 6+ različitih izvora istine za stanje venture-a — `assessmentData`, `/api/assessment/phases`, `/api/v1/progress/phases`, phase-specific reports, lokalni React context, dashboard service. To pravi bugove kao "Phase 3 je 100% ali Phase 4 kaže nije".

**Core: `GET /api/v1/venture/state`**

Mora da vrati:
```json
{
  "current_phase": 4,
  "venture_mode": "CONTINUE",
  "completed_phases": [1, 2, 3],
  "blockers": [
    { "type": "HARD_BLOCK", "dimension": "financial_readiness", "message": "...", "unlock_condition": "..." }
  ],
  "missing_evidence": [
    { "phase": 3, "required": "DIRECT", "current_best": "DESK_RESEARCH", "message": "Potreban direktan kontakt sa kupcem" }
  ],
  "next_required_action": {
    "type": "ADD_DIRECT_EVIDENCE",
    "phase": 3,
    "message": "Dodajte intervju sa kupcem pre otključavanja Phase 4.",
    "url": "/assessment/market-research"
  },
  "phase_gates": {
    "4": { "locked": true, "reason": "Nedovoljno direktnih dokaza", "unlock_conditions": ["min 1 DIRECT evidence"] }
  },
  "deliverables": {
    "phase_3": { "status": "DRAFT", "confidence_score": 65 }
  },
  "venture_modes": {
    "available": ["CONTINUE", "PAUSE"],
    "current": "CONTINUE",
    "recommended": "CONTINUE"
  }
}
```

**Implementacija:**
1. `VentureStateService` (`src/services/venture_state_service.py`): upituje sve tabele, asembluje kompletni snapshot, upisuje u `VentureStateSnapshot` tabelu.
2. `GET /api/v1/venture/state` ruta.
3. `POST /api/v1/venture/state/refresh` ruta: force-recompute (poziva se posle svakog phase submita i evidence dodavanja).
4. Wire sve postojeće phase submit rute da pozivaju `venture_state_service.refresh(user_id)` posle svog rada.
5. Wire sve evidence POST rute da pozivaju `venture_state_service.refresh(user_id)` posle dodavanja.

Definition of done:
- `GET /api/v1/venture/state` vraća tačne podatke za `demo_full` usera.
- State tačno pokazuje koja faza je zaključana, koje deliverables su stale, koji je sledeći korak.
- Playwright: novi `@state` smoke test koji poziva endpoint i validira shape response-a.
- Svih 32 postojećih testova prolaze.

---

### Sprint E3 — Evidence Ledger

**Bez Evidence Ledger-a platforma je i dalje "korisnik nešto kaže, app mu nešto odgovori".**

CEO zahtev: Sistem mora da zna koji dokaz postoji, koliko je jak, koliko je svež, da li je validiran spolja, da li menja odluku, i šta još fali.

**Tipovi evidence (mora da postoje svi):**
customer_interview | market_signal | competitor_proof | survey | prototype_test | revenue_signal | mentor_feedback | document_upload | external_integration | letter_of_intent | pilot_result | repeat_purchase | referral

**Backend:**
1. `EvidenceLedger` API:
   - `POST /api/v1/evidence` — dodaj evidence item (type, strength, description, source, collected_at, externally_validated).
   - `GET /api/v1/evidence` — lista svih evidence za venture (filterable po phase, strength, type, freshness).
   - `POST /api/v1/evidence/<id>/validate` — označi kao eksterno validiran (mentor, partner, ekspert).
   - `GET /api/v1/evidence/gaps` — šta fali: koje faze nemaju minimum jakih dokaza.
2. `EvidenceAnalysisService`:
   - `get_strength_distribution(user_id)` → koliko BELIEF, OPINION, DIRECT, BEHAVIORAL itd.
   - `get_missing_per_phase(user_id)` → šta još fali za svaku fazu.
   - `changes_decision(evidence_id)` → da li novi evidence menja preporuku PathDecisionEngine-a.
3. Wire `venture_state_service.refresh()` → poziva `EvidenceAnalysisService` → updateuje `missing_evidence` u snapshot.

**Frontend:**
1. Nova stranica `/evidence-ledger` ili tab u Strategy Engine: lista svih dokaza, filterable, sortable po strength/freshness.
2. Na svakom Phase 3 evidence add formu: Real-time feedback "Ovaj dokaz je DESK_RESEARCH. Potrebno je DIRECT pre Phase 4."
3. Evidence strength vizualizacija: progress bar od BELIEF do BEHAVIORAL.
4. "Šta još fali" panel: per-phase lista minimalnih evidence zahteva.

Definition of done:
- `GET /api/v1/evidence/gaps` vraća tačne podatke za `demo_full`.
- Frontend pokazuje evidence listu sa strength badges.
- Playwright: `@evidence` test koji dodaje evidence i verifikuje da se reflection pokazuje u venture state.

---

### Sprint E4 — Evidence-Based Phase Gates

**Phase unlock ne sme biti samo "100% popunjena forma". Phase complete = required answers + required evidence + backend decision.**

**CEO zahtev:** Phase 3 Market Research nije stvarno kompletan ako korisnik samo napiše "ima tržište". Mora imati minimalan dokaz.

**Gate rules (backend, ne frontend):**

| Phase | Required evidence (minimum) | Block level if missing |
|---|---|---|
| Phase 3 complete | 0 DIRECT ili BEHAVIORAL | SOFT_BLOCK (može dalje, upozorenje) |
| Phase 4 unlock | ≥1 DIRECT ili BEHAVIORAL | HARD_BLOCK (ne može dalje) |
| Phase 5 unlock | Phase 4 blueprint APPROVED | HARD_BLOCK |
| Phase 6 unlock | Phase 5 adoption_signal ≠ NONE | HARD_BLOCK |
| Phase 7 unlock | Phase 6 operations plan APPROVED | HARD_BLOCK |

**Implementacija:**
1. `PhaseGateEvaluator` (`src/services/phase_gate_evaluator.py`): za svaku phase gate rule, proverava evidence count/strength + deliverable status. Vraća `{ locked: bool, reason: str, unlock_conditions: list }`.
2. Wire `PhaseGateEvaluator.evaluate_all(user_id)` u `VentureStateService.compute()` → rezultat ide u `phase_gates` u venture state snapshot.
3. Frontend phase picker: čita `ventureState.phase_gates` (iz Sprint E5 context) — ne kompjutira lokalno.
4. "AI research is not direct validation" label na svim AI-generisanim evidence sugestijama.
5. Assumption tracker u Phase 3: user markira assumptions kao CONFIRMED/REFUTED/UNKNOWN.

Definition of done:
- Novi test user bez direktnih dokaza: Phase 4 je zaključana sa jasnim razlogom.
- `demo_full` user (ima sve): Phase 4 nije zaključana.
- Playwright: `@gates` test verifikuje oba scenarija.

---

### Sprint E5 — Frontend Koristi Samo Backend State

**Sve u frontu prestaje da nagađa. Nema lokalnog state-a za venture decisions.**

**Novi: `VentureStateContext` (React context)**
- Fetches `GET /api/v1/venture/state` on mount, kešira u context.
- Refresh: na page focus, posle svakog form submit, posle svakog action approval, posle evidence add.
- Exposes: `ventureState`, `isLoading`, `refresh()`, `blockers`, `phaseGates`, `nextAction`, `missingEvidence`.
- Svi consumeri čitaju iz context-a — nema direktnih API poziva za gate decisions.

**Promene u postojećim komponentama:**
1. `AssessmentPage.jsx`: phase lock/unlock iz `ventureState.phase_gates` — BRISANJE `assessmentData`-based lockinga.
2. `BusinessPillarsPlanning.jsx`: gate check iz `ventureState.phase_gates` — BRISANJE lokalnog Phase 3 report check-a.
3. `UnifiedDashboard.jsx`: replace sve static fallbacks sa `ventureState.nextAction`, `ventureState.blockers`, `ventureState.missing_evidence`.
4. `SideNav.jsx`: blocker badge (crvena tačka) na sidebar itemima gde venture state ima aktivne blockere.
5. `VentureProfilePage.jsx`: deliverable kartice pokazuju `deliverable_status` badge iz `ventureState.deliverables`.
6. `ActionCenterPage.jsx`: `ventureState.allowed_actions` i `blocked_actions` kao "Šta mogu sada?" panel.

**Brisati:**
- Sav `assessmentData`-based phase locking.
- Sav statički fallback tekst koji kaže "Phase X je završena" bez backend potvrde.
- Sva lokalna nagađanja o tome šta je zaključano.

Definition of done:
- Dashboard čita venture state iz context-a, nula statičkih fallback-ova za gate decisions.
- Phase picker se zaključava/otključava samo na osnovu `ventureState.phase_gates`.
- Playwright: smoke test verifikuje da `demo_full` vidi svih 7 faza otključano.
- Svih 32 postojećih testova prolaze.

---

### Sprint E6 — Action Center kao Execution Engine

**Ovo sprint transformiše Action Center iz liste zadataka u motor rada.**

CEO zahtev: Svaka akcija mora imati: recommended action → why now → what evidence it addresses → expected outcome → cost/risk → approval → execution → result captured back into venture state.

**Backend:**
1. `ActionRecommendationService` (`src/services/action_recommendation_service.py`):
   - Čita `VentureStateSnapshot` + `missingEvidence` + `blockers`.
   - Generiše prioritizovane preporuke: `{ action_type, why_now, evidence_it_addresses, expected_outcome, estimated_effort, risk_level, requires_approval }`.
   - Poziva `PathDecisionEngine` za routing kontekst.
2. `GET /api/v1/actions/recommended` → lista preporučenih akcija sa kompletnim kontekstom.
3. `POST /api/v1/actions/<id>/outcome`: proširiti da prihvata `outcome_data`, `evidence_type`, `outcome_summary`.
   - Na outcome recorded: kreira `EvidenceItem` iz outcome podataka.
   - Poziva `venture_state_service.refresh(user_id)` → nova evidence može otključati fazu.
   - Ako outcome kontradikuje `VentureRecord.assumptions`: `ContradictionDetector` event.
4. `POST /api/v1/actions/<id>/approve` i `/reject`: već postoji, wire u state refresh.

**Frontend:**
1. `ActionCenterPage.jsx`: Preporučena akcija prominentno na vrhu — "Preporučena akcija: X. Zašto sada: Y. Evidence koje adresira: Z."
2. "Označi kao završeno" modal: traži outcome + evidence type + summary.
3. Posle outcome submit: `ventureState.refresh()` → dashboard se odmah updateuje.
4. Ako nova evidence otključa fazu: toast "Phase 4 je sada otključana na osnovu tvog intervjua sa kupcem."
5. Blocked actions panel: jasno šta je zabranjeno i zašto (ne samo "Phase 5 is locked").

Definition of done:
- User završi akciju sa outcome → evidence je kreirana → venture state se refreshuje → phase gate potencijalno se otključava.
- Preporučene akcije su specifične za venture state, ne generičke.
- Playwright: `@actions` test koji snima outcome i verifikuje promenu u venture state-u.

---
### LAYER 2 — OPERATING COCKPIT + DELIVERABLES
---

### Sprint P1 — Operating Cockpit Dashboard

**Dashboard prestaje da bude "lepe kartice" i postaje command center.**

CEO zahtev: Dashboard mora da pokazuje: šta blokira venture, šta je sledeća odluka, koji dokaz je slab, koji rizik je crven, šta treba danas uraditi, šta se promenilo od poslednjeg puta.

*Moguće sada jer VentureStateContext postoji (Sprint E5) i venture state je živ.*

1. Hero widget: `ventureState.next_required_action` prominentno — "Sledeći korak: X. Jer: Y."
2. Blockers panel: aktivni blockeri sa unlock conditions (ne samo "Phase 4 locked").
3. Evidence freshness panel: stale evidence stavke sa re-validacija CTA.
4. Weak evidence alert: "Tvoj Phase 3 market research se oslanja samo na DESK_RESEARCH. Potreban direktan kontakt."
5. Red risks panel: sve dimenzije sa HARD_BLOCK ili WARNING nivoom.
6. "Šta se promenilo" widget: poređenje sa poslednjim sessionom — novi evidence, promenjeni statusi, nova preporuka.
7. Phase progress iz `ventureState.phase_gates` (ne lokalni data).
8. Deliverable health row: brzi pregled svih 7 statusa deliverables.
9. Brisanje: sav statički fallback tekst koji implicira napredak kada backend kaže blokirano.

Definition of done:
- Dashboard odgovara na sva 6 CEO pitanja: šta blokira, sledeća odluka, slab dokaz, crven rizik, šta danas, šta se promenilo.
- Playwright: visual test za dashboard na desktop, verifikuje prisustvo svih 6 panela.

---

### Sprint P2 — Versioned Deliverables

**Svaki output mora da ima verziju i izvor.**

CEO zahtev: Za svaki deliverable mora se znati: iz kojih odgovora je nastao, iz kojih dokaza, kada je osvežen, šta se promenilo, koja je verzija.

1. Svaki deliverable ima "Approve" dugme. Approval menja `deliverable_status → APPROVED`.
2. Na approval: sistem snima `evidence_count_at_generation` (tako da buduće evidence promene triggeruju STALE flag).
3. Venture Profile pokazuje per-deliverable status timeline: kada generisan, kada odobren, kada je postao stale, kada regenerisan.
4. "Regenerate" dugme dostupno kada je status STALE ili INVALIDATED.
5. Svaki generisani output sadrži: listu source odgovora (question_ids), listu source evidence (evidence_ids), datum generacije, confidence_score, verziju.
6. Cross-phase invalidation (iz Sprint E4) automatski flaguje downstream deliverables kao STALE.
7. PDF export: `POST /api/v1/export/<deliverable_type>` → PDF sa confidence labelom, evidence count, status badge, datumom, verzijom.

Definition of done:
- User može da vidi istoriju verzija deliverable-a.
- STALE deliverable je jasno obeležen sa razlogom.
- User može exportovati PDF svake odobrene deliverable-a.
- Playwright: `@deliverables` test koji odobrava deliverable i verifikuje export.

---

### Sprint P3 — No-Mock Enforcement

**Integracije ne smeju da glume realnost. Svako lažno prikazivanje mora biti zaustavljeno.**

Problem: MicroMentor search generiše profil kada pravi API nije konfigurisan. Dashboard intelligence panel prikazuje zaključke sa `BELIEF`-level evidence. Postoje hardcoded "sample data" stringovi u UI-u.

1. Backend: `MICROMENTOR_API_KEY` nije konfigurisan → `/api/v1/actions/mentors` vraća `{ available: false, message: "Mentor integration not configured. Contact your administrator." }`. Nema generisanih profila.
2. Frontend: svaki UI element koji čita iz nepostojeće integracije prikazuje "Not available — integration not configured" umesto lažnih podataka.
3. Proširiti `mock-guard.spec.js`: skenira SVE source fajlove za:
   - String "sample_", "placeholder", "TODO", "FIXME", "mock_", "fake_", "example_"
   - Hardcoded email adrese, URL-ove koji nisu realni API-ji, fake company names
   - AI-generated content koji se prikazuje bez confidence labela
4. Dashboard intelligence panel: svaki zaključak mora da ima `evidence_source` — ako izvor je `AI_RESEARCH` ili `BELIEF`, prikazuje se upozorenje "Ovo nije verifikovano."
5. Benchmark data: ako nema dovoljno realnih korisnika za poređenje, prikazuje se "Benchmark data unavailable — insufficient sample size."

Definition of done:
- Playwright `@guard` test prolazi sa proširenim listama zabranjenih pattern-a.
- MicroMentor UI prikazuje "not available" kada API nije konfigurisan (verifikovati u Docker testu).
- Nula hardcoded fake data u production code path-ovima.

---

### Sprint P4 — Adaptive Journey (6 Priority User Types)

**Platforma se adaptira na to ko je korisnik zaista. Routing preživljava sesije/uređaje.**

*Moguće jer Sprint E1 je dodao `user_type` u User model (durable).*

Priority user tipovi (po CEO prioritetu):
1. **Side-Hustler sa traction** → preskakanje Phase 1-2 ako su paying customers potvrđeni; direktno na Phase 4.
2. **Career Switcher** → finansijski runway check je obavezan prvi; upozorenje za employment contract/non-compete.
3. **Impact/Non-Profit Founder** → jezik se menja na beneficiary/mission/sustainability umesto revenue/profit.
4. **Failed Founder** → preskakanje basic discovery; fokus na šta konkretno nije uspelo i šta se promenilo.
5. **Local Service Builder** → nema startup žargona; fokus na operations, local market, cash flow.
6. **Deep-Tech/Academic** → commercialization path naglasak; IP/patent awareness.

1. `UserTypeDetectionService`: infer user type iz Phase 1 odgovora + onboarding odgovora. Upisuje u `user.user_type`.
2. `AssessmentContext`: čita user type iz venture state-a; filtrira/reorderiše pitanja.
3. Financial stabilization track: `financial_readiness_level >= HARD_BLOCK` → route ka stabilization taskovima pre Phase 2.
4. Burnout detection: >60h/sedmično + overwhelm signali → route ka triage track-u.
5. Legal/regulatory detection: healthcare, finance, childcare, food → "konsultujte pravnika" gate pre Phase 3.

Definition of done:
- Minimum 4 od 6 user tipova imaju poseban routing sa testovima.
- Side-hustler sa paying customers može preskočiti Phase 1-2.
- Financially unstable user vidi stabilization track.
- Adaptive behavior preživljava refresh i login sa drugog uređaja.

---

### Sprint P5 — Post-Journey Operating System

**Posle Phase 7 ne sme biti kraj. Svaki mode otvara drugačiji cockpit, drugačije akcije, drugačije gates.**

CEO zahtev: Operating modes = Continue building, Pivot, Pause, Stop, Scale carefully. Svaki otvara drugačiji workspace.

1. Graduation endpoint: `POST /api/v1/venture/graduate` — proverava CEO-ovih 10 graduation criteria, vraća pass/fail po kriterijumu.
2. Graduation check stranica `/graduation` sa checklistom.
3. Post-completion modes kao realne rute sa različitim cockpit-ima:
   - `/mode/continue` — task board, next 90-day plan, open actions, evidence gaps
   - `/mode/pivot` — šta se menja, koje deliverables se invaliduju, novi Phase 2 flow
   - `/mode/pause` — ko čuva, kada se vraćamo, šta monitoring nastavlja
   - `/mode/stop` — šta se dokumentuje, šta se arhivira, šta founder uči
   - `/mode/scale` — operations checklist, team building, funding prep
4. Svaki mode ima: drugačiji set preporučenih akcija, drugačije phase gates, drugačiji dashboard widgets.
5. `PostJourneyPanel.jsx` linkovi ka realnim mode rutama.

Definition of done:
- User sa 7 kompletnih faza može pristupiti graduation checklist-u.
- Svaki post-completion mode ima funkcionalnu stranicu.
- Pivot mode re-otvara Phase 2 flow sa kontekstom o tome šta je pošlo naopako.
- Playwright: `@post-journey` test koji prolazi graduation flow i otvara mode.

---
### LAYER 3 — AI TRUST + COMMERCIAL + SCALE
---

### Sprint P6 — AI Trust Layer

**Svaki AI output mora pokazati: confidence, assumptions, source evidence, missing evidence, freshness, cost.**

CEO zahtev: Bez ovoga korisnik vidi "AI kaže", a CEO doc traži sistem koji gradi poverenje kroz tačnost, transparentnost i korisnost.

1. Svaki AI-generisani output dodaje `ai_metadata` blok:
   ```json
   {
     "confidence": 72,
     "confidence_label": "Moderate — based on 2 direct evidence items",
     "assumptions": ["Target market is urban millennials", "Price sensitivity is medium"],
     "source_evidence_ids": [3, 7, 12],
     "missing_evidence": ["No revenue signal data", "No competitor pricing data"],
     "freshness": "Generated 2026-04-01. Evidence from 2025-10-01 (stale).",
     "estimated_cost_tokens": 1240,
     "safe_to_share_externally": false,
     "professional_review_recommended": true
   }
   ```
2. Frontend: `AIOutputCard` komponenta koja prikazuje ovaj blok ispod svakog AI generisanog sadržaja.
3. "Professional review recommended" badge kada confidence < 70 ili assumption list > 3.
4. "Not safe to share externally" banner kada deliverable status = DRAFT ili evidence je samo AI_RESEARCH.
5. Groq cost estimate prikazan pre svakog AI poziva koji user inicira.
6. `ai_cost_manager.py` (već postoji) — wire u frontend da prikaže estimate.

Definition of done:
- Svaki Phase 1-7 generisani output prikazuje `ai_metadata` blok.
- Low-confidence outputs imaju vidljivo upozorenje.
- Playwright: `@ai-trust` test verifikuje prisustvo confidence labela na Phase 3 report.

---

### Sprint P7 — Landing Page + Onboarding

**Korisnik mora da razume platformu pre nego što se registruje.**

CEO Section 3.1: Prva stvar koju novi korisnik vidi mora da komunicira da Changepreneurship nije obična poslovana platforma.

1. Nova `LandingPage.jsx` na ruti `/`.
2. Sekcije: Hero (plain-language obećanje), Upozorenje ("Ovo neće uvek reći da napreduješ"), Kako radi (3-step vizual), Ko je ovo za (user types panel), CTA ("Pokreni provjeru readiness-a").
3. `App.jsx` routing: anonimni korisnici na `/` vide `LandingPage`; autentifikovani na `/` idu na `/dashboard`.
4. Dark dizajn konzistentan sa aplikacijom. Mobile-responsive.
5. Playwright: E2E koji pokriva anonimni → landing → signup → onboarding → snapshot.

---

### Sprint P8 — Subscription / Credits

**Komercijalni model. Tek sada — jer do ovde platforma ima stvarnu vrednost za naplaćivanje.**

*Odluke o tijerima i gating logici moraju biti donete tokom Sprint P1–P3, ne tek ovde.*

1. `Subscription` model: `user_id, plan (FREE|STARTER|PRO), started_at, expires_at, is_active`.
2. Plan limiti: FREE = Phase 1-3 samo. STARTER = svih 7 faza, nema export. PRO = sve + export + AI insights.
3. `/subscription` stranica sa upgrade CTA.
4. Gate Phase 4+ za FREE plan korisnike: prikazuje upgrade prompt.
5. AI action cost estimati prikazani pre svakog Groq poziva.
6. `Credits` model za usage-based billing (stub za budući Stripe).

Definition of done:
- FREE user ne može pristupiti Phase 4 bez upgradea.
- PRO user može exportovati PDF deliverables.
- Playwright: `@subscription` test verifikuje gating.

---

### Sprint S1 — Jedna Realna Integracija End-to-End

**Integracije ne smeju da glume realnost. Jedna je bolja od pet lažnih.**

*Pre ovog sprinta: MicroMentor je preimenovan u "AI-suggested mentors" (Sprint P3). OAuth arhitektura je clean.*

1. Izabrati jednu od: LinkedIn OAuth, Google Workspace, ili Calendar (za scheduling mentor sesija).
2. Kompletni OAuth flow: connect → grant permissions → use data → revoke.
3. Connection permissions + revocation UI.
4. Audit trail za sve external akcije kroz ovu integraciju.
5. Result integration-a ide nazad u venture state (npr. mentor sesija rezultira u `EvidenceItem` tipa `mentor_feedback`).
6. Playwright: `@integration` test sa mocked external providerom.

Definition of done:
- Jedan external provider je connected, permissioned, korišćen, logovan, i revocable.
- Rezultati integracije su vidljivi u Evidence Ledger-u.

---

### Sprint S2 — CEO Metrics Infrastructure

Goal: 5-year CEO targets become measurable.

1. "Meaningful action" eventi — čuvaju se u `AuditLog` sa `event_category = 'MEANINGFUL_ACTION'`.
2. WAU query: distinct useri sa ≥1 meaningful action u poslednjih 7 dana.
3. Phase completion funnel: entry vs. completion rate po fazi, po cohort-u.
4. Hard-blocker compliance: `BlockerEvent` tabela beleži kada je prikazan; follow-up check na +24h.
5. Readiness score: baseline na Phase 1 entry; delta na 30/60/90 dana.
6. `/api/v1/admin/metrics` endpoint (admin-only JWT).

---

### Sprint S3 — Graduation Logic + Non-User Rejection

Goal: Platform knows when users are done and when users shouldn't be served.

1. `GraduationCheckerService`: evaluira CEO-ovih 10 graduation criteria.
2. Non-user rejection: onboarding detektuje get-rich-quick pattern → prikazuje eksplicitno re-framing.
3. Harmful venture detection: `ROUTE_HARD_ETHICAL_STOP` implementiran.
4. Survival crisis detection: nema prihoda + visoki dugovi → stabilization track, ne venture-building.

---

## 6. QA and Testing Standard

All future code delivery must include tests in the same PR/commit slice.

Minimum per change:

1. Static/build checks
   - Frontend: `npm run build`
   - Frontend: `npm run lint` where practical
   - Backend: targeted pytest for touched route/service

2. API checks
   - Authenticated curl/API smoke for every touched backend endpoint.
   - Negative case for gates/blockers.

3. Playwright E2E
   - Smoke path covering the changed user workflow.
   - Click every visible link added or changed.
   - Assert correct URL and no blank/redirect-to-home failure.

4. Visual QA
   - Screenshot for changed page at desktop.
   - Screenshot for changed page at mobile.
   - For dashboard/navigation changes, full app screenshot plus focused component screenshot.

5. Evidence
   - Store Playwright report/test-results.
   - Mention exact commands run and failures.
   - If Docker or external dependencies block testing, record blocker explicitly and do not claim feature is verified.

Docker target:

```powershell
$env:RATELIMIT_ENABLED = 'false'
docker compose -f "e:\GIT\001-Changepreneurship\docker-compose.yml" up -d --build
docker compose -f "e:\GIT\001-Changepreneurship\docker-compose.yml" --profile e2e run --rm playwright npm run test:smoke
docker compose -f "e:\GIT\001-Changepreneurship\docker-compose.yml" --profile e2e run --rm playwright npm run test:visual
```

---

## 7. Execution Roadmap

### Tačan redosled (ne menjati)

```
LAYER 0   Sprint 1                   ✅ DONE
LAYER 1   E1 → E2 → E3 → E4 → E5 → E6   ← START OVDE
LAYER 2   P1 → P2 → P3 → P4 → P5 → P6 → P7 → P8
LAYER 3   S1 → S2 → S3
```

### Zašto ovaj redosled

Bez Layer 1, svaki Layer 2 sprint gradi na pogrešnoj osnovi:
- P1 (Cockpit) bez E2 (State Engine) = dashboard koji čita statički data
- P2 (Versioned Deliverables) bez E1 (Schema) = nema `deliverable_status` kolone
- P3 (No-Mock) bez E3 (Evidence Ledger) = ne znamo šta je realno a šta lažno
- P6 (AI Trust Layer) bez E3 = nema evidence source za AI output

| Sprint | Ime | Procena | Layer |
|---|---|---|---|
| Sprint 1 | Frontend Wiring Rescue | DONE | L0 |
| Sprint E1 | DB Schema for Ecosystem | 1 nedelja | L1 |
| Sprint E2 | Venture State Engine — Jedna Istina | 1–2 nedelje | L1 |
| Sprint E3 | Evidence Ledger | 1–2 nedelje | L1 |
| Sprint E4 | Evidence-Based Phase Gates | 1 nedelja | L1 |
| Sprint E5 | Frontend Koristi Samo Backend State | 1 nedelja | L1 |
| Sprint E6 | Action Center kao Execution Engine | 1–2 nedelje | L1 |
| Sprint P1 | Operating Cockpit Dashboard | 1 nedelja | L2 |
| Sprint P2 | Versioned Deliverables + PDF Export | 1 nedelja | L2 |
| Sprint P3 | No-Mock Enforcement | 3–4 dana | L2 |
| Sprint P4 | Adaptive Journey (6 user tipova) | 2 nedelje | L2 |
| Sprint P5 | Post-Journey Operating System | 1–2 nedelje | L2 |
| Sprint P6 | AI Trust Layer | 1 nedelja | L2 |
| Sprint P7 | Landing Page + Onboarding | 3–4 dana | L2 |
| Sprint P8 | Subscription / Credits | 2 nedelje | L2 |
| Sprint S1 | Jedna Realna Integracija E2E | 2–3 nedelje | L3 |
| Sprint S2 | CEO Metrics Infrastructure | 1–2 nedelje | L3 |
| Sprint S3 | Graduation Logic + Non-User Rejection | 1–2 nedelje | L3 |

**Ukupna procena do punog ekosistema: ~22–28 nedelja.**

### Šta ne raditi pre Layer 1
- Ne graditi social/community features.
- Ne graditi ERP ili CRM features.
- Ne optimizovati vizuelni polish pre nego što ekosistem radi.
- Ne startovati Sprint P1 (Cockpit) pre Sprint E2 (State Engine) — cockpit bi čitao pogrešan data source.
- Ne startovati Sprint P2 (Deliverables) pre Sprint E1 (Schema) — kolone ne postoje.

### Komercijalna napomena
Sprint P8 (Subscription) je u Layer 2 jer komercijalne gating odluke utiču na dizajn Layer 2 sprintova. Tier logika (FREE/STARTER/PRO) i šta se gateuje mora biti odlučeno tokom Sprint P4–P5, čak i ako Stripe nije integrisan do Sprint P8.

---

## 8. Sanity Check 2026-05-07 - FULL Doc vs Actual Codebase (Revised 2026-05-08)

QA baseline run:
- Docker build passed for backend and frontend.
- Full Playwright suite passed: 32/32 tests.
- Covered smoke, visual, backend/frontend contract checks, no-mock guard, phase-gate regression, Venture Profile, Action Center, Value Zone, Phase 3-7 deliverables, and navigation/route-contract crawler (`@nav`).

Verdict:
- The app is no longer only an input/output website.
- It is now an ecosystem skeleton / early venture operating system.
- It is not yet the complete CEO vision of a dynamic, evidence-driven, action-oriented ecosystem.

What is already ecosystem-shaped:
1. Seven-phase journey exists with persisted backend progress and phase reports.
2. Phase 3-7 backend services generate concrete deliverables instead of only static page copy.
3. Phase gates are now tested, including the Phase 3 100% Market Research -> Phase 4 unlock regression.
4. Venture Profile, Action Center, Value Zone, Post-Journey modes, Consent, Connections, Account, and AI Insights exist as product areas.
5. Fake MicroMentor search no longer pretends to be real; it fails closed unless configured.
6. Dashboards increasingly read backend state instead of static frontend defaults.

Where it is still too input/output:
1. Many phase pages are still questionnaire -> generated report workflows, not continuous venture operations.
2. Evidence is not first-class enough. The app can still accept self-reported answers without proving interviews, market signals, customer behavior, or execution history.
3. There is no single canonical venture state engine. Assessment state, progress state, routing, reports, and action state still overlap.
4. External integrations are mostly skeletons unless real providers are configured.
5. Action Center tracks and suggests work, but it is not yet a full execution layer with external actions, approvals, costs, outcomes, and audit.
6. Post-journey modes exist, but the operating cockpit after Phase 7 is still early.
7. Commercial/subscription/credit model is still missing.
8. AI trust layer is partial; confidence, source evidence, freshness, assumptions, and cost are not shown everywhere.

Updated estimate:
- Technical skeleton: 65-70%.
- CEO ecosystem vision: 45-50%.
- Risk of feeling like a static/mocked input-output app: reduced, but still present in several workflows.

Next priority:
1. Make `/api/v1/progress/phases` plus routing/path-decision logic the single source of truth for every gate, next step, dashboard status, and navbar action.
2. Add an Evidence Ledger as a first-class backend object and require evidence thresholds for phase advancement.
3. Expand no-mock guard to block frontend mock fallbacks, fake generated external data, and hardcoded dashboard conclusions unless explicitly marked as demo data.
4. Turn Action Center into the execution spine: tasks, approvals, costs, external calls, outcome capture, and audit trail.
5. Build a real post-Phase-7 Operating Cockpit around blockers, evidence freshness, next required decision, active actions, and venture health.
6. Add at least one real integration end-to-end or remove/disable integration UX until it is real.

---

## 9. CEO Full Document Gap Analysis — 2026-05-08

Full audit of `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt` (v1.0, ~1.9MB) vs actual codebase. This supersedes the limited sanity check above.

### Implementation Status by Category

| Category | Status | Completeness | Notes |
|---|---|---|---|
| Core 7 Phases (routes, services, models, outputs) | ✅ IMPLEMENTED | 100% | All phases present and generating deliverables |
| Phase Gates & Hard Blockers | 🟡 PARTIAL | 70% | Logic exists; enforcement not fully tested via UI |
| Onboarding (first 15-minute snapshot) | 🟡 PARTIAL | 60% | Flow exists; risk detection misses legal, burnout, family, health |
| First-User Landing Page | ❌ MISSING | 0% | No public homepage explaining mission/promise/warning |
| User Type Adaptation | 🟡 PARTIAL | 25% | 4–5 of 16 CEO-required types |
| Financial Stabilization Track | 🟡 PARTIAL | 20% | Route defined; no questionnaire or tasks |
| Legal/Regulatory Routing | ❌ MISSING | 0% | No industry-risk detection or professional referral |
| Burnout Detection | ❌ MISSING | 0% | No overwork/overwhelm detection |
| Non-User Rejection Logic | ❌ MISSING | 0% | No exclusion for get-rich-quick, passive users, harmful ventures |
| Graduation Logic | ❌ MISSING | 0% | No formal "done" state, no graduation checklist |
| Post-Phase 7 Modes | 🟡 PARTIAL | 20% | Panel exists; not functional workspaces |
| Document/PDF Export | ❌ MISSING | 0% | All outputs trapped in DB; cannot be shared |
| CEO Metrics Infrastructure | ❌ MISSING | 0% | WAU, completion funnel, blocker compliance, readiness improvement — all untracked |
| Payment/Subscription | ❌ MISSING | 0% | No Stripe, no plans, no gating, €0 MRR |
| Mentor Matching (internal algorithm) | 🟡 PARTIAL | 50% | External MicroMentor API only; no internal quality scoring |
| Real-World Task Management | 🟡 PARTIAL | 50% | UserAction model exists; UX unclear |
| AI Trust Layer (confidence, cost, freshness) | 🟡 PARTIAL | 40% | Confidence exists; cost/freshness/evidence labels not universal |

### Overall Alignment
- Technical skeleton: 65–70% complete.
- CEO full ecosystem vision: 45–50% aligned.
- Commercial readiness: 5% (no subscription, no metrics, no export).

### Critical Gaps Not Previously Documented
1. No public landing page (P0-5 — added above).
2. No deliverable export (P0-6 — added above).
3. User type coverage is 25% of CEO requirement (Sprint 4 expanded above).
4. CEO 5-year targets are unmeasured (Sprint 9 added above).
5. No formal graduation criteria (Sprint 10 added above).
6. Legal/regulatory routing is entirely absent (Sprint 4 item 7 added above).
7. Burnout detection is entirely absent (Sprint 4 item 6 added above).
8. Non-user rejection is entirely absent (Sprint 10 item 5–7 added above).
9. Commercial model must be planned now, not at Sprint 7 (priority note in Section 7 added).
