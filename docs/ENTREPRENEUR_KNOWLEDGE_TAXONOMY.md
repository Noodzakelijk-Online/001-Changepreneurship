# Changepreneurship Unified Dual-Axis Master Tree & Knowledge Taxonomy

**Document ID:** `DOC-EKT-001`  
**Status:** Canonical Architecture & Playbook Reference  
**Covers:** First-Principles Dual-Axis Model (`F1–F8` + `B0–B10`) · EFMD / Jonathan T. Scott (36 Chapters) · Entrepreneur.com (8 Core Pillars & Encyclopedia) · Online Business Launch Blueprint (19 Chapters / 10 Steps, Modernized) · AI Context Engine Integration  

---

## 1. Honest Source Scope & Knowledge Distillate

Changepreneurship synthesizes practical entrepreneurship knowledge into original, structured, machine-readable rules, formulas, checklists, trade-offs, and deterministic failure-prevention patterns — never copying copyrighted prose verbatim.

| Source | Coverage & Scope | Role in Engine |
| :--- | :--- | :--- |
| **First-Principles Dual-Axis Model** | Complete 8 Founder capability layers (`F1–F8`, 34 sub-nodes) + 11 Business lifecycle stages (`B0–B10`, 46 sub-nodes), 3-tier Safety Ladder (`N1/N2/N3`), and Certainty Ladder (`V0–V5`). | Single canonical hierarchy (`src/data/venture_tree_schema.py`) unifying Phases 1–7, 44 Venture Builder components, 13 VentureKernel criteria, and 13 Operating Matrix dimensions. |
| **EFMD / Jonathan T. Scott (2nd Ed.)** | All **36 chapters** across Parts I–IV (*The Entrepreneur's Guide to Building a Successful Business*, based on empirical research across 224 SMEs in 14 countries). | Playbook patterns, 4 entry routes + acquisition/franchise due diligence, 13 failure causes, 18 pricing strategies, Garvin's 8 quality dimensions, 12-step delegation, cash vs. profit, circular waste reduction. |
| **Entrepreneur.com (`entrepreneur.com`)** | All **8 core editorial hubs & Encyclopedia** (`Starting a Business`, `Growing a Business`, `Money & Finance`, `Leadership`, `Science & Technology`, `Living`, `Franchises`, `Encyclopedia`). *Honest scope note:* distills timeless operational frameworks, SBA/bootstrapping/VC/SAFE/term-sheet structures, FDD 23-item due diligence, unit economics (CAC/LTV/Burn Multiple/Payback), SEO/funnel/retention, HR contractor vs. employee compliance, cybersecurity/privacy, founder burnout/80%-capacity, and SDE/EBITDA exit valuation — rather than scraping transient daily news archives. | Playbook enrichments, SaaS/ecommerce metrics, FDD/investment/exit due diligence, AI/automation & cybersecurity governance, deterministic failure triggers, and bounded AI context injection. |
| **Online Business Launch Blueprint (`online_business_blueprint_19ch`)** | All **19 chapters across Parts I–VI** (*Starting an Online Business For Dummies*, 4th Ed., Greg Holden — modernized for contemporary SaaS/PSP/SEO/compliance stacks). | Sequential 10-Step Launch Track (`OB-01`..`OB-10`, **81 persistent gates**), **12 Online Archetypes** (all 11 Ch. 19 plays + Ch. 2 flavors), 4 Site Goal Models, Ch. 18 10-Feature Pre-Launch QA, **19 full chapter modules (`CH-01`..`CH-19`)** across **76 TOC section clusters** with **112 operational rules**, **32 100%-bilingual Decision Matrices**, **19 Step-by-Step Procedures**, **50 bilingual formulas/benchmarks**, **27 Case-Study Lessons**, **38 Warnings**, 4 Field-Level Accounting Schemas, and **14 online failure-prevention rules (`FP_ONLINE_*`)**. |
| **Future Resources Registry** | Modular `KNOWLEDGE_SOURCES` catalog in `src/data/venture_playbook_kb.py`. | Ready to ingest additional book chapters, regional guides, or founder playbooks into the exact same node keys without schema breaks. |

---

## 2. Unifying 4 Silos Into One Canonical Tree

Previously, Changepreneurship held four disconnected hierarchies:
1. **Phases 1–7** (`self_discovery` through `business_prototype_testing`)
2. **44 Venture Builder Components** (`VENTURE_COMPONENT_SPECS`)
3. **13 VentureKernel Criteria** (`VentureKernel.CRITERIA`)
4. **13 FounderOperatingMatrix Dimensions** (`FounderOperatingMatrixService`)

In `src/data/venture_tree_schema.py`, every component, kernel criterion, matrix dimension, and phase gate projects onto the **Canonical Dual-Axis Tree**:
- **Spoor A — De Ondernemer (`F1–F8`):** Personal legal clearance, personal survival floor, mindset/identity, energy/executive bandwidth (strictly GDPR Art. 9 safe-harbor — no clinical labels), time/workspace, household/mentor/co-founder governance, 0→1 core skills, and founder–venture fit.
- **Spoor B — Het Bedrijf (`B0–B10`):** Direction & entry route, problem & buyer system, market & triangulated research, strategy & 3 product layers, MVP/concept testing, unit economics & pricing, legal/HR/IP/ethics, finance/bookkeeping/funding mix, marketing/sales/retention, operations/quality/supply-chain/tech/location, and KPIs/delegation/cooperative networks/international/exit.

---

## 3. Knowledge Mapping Matrix (`F1–F8` & `B0–B10`)

### Spoor A — De Ondernemer (`F1–F8`)

| Node | Sub-Nodes | Key EFMD & Entrepreneur.com Patterns | Linked Platform Primitives |
| :--- | :--- | :--- | :--- |
| **F1** Legal & Formal Clearance | `F1.1` Employer & IP · `F1.2` Personal Eligibility · `F1.3` Sector Barriers · `F1.4` Benefits & Partner Consent | Clean laptop/hours/IP separation; visa/residency; KYB banking; zoning/VOG/permits; benefit cliff & spousal consent. | `Phase 1`, `legal_employment`, `legal_compliance`, `industry_modules`, `legitimate_boundary` |
| **F2** Personal Financial Floor | `F2.1` Personal Budget · `F2.2` Liquid Runway · `F2.3` Income Bridge · `F2.4` Debt & Dependants · `F2.5` Lost Benefits/Insurance · `F2.6` Experiment Budget · `F2.7` Financial Literacy | Unencumbered cash vs. locked wealth; 3–6m+ cushion before leaving job; health/disability/pension gap; affordable loss; revenue ≠ VAT ≠ profit ≠ cash. | `Phase 1`, `financial_readiness`, `FinancialRecordsPage`, `finance_capital` |
| **F3** Identity & Mindset | `F3.1` Ownership · `F3.2` Uncertainty · `F3.3` Rejection & Truth · `F3.4` Perseverance vs. Stubbornness · `F3.5` Visibility & Motive | EFMD Attitude/Implementation/Diligence; 4 fears (age, money, rejection, education); healthy staircase of success; overconfidence bias vs. disconfirmation; pull vs. escape motives. | `Phase 1`, `motivation_quality`, `founder_idea_fit`, `purpose_mission_vision` |
| **F4** Bandwidth & Recovery | `F4.1` Energy & 80%-Rule · `F4.2` Executive Control & Decision Fatigue · `F4.3` Stability & Pause Plan | Overwork warning signs & neurological recovery; design 20% slack in schedule; avoid "safe busyness"; identity separation (*GDPR Art. 9 safe-harbor — operational pacing only, never medical diagnosis*). | `Phase 1`, `health_energy`, `personal_stability`, `founder_readiness` |
| **F5** Time, Rhythm & Tools | `F5.1` Uninterrupted Hours · `F5.2` Weekly Cadence · `F5.3` Clean Own Stack · `F5.4` Home Logistics | Protected calendar blocks; daily 15-min open/close routine; own domain/phone/laptop/CRM separate from employer/personal; sacred workspace boundaries. | `Phase 1`, `time_capacity`, `founder_readiness`, `physical_footprint` |
| **F6** Household, Network & Co-Founders | `F6.1` Household Alignment · `F6.2` Mentors & Peer Circle · `F6.3` Target Market Access · `F6.4` Co-Founder Governance Triad | Explicit partner alignment on time/risk; masterminds to prevent founder loneliness; complementary roles, 4y/1y vesting cliff, PIIA IP transfer, deadlock breaker. | `Phase 1`, `network_mentorship`, `founder_market_fit`, `ownership_rights`, `governance_decisions` |
| **F7** Core 0→1 Skills | `F7.1` Listen & 30s Explain · `F7.2` Build/Arrange Small · `F7.3` Sell & Ask for Money · `F7.4` Margin & Admin Math · `F7.5` Fast Learning | Discovery listening without pitching; concierge execution; asking price/order without stammering; napkin margin/break-even check; digital & bookkeeping hygiene. | `Phase 1–2`, `skills_experience`, `capabilities_assets`, `sales_operations` |
| **F8** Self-Knowledge & Fit | `F8.1` Lifestyle & Ambition · `F8.2` Energy Givers/Drainers · `F8.3` Cash Horizon & Entry Fit · `F8.4` Unfair Advantage | Solo vs. SME vs. VC-scale lifestyle match; 60-day cash need vs. 18-month build; matching founder habits to entry route. | `Phase 1–2`, `founder_idea_fit`, `founder_market_fit`, `venture_identity`, `goals_outcomes` |

### Spoor B — Het Bedrijf (`B0–B10`)

| Node | Sub-Nodes | Key EFMD & Entrepreneur.com Patterns | Linked Platform Primitives |
| :--- | :--- | :--- | :--- |
| **B0** Direction, Scope & Entry Route | `B0.1` Purpose & Goals · `B0.2` Boundary · `B0.3` Entry Route & Business Type · `B0.4` Stop/Pivot/Exit Criteria | 4 routes (Part-time, Startup, Buy Existing 15-pt DD, Franchise FDD 23-item DD); exit & stop criteria set upfront. | `Phase 1–2`, `venture_identity`, `purpose_mission_vision`, `goals_outcomes`, `boundary` |
| **B1** Problem & Audience | `B1.1` Problem Urgency · `B1.2` User/Decider/Payer · `B1.3` Alternatives · `B1.4` Customer Evidence & External Idea Sources | 79% of strong ideas come from customers/suppliers/competitors/market (EFMD); buyer ≠ user separation; non-leading discovery questions. | `Phase 2–3`, `idea_clarity`, `problem_opportunity`, `customer_system`, `problem`, `beneficiaries` |
| **B2** Market & Research | `B2.1` Reachable Niche & Demographics · `B2.2` Competitors · `B2.3` External Trends & IFC Criteria · `B2.4` Triangulation, Pilot, SWOT & Assumptions | Triangulate primary + secondary data; pilot-test surveys; IFC 5 location rules; honest SWOT; separate fact from assumption. | `Phase 3`, `market_validity`, `evidence_quality`, `market_demand`, `competition_ecosystem`, `external_environment`, `assumptions_evidence` |
| **B3** Strategy & Promise | `B3.1` Value Prop & 3 Product Layers · `B3.2` Strategic Focus & Paradoxes · `B3.3` Defensibility & Small-Firm Edge | Core / Actual / Augmented product; low-cost vs. differentiation vs. niche vs. innovation; 7 business model paradoxes; speed/personal service vs. giants. | `Phase 4`, `value_proposition`, `strategic_choices`, `competitive_advantage` |
| **B4** Offering & MVP | `B4.1` Core Offer & Product-to-Service · `B4.2` Concierge/MVP Design · `B4.3` Concept Test & Objections · `B4.4` Iteration & Lifecycle (Uses/Users/Usage) | Stahel product-to-service; test demand before heavy CapEx; capture disconfirmation; extend lifecycle via Uses/Users/Usage. | `Phase 4–5`, `offering_portfolio`, `offering` |
| **B5** Business Model & Unit Economics | `B5.1` Value Architecture · `B5.2` 18 Pricing Mechanics · `B5.3` Unit Economics (GM, CAC, LTV, Payback) · `B5.4` Cash Conversion & Payment Terms | Target costing vs. value pricing vs. cost-plus; 10% price cut = up to 50% profit loss; LTV:CAC ≥ 3:1 (gross-profit LTV); Net-30/prepay cash gap control. | `Phase 4 & 6`, `business_model`, `economic_model`, `sustainability` |
| **B6** Legal, HR, IP & Ethics | `B6.1` Entity & Dedicated Bank · `B6.2` Contracts & Contractor Classification · `B6.3` Privacy/Compliance/DD · `B6.4` IP, PIIA & Governance · `B6.5` Insurance & Ethics Litmus Test | Sole prop vs. Partnership (8-pt articles) vs. LLC/BV/Corp; 1099/ZZP misclassification test; FDD 14-day/Item 19/20/21; PIIA + 83(b)/vesting; E&O/Cyber/D&O/Home-policy exclusion; 2-round ethical check. | `Phase 6`, `legal_compliance`, `ownership_rights`, `governance_decisions`, `ip_innovation`, `risk_control_audit`, `security_privacy_resilience`, `ethics_impact_sustainability`, `industry_modules`, `governance`, `legitimate_boundary`, `accountable_actors` |
| **B7** Finance & Capital Mix | `B7.1` Budgets, Founder Salary, Break-Even & 3 Scenarios · `B7.2` Bookkeeping, COGS & Anti-Fraud · `B7.3` Cash Forecast & Business Credit · `B7.4` 12 Funding Sources & Term Sheets | Always budget founder wage; Worst/Expected/Best scenarios; double capital estimates; separate signature control; trade credit/SBA/grants/angels/SAFE/VC burn-multiple. | `Phase 4, 6 & 7`, `finance_capital`, `FinancialRecordsPage`, `sustainability` |
| **B8** Marketing, Sales & Retention | `B8.1` Naming, Branding & PR · `B8.2` 7 P's, Funnel, SEO, Email & Owned Audience · `B8.3` 15-Min Sales Call, Signals, Objections & Close · `B8.4` CRM, Retention, Difficult Customers & Concentration | 3–7 exposures; CPM check; don't rely solely on social media; inverted pyramid; 66% leave over poor service (43% attention, 32% professionalism); never >15% revenue in 1 client. | `Phase 4, 6 & 7`, `brand_narrative`, `marketing_demand`, `channels_distribution`, `sales_operations`, `customer_success` |
| **B9** Operations, Quality, Chain & Location | `B9.1` Value Streams & SOPs · `B9.2` Garvin 8 Quality & Benchmarking · `B9.3` Suppliers, MOQ, Shrinkage & Overseas Risk · `B9.4` Tech, AI Automation & Cybersecurity · `B9.5` Location & Lease Traps | Pull vs. stock waste (Lean); 10-step supplier vetting + credit check; shrinkage controls; MFA/GDPR trust asset; site dead-zones, zoning, turn-key vs. regular lease, percentage-rent & renewal options. | `Phase 6–7`, `value_streams`, `operations_delivery`, `quality_management`, `supply_chain`, `technology_architecture`, `data_knowledge`, `physical_footprint`, `delivery`, `resources` |
| **B10** Metrics, Team, Network & Growth | `B10.1` KPIs, Cohort & Burn Multiple · `B10.2` Hiring, 12-Step Delegation & Servant Leadership · `B10.3` Cooperative Networking · `B10.4` Scaling, Export, Circularity & Exit (SDE/EBITDA) | Reversing temporary crisis control grab; delegate with escalation guardrails; cooperative buying/logistics; avoid overtrading; circular loop shrinkage; 1.5–4x SDE vs. 3–7x+ EBITDA exit prep. | `Phase 7` & `Post-Journey`, `performance_learning`, `planning_projects_change`, `organisation_people`, `external_relationships`, `scaling_lifecycle`, `evidence_feedback` |

---

## 4. Safety Ladder (`N1 / N2 / N3`) & AI Context Contract

1. **Safety Tiers:**
   - **N1 — Risk-Free Discovery & Customer Conversations:** Open by default unless blocked by acute `F1` prohibition or `F4` HardStop.
   - **N2 — Bounded Small Experiments / Concierge MVP:** Requires `F1.1` clean employer/IP boundary, `F2.6` bounded experiment budget, and `F5.1` protected weekly hours.
   - **N3 — Irreversible Commitments (quitting job, signing 3–5y lease, loan, incorporating/hiring):** Requires verified/adequate `F1`, `F2.2` runway, `F2.5` insurance bridge, `F6.1` household alignment (`F6.4` if co-founders), `B1.4`/`B4.3` direct customer evidence, `B6.1` entity/bank, and `B7.1` break-even & overhead plan.
2. **AI Engine Injection (`AIContextBuilder`):**
   - Bounded (`~2,500 chars` max in prompt) under strict `SENSITIVE_DATA` consent.
   - AI receives exact active `entry_route`, `business_types`, `safety_ladder` state, active `online_blueprint_progress` (`OB-01`..`OB-10` + next unchecked gates), triggered failure-prevention warnings, and node-level checklists/formulas for blocked or active nodes.
   - AI output remains strictly **interpretive** and can never override deterministic blockers, phase gates, or missing-evidence flags.

---

## 5. Sequential 10-Step Online Business Launch Blueprint (`OB-01`..`OB-10` · Ch. 1–19 Modernized)

Canonical sequential workflow in `src/data/online_business_blueprint.py`, evaluated live alongside Track A & B inside `VentureTreeEngine._evaluate_online_launch_blueprint()` and served via `GET /api/v1/venture/blueprint/steps` and `/venture-blueprint`:

| Step | Book Parts & Chapters | Core Operational Scope (Modernized) | Upstream -> Downstream Chain | Linked Tree Nodes |
| :--- | :--- | :--- | :--- | :--- |
| **OB-01** | Part I · Ch. 1, 2, 4, 19 | 3 Cs research (Competitors, Customers, Culture — lurk first), 4 Cs that sell, 3-pillar competitor teardown, direct buyer proof | `—` → `OB-02`, `OB-03` | `B1.1`, `B1.4`, `B2.1`, `B2.2` |
| **OB-02** | Part I & III · Ch. 1, 2, 4, 8, 9, 10, 19 | Single focused flagship offer, 4 Site Goal Models & 8 Archetypes, make vs. source/POD sample checks, channel fee breakeven & card-fee floor | `OB-01` → `OB-03`, `OB-04`, `OB-06` | `B3.1`, `B4.1`, `B5.1`, `B9.3` |
| **OB-03** | Part I & V · Ch. 1, 2, 3, 16 | 4 Cyberbusiness plan anchors, 4-stage build cycle, home-office zoning & DBA, global trademark/UDRP clearance BEFORE branding, entity & "Get it in writing!" | `OB-01`, `OB-02` → `OB-04`, `OB-05`, `OB-07` | `F1.1`, `B0.1`, `B0.2`, `B6.1`, `B6.4` |
| **OB-04** | Part I, II & IV · Ch. 1, 2, 3, 7, 11 | Hosting terms (avoid 2–3y lock-in), SaaS/ASP "Stop, Look, Adjust" SLA audit, automated off-site backups, UPS & commercial insurance, TLS/patching/MFA & honored privacy policy | `OB-02`, `OB-03` → `OB-06`, `OB-07` | `F5.3`, `F5.4`, `B6.5`, `B9.4` |
| **OB-05** | Part I, II & V · Ch. 1, 5, 16, 17 | Complementary team roles, 3+ reference & responsiveness vetting, written spec + IP custody, pro brand template -> founder self-updates, contractor vs. employee compliance | `OB-03` → `OB-06`, `OB-08` | `F6.2`, `F6.4`, `B6.2`, `B10.2` |
| **OB-06** | Part II, IV & VI · Ch. 1, 5, 6, 8, 11, 18 | Short hyphen-free domain, 20-Second Clarity Test above the fold, scannable "you"-copy, transparent prices beside items, copyright-clean visuals, 3-link nav, speed & cross-browser QA | `OB-02`, `OB-04`, `OB-05` → `OB-07`, `OB-08`, `OB-09` | `B4.2`, `B8.1`, `B9.2` |
| **OB-07** | Part I, II, IV & V · Ch. 1, 8, 12, 17 | Multi-option payments, AVS billing vs. shipping fraud guard, stock verify BEFORE capture, fair shipping tiers + 30-day returns + reorder points, Accrual accounting (mandatory if inventory), loan/capital separation & tax/asset logs | `OB-03`, `OB-04`, `OB-06` → `OB-08`, `OB-10` | `B5.4`, `B7.2`, `B9.1`, `B9.3` |
| **OB-08** | Part I, II, III, IV & VI · Ch. 1, 2, 6, 10, 13, 18 | <24h named human reply SLA, hyperlinked FAQ/Fact Sheet, free expertise & bricks-and-clicks bridge, zero-spam opt-in newsletter + list backup, weekly ops timetable with protected rest day (>=98% rating) | `OB-05`, `OB-06`, `OB-07` → `OB-09`, `OB-10` | `B8.4`, `B9.2`, `F4.1` |
| **OB-09** | Part I, III & IV · Ch. 1, 4, 9, 10, 14, 15 | Crawlable buyer-intent SEO, complementary partner link exchanges & 3–4 line forum signature, own-site <-> marketplace cross-promotion, compliant giveaways, CPM vs. CPC/CTR ROI tracking | `OB-06`, `OB-08` → `OB-10` | `B8.2`, `B8.3`, `B10.3` |
| **OB-10** | Part I, II, IV, V & VI · Ch. 1, 8, 14, 15, 17, 18 | Lean iteration via referrer & query analytics, weekly P&L & automated uptime monitoring, >20 SKU DB catalog + hosting scale, human localization, Incoterms (`EXW/FOB/CFR/CPT`), export screening, insured transit & escrow | `OB-07`, `OB-08`, `OB-09` → `—` | `B4.4`, `B10.1`, `B10.4` |

### Complete 19-Chapter Encyclopedia (`CH-01`..`CH-19` · `src/data/online_business_chapters_kb.py`)

Exposed via `GET /api/v1/venture/blueprint/chapters`, `GET /api/v1/venture/blueprint/chapters/<chapter_ref>`, and the **19-Chapter Book Encyclopedia** tab on `/venture-blueprint`. Every chapter enforces **100% EN/NL bilingual parity** across rules, **32 multi-column Decision Matrices** (`rows_nl` + `rows_en` — including 3-Tier Startup Capital, Table 2-2 RAM Sizing, Online Classifieds Pros/Cons, 8-Tool Suite, 8 Hosting Models, 9-Step Image Pipeline, 3-Tier Site Search Ladder, 13-gTLD Table 8-1, 5-Path Marketplace Ladder w/ 41-unit Pro Breakeven, 5 Marketplace Formats w/ Dutch Auction, Table 10-1/10-2 Timetables, SaaS "Stop/Look/Adjust" Audit, CNP Fee/Liability Matrix, Table 14-1 Search Syndication, CPM vs. CPC & Salutations/Trade Red Flags, 6-Entity Legal Decision Matrix, 4 Field-Level Accounting Schemas & 5 NOMAD states, and Ch. 18 Complete 10-Pillar Matrix), **19 Step-by-Step Operational Procedures** (including 10-Step/4-Stage Site Build, 8-Step TEAS Trademark Filing, and 6-Step Accounting Software Init), **76 TOC section clusters**, **50 bilingual formulas/benchmarks**, **27 entrepreneur case lessons**, and **38 critical warnings**.

### Online Failure-Prevention Guardrails (`FP_ONLINE_*` — 14 Rules, 32 Total Rules)

14 deterministic online rules in `src/data/venture_playbook_kb.py` activate when an online business model or step check context is present, and clear automatically as the founder validates the underlying tree subnode or checks off the safeguarding step:
- `FP_ONLINE_NO_20SEC_CLARITY` (`B8.1`)
- `FP_ONLINE_HOSTING_LOCKIN_OR_NO_BACKUP` (`B9.4`)
- `FP_ONLINE_PAYMENT_FRAUD_BACKORDER` (`B7.2`)
- `FP_ONLINE_INVENTORY_CASH_ACCOUNTING` (`B7.2`)
- `FP_ONLINE_TRADEMARK_COPYRIGHT_EXPOSURE` (`B6.4`)
- `FP_ONLINE_SPAM_AUP_VIOLATION` (`B8.2`)
- `FP_ONLINE_WRITTEN_AGREEMENTS_MISSING` (`B6.2`)
- `FP_ONLINE_CROSS_BORDER_COMPLIANCE` (`B10.4`)
- `FP_ONLINE_PRE_STRATEGY_HOSTING_SPEND` (`B9.4`)
- `FP_ONLINE_UNPATCHED_OR_SINGLE_AGGREGATOR` (`B9.4`)
- `FP_ONLINE_BINDING_POLICY_OR_CONTEST_VIOLATION` (`B6.3`)
- `FP_ONLINE_DMCA_FAIR_USE_TRAP` (`B6.4`)
- `FP_ONLINE_TAX_RECORDS_OR_NEXUS_GAP` (`B7.2`)
- `FP_ONLINE_PREMATURE_LIVE_CHAT_OR_UNMODERATED_UGC` (`B8.4`)

---

## 6. Unified Knowledge & Propagation Graph (`CKPG v3.0`)

- **34 Canonical Venture Facts (`FACT_*`):** Connects all 4 knowledge sources (`first_principles`, `efmd_scott_36ch`, `entrepreneur_com_8pillars`, `online_business_blueprint_19ch`) directly to Onboarding + Phases 1–7 questions via `src/data/knowledge_graph_schema.py` and `src/services/knowledge_graph_engine.py`.
- **9 Live Executable Book Calculators:** `src/services/derived_formula_engine.py` evaluates runway net burn, Ch. 9 41-unit Pro Merchant breakeven, EFMD 10% price-cut erosion, LTV:CAC >= 3:1, Ch. 1 ~33% Q4 reserve, Ch. 3/11 hosting bandwidth tier, Ch. 15 CPM vs. CPC, live P5/P7 conversion, and Ch. 17 home-office/depreciation directly inside active assessment questions and the Knowledge Graph Explorer tab (`GET /api/v1/knowledge-graph/*`).
- **Reactive Stale Drift & Cross-Phase Contradictions:** Changing upstream answers never overwrites downstream user text silently — it surfaces `stale: true` alerts and cross-phase contradiction warnings in `AssessmentShell.jsx`, `VentureTreeExplorer.jsx`, and `AIContextBuilder` (strictly under `SENSITIVE_DATA` consent).
