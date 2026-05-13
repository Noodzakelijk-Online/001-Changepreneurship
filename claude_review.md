# Changepreneurship — Full CEO Document vs. Codebase Sanity Check

**Review Date:** 2025  
**Branch:** `eco-system-wiring`  
**CEO Doc:** `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt` (21,610 lines)  
**Backend:** Flask 3.1.1 / Python 3.12 / PostgreSQL 16 / Redis 7  
**Frontend:** React 19 / Vite 6 / TailwindCSS  

---

## 1. Executive Summary

The codebase is **significantly more built than a typical MVP**. All 7 phases exist end-to-end with services, routes, and frontend components. Core infrastructure for routing, re-entry, evidence, AI governance, venture state, and safety is in place.

However, the CEO document describes a **system of 22 VOS modules, 22 decision dimensions, 30+ founder-type overlays, 25 sector families, and a longitudinal outcome engine** spanning 10 years. Several of these are missing entirely, and many existing components need depth, verification, and frontend wiring.

**Overall completeness estimate:** ~52–58% of the full CEO spec.

**Rating by section:**

| CEO Section | Implementation Status | Completeness |
|-------------|----------------------|-------------|
| §1 Mission & WAU | Core tracking exists | 70% |
| §2 User Types | 6 types implemented; 30 needed | 30% |
| §3.1 First Session Experience | Onboarding page exists; depth unknown | 40% |
| §3.2 First 15 Minutes | Probably partial | 35% |
| §3.3 Seven Phases | All 7 implemented | 85% |
| §3.4 Non-Linear Routing | All 22+ route types defined | 70% |
| §3.5 Backwards/Change Handling | Framework exists | 60% |
| §3.6 Re-entry | Full staleness model | 75% |
| §3.7 Commitment Gates | Safety service exists | 50% |
| §4 Decision Engine (22 dims) | Phase 1 deep; others thin | 50% |
| §5 Phase Deliverables | All 7 output types exist | 75% |
| §5 VOS (22 modules) | 12/22 modules have real code | 50% |
| §6.1 Score Communication | Status labels + blockers | 75% |
| §6.2 Score Freshness | Staleness rules in reentry | 60% |
| §6.3 Sectors (25 families) | Not implemented | 5% |
| §6.4 Longitudinal Outcomes | Not implemented | 0% |

---

## 2. What's Solid and Working

These areas are genuinely implemented with meaningful depth:

### 2.1 Seven-Phase Assessment Flow
- `phase1.py` → `phase7.py` routes registered at `/api/v1`
- `phase1_rule_engine.py` (1,022 lines) — deep scoring engine
- `phase1_narrative_service.py`, `phase2_idea_service.py`, `phase3_market_service.py`, `phase4_pillars_service.py`, `phase5_concept_service.py`, `phase6_business_dev_service.py`, `phase7_prototype_service.py` — all exist
- `Phase1Form`, `IdeaDiscoveryAssessment`, `MarketResearchTools`, `BusinessPillarsPlanning`, `ProductConceptTesting`, `BusinessDevelopmentDecisionMaking`, `BusinessPrototypeTesting` — all lazy-loaded in React
- `PhaseGate.jsx` + `phase_gate_evaluator.py` (357 lines) + `PHASE_GATE_MATRIX.md` — phase locking logic

### 2.2 Non-Linear Routing Engine
- `path_decision_engine.py` (629 lines) defines all 22+ route categories (`ROUTE_CONTINUE`, `ROUTE_STABILIZE`, `ROUTE_FINANCIAL_STABILIZATION`, `ROUTE_BURNOUT_PREVENTION`, `ROUTE_HARD_ETHICAL_STOP`, etc.)
- Priority order from CEO §3.4 is encoded: Safety → Financial Stability → Contradictions → Idea Clarity → Market Evidence → Business Model → Operational Capacity → Acceleration → Next Question
- `routing.py` route at `/api/v1` exposes this to frontend
- `StrategyEnginePage.jsx` is the UI entry point

### 2.3 Re-Entry System
- `reentry_service.py` (281 lines) implements all 5 inactivity levels (NONE/LIGHT/STANDARD/DEEP/MAJOR)
- All CEO staleness rules coded: `financial_runway=28d`, `market_research=60d`, `competitor_analysis=90d`, `pitch_deck=30d`, `task_roadmap=14d`
- Returns a `ReentrySnapshot` with stale outputs, inactivity level, re-evaluation list

### 2.4 AI Governance & Safety
- `ai_consensus.py` (228 lines) — multi-model consensus
- `ai_guardrails.py` — safety rail enforcement
- `ai_context_builder.py` (268 lines) — context injection
- `ai_confidence_service.py` — confidence scoring
- `ai_cost_manager.py` — credit governance
- `audit_log_service.py` (240 lines) — audit trail
- `venture_safety_guidance_service.py` — "what not to do yet" service

### 2.5 VOS Core
- `vos_record_service.py` (784 lines) — VOS records
- `vos.py` route — VOS API
- `venture_cockpit_service.py` (226 lines) — cockpit aggregation
- `venture_state_service.py` (975 lines) — single source of truth for venture state
- `VentureStateContext.jsx` in frontend — syncs venture state to all components

### 2.6 Change Impact Analysis
- `change_impact_analyzer.py` (282 lines) — downstream/upstream/sidestream impact
- `contradiction_detector.py` (238 lines)
- `assumption_tracker.py` — assumption versioning
- `venture_changes.py` route
- `ChangeImpactModal.jsx` in frontend

### 2.7 Evidence Ledger
- `evidence.py` route
- `evidence_analysis_service.py` (330 lines)
- `EvidenceLedgerPage.jsx`
- Evidence quality distinction (CEO §4.3 — weak evidence treated separately)

### 2.8 Mind Map & Value Zone
- `mind_map_service.py` (988 lines)
- `value_zone_service.py` (699 lines)
- `MindMappingPage.jsx`, `ValueZonePage.jsx`
- Both exposed at `/api/v1`

### 2.9 Meaningful Activity Tracking
- `meaningful_activity_service.py` (219 lines)
- `metrics.py` route at `/api/v1`
- WAU-qualifying action list from CEO §1

### 2.10 Deliverables & Graduation
- `deliverables.py` route
- `graduation.py` route
- `GraduationPage.jsx`, `OperatingModePage.jsx`
- Phase completion panel

---

## 3. What Needs Depth (Partially Implemented)

### 3.1 First Session Experience (CEO §3.1–3.2)

**What exists:** `OnboardingPage.jsx` + `onboarding_v1.py` route  
**What's missing vs CEO spec:**

- CEO requires **9 starting-point choices** (no idea yet / rough idea / tested / failed founder etc.) — no evidence these 9 options exist
- **Promise + Warning display BEFORE signup** — not verified
- **Privacy explanation with 3 data-sharing options** (manual/connect/upload) — `ConnectedAccountsPage.jsx` exists but pre-signup framing unknown
- **AI co-founder intro screen** (not magical advisor, structured partner) — no evidence
- **8 high-signal questions** during first session with mid-session reflection (not end) — unclear if implemented in onboarding vs assessment
- **First Snapshot** must contain exactly: starting point, founder-readiness signal, idea-clarity signal, evidence signal, main risk, recommended next step, what NOT to do yet — not verified

**Task:** Audit `OnboardingPage.jsx` and `onboarding_v1.py` line-by-line against CEO §3.1–3.2 spec.

### 3.2 User Type System (CEO §6.3D)

**What exists:** `user_type_detection_service.py` (155 lines) with keyword-based detection of 6 types: `SIDE_HUSTLER`, `CAREER_SWITCHER`, `IMPACT_FOUNDER`, `FAILED_FOUNDER`, `LOCAL_SERVICE`, `DEEP_TECH`, `STANDARD`

**What's missing vs CEO spec (Section 6.3D lists 30 founder types):**
- First-time founder, Repeat founder, Side-hustle founder, Full-time founder, Necessity entrepreneur, Opportunity entrepreneur, Domain expert founder, Technical founder, Non-technical founder, Commercial founder, Operations founder, Creative founder, Academic/researcher founder, Freelancer/solo operator, Team/co-founder team, Corporate-transition founder, Low-resource founder, Overachiever/high-output founder, Cautious/over-analytical founder, Overconfident/under-validated founder, Returning founder, Multi-project/portfolio founder, Neurodiverse founder, Immigrant/cross-cultural founder, Socially isolated founder, Regulated-sector founder, Unknown/hybrid founder type

**CEO requirement:** Founder types are **modular overlays** — a user can belong to several at once. The overlays drive: routing adjustments, benchmark selection, dashboard modules, tone, required support.

**Critical missing:** Non-technical founder path (no co-founder/no-code MVP guidance), Low-resource founder (strict no-spend route), Overconfident/under-validated founder (evidence gates), Corporate-transition founder (transition planning).

### 3.3 Score Communication & Dimension Coverage (CEO §4.1, §6.1)

**What exists:** `phase1_rule_engine.py` (1,022 lines) with deep scoring for Phase 1; status levels (HEALTHY/OK/WARNING/SOFT_BLOCK/HARD_BLOCK/HARD_STOP)

**What's unclear:**
- Do **all 22 macro-dimensions** have explicit scoring across all phases?
  1. Personal Readiness, 2. Motivation & Purpose, 3. Financial Readiness, 4. Time & Capacity, 5. Skills/Experience/Execution, 6. Founder-Idea Fit, 7. Founder-Market Fit, 8. Idea Clarity, 9. Problem-Solution Fit, 10. Market Validity & Demand, 11. Business Model & Financial Logic, 12. Strategic Positioning & Competition, 13. Product/Service Feasibility, 14. Operational Readiness, 15. Network/Mentorship/Support, 16. Legal/Ethical/Regulatory Risk, 17. Evidence Quality, 18. Momentum/Engagement/Accountability, 19. Communication/Persuasion, 20. Technology & Future-Proofing, 21. Impact/Values/Cultural Alignment, 22. User Misuse/Overreach/Self-Deception
- CEO §6.1 requires **6-part messages** for every low score: Status label, Dimension name, Reason, Consequence, Allowed path, Unlock action
- CEO §6.1 requires **sensitive dimensions** (financial vulnerability, personal stability, burnout) to never show raw numbers
- CEO §6.1 requires every low score to generate a **dashboard action card** automatically

### 3.4 Score Freshness System (CEO §6.2)

**What exists:** `reentry_service.py` staleness rules, `venture_state_service.py`

**What's missing:**
- Per-score **confidence level** (separate from score value)
- Per-score **freshness timestamp**
- **Score state labels**: Current / Aging / Stale / Expired / Changed externally / User re-confirmation needed / Revalidation required
- **Trend display** (improving / declining / stable / stale / volatile)
- **Document readiness cascade**: when market evidence goes stale → pitch deck → needs review
- **Automation permission updates** based on score state (AI should not send stale documents externally)
- Dashboard table showing: Dimension | Status | Freshness | Confidence | Action

### 3.5 Commitment Gates (CEO §3.7)

**What exists:** `safety.py` route, `venture_safety_guidance_service.py`

**What's missing (CEO list of external commitment gates):**
- Quitting job gate (with warning, timing check, runway validation)
- Incorporating/registering gate
- Taking loan gate
- Accepting investment gate
- Hiring someone gate
- Signing lease gate
- Buying inventory gate
- Paying for development gate
- Launching publicly gate
- Collecting personal data gate
- Entering regulated sector gate
- Sending pitch deck externally gate
- Accepting donations/grants gate

5 warning levels per gate: Info → Advisory → Soft Block → Hard Block → Hard Stop

### 3.6 "Not Ready Right Now" Preparation Tracks (CEO §4.8)

**What exists:** `safety.py`, `venture_safety_guidance_service.py`

**CEO §4.8 requires 9 specific preparation tracks:**
1. Financial Stabilization track (with specific tasks)
2. Time Capacity Rebuilding track
3. Personal Stability/Burnout Prevention track
4. Idea Clarification track
5. Market Validation track
6. Mentor/Advisor track
7. Professional Review track
8. Founder-Idea Fit Rework track
9. Accountability Reset track

Each track should have: specific tasks, estimated timeline, what remains allowed during track, unlock condition to re-enter main flow.

### 3.7 Path Decision Engine Wiring (CEO §3.4)

**What exists:** `path_decision_engine.py` (629 lines) with all route types

**What needs verification:**
- Is the engine called on every assessment answer/response, or only on explicit route triggers?
- Does the engine's output actually route the UI (block next question, show reroute message, redirect to specific track)?
- Is the CEO-specified reroute message template implemented: *"I am not sending you to [next normal step] yet. Based on [detected signal], the more responsible next step is [action]..."*
- Are the 6 specific user scenarios (CEO §4.5) triggering correctly?

### 3.8 Benchmark Intelligence (CEO §6.3)

**What exists:** `benchmark_intelligence_service.py` (line count not captured — likely thin)

**What's missing:**
- No sector-family benchmarks for 25 sectors
- No benchmark confidence labels (Strong / Moderate / Directional / General / Insufficient)
- No data maturity thresholds (0-20 comparable cases → insufficient, 20-100 → directional, etc.)
- No peer comparison UI with careful framing (CEO: "never shame, never create rankings")
- No minimum viable benchmark scope at launch (CEO §6.3H)

### 3.9 Micromentor / Human Capital (VOS Module 16)

**What exists:** `micromentor_integration.py`

**What's missing (VOS Module 16 requires):**
- Mentor search and matching
- Advisor profile management
- Co-founder tracking (role map, decision rights, conflict notes)
- Freelancer management
- Human capital operating status

---

## 4. Critical Missing Features (Not Implemented)

These represent the **largest gaps** between the CEO spec and the codebase.

---

### 4.1 🔴 CRITICAL: Longitudinal Outcome System (CEO §6.4)

**Status:** NOT IMPLEMENTED  
**CEO requirement:** A complete Longitudinal Venture Outcome System to measure the two primary KPIs (entrepreneurship activation rate, 10-year bankruptcy reduction).

**Requires:**
- `LongitudinalOutcomeRecord` model
- Exit Snapshot mechanism (triggered when user completes, leaves, pauses, or becomes inactive)
- Follow-up schedule: 30d / 90d / 6m / 1y / 2y / 3y / 5y / 7y / 10y
- User Baseline Record (age range, employment, income stability, runway category, debt pressure, skill profile, etc.)
- Venture Baseline Record (sector, business model, type, capital intensity, regulation, stage at entry)
- Behaviour Baseline Record (phases started/completed, tasks completed, evidence submitted, warnings triggered, etc.)
- Follow-Up Record with 30 data points at each interval
- Outcome Categories: Active/Paused/Pivoted/Closed-responsibly/Closed-with-harm/Bankruptcy
- Prevented Harm Record (avoided unsafe spending, avoided premature quitting, etc.)
- Consent management for long-term data collection
- Alumni block in dashboard with update form, one-click status update, annual update link
- Incentive system for long-term data collection (free annual venture health snapshot)

**Note:** Without this system, the platform cannot measure its own primary KPIs. This is foundational for investor credibility.

---

### 4.2 🔴 CRITICAL: Sector Classification System (CEO §6.3)

**Status:** NOT IMPLEMENTED  
**CEO requirement:** 25 sector families with routing, benchmarks, professional-review triggers, document templates, AI execution options, and score freshness rules.

**Requires:**
- `SectorProfile` model (sector_family, official_code_mapping, tier/launch_support, risk_overlays, benchmark_confidence, freshness_rules)
- `SectorClassificationService` with user-facing taxonomy + official-code backend mapping
- 25 sector family definitions with: routing adjustments, professional-review triggers, high-capital gates, high-reputation-risk checks
- Founder-type + sector-family combination routing matrix
- Dashboard module prioritization per sector (e.g., local service founder → scheduling/pricing/ops first)
- Sector-specific question paths

**Blocked by this gap:** Benchmark intelligence, sector-specific document templates, correct professional-review triggering, sector-specific AI execution options, sector-specific re-entry freshness rates.

---

### 4.3 🔴 CRITICAL: CRM / Contact Management (VOS Module 5)

**Status:** NOT IMPLEMENTED  
**CEO requirement (VOS Module 5):** Contact, Network & Relationship CRM — track relationships with customers, mentors, advisors, co-founders, investors, partners.

**Requires:**
- `ContactRecord` model (name, relationship_type, contact_date, last_contact, conversation_notes, outreach_status, response_received)
- `CRMService` with contact tracking and outreach history
- Integration with outreach execution (action queue worker) so replies are logged
- Contact list management per venture
- Relationship strength scoring
- Co-founder/mentor contact flagging
- Frontend: contacts list within action center or VOS cockpit

---

### 4.4 🔴 CRITICAL: Opportunity Pipeline (VOS Module 7)

**Status:** NOT IMPLEMENTED  
**CEO requirement (VOS Module 7):** Opportunity Pipeline — track funding opportunities, partnership leads, customer prospects, grants, marketplace programs.

**Requires:**
- `OpportunityRecord` model (type: grant/investor/partnership/customer/program, status, deadline, source, estimated_value, notes)
- `OpportunityPipelineService` — create, update, archive, score opportunities
- Grant/deadline expiry tracking (auto-archive when deadline passes)
- Integration with action center (opportunity → task → outreach)
- Frontend: pipeline view in VOS cockpit or dedicated page

---

### 4.5 🔴 CRITICAL: First Session First Snapshot (CEO §3.1)

**Status:** LIKELY MISSING  
**CEO requirement:** After the first 10–15 minutes the platform must generate a First Snapshot containing exactly:
1. Current starting point
2. Founder-readiness signal
3. Idea-clarity signal
4. Evidence signal
5. Main risk detected
6. Recommended next step
7. What NOT to do yet

This snapshot must be shown **during the session (at ~minute 13–15), not at the end**. It must be persistent and returned to on re-entry.

**Requires:**
- `FirstSnapshotService` — generate snapshot from onboarding answers
- `FirstSnapshot` model (or VOS record of type FIRST_SNAPSHOT)
- Frontend: snapshot display card shown at end of onboarding flow
- Re-entry: snapshot shown in re-entry check for context
- The snapshot feeds into the Founder Readiness Profile (Phase 1 output)

---

### 4.6 🟠 HIGH: External Platform Integrations (VOS Module 15)

**Status:** THIN — `external_connection.py` model exists but likely underdeveloped  
**CEO requirement (VOS Module 15):** External Platforms, Marketplaces & Programs — where the venture will operate, sell, source, collaborate.

**Requires:**
- Connected account management with OAuth where applicable
- Platform categories: marketplace seller, B2B SaaS integrations, grant databases, accelerators, co-working, LinkedIn/outreach, payment processors, bookkeeping tools
- Status tracking per platform: connected/pending/deactivated/relevant
- Risk flags for platform dependency
- `ConnectedAccountsPage.jsx` exists — needs backend depth

---

### 4.7 🟠 HIGH: Next 90 Days / Operating Rhythm (VOS Module 22)

**Status:** UNCLEAR — no dedicated `next_90_days_service.py` found  
**CEO requirement (VOS Module 22):** Next 90 Days & Operating Rhythm — a structured action plan with quarterly goals, weekly rhythm, accountability check-ins.

**Requires:**
- `OperatingRhythmService` — generate and maintain 90-day plan from current phase/status
- Weekly task generation tied to meaningful activity tracking
- Quarterly review triggers
- Integration with re-entry (90-day plan updated on re-entry)
- Integration with venture safety (no sprint planned if hard block exists)
- Frontend: OperatingModePage probably covers this partially

---

### 4.8 🟠 HIGH: Financial Runway/Budget/Spend Control (VOS Module 9)

**Status:** Referenced in multiple services but no dedicated financial model  
**CEO requirement (VOS Module 9):** Financial Runway, Budget & Spend Control — track personal and venture finances, spending categories, runway calculation.

**Requires:**
- `FinancialRunwayRecord` model (income, fixed_costs, variable_costs, savings, debt, runway_weeks, last_updated, confidence)
- Runway calculation engine
- Spend categories and budget tracking
- Automated staleness after 28 days (already in reentry_service.py)
- Block triggers: when runway < threshold → spending blocks activate
- Integration with commitment gates (no loan/no hiring until runway defined)
- Frontend: financial health card in dashboard (partially in ExecutiveSummaryDashboard?)

---

### 4.9 🟡 MEDIUM: Score History & Version Tracking

**Status:** PARTIAL — `venture_changes.py` and `change_impact_analyzer.py` exist, `assumption_tracker.py` exists  
**CEO requirement (§3.5, §6.2):** Every score should have history with: current status, previous status, date of change, reason for change, evidence used, confidence level, affected outputs, action taken, user confirmed/disputed.

**Requires:**
- `ScoreHistoryRecord` model
- Score change reason logging (user update / user behaviour / external evidence / time-based staleness / inactivity / document dependency / professional feedback / automation result / manual correction)
- Score trend display (improving / declining / stable / volatile / stale)
- Document readiness cascade (market evidence stale → pitch deck needs review)
- UI: score history timeline per dimension

---

### 4.10 🟡 MEDIUM: Longitudinal AI Context (CEO §4.3, §4.7)

**Status:** PARTIAL  
**CEO requirement:** Peer comparison must be: Direct, neutral, evidence-based, action-oriented. Never shame or create rankings. Compare dimension not person.

**Requires:**
- Peer comparison framing that shows "compared with similar users at this stage, your X is below the recommended threshold for Y" — not "you are behind"
- Benchmark confidence labels on all comparisons
- No raw score comparisons without explanation
- Overachiever verification flow (CEO §4.6): check answer depth, internal consistency, behavioural evidence, external evidence, time realism, financial reality, market evidence, challenge response, longitudinal consistency

---

## 5. VOS Module Coverage Map

The CEO document defines the Venture Operating System as **22 modules**. Current codebase coverage:

| # | VOS Module | Primary Service/Route | Status |
|---|-----------|----------------------|--------|
| 1 | Venture Cockpit | `venture_cockpit_service.py` + `venture_cockpit.py` | ✅ Implemented |
| 2 | Founder Readiness & Capacity | `phase1_rule_engine.py` + `phase1_narrative_service.py` | ✅ Implemented |
| 3 | Idea, Strategy & Assumptions | `phase2_idea_service.py` + `assumption_tracker.py` | ✅ Implemented |
| 4 | Market Intelligence & Evidence | `phase3_market_service.py` + `evidence_analysis_service.py` | ✅ Implemented |
| 5 | Contact, Network & Relationship CRM | ❌ No service | 🔴 MISSING |
| 6 | Outreach & Real-World Execution | `action_queue_worker.py` + `sandbox.py` | ⚠️ Partial |
| 7 | Opportunity Pipeline | ❌ No service | 🔴 MISSING |
| 8 | Business Model, Revenue & Funding | `phase4_pillars_service.py` + `phase6_business_dev_service.py` | ✅ Implemented |
| 9 | Financial Runway, Budget & Spend Control | Referenced in multiple; no dedicated model | ⚠️ Partial |
| 10 | Product, Service, MVP & Delivery Design | `phase5_concept_service.py` + `phase7_prototype_service.py` | ✅ Implemented |
| 11 | Project, Tasks & Accountability | `user_action_service.py` (451 lines) | ✅ Implemented |
| 12 | Operations, SOPs & Process System | `phase6_business_dev_service.py` | ⚠️ Partial |
| 13 | Documents, Knowledge & External Materials | `deliverables.py` | ✅ Implemented |
| 14 | Risk, Legal, Ethics & Compliance | `safety.py` + `phase_gate_evaluator.py` | ✅ Implemented |
| 15 | External Platforms, Marketplaces & Programs | `external_connection.py` model | ⚠️ Thin |
| 16 | Human Capital (Mentors, Advisors, Co-Founders, Freelancers) | `micromentor_integration.py` | ⚠️ Partial |
| 17 | Automation, Agents & Execution Queue | `action_queue_worker.py` + `sandbox.py` | ⚠️ Partial |
| 18 | Metrics, BI & Learning System | `meaningful_activity_service.py` + `analytics.py` | ⚠️ Partial |
| 19 | Consumption, Credits & Cost Governance | `ai_cost_manager.py` | ⚠️ Partial |
| 20 | Governance, Permissions & Audit Trail | `audit_log_service.py` (240 lines) | ✅ Implemented |
| 21 | Decision Log, Version History & Dependency Map | `venture_changes.py` + `change_impact_analyzer.py` | ⚠️ Partial |
| 22 | Next 90 Days & Operating Rhythm | Unclear — possibly in `OperatingModePage.jsx` | ⚠️ Unclear |

**Summary:** 8/22 fully implemented, 10/22 partial, 4/22 missing entirely (Modules 5, 7, and gaps in 9, 22).

---

## 6. Detailed Next Tasks and Sprints

Tasks are ordered by **impact on CEO KPIs and user safety**. Critical (🔴) tasks block key platform promises.

---

### SPRINT A: First Session Completion (CEO §3.1–3.2)
**Priority:** Critical — this is what every new user experiences first.

**A-1: Audit and complete OnboardingPage.jsx**
- Read `OnboardingPage.jsx` and `onboarding_v1.py` end-to-end
- Verify against CEO §3.1: 9 starting-point choices, Promise+Warning before signup, privacy explanation with 3 data options, AI co-founder intro screen
- Verify against CEO §3.2: 8 high-signal questions (idea, motivation, time, finances, evidence, fears), mid-session reflection at minute ~10–12
- Gap-fill missing screens in `OnboardingPage.jsx`
- File: `changepreneurship-enhanced/src/pages/OnboardingPage.jsx`
- Backend: `changepreneurship-backend/src/routes/onboarding_v1.py`

**A-2: Build FirstSnapshotService**
- New service: `changepreneurship-backend/src/services/first_snapshot_service.py`
- Input: onboarding answers
- Output: `{starting_point, founder_readiness_signal, idea_clarity_signal, evidence_signal, main_risk, recommended_next_step, what_not_to_do_yet}`
- Must use `path_decision_engine.py` for routing signals
- Must use `phase1_rule_engine.py` for readiness signals
- Must store as VOS record (type `FIRST_SNAPSHOT`)
- Expose at `/api/v1/onboarding/snapshot`

**A-3: First Snapshot UI card**
- New component: `changepreneurship-enhanced/src/components/assessment/FirstSnapshotCard.jsx`
- Shown at end of onboarding flow
- Shown again at re-entry (fetched from API)
- Uses status labels not raw numbers
- Shows "what NOT to do yet" prominently

**Estimated effort:** 3–5 days

---

### SPRINT B: Sector Classification System (CEO §6.3)
**Priority:** Critical — blocks benchmark accuracy, professional-review triggers, routing.

**B-1: SectorProfile model**
- New file: `changepreneurship-backend/src/models/sector_profile.py`
- Fields: `id`, `sector_family_code`, `display_name`, `launch_tier` (1–5), `risk_overlays` (json), `professional_review_triggers` (json), `high_capital_flag`, `benchmark_confidence`, `freshness_rules` (json), `dashboard_priority_modules` (json), `official_sector_codes` (json)
- Seed with 25 sector families from CEO §6.3

**B-2: SectorClassificationService**
- New file: `changepreneurship-backend/src/services/sector_classification_service.py`
- `classify_from_text(text: str) -> List[str]` — keyword-based initial classification
- `classify_from_answers(answers: dict) -> SectorProfile` — from onboarding/phase 1
- `get_routing_overlays(sector_code: str) -> dict` — routing adjustments for this sector
- `get_professional_review_triggers(sector_code: str) -> List[str]` — when to force professional review
- Integration with `path_decision_engine.py` (sector overlays modify routing priorities)

**B-3: FounderTypeOverlayService (extend UserTypeDetectionService)**
- Extend `user_type_detection_service.py` from 6 types → 30 founder type overlays
- Each overlay is non-exclusive (user can have multiple)
- Overlays drive: routing adjustments, benchmark selection, tone, required support
- Priority overlays to implement first: Non-technical founder, Low-resource founder, Corporate-transition founder, Overconfident/under-validated founder, Returning founder
- Store multiple overlays on `User` model as JSON array

**B-4: Venture model sector fields**
- Add `sector_family_code`, `founder_type_overlays`, `business_model_type`, `capital_intensity`, `is_regulated_sector` to `Venture` model (migration required)
- Expose at `/api/v1/venture-profile`

**Estimated effort:** 4–6 days

---

### SPRINT C: Longitudinal Outcome System (CEO §6.4)
**Priority:** Critical for KPI measurement — needed for investor credibility and product learning.

**C-1: Outcome data models**
- New file: `changepreneurship-backend/src/models/venture_outcome.py`
- Models:
  - `UserBaselineRecord` — demographics, employment, runway category, debt, skill profile, support network, motivation type, founder type overlays
  - `VentureBaselineRecord` — sector, business model, venture type, capital intensity, regulation, stage at entry, existing traction
  - `BehaviourBaselineRecord` — phases started/completed, tasks, evidence, warnings triggered, AI actions used
  - `ExitSnapshotRecord` — phase, completion state, documents generated, revenue status, contacts made, reason for leaving, follow-up permission
  - `FollowUpRecord` — timestamp, follow_up_type (30d/90d/6m/1y/3y/5y/10y), venture_status, revenue_range, debt_level, bankruptcy_flag, harm_flags, user_reported
  - `OutcomeRecord` — final classification (Active/Paused/Pivoted/Closed-Responsibly/Closed-With-Harm/Bankruptcy/Prevented-Harm)
  - `HarmPreventionRecord` — type of harm prevented, warning that triggered it, alternative action taken

**C-2: LongitudinalOutcomeService**
- New file: `changepreneurship-backend/src/services/longitudinal_outcome_service.py`
- `create_baseline(user_id)` — called at onboarding completion
- `create_exit_snapshot(user_id, reason)` — called on: subscription cancel, 180d inactivity, venture archive, manual mark-as-launched/stopped
- `schedule_followup(user_id, follow_up_type)` — creates follow-up record for email/in-app
- `record_followup_response(user_id, follow_up_type, data)` — stores response
- `classify_outcome(user_id)` — classifies user into one of 15 outcome categories
- `detect_prevented_harm(user_id)` — checks if user avoided a flagged action

**C-3: Outcome API routes**
- New file: `changepreneurship-backend/src/routes/outcomes.py`
- `GET /api/v1/outcomes/baseline` — get baseline record
- `POST /api/v1/outcomes/followup` — submit follow-up response
- `GET /api/v1/outcomes/my-journey` — user-facing timeline

**C-4: Alumni dashboard block**
- New component: `changepreneurship-enhanced/src/components/dashboard/AlumniOutcomeBlock.jsx`
- Shows: current venture status, last updated, follow-up due date, one-click status update form
- Optional: annual update link with incentive text

**C-5: Consent for long-term data**
- Extend `ConsentSettingsPage.jsx` with long-term outcome tracking consent option
- Store in `data_consent_log.py` model
- Required before baseline record is created

**Estimated effort:** 6–8 days

---

### SPRINT D: CRM & Opportunity Pipeline (VOS Modules 5 & 7)
**Priority:** High — needed for outreach execution and opportunity management.

**D-1: ContactRecord model**
- New file: `changepreneurship-backend/src/models/contact_record.py`
- Fields: `venture_id`, `name`, `email`, `phone`, `relationship_type` (mentor/customer/investor/partner/co-founder/advisor/freelancer/other), `contact_source`, `first_contact_date`, `last_contact_date`, `contact_count`, `outreach_status`, `response_received`, `notes`, `priority`

**D-2: CRMService**
- New file: `changepreneurship-backend/src/services/crm_service.py`
- `add_contact()`, `update_contact()`, `log_interaction()`, `get_contact_pipeline()`, `get_stale_contacts(days=30)`, `flag_mentor_candidates()`, `flag_co_founder_candidates()`
- Integration with `action_queue_worker.py` — when outreach is executed, log interaction automatically
- Integration with `reentry_service.py` — stale mentor/customer contacts appear in re-entry check

**D-3: OpportunityRecord model**
- New file: `changepreneurship-backend/src/models/opportunity_record.py`
- Fields: `venture_id`, `opportunity_type` (grant/investor/partnership/customer/accelerator/program/marketplace), `name`, `source`, `status` (identified/pursuing/applied/won/lost/expired/archived), `deadline`, `estimated_value`, `notes`, `action_id` (FK to user_action)

**D-4: OpportunityPipelineService**
- New file: `changepreneurship-backend/src/services/opportunity_pipeline_service.py`
- `add_opportunity()`, `update_status()`, `archive_expired()`, `get_pipeline()`, `get_urgent_deadlines(days=14)`
- Auto-archive when deadline passes (cron/celery task or on-demand check)

**D-5: CRM + Pipeline routes**
- New file: `changepreneurship-backend/src/routes/crm.py`
- CRUD endpoints for contacts and opportunities
- Register in `main.py`

**D-6: CRM UI**
- Extend `ActionCenterPage.jsx` with contacts list and pipeline view, OR
- Create `CRMPage.jsx` + `OpportunityPipelinePage.jsx`
- Add to `App.jsx` routes and `SideNav.jsx`

**Estimated effort:** 5–7 days

---

### SPRINT E: Financial Runway Model (VOS Module 9)
**Priority:** High — financial readiness is the #1 hard blocker per CEO spec.

**E-1: FinancialRunwayRecord model**
- New file: `changepreneurship-backend/src/models/financial_runway.py`
- Fields: `user_id`, `monthly_income`, `monthly_fixed_costs`, `monthly_variable_costs`, `savings`, `debt_total`, `debt_monthly_repayment`, `runway_weeks`, `last_updated`, `confidence`, `notes`
- Runway calculation: `savings / (fixed_costs + variable_costs - income)`
- Staleness: flag if `last_updated` > 28 days ago

**E-2: FinancialRunwayService**
- New file: `changepreneurship-backend/src/services/financial_runway_service.py`
- `update_runway(user_id, data)` — update and recalculate
- `get_runway_status(user_id)` — returns current status (Current/Stale/Expired) + block signals
- `get_block_signals(user_id)` — returns list of actions blocked by current runway
- Integration with `path_decision_engine.py` — runway status feeds routing priority #2
- Integration with `phase_gate_evaluator.py` — runway gating for phases requiring spend

**E-3: Financial health widget**
- Extend `ExecutiveSummaryDashboard.jsx` or `Dashboard.jsx` with a financial health card
- Show: runway_weeks, status (Current/Stale), last_updated, blocked_actions list
- Link to update form

**Estimated effort:** 3–4 days

---

### SPRINT F: Score Freshness & History (CEO §6.2)
**Priority:** High — without this, scores are misleading after inactivity.

**F-1: ScoreHistoryRecord model**
- New file: `changepreneurship-backend/src/models/score_history.py`
- Fields: `user_id`, `dimension_name`, `previous_status`, `new_status`, `previous_score`, `new_score`, `confidence_level`, `freshness_state`, `change_reason`, `change_source`, `evidence_used`, `affected_outputs`, `user_confirmed`, `timestamp`

**F-2: ScoreFreshnessService**
- New file: `changepreneurship-backend/src/services/score_freshness_service.py`
- `get_freshness_state(dimension, last_updated, sector_code)` — returns Current/Aging/Stale/Expired
- `reduce_confidence(dimension, days_stale)` — confidence decay without score change
- `cascade_document_staleness(dimension, new_state)` — updates document readiness
- `get_trend(user_id, dimension)` — improving/declining/stable/volatile/unknown
- Sector-aware freshness rates (CEO §6.2.17 — AI/software ages faster than local service)
- Integration with `reentry_service.py` — deepens staleness detection
- Integration with `venture_state_service.py` — expose freshness in venture state API

**F-3: Score history UI**
- Add score history timeline per dimension to a dimension detail view
- Show: current status, confidence level, trend icon, last updated, reason for last change
- Separate panel for "what changed and why" per stale score

**Estimated effort:** 4–5 days

---

### SPRINT G: Commitment Gates (CEO §3.7)
**Priority:** High — prevents irreversible harm for high-stakes decisions.

**G-1: CommitmentGate model**
- New file: `changepreneurship-backend/src/models/commitment_gate.py`
- Gate types: QUIT_JOB / INCORPORATE / TAKE_LOAN / ACCEPT_INVESTMENT / HIRE_PERSON / SIGN_LEASE / BUY_INVENTORY / PAY_FOR_DEVELOPMENT / LAUNCH_PUBLICLY / COLLECT_PERSONAL_DATA / ENTER_REGULATED_SECTOR / SEND_PITCH_DECK / ACCEPT_DONATIONS
- Warning levels: 1=Info → 2=Advisory → 3=Soft Block → 4=Hard Block → 5=Hard Stop
- Gate conditions: check runway, phase completion, blockers, sector restrictions

**G-2: CommitmentGateService**
- Extend or separate from `venture_safety_guidance_service.py`
- `evaluate_gate(user_id, gate_type)` — returns level + reason + unlock condition + what remains allowed
- Each gate checks relevant dimensions and emits CEO-style message
- Integration with `path_decision_engine.py` (hard blocks bubble up to routing priority)

**G-3: Commitment gate UI modal**
- New component: `CommitmentGateModal.jsx`
- Triggered when user marks a high-stakes action in action center
- Shows: gate type, level, reason, consequence, allowed path, unlock condition
- CEO tone: direct, calm, non-shaming, action-oriented

**Estimated effort:** 3–4 days

---

### SPRINT H: Not-Ready Tracks (CEO §4.8)
**Priority:** Medium — prevents users from being stuck with no path forward.

**H-1: Preparation track definitions**
- Extend `venture_safety_guidance_service.py` with 9 named tracks
- Each track has: name, description, specific_tasks (list), estimated_duration, what_remains_allowed, unlock_condition
- Tracks: FINANCIAL_STABILIZATION / TIME_CAPACITY_REBUILDING / PERSONAL_STABILITY_BURNOUT_PREVENTION / IDEA_CLARIFICATION / MARKET_VALIDATION / MENTOR_ADVISOR / PROFESSIONAL_REVIEW / FOUNDER_IDEA_FIT_REWORK / ACCOUNTABILITY_RESET

**H-2: Track task generation**
- Each track generates specific tasks in `user_action_service.py`
- Tasks are phase-appropriate and tied to the unlock condition
- Task completion triggers re-evaluation of the blocker

**H-3: Track UI**
- Show active preparation track prominently in dashboard
- Show track name, current task, unlock condition, estimated time remaining
- When unlock condition is met, show "ready to return to main flow" message

**Estimated effort:** 3–4 days

---

### SPRINT I: Benchmark Intelligence Depth (CEO §6.3)
**Priority:** Medium — improves guidance quality, needed for investor credibility.

**I-1: BenchmarkRecord model**
- New fields/model for benchmark data keyed by sector + founder_type + phase + dimension
- Benchmark confidence labels stored per benchmark entry
- Minimum data maturity thresholds: 20 comparable cases = directional, 100 = moderate, 500 = strong

**I-2: BenchmarkDisplayService**
- Extend `benchmark_intelligence_service.py`
- `get_comparison(user_id, dimension)` — returns comparison text with confidence label
- Use founder-type + sector-family + phase combination for comparison group
- Always return confidence label with every benchmark
- Format: "Based on [X comparable users in this category]..." — never "you are behind"

**I-3: Benchmark display component**
- Extend dimension detail view to show peer context with confidence label
- Show: "Compared with [similar founders at this stage], your X is [above/at/below] the typical threshold for [action]"
- Show benchmark confidence label (Directional/Moderate/Strong)

**Estimated effort:** 3–4 days

---

### SPRINT J: Frontend Completeness Pass (CEO §3, §5)
**Priority:** Medium — polish existing UI to match CEO spec.

**J-1: Re-entry experience UI**
- When user returns after 7+ days, show re-entry check before dashboard
- Display stale items from `reentry_service.py` as a checklist
- CEO requirement: show where they left off, what changed, what's still valid, what needs review, blockers, recommended next action, what NOT to do yet
- Component: `ReentryCheckPage.jsx` or modal overlay

**J-2: "What Not To Do Yet" component**
- Ensure `venture_safety_guidance_service.py` output is prominently displayed
- Not hidden in a settings page — shown in dashboard as a persistent card
- CEO: this must be part of every snapshot and re-entry check

**J-3: Reroute message display**
- When `path_decision_engine.py` returns a non-CONTINUE route, show CEO-spec reroute message:
  *"I am not sending you to [next normal step] yet. Based on [signal], the more responsible next step is [action]. This matters because [reason]..."*
- Component: `RerouteMessageCard.jsx`
- Integration: all phase form components should check routing state before showing next question

**J-4: Score communication cards (CEO §6.1)**
- Every low-score display must use 6-part format: Status label, Dimension, Reason, Consequence, Allowed path, Unlock action
- Check all phase feedback components for compliance
- No raw numbers as primary message for sensitive dimensions

**J-5: Dashboard dimension table with freshness**
- Add a compact dimension health table to the main dashboard
- Columns: Dimension | Status | Freshness | Confidence | Primary Action
- Links to detailed view per dimension

**Estimated effort:** 4–6 days

---

### SPRINT K: Operating Rhythm / 90-Day Plan (VOS Module 22)
**Priority:** Medium-Low — improves engagement and momentum.

**K-1: OperatingRhythmService**
- New file: `changepreneurship-backend/src/services/operating_rhythm_service.py`
- `generate_90_day_plan(user_id)` — creates 90-day goal list from current phase + readiness state
- `get_weekly_tasks(user_id)` — returns 3–5 tasks for current week
- `record_weekly_checkin(user_id, completed_task_ids)` — logs completion, updates meaningful activity
- `check_quarterly_review(user_id)` — triggers re-evaluation after 90 days
- Integration with `meaningful_activity_service.py` — weekly rhythm = WAU signal

**K-2: 90-day plan UI**
- Extend `OperatingModePage.jsx` with 90-day plan display
- Weekly task list with completion checkboxes
- Progress toward 90-day goals
- Quarterly review prompt when period ends

**Estimated effort:** 3–4 days

---

## 7. Suggested Sprint Order

Based on CEO priority rules (Safety → Financial → Routing → Evidence → Business Model → Operations):

| Sprint | Theme | Blocks |
|--------|-------|--------|
| **A** | First Session Experience | Onboarding completion + First Snapshot | New users experience this immediately |
| **B** | Sector & Founder Type System | Benchmark accuracy + professional-review triggers |
| **C** | Longitudinal Outcome System | Primary KPI measurement |
| **D** | CRM & Opportunity Pipeline | Outreach execution + opportunity management |
| **E** | Financial Runway Model | Hard blocker #1 data source |
| **F** | Score Freshness & History | Prevents stale scores from blocking wrongly |
| **G** | Commitment Gates | Irreversible harm prevention |
| **H** | Not-Ready Tracks | User experience when blocked |
| **I** | Benchmark Intelligence | Peer comparison quality |
| **J** | Frontend Completeness | CEO spec compliance for all users |
| **K** | Operating Rhythm | Engagement and momentum |

---

## 8. Known Technical Risks

### 8.1 Test Coverage on New Models
Any new model (ContactRecord, OpportunityRecord, FinancialRunwayRecord, LongitudinalOutcomeRecord) will require:
- Migration file in `migrations/`
- Unit tests in `tests/`
- Seeding in `seed_database.py` or `test_data_generator.py`

### 8.2 Path Decision Engine Wiring
Before building new features that route users, verify that `path_decision_engine.py` output is actually consumed by the frontend. If the engine runs but the frontend doesn't use the routing decision, all routing logic is dead code.

**Verify:** Does `StrategyEnginePage.jsx` call `/api/v1/routing` and block/redirect based on the response? Does every phase form component check routing state before displaying the next question?

### 8.3 Onboarding vs. Assessment Overlap
There appear to be two paths: `OnboardingPage.jsx` and `AssessmentPage` (Phase 1 Form). These may duplicate or conflict. The CEO spec is clear: there is a 10–15 minute first session (onboarding) that generates a first snapshot, followed by deeper phases. Verify the user flow is clean and not double-collecting the same answers.

### 8.4 Migration Debt
Any sprint adding new models needs to ensure `wait_for_db.py`, `migrate_upgrade.py`, and Docker entrypoint run migrations cleanly. Test with `docker compose up -d --build backend`.

### 8.5 Data Privacy for Longitudinal Tracking
CEO §6.4 has strict privacy requirements for long-term data. Before Sprint C goes to production:
- Consent must be explicit and stored in `data_consent_log.py`
- Outcome records must be anonymizable
- GDPR-compliant deletion must be possible
- Revenue/debt data must use ranges, not exact figures
- Sensitive fields (mental health signals, bankruptcy) require extra protection

---

## 9. Quick Wins (Can Do in 1–2 Days Each)

These are low-effort, high-visibility improvements aligned with the CEO spec:

1. **Add "what NOT to do yet" card to dashboard** — call existing `venture_safety_guidance_service.py` and display output in a persistent dashboard card
2. **Add reroute message display** — when `path_decision_engine.py` returns non-CONTINUE, show reroute message using CEO template
3. **Add freshness labels to existing score displays** — show "Last updated X days ago" + Current/Stale state next to all dimension scores
4. **Extend user type detection to include Non-Technical and Low-Resource overlays** — two of the most common patterns, easy to add to `user_type_detection_service.py`
5. **Add benchmark confidence labels** — to any existing benchmark comparison, add "Directional" or "General" label until real peer data accumulates
6. **Re-entry check modal** — surface `reentry_service.py` stale items as a modal on login after 7+ days
7. **Add sector field to onboarding** — collect sector_family during onboarding so sector-aware routing can begin immediately

---

## 10. Files to Read Before Each Sprint

### Sprint A (First Session)
- `changepreneurship-enhanced/src/pages/OnboardingPage.jsx` (full)
- `changepreneurship-backend/src/routes/onboarding_v1.py` (full)
- CEO doc lines 432–1,432 (§3.1–3.2 first session detail)

### Sprint B (Sector System)
- `changepreneurship-backend/src/services/user_type_detection_service.py` (full)
- `changepreneurship-backend/src/models/venture.py` (full)
- CEO doc lines 16,000–16,412 (§6.3 full sector and founder type list)

### Sprint C (Longitudinal)
- `changepreneurship-backend/src/models/data_consent_log.py` (full)
- `changepreneurship-backend/src/models/vos_records.py` (full — understand record pattern)
- CEO doc lines 19,000–19,252 (§6.4 longitudinal outcome system)

### Sprint D (CRM)
- `changepreneurship-backend/src/services/action_queue_worker.py` (understand outreach execution)
- `changepreneurship-backend/src/models/external_connection.py` (understand existing contact model)
- `changepreneurship-enhanced/src/pages/ActionCenterPage.jsx` (understand current action center UI)

### Sprint E (Financial Runway)
- `changepreneurship-backend/src/services/phase_gate_evaluator.py` (understand how financial blocks are evaluated)
- `changepreneurship-backend/src/services/path_decision_engine.py` lines 1–120 (priority routing for financial)

---

*End of review. This document is auto-generated from CEO spec §§1–6 vs. codebase inventory and should be updated after each sprint.*
