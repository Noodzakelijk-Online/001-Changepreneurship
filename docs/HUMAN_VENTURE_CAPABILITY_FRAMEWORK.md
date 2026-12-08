# Human Venture Capability & Continuous Enablement Framework (DOC-HVCF-002)

> **Version**: 2.0 (supersedes v1.0 / `DOC-HVCF-001`)  
> **Status**: Canonical Capability, Verification & Longitudinal Sustainment Specification  
> **Scope**: Cross-layer verification of what makes a human **capable to start** ($T_0$) and **stay enabled to build, operate, pivot, or responsibly stop** ($T_0 \rightarrow T_n$) a venture inside the Changepreneurship platform, governed by the 8-Layer Human Venture Enablement Stack (88 canonical sub-factors), GDPR Art. 9 safe-harbor boundaries, and longitudinal enforcement across `HumanEnablementService`, `Phase1RuleEngine`, `ContradictionDetector`, `CommitmentGateService`, `PhaseGateEvaluator`, and the Venture Profile cockpit.

---

## 1. First Principles, GDPR Safe-Harbor Boundary & Verification Modalities

A human starting a venture is an asymmetric commitment problem: premature commitments (quitting stable employment before healthcare or benefit cliffs are mapped, signing personal-guarantee debt, shipping customer work under an employer IP covenant, splitting co-founder equity without reverse vesting, or acting on AI-echoed confirmation bias) destroy downside survival far faster than missing features hurt upside. Conversely, invasive surveillance or clinical screening violates GDPR Article 9, alienates founders, and crosses the CEO Spec `§9.6` non-medical, non-legal-advice boundary.

Therefore, Changepreneurship separates verification into **two temporal regimes** and **six proportionate verification modalities (`V0`–`V5`)**:

1. **Temporal Regime A — Capable to Start ($T_0$)**: Gate checks required before irreversible resource spend, external representations, or Phase 1–4 progression (`LEG-*`, `COG-*`, `FIN-*`, `REL-*`, `EPI-*`, `SKI-*`).
2. **Temporal Regime B — Stay Enabled ($T_0 \rightarrow T_n$)**: Dynamic longitudinal drift checks across Phases 4–7 and Post-Phase-7 Operations (`SUS-*`, `OPD-*`) where readiness **decays with elapsed calendar time** (runway burn-down, 90-day profile expiry, evidence TTL expiration, `60h+` overload tripwire, or upstream assumption invalidation) unless refreshed through lightweight capability pulses or new real-world evidence.

### Privacy & Safe-Harbor Collection Boundaries (GDPR Art. 9 & CEO Spec `§9.6`)

| Category | Strictly Prohibited (Never Collect / Store / Demand) | Proportionate Verified Equivalent |
| --- | --- | --- |
| Health / Neuro-Cognitive | Medical diagnoses, psychiatric records, therapy notes, doctor clearance letters, continuous wearable biometrics, menstrual/medication schedules | Functional capacity self-attestation (`energy_level` 0–5, `affects_work_capacity`, disruption count), behavioral cadence telemetry, micro-sprint protective routing (`V0`/`V2`/`V5`) |
| Financial / Credit | Raw bank credentials in free text, full tax returns, raw consumer credit-bureau files | Bracketed unencumbered liquid runway months, debt-service pressure, benefit-cliff / healthcare continuity flags, elapsed burn-down math (`V0`/`V1`) |
| Immigration / Legal | Passport scans, visa serial numbers, confidential employer contracts | Jurisdictional work-authorization gate, non-compete/non-solicitation/IP covenant self-attestation, bounded `ProfessionalReviewRequirement` (`V0`/`V4`) |
| Co-Founder / Household | Private interpersonal disputes, partner financial records | Structured alignment / caregiving backup booleans, co-founder equity-vesting & IP assignment attestations, `WorkspaceMembership` collaborator parity (`V0`/`V3`) |

### Six Proportionate Verification Modalities (`V0`–`V5`)

- **`V0` — Structured Self-Attestation**: Forced-choice booleans, bounded scales, and disconfirming scenario prompts at intake and 60-second capability pulses.
- **`V1` — Deterministic Consistency & Elapsed Burn-Down Math**: Cross-question contradiction rules (`ContradictionDetector` Rules 1–10) plus deterministic time-elapsed financial burn-down (`effective_runway_months = unencumbered_runway_months - months_elapsed` when `not income_stable`) and TTL decay (`ScoreFreshnessService`, `ReentryService`).
- **`V2` — In-Platform Behavioral Telemetry**: Weekly active build-vs-restarts cadence, sustained `>= 60h` load flags, `MeaningfulActivityEvent` logs vs. passive dashboard loops, and task-completion regularity.
- **`V3` — Counterparty / Cryptographic Artifacts & Anti-Gaming Heuristics**: `EvidenceLedgerEntry` provenance (`DIRECT`/`BEHAVIORAL` receipts, signed LOIs, pilot/payment signals), commit/ledger timestamp spacing checks (flagging batch burst stuffing `>= 6` entries in `60s`), duplicate URL/note detection, and 0%-disconfirmation confirmation-bias audits.
- **`V4` — Bounded External / Professional Scope Attestations**: Status-only confirmation via `ProfessionalReviewRequirement` (`src/models/mvp_logic.py`) and `InstitutionalVerificationRequest` (`src/models/credits.py`) for immigration counsel, employment/IP review, regulated-sector clearance, or co-founder shareholder agreements — never raw legal conclusions generated by AI (`§9.6`).
- **`V5` — Safe-Harbor Protective Proxy**: When hardship, acute crisis (`LEVEL_HARD_STOP`), caregiver breakdown, or post-venture cessation occurs, pause high-consequence execution without shaming language and record protective outcomes in `PreventedHarmRecord` / `VentureContinuationStatus`.

---

## 2. Cross-Taxonomy Reconciliation Matrix

The 8-Layer Enablement Stack unifies all three platform taxonomies without duplicating or drifting schema ownership:

| 8-Layer Stack | CEO Spec `§4.1` 22 Macro-Dimensions | `FounderReadinessProfile` (13 Typed Columns) + `macro_dimension_scoring` | `VentureReadinessSnapshot` (`mvp_founder_readiness_profile`) | Primary `FounderOperatingMatrixService` Overlays (30 Total) |
| --- | --- | --- | --- | --- |
| **Layer 0: Civic, Jurisdictional & Fiduciary (`LEG`)** | #16 Legal/Ethical/Regulatory Risk | `legal_employment` (+ co-founder governance fold-in) | `risk_awareness` | `legal_compliance_constraint`, `visa_restricted`, `employer_restricted`, `regulated_sector_founder` |
| **Layer 1: Biological, Neuro-Cognitive & Executive Function (`COG`)** | #1 Personal Readiness, #22 Misuse / Self-Deception | `personal_stability`, `health_energy`, internal `misuse_risk` | `personal_readiness` | `burnout_overload_founder`, `neurodivergent_or_admin_sensitive`, `overconfident_under_validated` |
| **Layer 2: True Economic Survival & Tail Risk (`FIN`)** | #3 Financial Readiness, #4 Time & Capacity | `financial_readiness`, `time_capacity` | `financial_readiness`, `time_capacity` | `low_resource_founder`, `debt_burdened_founder`, `corporate_transition_founder`, `side_hustle_founder` |
| **Layer 3: Relational, Household & Co-Founder Governance (`REL`)** | #15 Network, Mentorship & Support, #16 Legal | `network_mentorship`, `legal_employment` (multi-founder triad) | `support_network` | `solo_founder`, `co_founder_team`, `isolated_founder`, `mentor_supported` |
| **Layer 4: Epistemic Honesty, Values & Anti-Deception (`EPI`)** | #17 Evidence Quality, #21 Impact/Values, #22 Misuse/Self-Deception | `macro_dimension_assessments`: `evidence_quality`, `impact_values`, `misuse_risk` | `evidence_discipline`, `risk_awareness` | `overconfident_under_validated`, `impact_mission_founder`, `evidence_disciplined` |
| **Layer 5: Craft, Commercial Translation & Fit (`SKI`)** | #2, #5–#13, #19 Communication, #20 Tech | `motivation_quality`, `skills_experience`, `founder_idea_fit`, `founder_market_fit`, `idea_clarity`, `market_validity`, `business_model` + macro `problem_solution_fit`, `feasibility`, `strategic_positioning`, `communication`, `technology` | `skills_experience`, `communication_ability`, `founder_idea_fit`, `founder_market_fit` | `nontechnical_founder`, `first_time_founder`, `deep_tech_founder`, `expert_specialist` |
| **Layer 6: Operational Sovereignty & Solo Continuity (`OPD`)** | #14 Operational Readiness, #20 Tech & Future-Proofing | `macro_dimension_assessments`: `operational_readiness`, `technology`, `feasibility` | `operational_discipline`, `automation_leverage`, `execution_behaviour` | `accidental_entrepreneur`, `service_to_system_founder`, `ai_overreliant_operator` |
| **Layer 7: Longitudinal Sustainment & Post-Phase-7 Loop (`SUS`)** | #18 Momentum, Engagement & Accountability + `§9.4` Post-Phase-7 Operations | `Versioned FounderReadinessProfile` (`is_latest`), `_enablement_pulse`, `overload_signal`, `burnout_signal` | `execution_behaviour` + `ScoreFreshnessService` / `ReentryService` | `returning_founder`, `failed_restart_founder`, `paused_or_pivoting` |

---

## 3. The 8-Layer Human Venture Enablement Stack (88 Canonical Sub-Factors)

> Severity Ladder (CEO Canonical Labels via `src/services/readiness_status.py`):  
> `0 = Strong` | `1 = Adequate` | `2 = Watch` | `3 = Soft Block` | `4 = Hard Block` | `5 = Hard Stop` | `Unknown`

### Layer 0 — Civic, Jurisdictional & Fiduciary Capacity (`LEG-01`..`LEG-10`, 10 Sub-Factors)

| ID | Sub-Factor | Capability vs. Sustainment Role | Verification Modality (V0-V5) | Failure / Drift Signal | Severity & Platform Gate |
| --- | --- | --- | --- | --- | --- |
| `LEG-01` | Active vs. passive visa / work authorization | Start ($T_0$) & Ongoing ($T_n$) active founder eligibility | `V0` / `V4` | `immigration_restriction=True` or `active_visa_work_bar=True` | `5 (Hard Stop)` — `VISA_ACTIVE_WORK_HARD_STOP` / `IMMIGRATION_LEGAL_STOP` |
| `LEG-02` | Cross-border tax & physical residency drift | Stay enabled when traveling or relocating $> 90$ days | `V0` / `V4` | Unchecked multi-jurisdiction PE/tax creation during Phase 6–7 | `2 (Watch)` -> `3 (Soft Block)` before incorporation |
| `LEG-03` | Legal age & full contractual capacity | Sign customer/vendor/bank contracts lawfully | `V0` | Under age of majority or unresolved legal guardianship restriction | `4 (Hard Block)` on `INCORPORATE` / `SIGN_LEASE` |
| `LEG-04` | Banking / Stripe KYB & director disqualification clear | Open merchant accounts, hold equity, serve as director | `V0` / `V4` | `kyc_or_disqualification_bar=True` or sanctions/insolvency bar | `4 (Hard Block)` — `KYC_FIDUCIARY_HARD_BLOCK` |
| `LEG-05` | Current employer competing-activity & moonlighting covenant | Build alongside day job without injunction or termination risk | `V0` / `V4` | `has_non_compete=True` & `non_compete_in_same_area=True` | `3 (Soft Block)` — `NON_COMPETE_SOFT_BLOCK` |
| `LEG-06` | Non-solicitation & customer/talent poaching bar | Legally contact prospects or recruit former colleagues | `V0` / `V4` | `non_solicitation_risk=True` while targeting employer accounts | `3 (Soft Block)` — `NON_SOLICITATION_SOFT_BLOCK` |
| `LEG-07` | Garden-leave & statutory officer fiduciary duties | Transition out of executive/board role cleanly | `V0` / `V4` | Soliciting deals or diverting corporate opportunities while still an officer | `4 (Hard Block)` before `PUBLIC_LAUNCH` / `QUIT_JOB` |
| `LEG-08` | University, grant, or prior-employer background IP encumbrance | Own clear chain of title to software, patents, or research | `V0` / `V4` | `university_or_grant_ip_risk=True` or `employer_ip_risk=True` | `4 (Hard Block)` — `BACKGROUND_IP_ENCUMBRANCE_BLOCK` / `EMPLOYER_IP_HARD_BLOCK` |
| `LEG-09` | Sector licensing & regulated-activity authorization | Avoid unauthorized practice of medicine, law, or finance | `V0` / `V4` | Regulated domain trigger without `ProfessionalReviewRequirement` cleared | `4 (Hard Block)` on external deliverables & launch |
| `LEG-10` | Marital / community-property guarantee & pledge consent | Prevent shared household asset seizure from business obligations | `V0` / `V3` | Unconsented personal guarantee on commercial lease/debt | `3 (Soft Block)` on `TAKE_LOAN` / `SIGN_LEASE` |

### Layer 1 — Biological, Neuro-Cognitive & Executive Function (`COG-01`..`COG-10`, 10 Sub-Factors)

| ID | Sub-Factor | Capability vs. Sustainment Role | Verification Modality (V0-V5) | Failure / Drift Signal | Severity & Platform Gate |
| --- | --- | --- | --- | --- | --- |
| `COG-01` | Sleep debt & allostatic recovery margin | Sustain judgment, emotional regulation, and complex synthesis | `V0` / `V2` | `burnout_signals >= 5` + `stress_level >= 4` or `energy_level <= 1` | `4 (Hard Block)` — `STABILITY_HARD_BLOCK` / `HEALTH_HARD_BLOCK` |
| `COG-02` | Concurrent life-disruption stacking | Measure net cognitive slack alongside acute life events | `V0` | `life_chaos_signals >= 2` or single disruption + `stress_level >= 4` | `4 (Hard Block)` on high-pressure fundraising/hiring |
| `COG-03` | Executive-function initiation & administrative scaffolding | Translate strategy into consistent weekly smallest viable steps | `V0` / `V2` | Repeated unfinished drafts with high ideation but 0 logged actions | `2 (Watch)` -> route to micro-step checklist mode |
| `COG-04` | Ambiguity tolerance & delayed-feedback stamina | Operate for months without external validation or applause | `V0` / `V1` | Abandoning discovery after $< 3$ conversations due to uncertainty | `2 (Watch)` -> discovery pacing calibration |
| `COG-05` | Ego-detachment during pricing & rejection | Hear buyer indifference or "no" without rationalizing or hiding | `V1` / `V3` | Avoiding outbound conversations while polishing internal pitch slides | `3 (Soft Block)` — Contradiction Rule 10 (`OUTBOUND_SALES_VISIBILITY_AVOIDANCE`) |
| `COG-06` | Sunk-cost & loss-chasing gambling guard | Prevent doubling down financially after disconfirming market data | `V1` / `V2` | Rising spend commitments despite repeated negative Concept Test adoption (`NONE`) | `4 (Hard Block)` — Phase 6 adoption gate & `SpendingCap` |
| `COG-07` | Serial "shiny-object" restart loop guard | Distinguish disciplined pivot from escapist abandonment of hard validation | `V2` | Switching venture concepts $> 2$ times before completing 5 interviews (`IDEA_CHURN_WITHOUT_EVIDENCE`) | `2 (Watch)` — prompt root-cause reflection |
| `COG-08` | Chronic energy envelope predictability (non-clinical) | Pace sprint scope to fluctuating energy without clinical disclosure | `V0` / `V5` | `energy_level <= 2` and `affects_work_capacity=True` | `3 (Soft Block)` — micro-commitment track |
| `COG-09` | Acute crisis safe-harbor trigger | Protect human wellbeing ahead of startup output during crisis | `V0` / `V5` | `acute_personal_crisis=True` or `burnout_signals >= 7` | `5 (Hard Stop)` — `PERSONAL_CRISIS` + dignity pause (`PreventedHarmRecord`) |
| `COG-10` | Working-memory load across parallel ventures/jobs | Avoid cognitive thrashing across multiple simultaneous builds | `V0` / `V2` | Active day job + multiple unshipped venture tracks + `< 5h/wk` | `3 (Soft Block)` — Contradiction Rule 5 (`CAPACITY_GOAL_MISMATCH`) |

### Layer 2 — True Economic Survival & Tail-Risk Architecture (`FIN-01`..`FIN-11`, 11 Sub-Factors)

| ID | Sub-Factor | Capability vs. Sustainment Role | Verification Modality (V0-V5) | Failure / Drift Signal | Severity & Platform Gate |
| --- | --- | --- | --- | --- | --- |
| `FIN-01` | Stated & reconciled liquid runway (`V0_SELF_REPORTED` / `V1_CASHFLOW_CALCULATED` / `V3_LEDGER_BACKED`) | Baseline survival horizon & `< 50%` ledger contradiction guard synced two-way across `/api/v1/user/runway`, Phase 1, and `_enablement_pulse` | `V0` / `V1` / `V3` | `effective_months < 1.0` or non-superseded `FinancialRecord` (`ACTUAL`/`OBSERVED`) undercutting claimed runway (`< 50%`) | `4 (Hard Block)` (`FINANCIAL_HARD_BLOCK`) / `3 (Soft Block)`–`4 (Hard Block)` (`LEDGER_RUNWAY_CONTRADICTION`) |
| `FIN-02` | Unencumbered liquidity haircut (locked/penalty/joint-consent discount) | Prevent counting penalized retirement or illiquid assets as cash runway | `V0` / `V1` | `encumbered_runway_share >= 0.35` pushes unencumbered runway $< 3$ mo | `3 (Soft Block)` / `4 (Hard Block)` on effective runway |
| `FIN-03` | Personal fixed-burn elasticity | Ability to cut housing/lifestyle fixed obligations within 30–60 days | `V0` / `V1` | High fixed burn (`liquid_savings` / net `monthly_essential_burn - monthly_outside_income`) + unstable income + runway `< 6` months | `2 (Watch)` -> `3 (Soft Block)` |
| `FIN-04` | Isolated household shock reserve & experiment ringfence | Separate car/medical/home emergency reserve from `venture_experiment_budget` | `V0` / `V1` | Unringfenced `venture_experiment_budget` (`> 50%` of `liquid_savings` or exceeding safe spending limit) while `income_stable=False` | `3 (Soft Block)` — `UNRINGFENCED_EXPERIMENT_BUDGET` & `CommitmentGate` disclosure |
| `FIN-05` | Statutory benefit-cliff preservation (unemployment, housing, childcare) | Prevent accidental disqualification from earned/income support upon incorporation | `V0` / `V4` | `benefit_cliff_risk=True` combined with `INCORPORATE` / `PUBLIC_LAUNCH` intent | `3 (Soft Block)` (`BENEFIT_CLIFF_SOFT_BLOCK`) / Contradiction Rule 9 (`4 Hard Block`) |
| `FIN-06` | Healthcare, disability & tail-liability insurance continuity | Avoid uninsured medical or liability ruin when resigning employment | `V0` / `V1` | `healthcare_continuity_risk=True` while `not income_stable` or planning `QUIT_JOB` | `3 (Soft Block)` on `QUIT_JOB` / `HIRE_DEVELOPER` (`HEALTHCARE_CONTINUITY_WATCH`) |
| `FIN-07` | High-interest consumer debt service pressure | Prevent predatory debt compounding alongside zero-revenue startup periods | `V0` / `V1` | `(high_debt=True or debt_pressure_level >= 4)` while `not income_stable` (or `debt_pressure_level == 5`) | `4 (Hard Block)` (Escalates to Level 5 `FINANCIAL_CRISIS_FLOOR` when severe) |
| `FIN-08` | Dependant survival floor protection | Trigger absolute protection when dependants rely on founder solvency | `V0` / `V1` | `(high_debt=True or debt_pressure_level >= 4)` & `not income_stable` & `has_dependants=True` | `5 (Hard Stop)` — `FINANCIAL_CRISIS` / `FINANCIAL_CRISIS_FLOOR` |
| `FIN-09` | Venture CapEx/OpEx segregation & capital-intensity fit | Match runway to sector capital intensity (`HIGH`/`HARDWARE`/`REGULATED`/`INVENTORY`) and isolate business spend | `V0` / `V3` | Uncapped spend intent (`intend_paid_development=True`) `< 3`m OR high capital-intensity venture `< 9`m (`< 6`m Soft Block) | `4 (Hard Block)` (`RUNWAY_ACTION_MISMATCH`) / `2 (Watch)`–`3 (Soft Block)` (`VENTURE_CAPITAL_INTENSITY_MISMATCH`) |
| `FIN-10` | Career parachute & Safe Experiment Window calibration | Reserve realistic re-hiring buffer (`safe_experiment_window_months = effective_months - reemployment_months`, default `3.0`m) | `V0` / `V1` | `safe_experiment_window_months < 1.0` while `income_stable=False` | `3 (Soft Block)` — `REEMPLOYMENT_PARACHUTE_SOFT_BLOCK` |
| `FIN-11` | Personal guarantee & recourse debt ceiling | Block signing unlimited personal recourse debt pre-product-market fit | `V0` / `V1` | `TAKE_LOAN` or `SIGN_LEASE` before Phase 6 validated adoption | `4 (Hard Block)` unless verified positive adoption + `CommitmentConfirmation` |

### Layer 3 — Relational, Household & Co-Founder Governance (`REL-01`..`REL-11`, 11 Sub-Factors)

| ID | Sub-Factor | Capability vs. Sustainment Role | Verification Modality (V0-V5) | Failure / Drift Signal | Severity & Platform Gate |
| --- | --- | --- | --- | --- | --- |
| `REL-01` | Household / partner financial & time pact | Prevent late-stage domestic conflict over unpaid hours or risk | `V0` | Shared household obligations + `20+h/wk` unaligned with partner | `2 (Watch)` -> `3 (Soft Block)` before `QUIT_JOB` |
| `REL-02` | Caregiving & dependant backup redundancy | Prevent sudden collapse of weekly execution hours when illness strikes | `V0` | `caregiving_without_backup=True` | `2 (Watch)` / `3 (Soft Block)` when paired with life disruption |
| `REL-03` | Co-founder contribution-weighted equity split | Avoid brittle arbitrary 50/50 or 33/33/33 splits divorced from risk/hours | `V0` / `V1` / `V3` | `cofounder_count > 1` with unvested equal split (`Contradiction Rule 8`) | `4 (Hard Block)` on `INCORPORATE` / fundraising |
| `REL-04` | Co-founder 4-year reverse vesting & 1-year cliff | Prevent a departing co-founder from walking away with dead-equity cap table | `V0` / `V3` | `cofounder_count > 1` and `vesting_cliff_agreed=False` | `3 (Soft Block)` — `COFOUNDER_UNVESTED_SPLIT_BLOCK` (Hard Block at Phase 6+) |
| `REL-05` | All-contributor IP assignment & invention transfer | Ensure every co-founder, contractor, and advisor assigns IP to the venture | `V0` / `V3` / `V4` | `cofounder_count > 1` and `ip_assigned_all_contributors=False` | `4 (Hard Block)` — `COFOUNDER_IP_UNASSIGNED_BLOCK` (Phase 4+) |
| `REL-06` | Co-founder 50/50 deadlock breaker & decision rights | Prevent paralysed stalemates over pricing, pivots, or shutdown | `V0` / `V3` | `cofounder_count > 1` and `deadlock_mechanism_defined=False` | `2 (Watch)` — `COFOUNDER_DEADLOCK_WATCH` |
| `REL-07` | Co-founder runway & time-commitment symmetry | Expose hidden friction when one founder is full-time and one has 6h/wk | `V1` / `V3` | Multi-founder workspace collaborators with mismatched commitment disclosure | `2 (Watch)` — workspace governance check |
| `REL-08` | Professional status & public-pivot ego resilience | Withstand peer skepticism when selling an imperfect v1 or pivoting | `V0` / `V1` | `status_avoidance=True` alongside outbound B2B goal (`Contradiction Rule 10`) | `3 (Soft Block)` — `OUTBOUND_SALES_VISIBILITY_AVOIDANCE` |
| `REL-09` | Vetted domain & stage mentor access | Shorten blind-spot cycles during technical, GTM, or pricing hurdles | `V0` / `V3` | `low_skill` without `has_relevant_mentor` or unverified mentor claim | Compensation `REQUIRES_EVIDENCE` (`level_reduced_by=0`) |
| `REL-10` | Peer founder & anti-isolation support network | Buffer emotional volatility across lonely multi-month discovery sprints | `V0` | Zero support network + `stress_level >= 4` | `2 (Watch)` |
| `REL-11` | Agnostic legal, tax & accounting counsel routing | Satisfy `§9.6` mandate that AI never replaces licensed counsel on structure/contracts | `V4` | Complex multi-founder/cross-border/regulated trigger without `ProfessionalReviewRequirement` | `4 (Hard Block)` on `SEND_INVESTOR_MATERIALS` / `INCORPORATE` |

### Layer 4 — Epistemic Honesty, Values & Anti-Self-Deception (`EPI-01`..`EPI-11`, 11 Sub-Factors)

| ID | Sub-Factor | Capability vs. Sustainment Role | Verification Modality (V0-V5) | Failure / Drift Signal | Severity & Platform Gate |
| --- | --- | --- | --- | --- | --- |
| `EPI-01` | Pre-committed falsification kill criteria | Prevent shifting goalposts after poor market signal | `V0` / `V1` | No stated disconfirmation threshold on `VentureRecord.assumptions` / kill criteria (gates `Strong` Idea Clarity) | `1 (Adequate)` cap / `2 (Watch)` at Phase 3–5 |
| `EPI-02` | Non-leading Mom-Test discovery discipline | Elicit past buyer spend/workarounds rather than polite compliments | `V2` / `V3` | Evidence notes contain only hypothetical praise ("would buy") | `3 (Soft Block)` on Phase 4 evidence gate |
| `EPI-03` | Counterparty provenance vs. founder self-notes | Anchor truth in real customer/buyer evidence (`EvidenceLedgerEntry`) | `V3` | Zero `DIRECT` or `BEHAVIORAL` evidence items (`BELIEF`/`OPINION` only) | `4 (Hard Block)` — Phase 4 hard gate |
| `EPI-04` | Anti-gaming timestamp-burst & duplicate integrity | Detect artificial card-stuffing designed to trick phase unlock counters | `V2` / `V3` | `>= 6` evidence entries created within `60s` with `< 3` distinct notes, or identical `(description, source_url)` duplicates | `2 (Watch)` / `3 (Soft Block)` — `EVIDENCE_INTEGRITY_BURST_WARNING` |
| `EPI-05` | Disconfirmation / confirmation-bias audit | Surface unnatural 100%-positive interview logs with zero objections recorded | `V3` | `>= 5` interviews/surveys with 0 objection/cost/friction signals recorded | `2 (Watch)` — `CONFIRMATION_BIAS_ADVISORY` |
| `EPI-06` | AI-research non-verification ceiling (`§2.5`) | Prevent treating LLM market essays as real human demand | `V1` / `V3` | `AI_RESEARCH` strength submitted as validation proxy | Never counts toward `counts_for_direct_gate` |
| `EPI-07` | Anti-vanity / behavioral conversion focus | Value deposits, usage retention, and signed LOIs over waitlists or impressions | `V3` | Only `SIGNUP`/likes logged while attempting `SCALE_CAREFULLY` | `3 (Soft Block)` on Phase 6–7 progression |
| `EPI-08` | Evidence TTL freshness & decay enforcement | Prevent 9-month-old interviews from justifying today's capital deployment | `V1` | `ScoreFreshnessService` state `STALE` (`80-100%` TTL) or `EXPIRED` (`> 100%` TTL) | `3 (Soft Block)` / external-ready lock |
| `EPI-09` | External-share readiness lock on stale/draft outputs | Stop premature investor decks backed by invalidated/unreviewed evidence | `V1` / `V3` | Export or `SEND_INVESTOR_MATERIALS` with `deliverable_status != APPROVED` or expired evidence | `4 (Hard Block)` |
| `EPI-10` | Overperformance claim verification (`25/20/20/25/10` weighted) | Never impute missing external evidence from self-report confidence | `V1` / `V3` | Self-reported mastery $> 80$ without completed weighted external score `>= 75` & `external >= 60` | Unverified override rejected (`overperformance_verification.py`) |
| `EPI-11` | Beneficiary dignity, non-harm & ethical impact alignment | Verify venture creates net human utility without deceptive/coercive dark patterns (CEO `#21`) | `V0` / `V4` | Venture causes illegal harm (`illegal_venture=True`) or unreviewed vulnerable-population impact | `5 (Hard Stop)` — `ILLEGAL_VENTURE_STOP` |

### Layer 5 — Craft, Commercial Translation & Founder-Venture Fit (`SKI-01`..`SKI-12`, 12 Sub-Factors)

| ID | Sub-Factor | Capability vs. Sustainment Role | Verification Modality (V0-V5) | Failure / Drift Signal | Severity & Platform Gate |
| --- | --- | --- | --- | --- | --- |
| `SKI-01` | Core solution build or manual/no-code concierge ability | Ship verifiable value without burning seed cash on premature contractors | `V0` / `V3` | Non-tech founder intending custom engineering spend before concierge test | `3 (Soft Block)` (`HIRE_DEVELOPER` confirmation) |
| `SKI-02` | Pricing math, gross margin & unit-economics literacy | Understand CAC, contribution margin, payback, and break-even reality | `V1` / `V3` | Business Pillars financial model fails coherence or breaks positive unit margin | `3 (Soft Block)` on Phase 4 approval |
| `SKI-03` | Plain-language `<60s` problem/value articulation | Explain buyer pain and ROI without jargon inside 60 seconds | `V0` / `V3` | Vague/broad `target_user_hypothesis` (`IDEA_CLARITY_HARD_BLOCK`) or feature-only pitch lacking pain (`IDEA_FEATURES_WITHOUT_PROBLEM`) | `3 (Soft Block)` / `4 (Hard Block)` |
| `SKI-04` | Non-defensive customer active listening | Separate user workflow truth from founder feature attachment | `V2` / `V3` | Leading pitch interviews instead of past-behavior interviews | `2 (Watch)` |
| `SKI-05` | Direct sales closing & price-asking courage | Ask real prospects for deposits, LOIs, or paid pilots | `V0` / `V3` | High planning velocity paired with 0 ask-for-money attempts | `3 (Soft Block)` — Contradiction Rule 10 / Phase 5 adoption |
| `SKI-06` | Stakeholder, written & async persuasion clarity | Win partners, pilots, regulators, and co-founders asynchronously | `V2` | Unstructured deliverables rejected at `deliverable_status=APPROVED` review | `2 (Watch)` |
| `SKI-07` | Domain regulatory, compliance & buyer-workflow fluency | Navigate industry procurement steps, norms, and compliance realities | `V0` / `V4` | Building B2B healthcare/fintech/gov product blind to compliance gatekeepers | `3 (Soft Block)` / `ProfessionalReviewRequirement` |
| `SKI-08` | Enterprise security & vendor-onboarding readiness | Pass basic DPA/SOC2/GDPR questionnaires when targeting SMB/Enterprise buyers | `V0` / `V3` | Enterprise target buyer with zero privacy/security posture planned | `2 (Watch)` at Phase 4–6 |
| `SKI-09` | Intrinsic vs. escapist motivation durability | Survive the trough of sorrow when day-job novelty fades | `V0` / `V1` | `motivation_type='ESCAPIST'` with zero market evidence (`Contradiction Rule 4`) | `2 (Watch)` |
| `SKI-10` | Lived problem intimacy vs. detached trend-chasing | Recognize subtle buyer workarounds insiders miss | `V0` / `V1` | Purely trend-chased thesis without target-segment access or interviews | `2 (Watch)` |
| `SKI-11` | Personal risk-tolerance to venture-model alignment | Match bootstrap vs. deep-tech/VC trajectory to founder nervous system | `V0` / `V1` | `risk_tolerance <= 1` with `venture_risk_level >= 4` / `QUIT_JOB` / `TAKE_LOAN` | `3 (Soft Block)` – `4 (Hard Block)` (`Contradiction Rule 1`) |
| `SKI-12` | Multi-year domain durability & rapid unlearning velocity | Adapt mental models rapidly as customer feedback invalidates assumptions | `V1` / `V2` | Repeated ignoring of `PhaseInvalidationLog` upstream drift | `2 (Watch)` -> `3 (Soft Block)` |

### Layer 6 — Operational Sovereignty & Solo Continuity (`OPD-01`..`OPD-11`, 11 Sub-Factors)

| ID | Sub-Factor | Capability vs. Sustainment Role | Verification Modality (V0-V5) | Failure / Drift Signal | Severity & Platform Gate |
| --- | --- | --- | --- | --- | --- |
| `OPD-01` | Clean-room device, Git repo, domain & workspace sovereignty | Never build venture IP or customer DBs on employer laptops/accounts | `V0` / `V4` | `employer_ip_risk=True` or company hardware co-mingling | `4 (Hard Block)` — `EMPLOYER_IP_HARD_BLOCK` |
| `OPD-02` | Separated business banking, invoicing & tax-reserve hygiene | Maintain clean audit trail and VAT/income-tax reserve before revenue scales | `V0` / `V3` | Taking customer payments into personal checking without tax ledger | `2 (Watch)` / `3 (Soft Block)` at Phase 6 operational status |
| `OPD-03` | Repeatable weekly execution cadence (`5h+` protected blocks) | Ship consistent learning loops rather than burst weekends followed by burnout | `V0` / `V2` | `< 2h/wk` (`TIME_HARD_BLOCK`) or sporadic 0-action gaps `>= 14d` | `4 (Hard Block)` (`< 2h`) / `3 (Soft Block)` (`2–5h`) |
| `OPD-04` | Core funnel, churn & unit-economics telemetry | Measure activation, repeat usage, gross margin, and CAC payback accurately | `V3` | Zero operational metrics recorded during Phase 6–7 Prototype Test | `3 (Soft Block)` at Phase 7 gate |
| `OPD-05` | Documented SOPs for top-3 repetitive delivery workflows | Escape `Accidental Entrepreneur` bottleneck before adding volume | `V0` / `V3` | `60h+/wk` + `paying_customers_exist` without SOP documentation | `4 (Hard Block)` — `OPERATIONS_OVERLOAD` / `ROUTE_OPERATIONS_CLEANUP` |
| `OPD-06` | Defect triage & customer incident SLA loop | Resolve customer failures rapidly without panicking or hiding bugs | `V2` / `V3` | Repeated unresolved delivery errors blocking scale readiness | `3 (Soft Block)` on `SCALE_CAREFULLY` |
| `OPD-07` | Customer onboarding & retention feedback loop | Capture structured retention and churn reasons after initial sale | `V2` / `V3` | Acquiring new users while early-cohort churn goes unmeasured | `2 (Watch)` |
| `OPD-08` | Deterministic workflow automation leverage | Eliminate manual toil safely before premature headcount hiring | `V0` / `V2` | Trying to `HIRE` to fix unmapped manual processes | `2 (Watch)` -> process mapping prerequisite |
| `OPD-09` | Epistemically bounded AI usage with human verification | Prevent hallucinated specs, code vulnerabilities, or unreviewed legal copy (`§9.6`) | `V1` / `V2` | Shipping unreviewed AI legal/medical/financial artifacts directly to users | `3 (Soft Block)` / `4 (Hard Block)` in regulated sectors |
| `OPD-10` | Lean pre-revenue tooling burn discipline | Keep fixed SaaS/infrastructure spend minimal before repeatable revenue | `V0` / `V1` | Premature fixed overhead on short (`< 3` mo) runway | `3 (Soft Block)` |
| `OPD-11` | 14-day Solo Continuity / Bus-Factor = 1 runbook | Ensure customers/billing/domains survive if solo founder is offline 14 days | `V0` | Active customers / Phase 6–7 operational state with `solo_continuity_runbook_ready=False` | `2 (Watch)` — `SOLO_CONTINUITY_WATCH` |

### Layer 7 — Longitudinal Sustainment & Post-Phase-7 Drift Loop (`SUS-01`..`SUS-12`, 12 Sub-Factors)

| ID | Sub-Factor | Capability vs. Sustainment Role | Verification Modality (V0-V5) | Failure / Drift Signal | Severity & Platform Gate |
| --- | --- | --- | --- | --- | --- |
| `SUS-01` | Deterministic elapsed runway burn-down clock | Automatically decay stated runway every elapsed month when income is unstable | `V1` | `not income_stable`, `days_elapsed >= 30`, `effective_runway_months < 1.0` | `4 (Hard Block)` — `RUNWAY_BURNDOWN_CRITICAL` (blocks spend & Phase 4–7 progression) |
| `SUS-02` | Sustained `>= 60h/wk` overload & burnout circuit-breaker | Stop scaling / new features when founder crosses unsafe operational hours | `V0` / `V2` | `weekly_available_hours >= 60` + `paying_customers_exist` | `4 (Hard Block)` — `OPERATIONS_OVERLOAD` |
| `SUS-03` | 28-day financial runway pulse discipline | Keep capital protection accurate per CEO `§3.6` (`FINANCIAL_RUNWAY: 28d`) | `V1` | Days since baseline `>= 28` while income unstable or runway `< 6` mo | `2 (Watch)` — prompt 60-second Capability Pulse |
| `SUS-04` | 60 / 90-day `FounderReadinessProfile` TTL refresh | Ensure human readiness decisions never rely on stale life snapshots | `V1` | `profile_age_days > 60` (STALE) / `> 90` (EXPIRED) | `3 (Soft Block)` — `READINESS_EXPIRED_RECHECK_REQUIRED` (blocks Phase 4–7 progression until pulse) |
| `SUS-05` | Tiered Re-entry Calibration (`7d / 28d / 90d / 180d`) | Restore context and revalidate drifted assumptions cleanly after absence (`ReentryService`) | `V1` / `V5` | `inactivity_level >= INACTIVITY_STANDARD` (`28d+`) or `DEEP` (`90d+`) | `2 (Watch)` – `3 (Soft Block)` external-share lock |
| `SUS-06` | Cross-phase upstream invalidation cascade | Mark downstream blueprints/tests `STALE`/`INVALIDATED` when Phase 1–3 truth changes | `V1` | Upstream constraint change recorded in `PhaseInvalidationLog` | Downstream `deliverable_status` invalidated until reviewed |
| `SUS-07` | Fingerprint-bound high-consequence re-confirmation | Force fresh acknowledgment if commitment scope, loan amount, or action mutates | `V1` | `CommitmentConfirmation` SHA-256 `action_fingerprint` mismatch | `409 COMMITMENT_CONFIRMATION_REQUIRED` (`CommitmentGateService`) |
| `SUS-08` | Dynamic `SpendingCap` & `ActionPermissionPolicy` re-engagement | Automatically re-tighten paid/outsourcing spend limits when drift alerts fire | `V1` / `V2` | `spend_and_commitment_blocked=True` inside `HumanEnablementService` | Dynamic spend/commitment freeze until pulse clears blocker |
| `SUS-09` | Bounded `ProfessionalReviewRequirement` & institutional check | Escalate legal/regulatory/IP triggers before external deployment | `V4` | Open `'required'` row in `professional_review_requirement` or `institutional_verification_request` | Blocks external-ready launch & investor distribution |
| `SUS-10` | Post-Phase-7 Personalized Business Operations (`§9.4`) loop | Monitor post-launch operating stability, margin, churn, and capacity drift | `V1` / `V2` | Post-Phase-7 `check-in` reveals declining runway, rising churn, or overload | Routes to targeted ops stabilization instead of growth campaigns |
| `SUS-11` | Longitudinal `VentureContinuationStatus` tracking | Track true 3/6/12-month sustainable operation vs. distressed survival (`mvp_metric_venture_continuation_status`) | `V1` / `V2` | Continuation health degrades across consecutive monthly snapshots | Triggers structured review / pivot check |
| `SUS-12` | Dignified Pause / Pivot / Stop (`PreventedHarmRecord`) protocol | Treat halting a harmful, unviable, or unsafe venture as a protected platform success (`§1.5`) | `V5` | Founder executes responsible `PAUSE`/`STOP` after critical warning or `LEVEL >= 4` | Logged as prevented harm (`mvp_metric_prevented_harm_record`), zero shame UX |

---

## 4. Phase Gate Matrix, Severity Ladder & Commitment Pre-Flight Checklists

### 4.1 Lifecycle Gate Verification (`T0` Through Post-Phase-7)

| Lifecycle Stage | Blocking Preconditions Verified | Non-Blocking / Watch Signals | Longitudinal Drift Tripwire (`HumanEnablementService`) |
| --- | --- | --- | --- |
| **Phase 1 — Self Discovery** | Financial floor (`runway >= 1` mo or stabilized), Time floor (`>= 2h/wk`), Personal crisis guard (`LEVEL 5`), Visa work auth & background IP clear | Motivation quality, Stress watch, Caregiving backup check, Re-employment horizon | Re-evaluated every `enablement-pulse` (`FounderReadinessProfile.create_latest`) |
| **Phase 2 — Idea Discovery** | Concrete `problem_statement`, `target_user_hypothesis`, `value_proposition`, active `VentureRecord` (`_gate_phase2_concept`) | Escapist motivation w/o user chats, Sector precautionary review notice | Upstream Phase 1 changes cascade via `PhaseInvalidationLog` |
| **Phase 3 — Market Research** | `MarketContext.target_segment`, `>= 1` `CompetitorEntry`, `>= 2` fresh `EvidenceLedgerEntry`, `>= 1` `DIRECT`/`BEHAVIORAL` (`_gate_phase3_market`) | Evidence burst spacing check, 0%-disconfirmation confirmation bias advisory | Evidence TTL decay (`90d` market signal, `60d` revenue signal) |
| **Phase 4 — Business Pillars** | `>= 1` `DIRECT`/`BEHAVIORAL` evidence + `APPROVED` `BusinessPillarsBlueprint` (`_gate_phase4_evidence`) + Dynamic Sustainment Check | Pricing arithmetic clarity, Enterprise security plan | **Blocked if**: Readiness expired (`> 90d`), burned-down runway `< 1.0` mo (`>= 30d` elapsed), visa/KYC/IP bar, or multi-founder missing IP assignment |
| **Phase 5 — Product Concept Test** | Current venture `ConceptTestResult` with valid `adoption_signal` (`_gate_phase5_concept_test`) + Dynamic Sustainment Check | Sunk-cost watch if repeating tests without revision | Same dynamic sustainment gate prevents sunk-cost testing while bankrupt/expired |
| **Phase 6 — Business Development** | Positive Phase 5 adoption (`!= NONE`), `APPROVED` `VentureEnvironment` with decision (`_gate_phase6_environment`) + Multi-founder vesting & IP check | Solo continuity runbook (`OPD-11`), Ops overload `< 60h` check | **Blocked if**: multi-founder missing 4yr vesting/cliff or unassigned IP, burned-down runway, expired readiness |
| **Phase 7 — Prototype Testing** | `APPROVED` `VentureEnvironment` + `PrototypeTestResult` with `scale_readiness` & valid decision (`_gate_phase7_prototype_test`) + Dynamic Sustainment Check | Process SOP completeness, Tax/banking hygiene | **Blocked if**: overload crisis, expired readiness, burned-down runway `< 1.0` mo, unresolved IP/vesting |
| **Post-Phase-7 Operations (`§9.4`)** | `CommitmentGateService` SHA-256 fingerprint confirmation for all 10 high-consequence moves | 28d Financial Pulse, 14d Solo Continuity Check, `ReentryService` calibration, `PreventedHarmRecord` safe pause/stop | `GET /api/v1/ventures/enablement-health` continuously tracks burn-down, freshness, governance & provenance |

### 4.2 Compensation Integrity Invariant

Per `changepreneurship-backend/src/services/phase1_rule_engine.py` (`get_compensation_rules`, lines 885–1017):
- **Level 4 (`Hard Block`) and Level 5 (`Hard Stop`) are NEVER compensable.**
- Even on **Level 2–3 (`Watch` / `Soft Block`)**, compensation claims (`low_runway_stable_income`, `low_skill_relevant_mentor`, `low_skill_technical_partner`, `low_skill_manual_or_nocode_route`, `low_skill_prior_execution`, etc.) strictly record `'evidence_required': True`, `'status': 'REQUIRES_EVIDENCE'`, and **`'level_reduced_by': 0`** until real counterparty/skill verification occurs.

### 4.3 Pre-Flight Human Checklists Across All 10 `COMMITMENT_TYPES`

Implemented in `CommitmentGateService.COMMITMENT_PREFLIGHT_CHECKS`:
1. `QUIT_JOB`: Unencumbered runway `>= 6` mo, `healthcare_continuity_risk=False`, `benefit_cliff_risk=False`, household pact confirmed, re-employment horizon `<=` effective runway.
2. `INCORPORATE`: `benefit_cliff_risk=False`, `kyc_or_disqualification_bar=False`, `ip_assigned_all_contributors=True`, `vesting_cliff_agreed=True` (if co-founders), `employer_ip_risk=False`.
3. `TAKE_LOAN`: `income_stable` OR positive Phase 5–6 adoption, zero marital unconsented guarantee, downside stress-test against dependant floor.
4. `SIGN_LEASE`: Validated location demand (`Phase 3/5`), break-clause reviewed by counsel (`V4`), liquid shock buffer intact outside lease deposit.
5. `ACCEPT_INVESTMENT`: Co-founder vesting/IP/deadlock triad locked, dilution & governance rights reviewed with independent legal counsel (`§9.6`).
6. `HIRE_DEVELOPER`: Clean-room repo sovereignty (`OPD-01`), contractor IP assignment clause, `>= 1` `DIRECT`/`BEHAVIORAL` evidence prior to build spend, unencumbered runway `>= 3` mo.
7. `BUY_INVENTORY`: Validated buyer orders/pre-orders (`Phase 5`), warehousing & unit-margin verified, household survival reserve ring-fenced.
8. `PAID_ADS`: Verified organic message clarity (`< 60s`), CAC/LTV ceiling capped via `SpendingCap`, no active runway burn-down block.
9. `PUBLIC_LAUNCH`: `active_visa_work_bar=False`, regulated-sector `ProfessionalReviewRequirement` cleared (`V4`), customer onboarding & incident triage SOP active.
10. `SEND_INVESTOR_MATERIALS`: Deliverables `APPROVED` & non-stale (`EPI-09`), overperformance claims verified (`overperformance_verification.py`), background IP & cap-table clean.

---

## 5. Verified Codebase Traceability

Every rule, signal, persistence table, API route, and test file below is directly verified against the repository:

### 5.1 Database Models & Tables (`changepreneurship-backend/src/models/`)

| Model Class | Exact Table Name | Source File | Role in Framework |
| --- | --- | --- | --- |
| `FounderReadinessProfile` | `founder_readiness_profile` | `changepreneurship-backend/src/models/founder_profile.py` | 13 typed Phase-1 columns (`is_latest` versioned; intentionally has NO `venture_id`), `active_blockers`, `compensation_rules_applied`, internal `macro_dimension_assessments` JSON (stores `_enablement_pulse`, omitted from `to_dict`) |
| `PhaseGate` (profile) | `phase_gate` | `changepreneurship-backend/src/models/founder_profile.py` | Per-phase status & unlock tracking linked to readiness |
| `VentureReadinessSnapshot` (aliased `FounderReadinessProfile`) | `mvp_founder_readiness_profile` | `changepreneurship-backend/src/models/mvp_infrastructure.py` | 13 venture-scoped operational JSON columns + `owner_modified_at` & assessment fingerprints |
| `PhaseGate` (MVP) | `mvp_phase_gate` | `changepreneurship-backend/src/models/mvp_infrastructure.py` | Venture-scoped phase lock/gate persistence |
| `VentureRecord` | `venture_record` | `changepreneurship-backend/src/models/venture_record.py` | Active venture concept anchor, `assumptions` (bounded `CHECKIN` & `ENABLEMENT_PULSE` event log), `deliverable_status` |
| `EvidenceLedgerEntry` | `evidence_ledger_entry` | `changepreneurship-backend/src/models/ecosystem.py` | Authoritative customer/market evidence ledger (`BELIEF`..`BEHAVIORAL`), staleness & `counts_for_direct_gate` |
| `EvidenceRecord` | `evidence_record` | `changepreneurship-backend/src/models/mvp_logic.py` | Structured MVP evidence attachment record |
| `CommitmentConfirmation` | `commitment_confirmation` | `changepreneurship-backend/src/models/commitment_gate.py` | SHA-256 `action_fingerprint`-bound owner acknowledgments for all 10 `COMMITMENT_TYPES` |
| `UserFitAssessment`, `ActionPermissionPolicy`, `SpendingCap`, `ProfessionalReviewRequirement`, `VentureConnectionMode` | `user_fit_assessment`, `action_permission_policy`, `spending_cap`, `professional_review_requirement`, `venture_connection_mode` | `changepreneurship-backend/src/models/mvp_logic.py` | Safe-harbor fit routing, execution permissions, financial spend caps, regulated-sector professional review queues |
| `InstitutionalVerificationRequest` | `institutional_verification_request` | `changepreneurship-backend/src/models/credits.py` | Bounded institutional/credential verification requests |
| `PreventedHarmRecord`, `VentureContinuationStatus`, `ReadinessSnapshot`, `HardBlockerMetric` | `mvp_metric_prevented_harm_record`, `mvp_metric_venture_continuation_status`, `mvp_metric_readiness_snapshot`, `mvp_metric_hard_blocker_metric` | `changepreneurship-backend/src/models/mvp_metrics.py` | Longitudinal outcome, continuation, and protected-pause impact measurement |
| `Workspace`, `WorkspaceMembership`, `WorkspaceAuditEvent` | `workspace`, `workspace_membership`, `workspace_audit_event` | `changepreneurship-backend/src/models/workspace.py` | Multi-founder/collaborator membership parity and append-only governance audit trail |

### 5.2 Deterministic Services, Routes & Frontend Components

- **Backend Services (`changepreneurship-backend/src/services/`)**:
  - `human_enablement_service.py` — `HumanEnablementService` (`evaluate_health`, `evaluate_gate_sustainment_blockers`, `apply_pulse` covering burn-down math, 90d TTL, visa/KYC/IP/benefit-cliff/healthcare, multi-founder triad, and evidence anti-gaming audit).
  - `phase1_rule_engine.py` — `Phase1RuleEngine` (6 Maslow + 7 venture dimensions, optional deep enablement safeguards, `evaluate_cofounder_governance`, worst-case composite, `get_compensation_rules`).
  - `contradiction_detector.py` — `ContradictionDetector` (Rules 1–10 including `COFOUNDER_UNVESTED_EQUAL_SPLIT`, `BENEFIT_CLIFF_UNHEDGED_INCORPORATION`, `OUTBOUND_SALES_VISIBILITY_AVOIDANCE`).
  - `commitment_gate_service.py` — `CommitmentGateService` (SHA-256 `action_fingerprint` confirmation + `COMMITMENT_PREFLIGHT_CHECKS` + `preflight_summary`).
  - `phase_gate_evaluator.py` — `PhaseGateEvaluator` (Phases 1–7 deterministic exit/entry gates + dynamic `_check_sustainment_gate` on Phases 4–7).
  - `score_freshness_service.py` & `reentry_service.py` — Evidence TTL & `7d/28d/90d/180d` returning-founder re-orientation.
  - `overperformance_verification.py` & `macro_dimension_scoring.py` — 5-component weighted verification and 10 macro-dimension internal scoring.
  - `equity_vesting_service.py`, `founder_operating_matrix_service.py` (`30` `OVERLAY_DEFINITIONS`), `professional_review_service.py`, `low_score_communication_service.py`, `readiness_status.py`.
- **API Routes & Contracts**:
  - `changepreneurship-backend/src/routes/venture_profile.py` (`GET /api/v1/ventures/profile`, `GET /api/v1/ventures/active`, `POST /api/v1/ventures/checkin`, `GET /api/v1/ventures/enablement-health`, `POST /api/v1/ventures/enablement-pulse`).
  - `changepreneurship-backend/src/routes/mvp_infrastructure.py` (mounted at `/api/mvp` in `src/main.py`).
  - `changepreneurship-backend/canonical_state_contract.md` & `docs/API_RETENTION_MANIFEST.json`.
- **Frontend Modules (`changepreneurship-enhanced/src/`)**:
  - `components/venture/EnablementPulseCard.jsx` & `components/venture/enablementPulseState.js` — Interactive 8-layer sustainment diagnostic cockpit + 60-second Capability Pulse updater.
  - `pages/VentureProfilePage.jsx` — Cross-phase synthesis cockpit mounting `EnablementPulseCard`.
  - `components/assessment/PhaseGate.jsx`, `lib/phaseAccess.js`, `lib/readinessStatus.js` — Fail-closed gate locking and canonical 6-level status vocabulary.
- **Verified Automated Test Suites**:
  - Backend: `changepreneurship-backend/tests/test_human_enablement_sustainment.py`, `test_api_usage_audit.py`, `test_api_retention_manifest.py`, `test_readiness_model_boundaries.py`, `test_readiness_message_contracts.py`, `test_readiness_input_integrity.py`, `test_readiness_payloads_unit.py`, `test_venture_priority_order.py`, `test_overperformance_verification.py`, `test_commitment_gates.py`, `test_gate_failsafe.py`, `test_phase_gate_exit_artifacts.py`, `test_phase1_readiness_composite.py`, `test_phase1_compensation.py`, `test_venture_profile_contract.py`, `test_workspace_rbac.py`.
  - Frontend: `changepreneurship-enhanced/src/components/venture/enablement-pulse.test.js`.
