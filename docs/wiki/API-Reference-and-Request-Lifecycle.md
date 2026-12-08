# API Reference and Request Lifecycle

The Changepreneurship backend is an **API-only Flask 3 application** (`changepreneurship-backend/src/main.py` with `static_folder=None`) built around `60` registered Flask blueprints. It never serves SPA HTML directly; instead, Caddy (`Caddyfile`) or Vite routes `/api/*` requests to Flask on port `5000`.

---

## 1. End-to-End Request Lifecycle

Every mutating or protected request traverses a deterministic security, consent, and state-propagation pipeline before returning JSON:

```mermaid
sequenceDiagram
    participant UI as "React SPA (apiService)"
    participant Proxy as "Caddy Edge Proxy / Vite"
    participant Route as "Flask Blueprint (/api/v1/*)"
    participant Guard as "Auth + RBAC + Rate Limiter"
    participant Service as "Domain Service Layer"
    participant Graph as "VentureStateService + CKPG v3.0"
    participant DB as "PostgreSQL 18.6"

    UI->>Proxy: HTTPS Request (+ Cookie / Bearer + Idempotency-Key)
    Proxy->>Route: Forward /api/* (ProxyFix x_for=1, x_proto=1, x_host=1)
    Route->>Guard: verify_session_token() + Workspace RBAC + limiter.py
    Guard-->>UI: 401/403/429 if invalid, locked, or rate-limited
    Route->>Service: Validate payload bytes/fields + consent checks
    Service->>DB: Persist domain changes transactionally
    Service->>Graph: Recompute Phase Gates, Formulas, and CKPG Stale Watermarks
    Graph->>DB: Persist VentureState snapshot & risk/action updates
    Graph-->>Route: Canonical JSON envelope
    Route-->>UI: Response (with governance metadata when AI-generated)
```

### Cross-Cutting Request Policies (`src/utils/`)
- **Authentication (`auth.py` → `verify_session_token`)**: Validates session tokens, user suspension/deletion status, and active venture/workspace scoping.
- **Role-Based Access Control (`workspaces.py`, `phase_access.py`)**: Enforces `owner`, `admin`, `member`, and `reviewer` workspace roles and backend phase-unlock gates (`VALIDATED_COMPLETE` required before downstream phases unlock).
- **Rate Limiting (`limiter.py`)**: Redis-backed request throttling on public, auth, assessment, and AI endpoints (`/api/health` is exempt).
- **Idempotency & Payload-Hash Approval (`actions.py`)**: Outbound actions (`UserAction`) compute SHA-256 payload hashes; modifying a drafted email/action invalidates prior approval until the user re-approves the exact payload.
- **GDPR Sensitive-Data Lock (`SensitiveDataConsentRequired` in `ai_context_builder.py`)**: Fails closed if a caller requests founder profile or sensitive assessment slices for AI generation without an active consent record in `DataConsentLog`.

---

## 2. Blueprint Catalog (`src/main.py` — 60 Registered Blueprints)

| Domain | Prefix | Blueprints Registered |
| --- | --- | --- |
| **Core Auth & Users** | `/api/auth`, `/api`, `/api/v1` | `auth_bp`, `user_bp` (registered under both `/api` and `/api/v1` as `user_v1`), `account_bp`, `privacy_bp`, `workspaces_bp` |
| **Public & Step 0 Onboarding** | `/api/v1` | `onboarding_v1_bp` (`/public/onboarding-preview`, `/onboarding/*`), `venture_state_bp` (`/step0/founder-fit`, `/assessment/answer-coach`) |
| **7-Phase Assessment** | `/api/assessment`, `/api/v1`, `/api/enhanced-assessment` | `assessment_bp`, `enhanced_assessment_bp`, `phase1_bp` through `phase7_bp`, `purpose_discovery_bp`, `mind_mapping_bp`, `mind_map_v1_bp`, `value_zone_bp`, `value_zone_v1_bp`, `ai_adoption_bp` |
| **Venture Brain, State & CKPG v3.0** | `/api/v1` | `venture_state_bp` (`/venture/state*`, `/journey/*`, `/venture/tree*`, `/venture/blueprint/*`, `/knowledge-graph/*`), `venture_builder_bp`, `venture_profile_bp`, `venture_cockpit_bp`, `venture_changes_bp`, `venture_outcomes_bp`, `progress_bp`, `routing_bp` |
| **Evidence, VOS & Surveys** | `/api/v1`, `/api/data/import` | `evidence_bp`, `vos_bp`, `validation_surveys_bp`, `data_import_bp` |
| **Actions, Safety & Review** | `/api/v1` | `actions_bp`, `commitment_gate_bp`, `safety_bp`, `prevented_harm_bp`, `professional_review_bp`, `review_queue_bp`, `notifications_bp` |
| **AI & Credits** | `/api/ai`, `/api/v1`, `/`, `/api/mvp/mentor-sources` | `ai_bp`, `ai_recommendations_bp`, `credits_bp`, `billing_bp`, `llm_status` (diagnostics), `mentor_sources_bp` |
| **Deliverables & Startup Toolkit** | `/api/v1` | `deliverables_bp` (`/deliverables/*`, `/export/*`, `/share/*`), `startup_tools_bp`, `growth_strategy`, `project_resources_bp`, `graduation_bp`, `post_journey_bp` |
| **MVP, Analytics & Ops** | `/api/mvp`, `/api/analytics`, `/api/v1` | `mvp_bp`, `mvp_logic_bp`, `analytics_bp`, `metrics_bp`, `institutional_verification_bp`, `system_diagnostics_bp`, `dashboard_bp`, `_sandbox_bp`, `_test_helpers_bp` |

---

## 3. Key Endpoint Reference

### A. Public Discovery & Intake (`onboarding_v1.py`, prefix `/api/v1`)
- `POST /api/v1/public/onboarding-preview` — Account-free, 0-credit deterministic 60-second venture stress-test (`FirstSnapshotService.compute()`). Returns `stage`, `founder_readiness`, `idea_clarity`, `evidence_signal`, `initial_phase_route`, `main_risk`, `recommended_next_step`, `what_not_do_yet`, `is_regulated`, `ai_execution_plan`, and `founder_direction_needed`.
- `POST /api/v1/onboarding/intake` — Authenticated upsert of initial intake snapshot, creates `ONBOARDING` `RiskRecord` rows, and triggers `VentureState` recomputation.
- `GET /api/v1/onboarding/snapshot` / `GET /api/v1/onboarding/state` — Reads current canonical onboarding state.
- `GET /api/v1/onboarding/export` — Exports sanitized HTML/JSON readiness packet respecting Phase Gate blocks (`EXPORT_PHASE_GATE_STATUSES`).

### B. Step 0, Answer Coach & Phases 1–7 (`venture_state.py`, `assessment.py`, `phase1.py`–`phase7.py`)
- `GET /api/v1/step0/founder-fit` & `POST /api/v1/step0/founder-fit` — Loads or persists the **Step 0 Entrepreneurial Readiness** check (*"Is iemand in staat om een ondernemer te zijn?"*) across 8 behavioral/capacity pillars and syncs `FACT_STEP0_FOUNDER_FIT` into CKPG v3.0.
- `POST /api/v1/assessment/answer-coach` — Invokes `AnswerCoachService.coach_answer()` to rewrite vague founder inputs into specific, testable statements with clear follow-up prompts without fabricating customer evidence.
- `GET /api/v1/phase1/report`, `POST /api/v1/phase1/submit`, `POST /api/v1/phase1/runway-update`, `GET /api/v1/phase1/stabilization-plan` (and parallel Phase 2–7 routes under `/api/v1`) — Persist answers per phase and immediately invoke `KnowledgeGraphEngine.record_phase_save_watermarks()`.

### C. Canonical Venture State, Venture Tree & CKPG v3.0 (`venture_state.py`, prefix `/api/v1`)
- `GET /api/v1/venture/state` & `POST /api/v1/venture/state/refresh` — Returns the single-source-of-truth state consumed by `VentureStateContext.jsx` (`phase_gates`, `blockers`, `next_required_action`, `not_ready_for`, `evidence_summary`, `founder_matrix`, `validated_complete_phases`, `draft_complete_phases`).
- `GET /api/v1/journey/context` & `GET /api/v1/journey/prefill/<phase_id>` — Provides upstream dependency summaries and cross-phase prefill suggestions for `phase_id` (`self_discovery`, `idea_discovery`, `market_research`, `business_pillars`, `product_concept_testing`, `business_development`, `business_prototype_testing`).
- `GET /api/v1/venture/tree`, `POST /api/v1/venture/tree/profile-context`, `GET /api/v1/venture/playbook/<node_id>` — Evaluates Track A (`F1..F8`) + Track B dual-axis venture tree and playbook rules.
- `GET /api/v1/venture/blueprint/steps`, `GET /api/v1/venture/blueprint/chapters`, `GET /api/v1/venture/blueprint/chapters/<chapter_ref>` — Exposes the 10-step Online Business Launch Blueprint (`81` checks) and 19-chapter encyclopedia modules (`32` matrices, `19` procedures, `50` formulas).
- `GET /api/v1/knowledge-graph/context` — Full CKPG v3.0 evaluation packet (35 canonical facts, active values, 9 executable formula results, cross-phase contradictions, stale nodes).
- `GET /api/v1/knowledge-graph/node/<node_id>` — Node-scoped context packet (upstream facts fed into this phase/node + downstream consumers affected).
- `POST /api/v1/knowledge-graph/impact-preview` — Simulates what downstream phases, formulas, and facts become affected if a specific canonical fact changes.
- `POST /api/v1/knowledge-graph/acknowledge-stale` — Marks reviewed downstream nodes clean after a founder approves/updates affected sections.

### D. Evidence Ledger, Actions, Deliverables, Toolkit, Billing & GDPR
- **Evidence (`evidence.py`, `/api/v1`)**: `GET/POST /api/v1/evidence` & `/evidence/ledger`, `GET /evidence/gaps`, `POST /evidence/extract-notes` (zero-credit interview note parser).
- **Action Center (`actions.py`, `/api/v1`)**: `GET /actions/pending`, `GET /actions/history`, `POST /actions/propose`, `POST /actions/<id>/approve`, `POST /actions/<id>/reject`, `POST /actions/<id>/cancel`, `POST /actions/<id>/execute`, `POST /actions/<id>/outcome`.
- **Deliverables & Share Links (`deliverables.py`, `/api/v1`)**: `GET /deliverables`, `POST /deliverables/<phase_key>/approve`, `GET /export/audience/<target>`, `POST /deliverables/<phase_key>/share-links`, `DELETE /deliverables/share-links/<link_id>`.
- **Startup Toolkit (`startup_tools.py`, `/api/v1`)**: `POST /venture/legal-entity-recommendation`, `GET /venture/formation-checklist`, `POST /venture/equity-split`, `POST /venture/unit-economics-simulator`, `POST /venture/growth-strategy-simulator`.
- **AI & Credits (`ai_routes.py`, `credits.py`, `billing.py`)**: `POST /api/ai/insights-report`, `GET /api/v1/credits/history`, `PATCH /api/v1/credits/cap`, Stripe one-time checkout & webhook handlers.
- **Workspaces & GDPR (`workspaces.py`, `privacy.py`)**: `/api/v1/workspaces*` team invites/RBAC/audit logs; `GET /api/v1/privacy/export`, `POST /api/v1/privacy/delete-account`, `POST /api/v1/privacy/delete-account/recover`.

---

**Related Wiki Pages:** [Data Model and Knowledge Graph](./Data-Model-and-Knowledge-Graph.md) · [AI Engine, Guardrails, and Credits](./AI-Engine-Guardrails-and-Credits.md) · [Frontend Architecture and UI System](./Frontend-Architecture-and-UI-System.md)
