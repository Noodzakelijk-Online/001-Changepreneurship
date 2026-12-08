# Changepreneurship — Venture Building & Knowledge Propagation Graph (`DOC-VBDG-002`)

**Status:** Canonical Authoritative Specification (`dependency_graph_version: "3.0"` · `CKPG v3.0`)
**Companion Authorities:** [PHASE_GATE_MATRIX.md](../changepreneurship-backend/PHASE_GATE_MATRIX.md), [canonical_state_contract.md](../changepreneurship-backend/canonical_state_contract.md), [HUMAN_VENTURE_CAPABILITY_FRAMEWORK.md](./HUMAN_VENTURE_CAPABILITY_FRAMEWORK.md), [ENTREPRENEUR_KNOWLEDGE_TAXONOMY.md](./ENTREPRENEUR_KNOWLEDGE_TAXONOMY.md)

---

## 1. Canonical End-to-End Venture Building Sequence

Every step produces structured outputs that become explicit **upstream inputs, pre-fill drafts, option filters, and consistency checks** for downstream questions and deliverables:

1. **Stage 0 — Pre-Journey Onboarding (`OnboardingSnapshot`)**
   - Captures initial problem/idea (`q_problem`), target user (`q_who`), initial evidence (`q_evidence`), runway band (`q_runway`), weekly time (`q_time`), primary fear (`q_fear`), regulatory flag (`q_regulatory`), and `starting_point`.
2. **Phase 1 — Self Discovery & Founder Readiness (`self_discovery`, `FounderReadinessProfile`)**
   - Evaluates founder fit, capacity (`weekly_available_hours`), financial runway & parachute floor (`financial_runway_months`, `liquid_savings`, `monthly_essential_burn`, `monthly_outside_income`, `income_stable`), legal constraints (`legal_restrictions`), wellbeing, and initial concept framing (`idea_description`, `target_user_description`, `value_proposition`, `first_use_case`, `falsification_criteria`, `primary_fear`).
3. **Phase 2 — Idea Discovery & Concept Definition (`idea_discovery`, `VentureRecord` + `AssumptionRecord`)**
   - Converts raw problem/idea and founder alignment (`passion-work-matrix`, `current-skills`, `cause-alignment`) into structured problem/value/target definitions, `sector_family`, testable claims (`AssumptionRecord.claim`), and an evaluated opportunity.
4. **Phase 3 — Market Research & Evidence Validation (`market_research`, `MarketContext` + `CompetitorEntry` + `MarketValidityReport`)**
   - **Logical Section Order:**
     1. `problem-classification` (`problem-type`, `problem-urgency`, `problem-frequency`) — classify severity & cadence of the Phase 2 problem first
     2. `customer-research` (`primary-persona`, `customer-journey`, `customer-validation`) — ground persona & journey around that classified problem
     3. `stakeholder-mapping` (`stakeholder-ecosystem`) — map regulators (surfaced from Onboarding/Phase 1/sector), buyers, suppliers, investors
     4. `competitive-analysis` (`competitor-identification`, `competitive-advantage`, `market-positioning`) — compare alternatives for that persona & problem
     5. `market-validation` (`validation-methods`, `success-metrics`, `validation-timeline`) — lock validation plan tied to time capacity & Phase 2 claims
     6. `research-insights` — synthesized Market Validity Report (`claim`-keyed assumptions reconciled against fresh evidence)
5. **Phase 4 — Business Pillars & Venture Design (`business_pillars`, `BusinessPillarsData` + `BusinessPillarsBlueprint` + VOS `RiskRecord`)**
   - Defines customer segments (`target-segments` → quick-pick chips for `segment-priority`), value proposition canvas & USP, revenue/business model, 3-year financial projections (`financial-projections` ↔ `venture-financial-model`), funding strategy, risk register (synced to VOS `RiskRecord`), key resources/partnerships, and GTM launch timeline.
6. **Phase 5 — Product Concept Testing (`product_concept_testing`, `ConceptTestData` + `ConceptTestResult` + `EvidenceLedgerEntry`)**
   - Tests the Phase 4 USP & Phase 2/3 validation hypothesis (`pct-s1-*`), records sample size (`pct-s2-2`) and concrete conversions (`pct-s3-5`), computes live conversion rate, records traceable `EvidenceLedgerEntry`, and validates signal (`STRONG`/`MODERATE`/`WEAK`/`NONE`).
7. **Phase 6 — Business Development & Operating Environment (`business_development`, `BusinessDevData` + `VentureEnvironment` + `DocumentRecord` + VOS `RiskRecord`)**
   - Synthesizes validated Phase 1–5 truths into operating blueprint, GTM execution, legal/tax structure (surfaced with Phase 1/Onboarding legal/regulatory signals), risk mitigations (`RiskRecord`), 30/60/90-day roadmap (`bd-s5-3..5`), and hash-bound Phase 6 documents (`PITCH_DECK`, `FINANCIAL_MODEL`, `SOP` with populated `source_ids` and `evidence_ids`).
8. **Phase 7 — Business Prototype Testing (`business_prototype_testing`, `PrototypeTestData` + `PrototypeTestResult`)**
   - Captures real-world traction (`pt-s1-1` = `none` conditionally skips `pt-s1-2`), conversion funnel (`pt-s2-1`/`pt-s2-2`), delivery & unit-economic reality (`pt-s4-1`/`pt-s4-2`), and produces deterministic **Plan-vs-Actual** comparison against Phase 4/5/6 commitments.
9. **Downstream Operating Surfaces**
   - **Venture Builder** (`venture_builder_seed`): Component-scoped upstream insights from Phases 1–7 (`problem_opportunity`, `customer_system`, `value_proposition`, `market_arena`, `competition_alternatives`, `economic_model`, `finance_capital`, `channels`, `marketing`, `operations`, `legal_compliance`, `risk_control_audit`, `founder_readiness`, `strategy`, `offering`).
   - **Startup Tools** (`startup_tools_prefill`): One-click defaults for Unit Economics (`runway`), Growth Strategy, Startup Formation, and Equity Split.
   - **Audience Blueprints & Post-Journey Roadmap**: Full Phase 1–7 inclusion (`ConceptTestResult` + `PrototypeTestResult` + Phase 6 30/60/90-day roadmap).

---

## 2. Canonical Question X → Question Y Dependency Matrix

### 2.1 Cross-Phase Links (14 Core Chains)

| # | Upstream Output (`Question X / Source`) | Downstream Consumer (`Question Y / Surface`) | Transfer Mode |
|---|---|---|---|
| 1 | Onboarding `q_problem` -> P1 `idea_description` -> P2 `problem-experiences` & `problem-observation` | P3 `problem-type`/`problem-urgency`, P5 `pct-s1-1`, P6 `bd-s1-1`, Builder `problem_opportunity` | Prefill + Upstream Context + Draft |
| 2 | Onboarding `q_who` -> P1 `target_user_description` -> P2 `target-customer` -> P3 `primary-persona` | P4 `target-segments` -> P4 `segment-priority` chips -> P5 `pct-s1-2` -> P6 `bd-s1-3` & `bd-s3-1` -> Builder `customer_system` | Prefill + Quick-Pick Chips + Context |
| 3 | P1 `value_proposition` -> P2 `value-proposition` | P4 `value-proposition-canvas` & `unique-selling-proposition` -> P5 `pct-s1-3` -> P6 `bd-s1-2` -> Builder `value_proposition` | Prefill + Upstream Context + Draft |
| 4 | Onboarding `q_runway` -> P1 `financial_runway_months`, `liquid_savings`, `monthly_essential_burn`, `monthly_outside_income` | P4 `venture-financial-model.starting_cash_available`, `financial-projections`, `funding-strategy` -> P6 `bd-s2-4` -> Builder `finance_capital` -> Startup Tools `unit_economics` | Prefill + Consistency Guard + Seed |
| 5 | Onboarding `q_time` -> P1 `weekly_available_hours` | P3 `validation-timeline`, P4 `launch-timeline`, P6 `bd-s5-3..5`, Equity Split tool | Prefill + Capacity Check |
| 6 | Onboarding `q_evidence` -> P1 `has_spoken_to_users` | P3 `customer-validation` & `validation-methods`, P5 `pct-s2-1`/`pct-s2-2` | Prefill + Validation Gate Context |
| 7 | Onboarding `q_fear` (+ `RiskRecord`) -> P1 `primary_fear` | P4 `risk-register` -> VOS `RiskRecord` -> P6 `bd-s5-1` & `bd-s5-2` -> Builder `risk_control_audit` | Prefill + Draft + Risk Sync |
| 8 | P3 `competitor-identification`, `competitive-advantage`, `market-positioning` | P4 `unique-selling-proposition`, P6 `bd-s1-4` -> Builder `competition_alternatives` & `strategy` | Context + Cross-Phase Bridge |
| 9 | P3 `willingness_to_pay`/`estimated_price_range` -> P4 `revenue-model`, `business-model-canvas`, `financial-projections`, `venture-financial-model` | P6 `bd-s2-1`, `bd-s2-2`, `bd-s2-3`, P7 `pt-s4-1`/`pt-s4-2` (`plan_vs_actual`), Builder `economic_model` | Draft + Plan-vs-Actual + Seed |
| 10 | P3 `stakeholder-ecosystem.suppliers` -> P4 `key-partnerships`, `customer-acquisition`, `marketing-channels`, `launch-timeline` | P6 `bd-s3-1..4` (GTM), Builder `channels` & `marketing`, Growth Strategy tool | Draft + Upstream Context + Seed |
| 11 | P1 `domain_skill_level`, `relevant_experience_years`, `has_technical_cofounder`, `using_nocode_tools` -> P2 `current-skills` & `sector_family` | P4 `key-resources`, P6 `bd-s4-4`, Builder `founder_readiness` & `operations`, Equity Split tool | Capability Warning + Context |
| 12 | Onboarding `q_regulatory` + P1 `legal_restrictions` (`has_non_compete`, `employer_ip_risk`, `immigration_restriction`) + P2 `sector_family` | P3 `stakeholder-ecosystem.regulators`, P6 `bd-s4-1` (Legal/Tax) & `bd-s4-4`, Builder `legal_compliance`, Startup Formation tool | Legal/Regulatory Alert + Seed |
| 13 | P1 `falsification_criteria` + P3 `customer-validation`, `validation-methods`, `success-metrics` | P5 `pct-s1-4` (success threshold), `pct-s2-1` (method), `pct-s4-3` (evidence strength) | Upstream Context + Draft |
| 14 | P1 `paying_customers_exist` + P4 `financial-projections` + P5 `pct-s2-2`/`pct-s3-5` + P6 `bd-s5-3..5` | P7 `pt-s1-1..2`, `pt-s2-1..2`, `pt-s4-1..2`, `pt-s6-1` -> Post-Journey Roadmap & Audience Blueprints | Plan-vs-Actual + Conditional Skip + Sync |

### 2.2 Intra-Phase Links & Consistency Checks

- **Phase 2:** `passion-work-matrix` & `current-skills` surface synthesis above `value-proposition`; `problem-experiences` + `problem-observation` + `value-proposition` + `target-customer` appear as context on `opportunity-criteria`.
- **Phase 3:** Reordered sections evaluate problem severity before customer persona, regulators, and competitors; `competitor-identification` shows directly above `competitive-advantage` and `market-positioning`; `customer-validation` selection shows above `validation-methods`.
- **Phase 4:** `target-segments` generates clickable quick-pick chips in `segment-priority`; `venture-financial-model` provides structured numeric baseline beside `financial-projections`; `funding-strategy === 'bootstrap'` warns when Phase 1 runway `< 3m` without stable outside income; `risk-register` persists into VOS `RiskRecord`.
- **Phase 5:** Live conversion ratio computed from `pct-s2-2` vs `pct-s3-5`; warns immediately if `pct-s3-5 > pct-s2-2` or if `pct-s3-5 == 0` while selecting `pct-s4-3 === 'STRONG'`; `pct-s1-1` shows above `pct-s2-4`.
- **Phase 6:** `bd-s5-1` (risks) + Phase 4 `risk-register` show directly above `bd-s5-2` (mitigations); Phase 1/Onboarding legal & regulatory risks trigger a structured warning on `bd-s4-1`; `bd-s5-3..5` feed Post-Journey Roadmap.
- **Phase 7:** Selecting `pt-s1-1 === 'none'` skips `pt-s1-2`; live conversion rate shown from `pt-s2-1`/`pt-s2-2`; warns if `pt-s2-2 > pt-s2-1` or `pt-s1-1 === 'none'` paired with `pt-s4-1 === 'above_plan'`.

---

## 3. Non-Negotiable Platform Invariants

1. **Sequential Gates Stay Strict:** Core phases `1 -> 7` are NEVER skipped regardless of `user_type` or `starting_point` ([test_user_type_phase_skip_policy.py](../changepreneurship-backend/tests/test_user_type_phase_skip_policy.py)); only sub-questions conditional on prior answers (e.g., `pt-s1-2` when `pt-s1-1 === 'none'`) are skipped.
2. **Never Silently Overwrite User Input:** Suggested drafts and Onboarding carry-forwards apply ONLY when a target field is empty or via an explicit one-click **"Use as starting draft"** action.
3. **AI Never Validates Gates:** Cross-phase links and pre-fills carry founder-authored data and rule-engine outputs; only verified `DIRECT`/`BEHAVIORAL` evidence and approved artifacts satisfy phase gates.
4. **Strict Multi-Venture Scoping:** All Phase 2–7 and VOS queries scope to the active `venture.id` (falling back to `None` only for legacy unscoped records).

---

## 4. Unified Canonical Knowledge & Propagation Graph (`CKPG v3.0`)

Upgrades the 1-hop `v2.0` dependency graph into a full **Hub-and-Spoke Canonical Fact DAG** (`src/data/knowledge_graph_schema.py`, `src/services/derived_formula_engine.py`, `src/services/knowledge_graph_engine.py`):

- **34 Typed Canonical Facts (`FACT_*`) across 8 Domains:** Every producer (`ONB:*`, `P1:*..P7:*`, `OB-*`, `TREE:*`) fills typed Canonical Facts consumed downstream by subsequent phases, Venture Builder components, Startup Tools, Venture Tree subnodes (`F1.1..B10.4`), and Online Launch Blueprint steps (`OB-01..OB-10`).
- **Transitive Multi-Hop Traversal (`X -> Y -> Z`):** `KnowledgeGraphEngine` runs acyclic BFS over `build_node_adjacency()` (`max_hops=4`) and enriches `GET /api/v1/journey/context` and `GET /api/v1/knowledge-graph/*` (`context`, `node/<node_id>`, `impact-preview`, `acknowledge-stale`).
- **9 Executable Formula Calculators (`DerivedFormulaEngine`):** Computes live advice from founder-entered numbers (never fabricating estimates when inputs are absent):
  - `FX_RUNWAY_NET_BURN`, `FX_PRO_MERCHANT_41_UNIT_BREAKEVEN`, `FX_EFMD_PRICE_CUT_EROSION`, `FX_LTV_CAC_RATIO`, `FX_Q4_SEASONAL_RESERVE`, `FX_HOSTING_BANDWIDTH_TIER`, `FX_CPM_VS_CPC_BREAKEVEN`, `FX_CONVERSION_AND_PLAN_VS_ACTUAL`, `FX_HOME_OFFICE_AND_DEPRECIATION`.
- **Reactive Stale Ripple Without Silent Overwrites:** Saving a phase records SHA-256 `upstream_hash` watermarks inside `venture_tree_context.knowledge_graph_watermarks`. When Question `X` changes later, already-answered downstream `Y`/`Z` nodes flag `stale: true` with 1-click acknowledgment (`POST /api/v1/knowledge-graph/acknowledge-stale`) inside `AssessmentShell.jsx` and the **Knowledge Graph (`X -> Y -> Z`)** tab in `VentureTreeExplorer.jsx`.
- **AI Engine Injection:** `AIContextBuilder` embeds a bounded `knowledge_graph` slice (`<= 2,500` chars) strictly under locked `SENSITIVE_DATA` consent.
