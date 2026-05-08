# Mind Map + Value Zone Implementation Spec

Last updated: 2026-05-08  
Branch: `eco-system-wiring`  
Audience: Claude Code / implementation agent  
Mode: no mock, no static dashboard, no parallel truth

---

## 0. Executive Verdict

Current `MindMappingPage` and `ValueZonePage` are not yet CEO-grade ecosystem features.

They are useful UI shells, but not enough:

- `MindMappingPage` is mostly a static idea summary built from `/v1/ventures/active`.
- `ValueZonePage` is mostly a three-phase completion badge: strengths + passion + market.
- Backend has old `/api/mind-mapping` and `/api/value-zone` routes, but frontend does not use them as canonical product logic.
- Existing backend routes contain generic templates, session state, and sample market data.
- CEO doc requires a living venture system: evidence-driven, change-aware, traceable, blocker-aware, and action-oriented.

Target:

- **Mind Map = living venture dependency map.**
- **Value Zone = evidence-based founder/idea/market fit engine.**

Do not implement these as decorative pages.

---

## 1. CEO Doctrine References

Use these as product law.

### Platform Is Not Advice Generator

CEO doc says platform acts like automated co-founder:

- asks right questions
- challenges weak assumptions
- checks founder readiness
- validates market
- creates practical building blocks
- helps user decide next action and why

Reference:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:30`
- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:32`

### Real Product = Decision System

CEO doc says real product determines:

- whether founder is ready
- whether idea is clear
- whether market evidence is strong enough
- whether business model is coherent
- what must happen next

Reference:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:214`

### 7 Phases Must Be Decision + Execution Journey

CEO doc says each phase:

- collects data
- tests assumptions
- creates deliverable
- creates clear decision
- can route to continue, revise, validate, pause, seek support, pivot, or stop

Reference:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:1868-1905`
- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:2504-2511`

### Phase Completion Is Not Form Completion

CEO doc says:

- phase complete only when decision purpose fulfilled
- Phase 3 complete when enough evidence exists to judge market validity
- AI output must remain draft until approved
- real-world evidence outranks internal confidence

Reference:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:2464-2477`

### Venture Is Living Model

CEO doc says:

- users can revise any answer/evidence/assumption/output
- system must preserve traceability
- system must explain consequences of changes
- example: changing primary customer affects market research, pricing, outreach templates, business plan

Reference:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:2880-2884`
- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:3030`

### Founder-Idea Fit + Founder-Market Fit

Founder-Idea Fit measures whether venture fits:

- values
- personality
- risk tolerance
- lifestyle
- skills
- resources
- willingness to do required activities

Founder-Market Fit measures whether user has:

- credibility
- access
- understanding
- trust
- network
- distribution access
- ability to speak market language

Reference:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:4095-4130`

### Decision Stack

CEO doc implies layers:

- safety layer
- phase layer
- evidence layer
- fit layer
- execution layer
- AI optimization layer

Reference:

- `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt:16757-16768`

---

## 2. Current Code Reality

### Mind Map Current State

Frontend:

- `changepreneurship-enhanced/src/pages/MindMappingPage.jsx`
- calls `apiService.request('/v1/ventures/active')`
- builds local `NODE_TYPES`
- builds `nodeValues` from `venture` fields only
- locks most nodes until Phase 2 complete

Important lines:

- `MindMappingPage.jsx:12` node definitions
- `MindMappingPage.jsx:67` active venture request
- `MindMappingPage.jsx:84` local `nodeValues`

Backend:

- `changepreneurship-backend/src/routes/mind_mapping.py`
- has generic `MindMappingTool`
- creates business model element templates
- endpoints: `/api/mind-mapping/create`, `/update-node`, `/create-connection`, `/create-scenario`, `/export-business-plan`
- not canonical to current frontend

Problem:

- FE does not consume backend mind map.
- Backend mind map is generic business model canvas, not venture dependency map.
- No evidence nodes.
- No stale/invalidated output nodes.
- No affected-output graph.
- No change history.
- No action recommendations.

### Value Zone Current State

Frontend:

- `changepreneurship-enhanced/src/pages/ValueZonePage.jsx`
- calls `/v1/ventures/active`
- calls `/v1/phase7/report`
- derives completion from `phaseGates`
- treats `DRAFT_COMPLETE` as done
- shows "Value Zone active" when Phase 1/2/3 are done and no Phase 7 conflict

Important lines:

- `ValueZonePage.jsx:12` dimensions
- `ValueZonePage.jsx:91-92` API calls
- `ValueZonePage.jsx:104-106` gate completion logic
- `ValueZonePage.jsx:113` all-three-done logic

Backend:

- `changepreneurship-backend/src/routes/value_zone_validator.py`
- old validator with passion/skill categories
- hardcoded sample market data for some categories
- session-based complete analysis
- endpoints: `/api/value-zone/analyze-passions`, `/analyze-skills`, `/analyze-market`, `/find-zones`, `/complete-analysis`

Problem:

- FE does not use backend value-zone validator.
- Backend validator uses generic category matching and sample market data.
- No canonical VentureState integration.
- No EvidenceLedger integration.
- No founder-idea/market fit scoring from actual answers/evidence.
- `DRAFT_COMPLETE` can mark Value Zone as active, which violates evidence-first rule.

---

## 3. Non-Negotiable Implementation Rules

1. **VentureState is source of truth.**
   Use `/api/v1/venture/state` or backend `VentureStateService`.

2. **EvidenceLedgerEntry is evidence source of truth.**
   Do not read legacy `EvidenceItem` for new logic.

3. **No mock / sample / static success states.**
   If data missing, show missing-data state and next action.

4. **No phase completion by form-only when product meaning requires validation.**
   `DRAFT_COMPLETE` means "draft done, validation missing".

5. **Every insight must say why.**
   User must see what caused a score/status/blocker.

6. **Every blocker must provide unlock condition.**
   Not just "blocked"; say exact next action.

7. **Every change must show impact.**
   If target customer, problem, pricing, evidence, or adoption signal changes, show affected outputs.

8. **AI may explain, not invent.**
   AI can synthesize structured data. AI must not fabricate evidence, traction, customers, market data, revenue, legal status, or validation.

---

## 4. Product Definition: Mind Map

### 4.1 What Mind Map Is

Mind Map is not a brainstorming canvas.

It is the **venture dependency graph**:

```text
Founder readiness
  -> founder constraints
  -> allowed route

Idea concept
  -> problem statement
  -> target customer
  -> value proposition
  -> assumptions

Market research
  -> evidence
  -> competitors
  -> validation gaps
  -> market verdict

Business pillars
  -> model
  -> pricing/funding
  -> operations
  -> deliverables

Tests/actions
  -> outcomes
  -> new evidence
  -> changed gates
  -> invalidated deliverables
```

Purpose:

- show what the platform currently believes
- show what that belief is based on
- show which parts are validated vs assumed
- show what is stale
- show contradictions
- show what changes affect downstream outputs
- let user navigate to the next risk-reducing action

### 4.2 What Mind Map Must Show

Minimum nodes:

| Node Type | Source | Meaning |
|---|---|---|
| `FOUNDER_PROFILE` | Phase 1 deliverable / VentureState | readiness, strengths, constraints |
| `VENTURE_CONCEPT` | VentureRecord / Phase 2 | clarified concept |
| `PROBLEM` | VentureRecord | problem statement |
| `TARGET_CUSTOMER` | VentureRecord + MarketContext | primary customer / beneficiary |
| `VALUE_PROPOSITION` | VentureRecord | proposed value |
| `ASSUMPTION` | VentureRecord.assumptions | untested claim |
| `EVIDENCE` | EvidenceLedgerEntry | proof item |
| `COMPETITOR` | CompetitorEntry | alternative / competitor |
| `MARKET_VERDICT` | MarketValidityReport / PhaseGateEvaluator | market validity status |
| `BUSINESS_PILLAR` | BusinessPillarsBlueprint | model/pricing/funding/ops |
| `DELIVERABLE` | VentureState deliverables | official/draft/stale outputs |
| `BLOCKER` | VentureState blockers + phase gates | hard/soft blocker |
| `ACTION` | UserAction / Action Center | required next action |
| `CHANGE_EVENT` | invalidation/change logs | what changed and impact |

### 4.3 Node Statuses

Every node must have status:

```text
MISSING
DRAFT
ASSUMED
VALIDATED
CONTRADICTED
STALE
BLOCKED
APPROVED
INVALIDATED
```

Rules:

- `ASSUMED`: user/internal/AI claim without external proof.
- `VALIDATED`: backed by required evidence threshold.
- `STALE`: evidence/deliverable has stale_at or invalidated_at.
- `CONTRADICTED`: newer evidence conflicts with old assumption/output.
- `BLOCKED`: prevents downstream phase/action.
- `APPROVED`: human-approved deliverable.

### 4.4 Edge Types

Every edge must have type:

```text
DEPENDS_ON
VALIDATED_BY
CONTRADICTS
AFFECTS
GENERATED
BLOCKS
UNLOCKS
REFRESHES
```

Examples:

- Target Customer `VALIDATED_BY` Evidence item.
- Market Verdict `DEPENDS_ON` Evidence summary.
- Business Pillars Blueprint `DEPENDS_ON` Target Customer + Value Proposition + Market Verdict.
- New evidence `AFFECTS` Phase 3 gate + Phase 4 gate.
- Changed target customer `REFRESHES` market research + pricing + outreach + business plan.
- Missing direct evidence `BLOCKS` Business Pillars.

### 4.5 Mind Map Page UX

Page sections:

1. **Header**
   - active venture name
   - current mode/status
   - last computed timestamp
   - evidence health summary

2. **Graph View**
   - grouped by phase/layer
   - nodes colored by status
   - edges visible on hover/select
   - no huge decorative graph if unreadable

3. **Selected Node Inspector**
   Shows:
   - source table/record
   - status
   - confidence
   - evidence backing it
   - downstream affected nodes
   - current blockers
   - CTA action

4. **Impact Panel**
   Shows recent changes:
   - what changed
   - what outputs are affected
   - whether regeneration/review required

5. **Gaps Panel**
   Shows missing critical inputs:
   - missing target customer
   - no direct evidence
   - stale competitor data
   - unapproved blueprint

6. **Action CTA**
   Must link to correct existing flow:
   - Evidence Ledger
   - Assessment phase
   - Action Center
   - Venture Profile deliverable approval

### 4.6 Mind Map API

Create canonical v1 endpoint.

Do not use old session-based route as product source.

Recommended:

```http
GET /api/v1/mind-map
POST /api/v1/mind-map/refresh
GET /api/v1/mind-map/node/:id
```

Response:

```json
{
  "venture_id": 12,
  "computed_at": "2026-05-08T12:00:00Z",
  "source_version": {
    "venture_state_computed_at": "...",
    "evidence_count": 5,
    "deliverable_count": 3
  },
  "summary": {
    "total_nodes": 24,
    "validated_nodes": 7,
    "blocked_nodes": 2,
    "stale_nodes": 1,
    "critical_gap": "Phase 4 needs direct customer evidence"
  },
  "nodes": [
    {
      "id": "target_customer",
      "type": "TARGET_CUSTOMER",
      "label": "Target Customer",
      "value": "Romanian early-stage founders",
      "status": "ASSUMED",
      "phase": 2,
      "source": {
        "kind": "VentureRecord",
        "id": 12,
        "field": "target_user_hypothesis"
      },
      "confidence": 62,
      "evidence_ids": [44, 45],
      "missing": [],
      "stale": false,
      "cta": {
        "label": "Validate target customer",
        "path": "/evidence-ledger?phase=3"
      }
    }
  ],
  "edges": [
    {
      "id": "target_customer__validated_by__e44",
      "from": "target_customer",
      "to": "evidence_44",
      "type": "VALIDATED_BY",
      "strength": "DIRECT"
    }
  ],
  "recent_changes": [
    {
      "id": 3,
      "changed": "Target customer changed",
      "impact": [
        "Market Research needs review",
        "Business Pillars Blueprint stale",
        "Outreach templates need regeneration"
      ],
      "severity": "HIGH"
    }
  ],
  "recommended_action": {
    "type": "ADD_DIRECT_EVIDENCE",
    "reason": "Business Pillars are blocked until direct customer signal exists.",
    "path": "/evidence-ledger?phase=3"
  }
}
```

### 4.7 Mind Map Backend Builder

Implement service:

```text
changepreneurship-backend/src/services/mind_map_service.py
```

Inputs:

- `VentureStateService.get_or_compute(user_id)`
- `VentureRecord`
- `EvidenceLedgerEntry`
- `MarketContext`
- `CompetitorEntry`
- `BusinessPillarsBlueprint`
- deliverables from VentureState
- blockers from VentureState
- action center pending actions
- invalidation/change logs where available

Output:

- pure JSON graph
- no writes unless refresh cache implemented

Important:

- No AI needed for first implementation.
- AI can later summarize graph, but graph itself must be deterministic.

### 4.8 Mind Map Acceptance Criteria

Must pass:

- If no active venture: page shows empty state + Start Venture CTA.
- If Phase 2 incomplete: idea nodes are missing/draft, not fake.
- If target customer exists but no direct evidence: target customer node = `ASSUMED`.
- If DIRECT evidence exists for target customer: target customer node links evidence and can become `VALIDATED`.
- If evidence stale: evidence node and dependent nodes show stale warning.
- If Business Pillars Blueprint generated before evidence change: blueprint node shows stale/needs review.
- If Phase 4 blocked: Business Pillars node status = `BLOCKED`, edge from missing evidence gap.
- No node claims "validated" without EvidenceLedger or approved deliverable basis.

---

## 5. Product Definition: Value Zone

### 5.1 What Value Zone Is

Value Zone is not "you completed three phases".

Value Zone is the evidence-based intersection of:

```text
Founder strengths/capacity
  × durable motivation/problem passion
  × founder-idea fit
  × founder-market fit
  × market demand evidence
  × execution feasibility
```

Purpose:

- tell user where they have real advantage
- separate passion from proof
- detect founder/idea/market mismatch
- determine whether current venture is inside or outside user's best zone
- recommend next action: continue, validate, narrow, get mentor, change customer, change role, pause, pivot

### 5.2 Current Page Must Change

Current issue:

```js
g.status === 'VALIDATED_COMPLETE'
|| g.compat_status === 'COMPLETED'
|| g.status === 'DRAFT_COMPLETE'
```

This treats `DRAFT_COMPLETE` as complete.

For Value Zone this is wrong.

`DRAFT_COMPLETE` means:

- user filled form
- product meaning not validated yet
- should show "mapped, not validated"

Value Zone status must not become `ACTIVE` from draft-only inputs.

### 5.3 Value Zone Statuses

Use these statuses:

```text
NOT_MAPPED
PARTIALLY_MAPPED
MAPPED_UNVALIDATED
ACTIVE_VALIDATED
CONFLICTED
STALE
BLOCKED
```

Meaning:

- `NOT_MAPPED`: not enough Phase 1/2 data.
- `PARTIALLY_MAPPED`: some dimensions exist.
- `MAPPED_UNVALIDATED`: internal fit exists, market proof missing.
- `ACTIVE_VALIDATED`: strong founder fit + market evidence + no hard blocker.
- `CONFLICTED`: founder/idea/market mismatch or Phase 7 STOP/PIVOT/PAUSE.
- `STALE`: key evidence or output stale.
- `BLOCKED`: hard blocker prevents responsible progress.

### 5.4 Value Zone Dimensions

Minimum dimensions:

| Dimension | Source | Evidence Required |
|---|---|---|
| Founder Strengths | Phase 1 / Founder profile | no external evidence required, but confidence based on answers/resume if present |
| Constraints / Runway | Phase 1 | no external evidence required, but blocks route |
| Problem Passion | Phase 2 | internal signal, not market proof |
| Founder-Idea Fit | Phase 1 + Phase 2 | logic-based fit |
| Founder-Market Fit | Phase 1 + Phase 3 | market access/credibility evidence |
| Market Demand | Phase 3 + EvidenceLedger | direct/behavioral evidence required |
| Execution Feasibility | Phase 4-6 | deliverable/action/prototype signals |

### 5.5 Value Zone Scoring

First implementation can be deterministic.

Suggested scores:

```text
founder_strength_score      0-100
constraint_risk_score       0-100 where higher = safer
motivation_durability_score 0-100
founder_idea_fit_score      0-100
founder_market_fit_score    0-100
market_evidence_score       0-100
execution_feasibility_score 0-100
```

Overall:

```text
value_zone_score = weighted score
```

Suggested weights:

- founder strengths: 15%
- constraints/runway: 10%
- motivation durability: 10%
- founder-idea fit: 15%
- founder-market fit: 20%
- market evidence: 25%
- execution feasibility: 5%

Hard overrides:

- no direct/behavioral market evidence → max status `MAPPED_UNVALIDATED`
- hard blocker in VentureState → `BLOCKED`
- Phase 7 STOP/PIVOT/PAUSE → `CONFLICTED`
- stale critical evidence → `STALE` or warning, depending severity
- no target customer → max status `PARTIALLY_MAPPED`

### 5.6 Evidence Quality Mapping

Evidence strength should affect market evidence score:

```text
BELIEF: 0
OPINION: 10
DESK_RESEARCH: 25
AI_RESEARCH: 30 but never validates
INDIRECT: 50
DIRECT: 75
BEHAVIORAL: 90
```

Important:

- `AI_RESEARCH` can inform, never validate.
- `DIRECT` and `BEHAVIORAL` unlock higher confidence.
- Externally validated evidence can add bonus.
- Stale evidence reduces score.

### 5.7 Value Zone API

Create canonical v1 endpoint.

Recommended:

```http
GET /api/v1/value-zone
POST /api/v1/value-zone/refresh
```

Response:

```json
{
  "venture_id": 12,
  "computed_at": "2026-05-08T12:00:00Z",
  "status": "MAPPED_UNVALIDATED",
  "score": 58,
  "headline": "Founder/problem fit exists, but market validation is not strong enough yet.",
  "dimensions": [
    {
      "id": "founder_strengths",
      "label": "Founder Strengths",
      "score": 72,
      "status": "MAPPED",
      "source": ["phase1", "founder_profile"],
      "evidence_basis": [],
      "why": "Strong product and customer discovery signals from self-discovery.",
      "gaps": []
    },
    {
      "id": "market_demand",
      "label": "Market Demand",
      "score": 45,
      "status": "UNVALIDATED",
      "source": ["phase3", "evidence_ledger"],
      "evidence_basis": [44, 45],
      "why": "Market has signals, but not enough direct/behavioral evidence.",
      "gaps": ["Add at least 1 direct customer interview or behavioral signal."]
    }
  ],
  "fit_summary": {
    "founder_idea_fit": {
      "score": 68,
      "status": "OK",
      "reason": "Motivation and skills partially align with required founder role."
    },
    "founder_market_fit": {
      "score": 42,
      "status": "WEAK",
      "reason": "User has limited direct access to target customer."
    }
  },
  "hard_limits": [
    {
      "type": "MARKET_EVIDENCE_REQUIRED",
      "reason": "Direct evidence is required before Business Pillars can be treated as validated.",
      "blocks": ["ACTIVE_VALIDATED", "product development confidence"]
    }
  ],
  "recommended_action": {
    "type": "ADD_DIRECT_EVIDENCE",
    "label": "Run 3 customer interviews",
    "path": "/action-center",
    "reason": "This is the fastest way to test founder-market fit and unlock stronger Value Zone status."
  },
  "do_not_claim": [
    "Do not claim this venture is validated.",
    "Do not generate investor-ready language yet."
  ]
}
```

### 5.8 Value Zone Backend Service

Implement service:

```text
changepreneurship-backend/src/services/value_zone_service.py
```

Inputs:

- `VentureStateService.get_or_compute(user_id)`
- `VentureRecord`
- Phase 1 report/profile if available
- Phase 2 clarified venture output
- `MarketContext`
- `EvidenceLedgerEntry`
- `CompetitorEntry`
- Phase 7 report if available
- blockers
- deliverables

Output:

- deterministic score/status
- clear reasons
- next action
- no mock market data

Do not depend on:

- session-only data from `value_zone_validator.py`
- hardcoded `market_data`
- generic category matching as primary source

Old `value_zone_validator.py` can be kept as legacy helper, but must not be canonical.

### 5.9 Value Zone Page UX

Page sections:

1. **Header**
   - status badge
   - score
   - active venture
   - current hard limit if any

2. **Main Verdict**
   Examples:
   - `Value Zone active and validated`
   - `Mapped, but market validation missing`
   - `Strong passion, weak founder-market fit`
   - `Viability conflict: Phase 7 recommends pivot`

3. **Dimension Cards**
   Each card:
   - score
   - status
   - why
   - evidence basis
   - missing data
   - link to fix

4. **Fit Matrix**
   Rows:
   - founder-idea fit
   - founder-market fit
   - market evidence
   - execution feasibility

5. **Evidence Basis**
   Show actual evidence items used.
   No evidence = say no evidence.

6. **Risk / Contradiction Panel**
   Show:
   - phase 7 STOP/PIVOT/PAUSE
   - market evidence contradiction
   - stale research
   - founder role mismatch

7. **Recommended Next Action**
   One clear CTA.

### 5.10 Value Zone Acceptance Criteria

Must pass:

- If Phase 1/2 done but Phase 3 has no direct evidence:
  - status = `MAPPED_UNVALIDATED`
  - not `ACTIVE_VALIDATED`
  - page explains market evidence missing

- If direct evidence exists but founder-market fit weak:
  - status may be `MAPPED_UNVALIDATED` or `CONFLICTED`
  - page recommends market access / mentor / customer access task

- If Phase 7 returns STOP/PIVOT/PAUSE:
  - status = `CONFLICTED`
  - page does not say Value Zone active without warning

- If all required evidence strong:
  - status = `ACTIVE_VALIDATED`
  - evidence basis shown

- If key evidence stale:
  - status = `STALE` or warning
  - next action = refresh evidence

- No sample market category text unless backed by user data or real integration.

---

## 6. Shared Data Rules

### 6.1 Evidence Counting

Correct evidence shape from backend:

```json
{
  "strength_distribution": {
    "by_strength": {
      "DIRECT": 2,
      "BEHAVIORAL": 1
    },
    "direct_count": 3,
    "has_direct": true
  }
}
```

Frontend must not do:

```js
dist.DIRECT + dist.BEHAVIORAL
```

Frontend must use:

```js
dist.direct_count
// or
dist.by_strength.DIRECT + dist.by_strength.BEHAVIORAL
```

### 6.2 Phase 4 Evidence Meaning

Phase 4 unlock should be based on direct/behavioral market evidence from Phase 3/market validation context.

Do not require evidence item `phase = 4` to unlock Phase 4.

Correct meaning:

```text
Business Pillars may start when market validation has at least one DIRECT or BEHAVIORAL signal.
```

Wrong meaning:

```text
Business Pillars requires evidence tagged as phase 4.
```

### 6.3 Draft vs Validated

`DRAFT_COMPLETE`:

- form/draft exists
- not validated
- can sometimes unlock next work
- must not be treated as proof

`VALIDATED_COMPLETE`:

- phase purpose fulfilled
- required evidence/content/deliverable checks passed

For Value Zone:

- `DRAFT_COMPLETE` may map a dimension
- only `VALIDATED_COMPLETE` or evidence-backed result validates it

---

## 7. Suggested Implementation Order

### Step 1: Fix Data Semantics First

Before building fancy UI:

- fix evidence distribution consumption in FE
- fix gap analysis for Phase 4 to count market validation evidence, not `phase=4`
- ensure `/v1/venture/state/refresh` after evidence add
- add test proving Phase 3 direct evidence unlocks Phase 4

### Step 2: Build ValueZoneService

Create backend deterministic service:

- reads VentureState
- reads EvidenceLedger
- reads venture/phase outputs
- returns score/status/dimensions/reasons

No AI. No mock.

### Step 3: Rewire ValueZonePage

Frontend:

- call `/v1/value-zone`
- remove local completion-only logic
- render status/dimensions/hard limits/evidence basis
- show missing-data states

### Step 4: Build MindMapService

Backend:

- graph builder
- node statuses
- edge types
- recent impact/change data
- recommended action

### Step 5: Rewire MindMappingPage

Frontend:

- call `/v1/mind-map`
- render graph/list hybrid
- node inspector
- impact panel
- gaps/CTA

### Step 6: Retire Legacy Routes Or Mark Legacy

Routes:

- `/api/mind-mapping/*`
- `/api/value-zone/*`

Options:

1. keep but mark legacy
2. wrap them around new v1 services
3. delete later after tests prove no usage

Do not let old routes become parallel truth.

---

## 8. Testing Requirements

### 8.1 Backend Unit Tests

Add tests for:

- `ValueZoneService` no evidence → `MAPPED_UNVALIDATED`
- `ValueZoneService` direct evidence → higher market score
- `ValueZoneService` behavioral evidence → high market score
- `ValueZoneService` Phase 7 STOP → `CONFLICTED`
- `ValueZoneService` stale evidence → `STALE` warning
- `MindMapService` no venture → empty graph
- `MindMapService` target customer + evidence → `VALIDATED_BY` edge
- `MindMapService` blocked Phase 4 → Business Pillars node `BLOCKED`
- `MindMapService` stale deliverable → deliverable node `STALE`

### 8.2 API Tests

Add tests:

```text
GET /api/v1/value-zone
GET /api/v1/mind-map
POST /api/v1/value-zone/refresh
POST /api/v1/mind-map/refresh
```

Assertions:

- authenticated required
- response shape stable
- no sample data in response
- no success status without required evidence

### 8.3 Playwright E2E Tests

Add full browser tests:

1. Login/create test user.
2. Complete Phase 1 + Phase 2.
3. Open Value Zone.
4. Assert status is not `ACTIVE_VALIDATED`.
5. Add AI research only.
6. Assert still not active.
7. Add DIRECT evidence.
8. Refresh VentureState.
9. Open Value Zone.
10. Assert market evidence dimension improves and evidence item appears.
11. Open Mind Map.
12. Assert evidence node exists.
13. Assert target customer has `VALIDATED_BY` edge/inspector evidence.
14. Change target customer.
15. Assert affected outputs panel appears.

### 8.4 Visual Tests

Screenshots:

- Value Zone empty/partial
- Value Zone mapped unvalidated
- Value Zone active validated
- Value Zone conflicted
- Mind Map empty
- Mind Map with blocked Phase 4
- Mind Map with evidence edges
- Mind Map stale/impact state

### 8.5 Guard Tests

Add static guard tests:

- Value Zone page must not contain hardcoded `market_data`.
- Value Zone page must not mark `DRAFT_COMPLETE` as fully validated.
- Mind Map page must call `/v1/mind-map`.
- Value Zone page must call `/v1/value-zone`.
- No new logic reads legacy `EvidenceItem`.
- No new canonical logic uses Flask `session` for value zone/mind map.

---

## 9. Definition Of Done

Mind Map done when:

- page reads canonical `/v1/mind-map`
- graph contains real venture/evidence/deliverable/action nodes
- statuses are deterministic and source-backed
- selected node explains source + evidence + downstream impact
- stale/blocker/contradiction states visible
- no mock/static success claims

Value Zone done when:

- page reads canonical `/v1/value-zone`
- status is not based only on phase completion
- `DRAFT_COMPLETE` does not equal validated
- evidence basis visible
- founder-idea fit and founder-market fit represented
- weak/no evidence blocks active/validated state
- Phase 7 STOP/PIVOT/PAUSE creates conflict state
- no hardcoded sample market data used as proof

Full done when:

- backend tests green
- Playwright E2E green
- visual tests updated and green
- full suite green, not only focused tests

---

## 10. Claude Implementation Notes

Do not start by making UI prettier.

Correct order:

1. backend truth
2. API contract
3. FE wiring
4. E2E proof
5. visual polish

If unsure:

- prefer "unknown / missing / needs validation" over invented confidence
- prefer one clear CTA over many generic suggestions
- use EvidenceLedger and VentureState
- never make a green success panel unless backend status says it is allowed

Core loop to implement:

```text
User changes input/evidence
  -> VentureState refreshes
  -> Value Zone status recalculates
  -> Mind Map dependencies recalculate
  -> affected outputs are marked stale/needs review
  -> Action Center proposes next action
  -> user can see why
```

That loop is the ecosystem.

