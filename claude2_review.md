# Changepreneurship — Unified Platform Review (CEO Doc vs. Codebase)

**Created:** 2026-05-13  
**Source A:** `claude_review.md` (Claude deep-dive, CEO §§1–6 vs. codebase line-by-line)  
**Source B:** `gpt_review.md` (GPT architectural sanity check)  
**Branch:** `eco-system-wiring` (post P0-1..P0-5 sprint — all six Playwright suites green: 361 passed, 1 skipped)  
**CEO Doc:** `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt` (22,856 lines, 14 sections)  
**Stack:** Flask 3.1.1 / Python 3.12 / PostgreSQL 16 / Redis 7 / React 19 / Vite 6 / TailwindCSS  

---

## 1. Executive Verdict

Both reviewers agree: this is no longer a CRUD assessment app. It is a partial VOS ecosystem with genuine canonical state, phase gates, evidence ledger, action lifecycle, AI governance, safety routing, mind map and value zone. The key word is *partial*.

**Overall completeness estimate vs. full CEO spec: 52–58%**

| CEO Section | Status | Completeness |
|---|---|---|
| §1 Mission & WAU Tracking | Core tracking exists, WAU-qualifying list encoded | 70% |
| §2 User Types (30 overlays) | 6 types implemented; 30 needed | 30% |
| §3.1 First Session Experience | Onboarding page exists; first-snapshot depth unknown | 40% |
| §3.2 First 15 Minutes | Likely partial | 35% |
| §3.3 Seven Phases (7/7) | All 7 structurally implemented | 85% |
| §3.4 Non-Linear Routing (22+ routes) | All route categories defined | 70% |
| §3.5 Backwards/Change Handling | Framework exists | 60% |
| §3.6 Re-entry / Staleness | Full staleness model | 75% |
| §3.7 Commitment Gates (13 types) | Safety service exists; not all 13 gates implemented | 45% |
| §4 Decision Engine (22 dims) | Phase 1 deep; others thin | 50% |
| §5 Phase Deliverables (7/7) | All 7 output types exist | 75% |
| §5 VOS (22 modules) | 12/22 have real code; see map in §5 | 50% |
| §6.1 Score Communication | Status labels + blockers exist | 75% |
| §6.2 Score Freshness & Confidence | Staleness rules in reentry; no per-score confidence | 55% |
| §6.3 Sectors (25 families) | Not implemented | 5% |
| §6.4 Longitudinal Outcomes | Not implemented | 0% |
| §7 AI Governance | Guardrails and context builder exist; not universal | 60% |
| §8 Business Model & Monetization | Not a platform concern for this review | N/A |
| §9 Edge Cases | Some safety/commitment logic; incomplete | 40% |
| §10–11 Reference / Mentorship | micromentor_integration.py exists; thin | 25% |
| §12 Data, Privacy, Consent | Consent/connection models exist; export/delete incomplete | 45% |
| §13 Priority & Sequencing | P0 sprint complete; next sprints mapped below | Active |
| §14 Open Space | Future scope | — |

**Maturity summary by area:**

| Area | Maturity |
|---|---|
| Canonical source of truth | 70–75% |
| Seven-phase journey | 65–75% |
| Evidence-based gates | 70% |
| VOS record-first architecture | 45–55% |
| Trusted action system | 40–50% |
| Cockpit/dashboard guidance | 45–55% |
| Founder Operating Matrix | 25–35% |
| Score freshness/confidence | 35–45% |
| Benchmarks/cohorts/outcomes | 20–30% |
| AI governance | 55–65% |
| Data/privacy/consent | 40–50% |

**Bottom line:** The platform must stop claiming "complete" where it is only structurally present. The next work should make the ecosystem *operational*, *traceable*, and *consistent* across every surface. The biggest single gap is not UI polish — it is the missing proof of a trusted action that can take one user from confusion to an approved, traceable, external action through a connected account.

---

## 2. What Is Real In The Codebase

The following are genuine, CEO-aligned components with meaningful depth:

**Backend services:**
- `venture_state_service.py` (975 lines) — canonical state, phase gates, blockers, deliverables, stale evidence, next required action
- `phase_gate_evaluator.py` (357 lines) — hard/soft blocking logic, unlock conditions
- `path_decision_engine.py` (629 lines) — all 22+ CEO route categories encoded with priority order
- `phase1_rule_engine.py` (1,022 lines) — deep Phase 1 scoring
- `evidence_analysis_service.py` (330 lines) — evidence quality analysis
- `mind_map_service.py` (988 lines) — dependency graph, source-of-truth alignment
- `value_zone_service.py` (699 lines) — value-zone status from evidence + venture state
- `vos_record_service.py` (784 lines) — VOS record writes from actions, deliverables, metrics
- `venture_cockpit_service.py` (226 lines) — cockpit snapshot: next action, blockers, stale warnings
- `reentry_service.py` (281 lines) — all 5 inactivity levels, sector-aware staleness rules
- `ai_context_builder.py` (268 lines) — AI context bound to structured system state
- `ai_guardrails.py` — safety rail enforcement
- `ai_consensus.py` (228 lines) — multi-model consensus
- `ai_confidence_service.py`, `ai_cost_manager.py` — confidence scoring and credit governance
- `audit_log_service.py` (240 lines) — audit trail
- `change_impact_analyzer.py` (282 lines) — downstream/upstream/sidestream impact
- `contradiction_detector.py` (238 lines)
- `assumption_tracker.py` — assumption versioning
- `action_execution_policy.py` — honest policy: manual/connection-required/draft-only/live
- `sandbox_webhook_executor.py` — sandbox execution with receipts and logs
- `user_action_service.py` (451 lines) — action lifecycle with approvals, stale state, audit trail
- `venture_safety_guidance_service.py` — "what not to do yet" service
- `meaningful_activity_service.py` (219 lines) — WAU-qualifying action list

**Backend models:**
- `ecosystem.py` — evidence/action ecosystem records, canonical evidence_status mapping
- `user_action.py` — action lifecycle, approval statuses, execution receipts
- `external_connection.py` — connected account model with permission levels, token fields
- `data_consent_log.py` — immutable consent grant/revoke audit trail
- `vos_records.py` — 12 VOS record types: assumptions, contacts, outreach, risks, decisions, relationships, tasks, documents, metrics, integrations, approvals, versions

**Backend routes:**
- `vos.py` — VOS summary + all 12 record-type endpoints
- `safety.py` — consent, connections, venture management
- `venture_changes.py` — change event log
- `deliverables.py` — unified deliverable registry with stale_reasons
- Phase routes `phase1.py`–`phase7.py`, `routing.py`, `evidence.py`, `graduation.py`, `metrics.py`

**Frontend pages:**
- `ActionCenterPage.jsx`, `EvidenceLedgerPage.jsx`, `MindMappingPage.jsx`, `ValueZonePage.jsx`
- `VentureProfilePage.jsx`, `ConsentSettingsPage.jsx`, `ConnectedAccountsPage.jsx`, `OperatingModePage.jsx`
- `Phase1Form` through `BusinessPrototypeTesting` — all lazy-loaded
- `PhaseGate.jsx`, `ChangeImpactModal.jsx`

**Tests (post P0 sprint — all green):**
- `guard.spec.js` (172 passed), `action-lifecycle.spec.js` (23), `platform-source-of-truth.spec.js` (17)
- `ecosystem-source-of-truth.spec.js` (86 passed, 1 skipped), `smoke.spec.js` (39), `mindmap-valuezone.spec.js` (25)

---

## 3. Current State After P0 Sprint

The following red flags from both reviews were resolved in the P0-1..P0-5 sprint and are now **green**:

| P0 Task | Problem | Fix Applied | Status |
|---|---|---|---|
| P0-1 | `draft_phase3` fixture used wrong phase_id `market_validation`, created evidence making Phase 3 VALIDATED_COMPLETE instead of DRAFT_COMPLETE, missing VentureRecord | Fixed phase_id, removed evidence, added VentureRecord + FounderReadinessProfile, fixed UserSession fields, fixed cleanup order | ✅ Fixed |
| P0-2 | Smoke test expected `v0_partial` but backend returned `v1_structural` | Updated VOS test, added honesty field assertions | ✅ Fixed |
| P0-3 | 19 mindmap-valuezone tests failed with "must be authenticated" | Replaced `authHeaders(page)` with `headersFor(page)` (sessionStorage-first with file token fallback) | ✅ Fixed |
| P0-4 | `vos.py` docstring said `v0_partial`, response missing `maturity`/`missing_write_paths`/`not_full_reason` | Updated docstring, added honesty fields | ✅ Fixed |
| P0-5 | Bonus: `deliverables.py` `rec=None` branch missing `stale_reasons: []` | Added `stale_reasons: []` | ✅ Fixed |
| P0-5 | Bonus: Ecosystem test `VALID_STATUSES` missing `SUPPORTING`/`INFORMING`/`WEAK` (canonical T-SOT-8 evidence_status values) | Added to VALID_STATUSES | ✅ Fixed |
| Seed bug | `seed_demo_full.py` seeded deliverables with `venture_id=None` — `AssessmentToCanonicalArtifactSyncService` created a VentureRecord on first API call, making `venture_id` non-null, which filtered out seeded deliverables | Seeded explicit VentureRecord, linked all deliverables to `vid` | ✅ Fixed |

---

## 4. Remaining Red Flags

These are real, observed gaps that the P0 sprint did not address:

1. **VOS is not yet fully record-first.** `RelationshipRecord`, `IntegrationRecord`, `VersionRecord` and some `DocumentRecord` flows have no real product-event write paths. Models and GET endpoints exist, but user actions do not create these records.

2. **Trusted action system has no real external execution proof.** Policy service correctly refuses fake live execution. Sandbox executor exists. But: no connected-account execution has been end-to-end tested. CEO §13.2 defines this as the 90-day proof.

3. **Founder Operating Matrix is too thin.** `user_type_detection_service.py` detects 6 types. CEO spec requires 30 modular overlays that drive routing, benchmark selection, dashboard modules and tone. Non-technical, low-resource, overconfident/under-validated and corporate-transition overlays are entirely missing.

4. **Score freshness and confidence are partial.** `reentry_service.py` has staleness rules. But there is no per-score confidence level separate from score value, no score state labels (Current / Aging / Stale / Expired), no document readiness cascade, no trend display.

5. **First 15-minute CEO onboarding is not complete.** `onboarding_v1.py` exists but the CEO spec requires 9 starting-point choices, Promise + Warning before signup, 8 high-signal questions, and a First Snapshot generated mid-session at minute 13–15. Not verified as implemented.

6. **Guidance is present but not a full causal layer.** The cockpit shows next action and warnings. The platform still lacks "why this now", "what this unlocks", "what changed", "what is blocked" causal explanations consistently across dashboard, phases, mind map, value zone and action center.

7. **Privacy/control is incomplete.** Consent grant/revoke and connected account revoke exist. Missing: complete user-facing data inventory, export-all-data flow, delete-account flow, benchmark contribution control, proof that anonymized benchmark data cannot identify users.

8. **Longitudinal outcomes do not exist.** CEO §6.4 is the foundation for the platform's primary KPIs (activation rate, 10-year bankruptcy reduction). No `LongitudinalOutcomeRecord`, no exit snapshot, no follow-up schedule.

9. **CRM (VOS Module 5) and Opportunity Pipeline (VOS Module 7) are entirely missing.** No `ContactRecord`, no `CRMService`, no `OpportunityRecord`.

10. **Sector classification (25 families) does not exist.** Blocks benchmark accuracy, professional-review triggers, sector-specific routing, and correct AI execution options.

---

## 5. VOS Module Coverage Map

The CEO document defines the Venture Operating System as **22 modules**:

| # | VOS Module | Primary Service/Route | Status |
|---|---|---|---|
| 1 | Venture Cockpit | `venture_cockpit_service.py` + `venture_cockpit.py` | ✅ Implemented |
| 2 | Founder Readiness & Capacity | `phase1_rule_engine.py` + `phase1_narrative_service.py` | ✅ Implemented |
| 3 | Idea, Strategy & Assumptions | `phase2_idea_service.py` + `assumption_tracker.py` | ✅ Implemented |
| 4 | Market Intelligence & Evidence | `phase3_market_service.py` + `evidence_analysis_service.py` | ✅ Implemented |
| 5 | Contact, Network & Relationship CRM | No service, no model | 🔴 MISSING |
| 6 | Outreach & Real-World Execution | `action_queue_worker.py` + sandbox executor | ⚠️ Partial (sandbox only) |
| 7 | Opportunity Pipeline | No service, no model | 🔴 MISSING |
| 8 | Business Model, Revenue & Funding | `phase4_pillars_service.py` + `phase6_business_dev_service.py` | ✅ Implemented |
| 9 | Financial Runway, Budget & Spend Control | Referenced in multiple services; no dedicated model | ⚠️ Partial |
| 10 | Product, Service, MVP & Delivery Design | `phase5_concept_service.py` + `phase7_prototype_service.py` | ✅ Implemented |
| 11 | Project, Tasks & Accountability | `user_action_service.py` (451 lines) | ✅ Implemented |
| 12 | Operations, SOPs & Process System | `phase6_business_dev_service.py` | ⚠️ Partial |
| 13 | Documents, Knowledge & External Materials | `deliverables.py` | ✅ Implemented |
| 14 | Risk, Legal, Ethics & Compliance | `safety.py` + `phase_gate_evaluator.py` | ✅ Implemented |
| 15 | External Platforms, Marketplaces & Programs | `external_connection.py` model | ⚠️ Thin |
| 16 | Human Capital (Mentors, Advisors, Co-Founders) | `micromentor_integration.py` | ⚠️ Partial |
| 17 | Automation, Agents & Execution Queue | `action_queue_worker.py` + sandbox | ⚠️ Partial |
| 18 | Metrics, BI & Learning System | `meaningful_activity_service.py` + `analytics.py` | ⚠️ Partial |
| 19 | Consumption, Credits & Cost Governance | `ai_cost_manager.py` | ⚠️ Partial |
| 20 | Governance, Permissions & Audit Trail | `audit_log_service.py` (240 lines) | ✅ Implemented |
| 21 | Decision Log, Version History & Dependency Map | `venture_changes.py` + `change_impact_analyzer.py` | ⚠️ Partial |
| 22 | Next 90 Days & Operating Rhythm | Possibly in `OperatingModePage.jsx`; no dedicated service | ⚠️ Unclear |

**Summary:** 8/22 fully implemented — 10/22 partial — 4/22 missing entirely.

---

## 6. Detailed Sprint Plan

All work through Docker. No fake external success shown as real. No tests deleted to make suite pass.

---

### P1-1 — Complete VOS Record Write Paths

**Problem:** VOS has 12 record types structurally. Models and GET endpoints exist. CEO §5 says documents and dashboards must be views generated from *living records*. Several record types have no real product-event write path.

**Missing write paths to wire:**
- New contact/outreach action → `ContactRecord` / `OutreachRecord` / `RelationshipRecord`
- Connected account created → `IntegrationRecord`
- Connected account revoked → `IntegrationRecord` status update
- Deliverable generated → `DocumentRecord`
- Deliverable approved → `ApprovalRecord` + `VersionRecord`
- Deliverable exported → `DocumentRecord` export metadata + frozen `VersionRecord`
- Action proposed/approved/executed/outcome → `TaskRecord` + `ApprovalRecord` + `MetricRecord` where relevant

**Service methods to add in `vos_record_service.py`:**
- `record_relationship_created`, `record_relationship_updated`
- `record_integration_connected`, `record_integration_revoked`
- `record_document_generated`, `record_document_approved`, `record_document_exported`, `record_document_superseded`
- `record_version_created`, `record_version_superseded`
- `record_task_created`, `record_task_completed`
- `record_metric_observed`

**VOS summary upgrade:** `/api/v1/vos/summary` must include `record_operational_status` per record type:
```json
{
  "record_type": "relationships",
  "model_exists": true,
  "read_endpoint_exists": true,
  "write_path_exists": false,
  "last_written_at": null
}
```
`version` stays `v1_structural` until every record type has a real write path and tests. Only after all 12 records have write paths may `v1_full` be exposed.

**Acceptance criteria:**
- Tests create real events and assert corresponding VOS records are created
- No VOS record type listed as complete without a write-path test
- `missing_write_paths` array in VOS summary shrinks as paths are wired

**Files to touch:** `src/routes/vos.py`, `src/services/vos_record_service.py`, `src/routes/actions.py`, `src/routes/safety.py`, `src/routes/deliverables.py`

---

### P1-2 — Trusted Action System Proof

**Problem:** CEO §13.2 says the top engineering priority is the trusted action system. The platform must be narrow and honest, not fake and broad. Current code has policy, approvals and sandbox execution but no real connected-account execution proof.

**Required lifecycle:**
`proposed → reviewed → approved → connected account checked → permission checked → live/draft/manual mode selected → execution attempt logged → receipt stored → outcome recorded → VOS records updated`

**Implementation logic:**
1. Add executor adapter interface: `can_execute(action, connection)`, `prepare_payload(action)`, `execute(action, connection, idempotency_key)`, `record_receipt(result)`
2. Add one concrete executor (email validation outreach via development-safe provider/mode). Key is not the provider — key is the lifecycle.
3. Executor must support dry-run/test mode in Docker. Must produce a receipt with provider id or deterministic test receipt id. Must be idempotent.
4. `ActionExecutionPolicyService`: only return `LIVE_EXTERNAL_SEND` for action types with a real executor. Return `MANUAL_SEND_REQUIRED` honestly otherwise.
5. `UserActionService`: do not execute stale actions; require explicit approval; attach audit entries per transition; write VOS Task/Approval/Integration/Metric records.
6. Action Center UI: show exactly why an action can/cannot execute live; show connection status, required permission, manual mode when live is unavailable, receipt after execution.

**Acceptance criteria:**
- Missing connection → blocked
- Insufficient permission → blocked
- Stale action → blocked
- Duplicate execution → idempotency check fires
- Successful execution creates: action audit entry, execution receipt, VOS `TaskRecord`, `ApprovalRecord`, `IntegrationRecord`, `MetricRecord`
- UI shows receipt and next responsible action after execution

**Files to touch:** `src/services/action_execution_policy.py`, `src/services/user_action_service.py`, `src/services/sandbox_webhook_executor.py`, `src/models/external_connection.py`, `src/routes/actions.py`, `src/components/ActionCenterPage.jsx`

---

### P2-1 — Causal Guidance Layer

**Problem:** The CEO doc requires the user to always understand: where am I, what changed, what matters now, why this action, what does this unlock, what should I not do yet, which records are affected. The cockpit has some of this but is not a full causal layer.

**New backend service:** `src/services/venture_guidance_service.py`
**New route:** `GET /api/v1/venture/guidance`

**Response shape:**
```json
{
  "current_position": {"phase_id": "market_research", "phase_number": 3, "phase_status": "BLOCKED", "venture_mode": "VALIDATION"},
  "what_changed": [{"event_type": "EVIDENCE_ADDED", "summary": "...", "affected_records": [...], "created_at": "..."}],
  "next_responsible_action": {
    "type": "ADD_DIRECT_EVIDENCE", "title": "...", "why_now": "...",
    "expected_effect": "...", "unlocks": ["Phase 4 Business Pillars"],
    "blocked_by": [], "risk_reduced": "market_validity"
  },
  "do_not_do_yet": [],
  "pending_approvals": [],
  "stale_items": [],
  "confidence": {"state_confidence": "MEDIUM", "reason": "..."},
  "source_state_version": "..."
}
```

**Compose from:** `VentureStateService`, `VentureCockpitService`, `venture_changes.py`, `VentureSafetyGuidanceService`, `ActionRecommendationService`, `VOSRecordService`

**Frontend:** New `VentureGuidancePanel.jsx` — used in dashboard, phase page, mind map, value zone, action center. Compact. Guides, does not become a chatbot.

**Backend tests must cover:** blocked phase, stale evidence, pending approval, no evidence, action already approved.

**Playwright test:** checks guidance consistency across at least three pages for same seeded user.

---

### P2-2 — First 15-Minute CEO Onboarding

**Problem:** CEO §3.2 defines the first 15 minutes very specifically: orient the founder, detect biggest risk, produce one useful next action. This is not a generic onboarding form.

**Files to audit first:** `src/routes/onboarding_v1.py`, `src/pages/OnboardingPage.jsx`, `src/services/user_type_detection_service.py`

**Required flow:**
1. Promise + Warning: "This system helps reduce avoidable venture failure. It will challenge unsafe assumptions."
2. Starting-point selection (9 options): no idea / rough idea / already building / already selling / stuck / restarting after failure / side hustle / team venture / regulated-high-risk
3. Privacy and data explanation
4. AI role explanation: AI helps structure and generate, but gates and blocks are system-governed
5. Permission to begin first check
6. High-signal questions: stage, goal, idea/problem, target user, evidence, runway, time capacity, biggest fear, regulated/legal sensitivity
7. Initial Orientation Snapshot (generated mid-session at ~minute 13): starting point, founder-readiness signal, idea-clarity signal, evidence signal, main risk, recommended next step, what NOT to do yet

**First Snapshot Service:**
- New: `src/services/first_snapshot_service.py`
- Input: onboarding answers
- Output: `{starting_point, founder_readiness_signal, idea_clarity_signal, evidence_signal, main_risk, recommended_next_step, what_not_to_do_yet}`
- Uses `path_decision_engine.py` for routing signals, `phase1_rule_engine.py` for readiness signals
- Stored as VOS record (type `FIRST_SNAPSHOT`)
- Exposed at `GET /api/v1/onboarding/snapshot`
- Shown again on re-entry

**Acceptance criteria:**
- New user gets a useful snapshot without completing a full phase
- Snapshot is saved and visible in cockpit/dashboard
- Snapshot feeds `VentureStateService` (not frontend-only state)
- Low-runway or high-risk answers trigger safer guidance
- Regulated/legal sector answer routes to professional review guidance

---

### P3-1 — Score Freshness, Confidence and Expiry

**Problem:** CEO §6.2 requires score, confidence and freshness as three separate concepts with state labels and cascades. Current code has staleness rules in `reentry_service.py` but no per-score confidence, no state labels, no document cascade.

**New model field group / service output: `ScoreState`**
- `dimension`, `score`, `confidence`, `freshness_state` (CURRENT / AGING / STALE / EXPIRED), `last_evidence_at`, `stale_at`, `expired_at`, `reason`, `affected_phase_ids`, `affected_document_ids`, `trend` (improving / declining / stable / volatile)

**New service:** `src/services/score_freshness_service.py`
- `get_freshness_state(dimension, last_updated, sector_code)` — returns Current/Aging/Stale/Expired
- `reduce_confidence(dimension, days_stale)` — confidence decay without score change
- `cascade_document_staleness(dimension, new_state)` — updates document readiness
- `get_trend(user_id, dimension)` — trend calculation
- Sector-aware freshness rates (AI/software ages faster than local service per CEO §6.2.17)
- Feed `VentureStateService` — expose freshness summary in venture state API

**Acceptance criteria:**
- Old market evidence makes market validity score Stale
- Stale score marks relevant deliverables as needing review
- Expired score cannot grant external-ready status
- User can see whether score is low because evidence is weak, missing, stale or contradictory
- Backend tests for CURRENT, AGING, STALE, EXPIRED transitions
- UI shows freshness badges beside scores
- Old high score is not shown as current if evidence expired

---

### P3-2 — Founder Operating Matrix V1

**Problem:** CEO doc defines founder type and sector as dynamic routing inputs, not vanity labels. `user_type_detection_service.py` detects 6 types. CEO spec requires 30 modular overlays (a user can have multiple).

**Extend or replace with:** `src/services/founder_operating_matrix_service.py`

**Output:**
```json
{
  "primary_overlay": "NON_TECHNICAL_FOUNDER",
  "secondary_overlays": ["LOW_RESOURCE_FOUNDER", "FIRST_TIME_FOUNDER"],
  "sector_family": "software_saas_ai",
  "risk_modifiers": ["NO_TECHNICAL_COFOUNDER", "PRE_REVENUE"],
  "recommended_support_style": "STRUCTURED_STEP_BY_STEP",
  "skipped_checks": [],
  "required_caution_checks": ["TECHNICAL_DEPENDENCY_GATE", "SPEND_GATE"],
  "confidence": "MEDIUM",
  "evidence_used": ["idea_discovery_responses", "onboarding_answers"]
}
```

**Required overlays (minimum V1):** first-time, repeat, failed/restart, side-hustle, full-time, necessity, opportunity, domain expert, technical, non-technical, commercial, operations, creative, impact, academic/deep-tech, accidental, freelancer/solo, team, corporate-transition, low-resource, overachiever, cautious/over-analytical, overconfident/under-validated, returning, portfolio, neurodiverse, immigrant/cross-cultural, socially isolated, regulated-sector, unknown/hybrid

**Required sector families (minimum V1):** local services/trades, professional services/consulting, software/SaaS/AI, e-commerce/retail, food/hospitality, education, health/wellness/care, creative/media, social impact/nonprofit, climate/sustainability, real estate, logistics/mobility, manufacturing/hardware, deep-tech/research, finance/fintech, legal/compliance, HR/recruitment, marketplaces/communities, tourism/events, agriculture, government/civic, wholesale/import/export, cybersecurity/privacy, franchising/licensing, hybrid/unknown

**Priority to implement first:** Non-technical founder, Low-resource founder, Overconfident/under-validated founder, Corporate-transition founder, Returning founder

**Acceptance criteria:**
- Matrix affects routing, guidance, benchmark cohort and safety warnings
- User can see why a type/sector was inferred and can correct/confirm it
- Low confidence uses unknown/hybrid, not fake certainty
- Backend tests for at least 8 overlays and 6 sector families
- VentureState includes matrix summary
- Benchmark cohort uses matrix only when confidence is sufficient

---

### P4-1 — Document Versioning and Approval Freeze

**Problem:** CEO §5 says documents are living views until approved/exported. External outputs need controlled versioning, user approval and frozen snapshots. Current deliverable lifecycle does not enforce the full freeze/supersede lifecycle.

**Required document lifecycle states:**
`INTERNAL_VIEW → DRAFT → REVIEW_REQUIRED → APPROVED → EXTERNAL_READY → EXPORTED → STALE → SUPERSEDED → BLOCKED`

**Rules:**
- Internal views may update from records at any time
- Approved documents are frozen
- If underlying records change after approval, approved docs become STALE and require re-approval
- Exported documents remain frozen forever — content cannot change retroactively
- New exports create a new version (`VersionRecord`)
- External-ready requires: approval, freshness, and no hard blockers
- Score freshness cascade (from P3-1): when underlying evidence becomes stale → document staleness triggered

**Acceptance criteria:**
- Editing evidence after a document is approved marks it stale
- Exported document content never changes retroactively
- New export creates a new `VersionRecord`
- UI shows current version, stale reason and approval state
- Backend tests for: approve, export, stale after evidence change, supersede

**This sprint completes `VersionRecord` and `DocumentRecord` write paths (wired from P1-1).**

---

### P4-2 — Data Control, Deletion and Benchmark Consent

**Problem:** CEO doc requires user agency and privacy. Consent logs exist, but full user data control is not complete. Connected account tokens must be revokable. Benchmark contribution must be opt-in.

**New backend endpoints:**
- `GET /api/v1/account/data-inventory` — all data about this user grouped by category
- `GET /api/v1/account/export` — full data export (JSON)
- `POST /api/v1/account/delete-request` — initiates deletion with confirmation step
- `DELETE /api/v1/account/delete` — executes deletion after confirmation

**Data inventory categories:** profile/account, assessments, venture records, evidence, actions, deliverables, VOS records, connections, consent logs, benchmark contributions

**Deletion rules:**
- User personal records deleted or anonymized
- External tokens revoked and cleared (never left live)
- Benchmark aggregate survives only if non-identifying
- Consent revocation stops future benchmark contribution immediately

**Acceptance criteria:**
- User can see what data exists
- User can revoke benchmark sharing
- User can disconnect accounts
- User can request and complete account deletion
- Deletion leaves no live external tokens
- No API response leaks token values
- Backend tests for: consent revoke, connection delete, account delete, data export

---

### P5-1 — Benchmark and Outcome Engine

**Problem:** CEO §6.4 says responsible delays/stops are success outcomes too. Benchmarks must not fake precision. Current benchmark model is early and outcome tracking does not exist.

**New models:** `OutcomeCheckIn`, `LongitudinalOutcomeRecord`, `BenchmarkContributionRecord`

**Outcome tracking (items to record):**
venture continued, paused responsibly, stopped responsibly, pivoted, launched, got revenue, avoided unsafe action, external validation completed, harm avoided

**Longitudinal schedule:** 30d / 90d / 6m / 1y / 2y / 3y / 5y / 7y / 10y follow-ups

**Benchmark rules:**
- Minimum cohort size required before any benchmark is surfaced (20 comparable cases = directional, 100 = moderate, 500 = strong)
- Always show confidence/sample-size label
- No leaderboards
- No individual identification
- Show "insufficient data" instead of fake precision
- Never shame, never create rankings, compare dimension not person

**Founder-type + sector-family combination required** for any cohort comparison (from P3-2).

**Acceptance criteria:**
- User can complete monthly/quarterly check-in
- Responsible non-start or pause counts as positive safety outcome
- Benchmarks only surfaced above minimum sample size
- Confidence label always shown
- Outcome data updates VentureState and VOS MetricRecord

---

### P6-1 — AI Governance Completion

**Problem:** CEO §7 says AI can generate, interpret and assist, but cannot override rules, fake facts, act externally without consent or hide uncertainty. Guardrails exist. But enforcement must be universal across every AI endpoint.

**Audit all AI-touching routes:** `ai_routes.py`, `ai_recommendations.py`, `ai_adoption_roadmap.py`, `adaptive_assessment.py`, deliverable generation routes

**Every AI-generated output must include:**
- Source records used
- Confidence/uncertainty level
- "Not professional advice" disclaimer where relevant
- Blocked claims list
- External readiness status
- User approval requirement if external-facing

**AI must never (enforce with tests):**
- Mark a phase complete
- Override a hard blocker
- Create fake evidence
- Generate external-ready documents without approval
- Execute external actions autonomously
- Present probabilities as certainties

**Acceptance criteria:**
- Test: AI output cannot bypass deterministic phase gates
- Test: AI output cannot create direct evidence
- Test: AI-generated document includes required metadata fields
- Test: High-risk topic routes to professional review guidance
- UI: AI-generated badge visible on all AI-created documents and actions

---

### P7-1 — CEO-Grade Dashboard/Cockpit Upgrade

**Problem:** The cockpit exists but the CEO doc wants every login to immediately answer: what matters now, what changed, what is blocked, what not to do. Current dashboard does not meet that bar.

**Dashboard must answer in 30 seconds:**
- Where am I in my journey?
- What should I do next?
- Why does this action matter?
- What is blocking me?
- What changed since last visit?
- What should I avoid right now?

**Backend compose from:** `VentureStateService`, `VentureGuidanceService` (from P2-1), `VentureCockpitService`, `VOSRecordService`, `ActionService`

**Frontend upgrade requirements:**
- Current venture state (phase, gates, blockers)
- One next responsible action with why-now explanation
- What changed since last visit (from `venture_changes.py`)
- Blockers with unlock conditions
- Pending approvals
- Stale documents/evidence list
- External action status
- What NOT to do yet (from `venture_safety_guidance_service.py`) — prominent, not hidden
- VOS record health summary
- No marketing hero. Dense and operational. Action/approval buttons obvious.

**Consistency requirement:** Dashboard and mind map must agree. Dashboard and action center must agree. No frontend-only state creates dashboard truth.

**Acceptance criteria:**
- Playwright screenshot/visual check for desktop and mobile
- Cross-surface source-of-truth test: same seeded user, three surfaces, identical phase/evidence/blocker state
- No frontend calculation can override backend gate status

---

## 7. Critical Missing Features (Not In Any Sprint Yet)

These require dedicated sprints after the above are done. Documented here to prevent them from being forgotten.

### CRM / Opportunity Pipeline (VOS Modules 5 & 7)

**VOS Module 5 — Contact, Network & Relationship CRM:**
- `ContactRecord` model: name, relationship_type (mentor/customer/investor/partner/co-founder/advisor/freelancer/other), first/last contact, outreach status, response received, notes, priority
- `CRMService`: add_contact, update_contact, log_interaction, get_stale_contacts, flag_mentor_candidates
- Integration with action queue: when outreach executes, log interaction automatically
- Integration with reentry: stale mentor/customer contacts appear in re-entry check

**VOS Module 7 — Opportunity Pipeline:**
- `OpportunityRecord`: type (grant/investor/partnership/customer/accelerator/program/marketplace), status, deadline, estimated_value
- `OpportunityPipelineService`: add/update/archive expired, get urgent deadlines (14 days)
- Auto-archive when deadline passes
- Integration with action center: opportunity → task → outreach

### Financial Runway Model (VOS Module 9)

- `FinancialRunwayRecord`: monthly_income, monthly_fixed/variable_costs, savings, debt, runway_weeks, last_updated, confidence
- Runway calculation: `savings / (fixed_costs + variable_costs - income)`
- Staleness at 28 days (already in `reentry_service.py`)
- Block triggers when runway below threshold
- Integration with `path_decision_engine.py` (routing priority #2) and `phase_gate_evaluator.py`

### Commitment Gates (CEO §3.7)

13 gate types: QUIT_JOB / INCORPORATE / TAKE_LOAN / ACCEPT_INVESTMENT / HIRE_PERSON / SIGN_LEASE / BUY_INVENTORY / PAY_FOR_DEVELOPMENT / LAUNCH_PUBLICLY / COLLECT_PERSONAL_DATA / ENTER_REGULATED_SECTOR / SEND_PITCH_DECK / ACCEPT_DONATIONS

5 warning levels per gate: 1=Info → 2=Advisory → 3=Soft Block → 4=Hard Block → 5=Hard Stop

Extend or separate from `venture_safety_guidance_service.py`. New `CommitmentGateModal.jsx` component. CEO tone: direct, calm, non-shaming, action-oriented.

### Not-Ready Preparation Tracks (CEO §4.8)

9 named tracks with specific tasks, estimated duration, unlock condition:
FINANCIAL_STABILIZATION / TIME_CAPACITY_REBUILDING / PERSONAL_STABILITY_BURNOUT_PREVENTION / IDEA_CLARIFICATION / MARKET_VALIDATION / MENTOR_ADVISOR / PROFESSIONAL_REVIEW / FOUNDER_IDEA_FIT_REWORK / ACCOUNTABILITY_RESET

Show active track prominently in dashboard. When unlock condition is met, show "ready to return to main flow".

### Score Communication (CEO §6.1)

Every low-score display must use the CEO 6-part format: Status label → Dimension name → Reason → Consequence → Allowed path → Unlock action. Sensitive dimensions (financial vulnerability, personal stability, burnout) must never show raw numbers.

---

## 8. Sprint Sequence

Do not start new feature sprints until P0 baseline is verified green. The P0 sprint is now complete.

| Sprint | Theme | Blocks / Rationale |
|---|---|---|
| ~~P0~~ | ~~Stabilize truth~~ | ~~Done. 361 passed.~~ |
| **P1-1** | Complete VOS write paths | Makes ecosystem operational, not just structural |
| **P1-2** | Trusted action proof | CEO §13.2 top priority; proves the platform is not fake |
| **P2-1** | Causal guidance layer | Users understand what to do and why |
| **P7-1** | Dashboard/cockpit upgrade | Every login is immediately useful |
| **P2-2** | First 15-minute onboarding | Every new user gets the correct first experience |
| **P3-1** | Score freshness + confidence | Prevents stale scores from creating false safety |
| **P3-2** | Founder Operating Matrix V1 | Routing, benchmarks and guidance become personalized |
| **P4-1** | Document versioning + freeze | Documents become trusted external artifacts |
| **P4-2** | Data control + deletion | Ethical durability and GDPR compliance |
| **P5-1** | Benchmark + outcome engine | Primary KPI measurement; investor credibility |
| **P6-1** | AI governance completion | Universal AI safety enforcement |
| CRM | VOS Modules 5 & 7 | Outreach and opportunity tracking become real |
| Financial | VOS Module 9 | Hard blocker #1 data source properly tracked |
| Gates | Commitment Gates §3.7 | Irreversible harm prevention |
| Tracks | Not-ready prep tracks §4.8 | Users always have a path forward when blocked |
| Outcomes | Longitudinal outcome system §6.4 | 10-year primary KPI measurement |

---

## 9. Non-Negotiable Guardrails

These apply to every sprint. They are not suggestions.

- Do not remove failing tests to make the suite green.
- Do not hardcode demo truth in the frontend.
- Do not use localStorage or frontend progress as source of truth for gates.
- Do not show `VALIDATED_COMPLETE` without backend evidence/gate proof.
- Do not show external action success without a receipt.
- Do not call sandbox execution a real external integration.
- Do not upgrade VOS to `v1_full` until all 12 record types have real write paths and tests.
- Do not let AI override blockers or phase gates.
- Do not expose tokens in API responses.
- Do not fake benchmark precision.
- Do not build decorative UI before truth/action consistency is green.
- Do not claim a CEO feature is complete unless there is a backend source of truth and a test proving it.

---

## 10. Quick Wins (1–2 Days Each)

Low-effort, high-visibility items aligned with the CEO spec:

1. Add "what NOT to do yet" persistent card to dashboard — call existing `venture_safety_guidance_service.py` output
2. Add reroute message display — when `path_decision_engine.py` returns non-CONTINUE, show the CEO-spec reroute message: *"I am not sending you to [next normal step] yet. Based on [signal], the more responsible next step is [action]..."*
3. Add freshness labels to existing score displays — "Last updated X days ago" + Current/Stale badge
4. Extend user type detection to include Non-Technical and Low-Resource overlays — two of the most common patterns
5. Add benchmark confidence labels — "Directional" or "General" label on any existing benchmark comparison until real peer data accumulates
6. Re-entry check modal — surface `reentry_service.py` stale items as a modal on login after 7+ days
7. Add sector field to onboarding — collect `sector_family` during onboarding so sector-aware routing can begin immediately

---

## 11. Technical Risks

### Path Decision Engine Wiring
Before building new routing features, verify that `path_decision_engine.py` output is actually consumed by the frontend. If the engine runs but the frontend ignores the routing decision, all routing logic is dead code. **Verify:** Does `StrategyEnginePage.jsx` call `/api/v1/routing` and block/redirect based on the response?

### Onboarding vs. Assessment Overlap
Two paths exist: `OnboardingPage.jsx` and Phase 1 Form. These may duplicate or conflict. CEO spec is clear: 10–15 minute onboarding generates a first snapshot, then deeper phases. Verify the user flow is clean and answers are not collected twice.

### Migration Debt
Every sprint adding new models needs `wait_for_db.py`, `migrate_upgrade.py` and Docker entrypoint to run migrations cleanly. Test with `docker compose up -d --build backend` after every migration addition.

### Test Coverage on New Models
Any new model (ContactRecord, OpportunityRecord, FinancialRunwayRecord, LongitudinalOutcomeRecord, ScoreState) requires: migration file, unit tests in `tests/`, seeding in `seed_database.py`.

### Data Privacy for Longitudinal Tracking
Before outcome tracking goes to production: explicit consent stored in `data_consent_log.py`, outcome records must be anonymizable, GDPR-compliant deletion must work, revenue/debt data must use ranges not exact figures, sensitive fields (mental health signals, bankruptcy) require extra protection.

### VOS Write Paths May Cause Cascading State Changes
When wiring P1-1 write paths (deliverable approved → VersionRecord), verify that `VentureStateService` caching (Redis) is invalidated correctly. Stale cache after a write is worse than no cache.

### AI Governance Gaps Are Systemic, Not File-Level
P6-1 cannot be done by auditing one route. Every route that calls an AI service needs the same metadata contract. Plan for a systematic pass, not a spot fix.

---

## 12. Files to Read Before Each Sprint

**Before P1-1 (VOS Write Paths):**
- `src/models/vos_records.py` (full)
- `src/services/vos_record_service.py` (full)
- `src/routes/vos.py` (full)
- `src/routes/actions.py`, `src/routes/safety.py`, `src/routes/deliverables.py`

**Before P1-2 (Trusted Action Proof):**
- `src/services/action_execution_policy.py` (full)
- `src/services/sandbox_webhook_executor.py` (full)
- `src/models/external_connection.py` (full)
- `src/services/user_action_service.py` (full)

**Before P2-1 (Causal Guidance):**
- `src/services/venture_cockpit_service.py` (full)
- `src/services/venture_safety_guidance_service.py` (full)
- `src/routes/venture_changes.py` (full)

**Before P2-2 (Onboarding):**
- `src/pages/OnboardingPage.jsx` (full)
- `src/routes/onboarding_v1.py` (full)
- CEO doc lines 432–1,432 (§3.1–3.2 first session detail)

**Before P3-1 (Score Freshness):**
- `src/services/reentry_service.py` (full)
- `src/services/venture_state_service.py` lines 1–120 (state structure)
- CEO doc lines 14,000–15,000 (§6.2 score freshness spec)

**Before P3-2 (Founder Matrix):**
- `src/services/user_type_detection_service.py` (full)
- `src/models/venture.py` (full — add sector/overlay fields)
- CEO doc lines 16,000–16,412 (§6.3 full sector + founder type list)

**Before P5-1 (Benchmarks/Outcomes):**
- `src/models/data_consent_log.py` (full)
- `src/models/vos_records.py` (understand record pattern)
- CEO doc lines 19,000–19,252 (§6.4 longitudinal outcome system)

---

## 13. What to Report After Each Sprint

For every completed sprint, report:

1. **Files changed** — exact file paths and nature of change
2. **CEO requirement satisfied** — which section of the CEO doc this addresses
3. **Source of truth used** — what backend service/model is now the authority
4. **Tests added or updated** — test names and what they assert
5. **Docker verification output** — exact pass/fail counts from all six suites
6. **Remaining gap or honest limitation** — what this sprint did NOT complete

If a sprint cannot be completed, report exactly what blocked it and what smaller safe step was completed instead.

---

*This document synthesizes `claude_review.md` (deep CEO-spec-vs-codebase analysis) and `gpt_review.md` (architectural sanity check). It supersedes both. Update after each sprint.*
