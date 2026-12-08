# Core Features and Workflows

Changepreneurship structures founder work around three operational questions: **What decision matters now? What evidence would help? What should happen next?**

Per `dev/FEATURES.md` (`2026-11-25` baseline against `main`), the platform tracks **80 functional user capabilities**: **25 Working end-to-end locally**, **5 Partial / requiring manual or live acceptance**, **46 Planned in the open backlog**, and **4 Intentionally Not Automated** for safety, legal, or GDPR reasons.

## End-to-End Founder Lifecycle

```mermaid
stateDiagram-v2
    [*] --> PublicStressTest: "60s Checkup (0 credits)"
    PublicStressTest --> GuidedIntake: "7-Question FirstSnapshot"
    GuidedIntake --> PhaseJourney: "Phases 1-7 + 44 Components"
    PhaseJourney --> DraftComplete: "Form 100% (Unvalidated)"
    DraftComplete --> EvidenceLedger: "Add DIRECT or BEHAVIORAL Proof"
    EvidenceLedger --> ValidatedComplete: "PhaseGateEvaluator Pass"
    ValidatedComplete --> ActionCenter: "Human-Approved Outreach / Blueprints"
    ActionCenter --> OutcomeFollowUp: "Response and State Recomputation"
    OutcomeFollowUp --> PhaseJourney: "Cascade Invalidation or Next Phase"
```

---

## 1. Implemented & Working End-to-End (Local Verification)

These 25 capabilities are implemented across the Flask backend, PostgreSQL schema, and React SPA and verified in local unit/E2E suites (`dev/FEATURES.md`):

- **Public Discovery, Step 0 & Intake (`ONB-01`–`ONB-04`)**:
  - Bilingual (`EN`/`NL`) landing and pricing showcase (`LandingPage.jsx`, `PricingPage.jsx`, plus GitHub Pages `/docs`) explaining that **AI executes the heavy lifting** while the founder steers top-level direction under `2.5×` prepaid credits with zero subscriptions.
  - Account-free 60-second pre-signup stress test (`PreSignupSnapshotWidget.jsx`, `onboarding_v1.py`) emitting risk, phase route, `ai_execution_plan`, and `founder_direction_needed`, paired with interactive deliverables (`SampleDeliverablesShowcase.jsx`).
  - **Step 0 Entrepreneurial Readiness** (`FounderReadinessStep0.jsx`, `step0_founder_fit_service.py`, `GET/POST /api/v1/step0/founder-fit`) assessing whether the founder has capacity/runway to undertake entrepreneurship before Phase 1 (`FACT_STEP0_FOUNDER_FIT`).
  - Guided intake (`OnboardingPage.jsx`, `first_snapshot_service.py`) generating a deterministic `FounderReadinessProfile` and initial risk items.
- **7-Phase Venture Journey, Answer Coach & CKPG v3.0 (`JRN-01`–`JRN-04`)**:
  - Resumable, owner-scoped workflows for **Self-Discovery**, **Idea Discovery**, **Market Research**, **Business Pillars**, **Product Concept Testing**, **Business Development**, and **Business Prototype Testing** (`App.jsx`, `assessment.py`, `phase1.py`–`phase7.py`).
  - **Active Answer Coach (`AnswerCoachPanel.jsx`, `answer_coach_service.py`, `POST /api/v1/assessment/answer-coach`)** + **Smart Question Navigator (`SmartQuestionNavigator.jsx`)** so founders who get stuck get structured clarity coaching and 1-click question navigation (internal `Feeds:` cross-phase tags stay hidden from end-user question cards).
  - **CKPG v3.0 Knowledge Propagation (`knowledge_graph_engine.py`, `derived_formula_engine.py`)** linking `35` canonical facts and `9` executable calculators across Step 0, Phases 1–7, the Dual-Axis Venture Master Tree (`VentureTreeExplorer.jsx`), and the 19-chapter Online Launch Blueprint (`VentureBlueprintPage.jsx`). Changing upstream fact `X` triggers non-overwriting `STALE` ripple warnings downstream.
  - Strict `PhaseGateEvaluator` (`src/services/phase_gate_evaluator.py`, `src/utils/phase_access.py`) separating `DRAFT_COMPLETE` from `VALIDATED_COMPLETE`.
  - Post-journey decision compass (`PostJourneyCockpitPage.jsx`, `post_journey.py`) recommending `operations`, `growth`, `funding`, or `stabilization` modes.
- **Venture Brain, Runway & Evidence (`BRN-01`, `BRN-05`, `EVD-01`–`EVD-04`)**:
  - Owner-scoped persistence and dependency graph across **44 venture components** (`VentureBuilderPage.jsx`, `venture_architecture_service.py`).
  - Personal financial survival and runway tracking (`UnifiedDashboard.jsx`, `StartupToolkitPage.jsx`).
  - **Evidence Ledger** (`EvidenceLedgerPage.jsx`, `evidence.py`) with 7 strength tiers (`BELIEF` up to `BEHAVIORAL`, where only fresh `DIRECT` and `BEHAVIORAL` unlock Phase 4+ gates), linked **Assumption Tracker** (`AssumptionTrackerPage.jsx`, `vos.py`), PII-free public micro-surveys (`/public/validation-surveys/<slug>`, `validation_surveys.py`), and deterministic zero-credit interview note extraction + ClamAV-scanned document uploads (`data_import.py`).
- **Action Queue, Blueprints, Toolkit & Governance (`ACT-01`, `AI-05`, `VOS-01`–`VOS-05`, `BIL-01`, `BIL-04`, `OPS-01`–`OPS-02`)**:
  - **Action Center** (`ActionCenterPage.jsx`, `actions.py`) enforcing payload hashes, idempotency, cancellation, and `OPERATOR_SAFETY_STOP` emergency halts.
  - Zero-credit deterministic recommendations (`ai_recommendations.py`, `ai_cost_manager.py`).
  - **Multi-Audience Startup Blueprints** (`VentureProfilePage.jsx`, `audience_document_service.py`, `pdf_renderer.py`) generating tailored HTML/PDF outputs for `founder`, `investor`, `bank_lender`, `grant`, `partner`, and `cofounder`, plus revocable time-bounded share links (`/share/<token>`, `deliverables.py`).
  - **Startup Toolkit** (`StartupToolkitPage.jsx`, `startup_tools.py`): Dutch legal entity selector (*Eenmanszaak*, *BV*, *VOF*, *Stichting* with ~€80k–€90k BV tax crossover logic and 7-step KvK checklist), 48-month co-founder equity/vesting calculator, and 24-month cash runway / `LTV:CAC` simulator.
  - **Prepaid Venture Credits** (`credits.py`, `BillingPage.jsx`, 15 starter credits after email verification, personal monthly spend cap), **Workspace Team** RBAC (`owner`, `admin`, `member`, `reviewer` in `workspaces.py`), **GDPR Data Export & Account Deletion** (`privacy.py`, `PrivacyPage.jsx`), and durable **Notification Inbox** (`notifications.py`, `notification_reminder_worker.py`).

---

## 2. Partial / Manual Verification Required

These 5 capabilities have implemented code paths but still require live external acceptance, UI completion, or final migration cleanup:

| Capability | Current Implementation | What Remains |
| --- | --- | --- |
| **Founder Operating Matrix (`BRN-02`)** | 13 base dimensions, 30 overlays, and 22 macro dimensions render on `VentureProfilePage.jsx`. | Editable/shareable 1-page mentor summary (`#189`). |
| **User SMTP Execution (`ACT-02`)** | `EmailSmtpExecutor` (`email_smtp_executor.py`) works against Mailhog with daily caps and suppression SHA-256 checks. | Live production SMTP verification and guided account-linking UI (`#187`). |
| **Legacy Action Retirement (`ACT-06`)** | `legacy_action_migration.py` and CLI migration command exist in `src/main.py`. | Final route retirement gate sign-off (`#117`). |
| **Metered AI Insights Report (`AI-01`)** | `/api/ai/insights-report` (`ai_routes.py`, `insights_report_service.py`) performs consent check, pre-estimation, reservation, and fallback. | Live Groq provider acceptance test (`#191`). |
| **Stripe Prepaid Checkout (`BIL-02`)** | `billing.py` and `stripe_checkout_service.py` handle one-time iDEAL/card intents, idempotent webhooks, and disputes locally. | Live Stripe acceptance drill (`#198`, `docs/STRIPE_VERIFICATION_RUNBOOK.md`). |

---

## 3. Planned in the Open Backlog

Key capabilities locked in `PROJECT_DIRECTION.md` and `docs/MASTER_PLAN.md` that are **not yet built** (tracked across 46 items in `dev/FEATURES.md` and open Epics):

- **15-Minute Onboarding Wedge (`ONB-05`, `#186`) & 25-Sector Risk Triage (`ONB-06`, `#204`)**: Enforce the `Q1: Y` entry wedge (15-min checkup + 1 approved email action) before unlocking all 44 modules.
- **First-Class Dutch *Stichting* & ANBI Track (`NLD-04`, `[FEAT-STG-01]` / `#226`, `#242`)**: Currently `StartupFormationService` only exposes *Stichting* as a basic dropdown option; full *statuten* checklists, ANBI *beleidsplan* export, grant/subsidy pipelines, and non-profit budgets remain to be built.
- **Agentic Build Mode (`AI-07`, `[FEAT-AI-05]` / `#227`, `#243`, `#244`) & Live 4-Tier AI Router (`AI-02`, `#191`)**: Today `llm_client.py` restricts live calls outside `/insights-report` and `scanner_engine/ai_evaluation.py` returns static data; Agentic Build Mode will actively draft editable plans, financials, GTM, checklists, and decks within `2.5x` spend caps.
- **Live Cross-Component Math Reality-Check (`BRN-09`, `[FEAT-VB-04]` / `#228`, `#245`, `#246`)**: Expand `contradiction_detector.py` beyond 5 Phase-1 heuristics to verify `TAM/SAM/SOM`, pricing, `LTV:CAC`, burn/runway, and legal/ANBI rules deterministically.
- **Launch-Readiness Handover Boundary (`VOS-12`, `[FEAT-VOS-03]` / `#229`)**: Enforce graduation export into post-launch operations/bookkeeping (`019-FAB`) without pulling daily bookkeeping into `001`.
- **OAuth 2.0 Email (`#187`), Delivery/Bounce Triage (`#188`), Dataroom Builder (`#220`), 36-Month Scenario Planner (`#216`), Institutional Cohorts (`#195`, `#196`), Full NL/EN Localization (`#199`), Public Trust Center (`#200`), and Prometheus/Grafana/OTel Observability (`#213`)**.

---

## 4. Intentionally Excluded (Never Automated)

1. **Autonomous Outbound Sends, Contracts, or Payments (`ACT-07`)**: Every external action requires explicit user payload-hash approval and a confirmed recipient.
2. **AI Overriding Deterministic Safety/Legal Blockers (`BRN-06`)**: The 9-order deterministic blocker hierarchy and `ProfessionalReviewService` prohibit AI from clearing crisis, legal, or financial-survival blocks.
3. **Auto-Top-Up Subscriptions (`BIL-09`)**: Prepaid wallets use manual one-time Stripe Checkout only; recurring billing or automatic debits are prohibited without an explicit EU/NL payment-law mandate.
4. **GDPR Art. 22 Automated Admission/Subsidy Decisions & Cold Scraping (`OPS-11`)**: Platform scores never act as sole automated grounds for funding/admission, and blind B2B contact scraping is banned.
