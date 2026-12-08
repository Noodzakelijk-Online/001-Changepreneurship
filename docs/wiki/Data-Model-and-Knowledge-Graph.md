# Data Model and Knowledge Graph

Changepreneurship persists venture state in **PostgreSQL 18.6** across `35` SQLAlchemy model modules and `67` Alembic migrations, then interprets that state through three deterministic layers: **VentureStateService (`44` components)**, **CKPG v3.0 (`35` canonical facts + reactive propagation)**, and **DerivedFormulaEngine (`9` quantitative calculators)**.

---

## 1. SQLAlchemy Data Model Map (`src/models/` — 35 Modules)

| Domain | Model Modules (`changepreneurship-backend/src/models/`) | What They Persist |
| --- | --- | --- |
| **Users, Identity & Teams** | `assessment.py` (`User`, `Assessment`, `PhaseProgress`), `workspace.py`, `founder_profile.py`, `external_connection.py` | Founder accounts, sessions, `FounderReadinessProfile`, workspace team memberships/invitations, Fernet-encrypted external connections. |
| **Onboarding & Phases 1–7** | `onboarding.py`, `market_research.py`, `business_pillars.py`, `concept_testing.py`, `business_development.py`, `prototype_testing.py`, `startup_growth.py` | Intake snapshots, Step 0 readiness, and structured phase answers for all 7 phases. |
| **Venture Brain & Records** | `venture.py`, `venture_record.py`, `venture_outcomes.py`, `vos_records.py`, `ecosystem.py`, `benchmark_data.py` | 44 persisted venture components (`venture_component_specs.py`), `AssumptionRecord`, `EvidenceRecord`, `RiskRecord`, `DecisionRecord`, longitudinal outcomes, benchmark records. |
| **MVP Journey & Metrics** | `mvp_infrastructure.py`, `mvp_logic.py`, `mvp_metrics.py`, `mvp_success_metrics.py` | Journey path decisions, readiness signals, and milestone tracking. |
| **Actions & Sandboxes** | `user_action.py`, `legacy_action_migration.py`, `commitment_gate.py`, `sandbox_execution_log.py`, `sandbox_receipt.py`, `notification.py`, `email_send_log.py` | Human-approved outbound `UserAction` queue, commitment gates, sandbox execution receipts, SMTP send/suppression logs, durable inbox reminders. |
| **AI, Credits & Compliance** | `ai_execution.py`, `credits.py`, `subscription.py`, `data_consent_log.py`, `owner_audit_event.py`, `owner_http_operation.py`, `account_erasure_receipt.py` | AI pre-estimates/reservations/settlements, `2.5×` credit ledger entries, spend caps, append-only GDPR consent and audit trails, account erasure receipts. |

---

## 2. Canonical Venture State & 44-Component Venture Brain

- **Single Source of Truth (`src/services/venture_state_service.py` & `phase_gate_evaluator.py`)**: Computes `phase_gates`, `blockers`, `next_required_action`, and `not_ready_for` rules server-side.
- **6 Canonical Phase Statuses**:
  1. `NOT_STARTED`
  2. `IN_PROGRESS`
  3. `DRAFT_COMPLETE` *(100% of form answers saved, but unvalidated — never unlocks downstream phases)*
  4. `VALIDATED_COMPLETE` *(form 100% + required artifact + fresh `DIRECT` or `BEHAVIORAL` evidence — unlocks next phase)*
  5. `BLOCKED` *(stopped by hard safety, legal, compliance, or financial-survival rule)*
  6. `STALE` *(an upstream assumption or evidence item changed, requiring review)*
- **44 Venture Brain Components (`src/data/venture_component_specs.py`)**: Organized across 9 categories (`foundation`, `governance`, `market`, `strategy`, `value`, `access`, `operations`, `enablers`, `viability`, `assurance`, `evolution`) from `venture_identity` and `purpose_mission_vision` through `economic_model`, `legal_compliance`, `scaling_lifecycle`, `physical_footprint`, and `industry_modules`.

---

## 3. CKPG v3.0 — Canonical Knowledge & Propagation Graph

Implemented in `src/services/knowledge_graph_engine.py` paired with `src/data/knowledge_graph_schema.py`, **CKPG v3.0** unifies Onboarding (Step 0), Assessment Phases 1–7, the Dual-Axis Venture Tree, the 10-Step Online Blueprint (`81` checks), and the 19-Chapter Encyclopedia (`32` matrices, `19` procedures, `50` formulas) so an output from question **X** feeds downstream **Y** and **Z**.

```mermaid
flowchart TD
    Step0["Step 0 Founder Fit + Phases 1-7 Answers"] --> Facts["35 Canonical Facts (FACT_*)"]
    Facts --> Formulas["DerivedFormulaEngine (9 Calculators)"]
    Facts --> Rules["Venture Playbook & 19-Chapter Knowledge"]
    Facts --> Watermarks["Phase Save SHA-256 Fact Watermarks"]
    Watermarks -->|"Upstream fact X hash changed"| Stale["Non-Overwriting Reactive Stale Ripple"]
    Stale -->|"Marks stale_review_needed"| UI["UI Drift Alerts & /impact-preview"]
    Facts --> Slice["build_ai_graph_slice() (<=2500 chars)"]
    Formulas --> Slice
    Slice --> AI["AIContextBuilder Prompt Injection"]
```

### The 35 Canonical Facts (`knowledge_graph_schema.py`)
1. **Founder & Fit (`Step 0` / `P1`)**: `FACT_STEP0_FOUNDER_FIT`, `FACT_WEEKLY_CAPACITY`, `FACT_FOUNDER_SKILLS`, `FACT_MOTIVATION_RISK`, `FACT_PRIMARY_FEAR`, `FACT_ENTRY_ROUTE`, `FACT_BUSINESS_TYPES`.
2. **Problem, Sector & Strategy (`P1`–`P2`)**: `FACT_CORE_PROBLEM`, `FACT_PROBLEM_SEVERITY`, `FACT_SECTOR_FAMILY`, `FACT_COMPETITIVE_LANDSCAPE`, `FACT_MARKET_POSITIONING`.
3. **Buyer, Value & Offer (`P3`, `P5`)**: `FACT_TARGET_BUYER`, `FACT_TARGET_SEGMENTS`, `FACT_SEGMENT_PRIORITY`, `FACT_VALUE_PROPOSITION`, `FACT_USP`, `FACT_ONLINE_ARCHETYPE`, `FACT_SITE_GOAL_MODEL`.
4. **Economics & Growth (`P4`, `P6`)**: `FACT_REVENUE_MODEL`, `FACT_UNIT_ECONOMICS`, `FACT_MONTHLY_ORDER_VOLUME`, `FACT_ACQUISITION_CHANNELS`, `FACT_SITE_TRAFFIC_PAYLOAD`, `FACT_LAUNCH_TIMELINE`.
5. **Cash, Legal, Validation & Risk (`P1`–`P7`)**: `FACT_RUNWAY_AND_CASH`, `FACT_FUNDING_STRATEGY`, `FACT_FINANCIAL_PROJECTIONS`, `FACT_HOME_OFFICE_ASSETS`, `FACT_LEGAL_REGULATORY_IP`, `FACT_ENTITY_AND_TAX`, `FACT_PAYMENT_AND_COMPLIANCE`, `FACT_VALIDATION_EVIDENCE`, `FACT_CONVERSION_FUNNEL`, `FACT_RISK_REGISTER`.

### Core Engine Methods & Invariants (`KnowledgeGraphEngine`)
- `evaluate_graph(user_id, venture_id)` — Evaluates all 35 facts, computes downstream consumer links, evaluates the 9 formulas, detects cross-phase contradictions, and identifies stale nodes.
- `get_node_context_packet(user_id, node_id)` — Feeds the Assessment UI (`Review an earlier answer` / `SmartQuestionNavigator`) with upstream fact summaries and downstream impact hints without cluttering end-user question prompts with raw system metadata.
- `preview_change_impact(user_id, fact_id, ...)` — Previews which downstream phases and calculators will require review before committing a pivot.
- `record_phase_save_watermarks(...)` & `acknowledge_stale(...)` — Stores SHA-256 fact hashes (`fact_hashes`) on phase saves.
- **Non-Overwriting Stale-Ripple Invariant**: When fact `X` changes, CKPG **never** silently overwrites founder-authored text in downstream phases `Y` or `Z`. Instead, downstream consumers are flagged `stale_review_needed` until the founder reviews/regenerates or explicitly acknowledges them.

---

## 4. Executable Derived Formula Engine (`derived_formula_engine.py`)

`DerivedFormulaEngine.evaluate()` calculates `9` deterministic financial and online-venture formulas directly from canonical inputs:

| Formula ID | Calculation Domain | Primary Source Framework |
| --- | --- | --- |
| `FX_RUNWAY_NET_BURN` | Monthly net burn vs. available cash runway buffer | Step 0 / Phase 1 Survival Guard |
| `FX_PRO_MERCHANT_41_UNIT_BREAKEVEN` | Merchant processing & per-unit contribution break-even | *Starting an Online Business For Dummies* (Ch. 10 / 41-style unit check) |
| `FX_EFMD_PRICE_CUT_EROSION` | Margin & required volume multiplier after discounting price | EFMD Venture Strategy |
| `FX_LTV_CAC_RATIO` | Customer Lifetime Value vs. Customer Acquisition Cost & payback | SaaS / Venture Pillars (`P4`) |
| `FX_Q4_SEASONAL_RESERVE` | Working-capital seasonal reserve buffer | Retail / E-Commerce Blueprint |
| `FX_HOSTING_BANDWIDTH_TIER` | Infrastructure bandwidth & scaling tier estimate | Online Business Ch. 8–10 |
| `FX_CPM_VS_CPC_BREAKEVEN` | Paid traffic CPM vs. CPC break-even conversion threshold | Online Marketing Ch. 13–15 |
| `FX_CONVERSION_AND_PLAN_VS_ACTUAL` | Visitor-to-buyer conversion variance (`plan` vs. `actual`) | Analytics Ch. 16–17 |
| `FX_HOME_OFFICE_AND_DEPRECIATION` | Workspace tax deduction ratio & equipment depreciation baseline | Operations & Tax Ch. 18–19 |

---

## 5. Dual-Axis Venture Tree & 19-Chapter Blueprint (`venture_tree_engine.py`)

`VentureTreeEngine` combines two axes and feeds both `AIContextBuilder` and `VentureTreeExplorer.jsx`:
- **Track A (`F1..F8`)**: Founder Readiness & Sustainability (capacity, runway, execution habits, domain fit).
- **Track B (`B0..B10`)**: Business Architecture & 10-Step Online Business Launch Blueprint (`81` verifiable launch checks) + `19`-Chapter Encyclopedia (`32` decision matrices, `19` procedures, `50` formulas in `src/data/online_business_chapters_kb.py`) + Failure Pattern Rules (`FAILURE_PATTERN_RULES`).

---

**Related Wiki Pages:** [API Reference and Request Lifecycle](./API-Reference-and-Request-Lifecycle.md) · [AI Engine, Guardrails, and Credits](./AI-Engine-Guardrails-and-Credits.md) · [Frontend Architecture and UI System](./Frontend-Architecture-and-UI-System.md)
