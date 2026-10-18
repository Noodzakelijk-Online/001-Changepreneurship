# Venture architecture goal: source-level completion audit

Updated: 2026-10-15. Status: **incomplete; production readiness not established**.

The source-bound application map is now separately contract-checked: **180
valid bindings across 41/44 components, zero invalid pairs**, from 230
documented concepts. Three components currently have no source-specific concept
binding (`founder_readiness`, `purpose_mission_vision`, `venture_identity`).
This is not the same as having no evaluator: each still has a component review
path, but its evaluator does not yet select a documented concept from the Brain
catalogue. The industry module now selects a private, source-bound human-rights
concept only when the founder explicitly enters that phrase. Focused integrity,
industry, ethics, quality, external relationship, initiative and
architecture-service/API tests pass **65/65**. The remaining gaps are recorded
rather than filled with unsupported mappings. See the
[latest source-binding checkpoint](PRODUCT_RELEASE_PLAN.md#source-bound-evaluator-integrity--2026-10-15).

Latest source coverage: **44 component-specific evaluation paths across 44
components**, with **230 individually documented concepts across 250 of 2,454
index rows**. There are no generic-only components, but **2,204 index rows
remain index-only**, so source and framework coverage is still incomplete.
The [negotiation knowledge increment](VENTURE_NEGOTIATION_KNOWLEDGE.md) adds
nine source-checked concepts across relationship, commercial, supply, ownership
and governance components. The external-relationship evaluator now activates a
source-bound BATNA context only from a dedicated founder-reported no-agreement
alternative; for a planned arrangement without one, it requests a plain-language
review action without exposing framework terms. It does not assess feasibility,
change readiness, calculate a deal range or recommend an outcome.
The new [industry-context and specialist-review component](VENTURE_INDUSTRY_SPECIALIST_REVIEW.md)
routes scoped questions to human review and legal/risk components; it does not
provide sector rules, determine compliance or assess safety.
The [people, environment and intended impact register](VENTURE_ETHICS_IMPACT.md)
captures plans and dated reports for human review without certifying impact,
assessing rights or inferring consent or representation.
The [growth, change and continuity component](VENTURE_SCALING_LIFECYCLE.md)
captures founder-chosen change paths with distinct plans and sourced reports;
growth remains optional, stages are not assigned, and transitions are not
recommended, authorized, executed or verified.
The [legal and regulatory question register](VENTURE_LEGAL_COMPLIANCE.md)
captures founder-owned questions, jurisdiction/source references and dated
reports without determining applicability, verifying compliance, authorizing
permits or giving legal advice.
The [physical-footprint component](VENTURE_PHYSICAL_FOOTPRINT.md) captures
founder-described operating settings, broad geography, work pattern, access,
resources and continuity while avoiding exact private addresses and making no
emissions, safety, accessibility or compliance determination.
The [ownership-rights component](VENTURE_OWNERSHIP_RIGHTS.md) captures proposed
and reported arrangements for human review, without establishing legal title,
calculating a cap table or applying shareholder law across jurisdictions.
The security/privacy/resilience component now distinguishes protection plans
from separately dated, sourced event and exercise reports. It remains a
founder-described review aid: no certification, compliance decision, alert
handling, incident response or recovery verification is performed. Its
source-checked internal concepts use bounded NIST references only; see
[the component contract](VENTURE_SECURITY_PRIVACY.md).
The purpose/direction component now captures founder-described reason,
intended change, beneficiaries, future direction, principles and trade-offs.
It is the registered upstream input to goals, with presence-only review and no
quality, impact, semantic-alignment or launch claim. Five focused backend tests
pass in isolated Python 3.12.13. The founder-readiness component now collects
venture-scoped capacity, constraints and support needs without a person score,
resource verification or sensitive personal profile; its backend regressions
pass. Both additions have English/Dutch Builder editors and fresh versioned
save/catalogue projections. The focused 96-test backend selection, 593-test
frontend suite, ESLint and temporary production build pass. These count as
additional structured paths, not a claim of complete semantic or framework
coverage.
The [external relationships component](VENTURE_EXTERNAL_RELATIONSHIPS.md) now
keeps organization-level relationships distinct from affected groups and
procurement/delivery cases. It records founder-reported scope, contributions,
arrangements and review with scoped sources; it does not verify partners,
agreements or legal effect, authorize contact or infer mutual benefit. Focused
frontend tests pass. A direct backend evaluator/schema/source-binding smoke
check passes under ephemeral Python 3.11 dependencies; the pytest harness did
not complete in this environment. The new alternative field does not establish
feasibility or change readiness. Production acceptance remains open.

The [governance and decision-record component](VENTURE_GOVERNANCE_DECISIONS.md)
separates venture scope and role-based arrangements from individual reported
decisions and later implementation observations. Reported accounts require
their own dates and source scopes; the component does not prescribe a board or
legal structure, determine authority or compliance, verify effectiveness or
assert execution. Internal source-linked concepts stay hidden from the founder.
The stakeholder component now has a group-level register for potential effects,
planned participation, dated reported input, source scopes and follow-up. It keeps
planned contact separate from reported engagement and explicitly makes no claim
of consent, representativeness, support or legitimacy. Its English/Dutch editor
reuses the existing component-storage and evidence paths. Backend syntax checks
and frontend lint/build passed; focused backend tests were added but could not
run in this environment because pytest and Flask-SQLAlchemy are unavailable.
Runtime/API acceptance remains open.
The [initiative, dependency and benefit-review component](VENTURE_PLANNING_PROJECTS_CHANGE.md)
adds 24 progressive founder prompts. It keeps intent, expected benefit,
deliverables, reported closure and later benefit observations distinct; it does
not execute or authorize work, funding or launch, and closure is not proof of
benefit. Focused tests for its strict schema, source scopes and persisted
component path pass; broader acceptance remains open.
The latest macroeconomic addition source-checks eight internal concepts and
maps them to venture components; it does not generate forecasts, market sizing,
lending quotes or transaction rates. See the
[macroeconomic scope](VENTURE_MACROECONOMICS.md).
The Builder's history and connection summaries clarify that the stored
confidence value is not evidence-rated; confidence calibration remains open.
The latest ethics/impact addition source-checks six concepts and keeps
OECD/UN due-diligence, stakeholder and measurement context internal; it does not
perform a legal compliance assessment, verify a supplier, certify impact or
prove a positive outcome. See the [ethics/impact scope](VENTURE_ETHICS_IMPACT.md).
The previous international-market addition maps eight cross-border concepts
to relevant venture components, with jurisdiction- and currentness-limited
source notes; it performs no country selection, tariff quoting, sanctions
screening, export classification, licensing or legal advice. See the
[international-market scope](VENTURE_INTERNATIONAL_MARKETS.md).
The [innovation and intellectual-property component](VENTURE_IP_INNOVATION.md)
adds 22 high-level founder planning topics with WIPO-sourced internal prompts;
it does not determine legal rights, patentability or compliance. The latest
combined local backend regression selection passed 273 tests and 33 subtests;
the latest focused architecture/coverage/financial/relations selection passed
180 tests. In the latest continuation, the full frontend suite passed 587
tests, full ESLint passed, and an isolated production build transformed 2,157
modules. The existing 571.20 kB
main-chunk warning remains.
The existing 571.20 kB main-chunk warning remains. Browser/API,
full-backend, hosted CI and release/operator acceptance remain open. See the latest
[release-plan entry](PRODUCT_RELEASE_PLAN.md) for detail.
The [data, information, records and knowledge component](VENTURE_DATA_KNOWLEDGE.md)
adds 24 scoped founder prompts across five groups, with source-bound internal
data-management concepts. It provides no dataset upload or row-entry feature,
but arbitrary text is not DLP-scanned; it executes no access, retention or
deletion action. Its local verification state is recorded in the latest
release-plan entry.
The [technology, systems and architecture component](VENTURE_TECHNOLOGY_ARCHITECTURE.md)
covers 23 founder-facing planning topics in five progressive groups and keeps
systems integration, IT governance and technical-debt concepts inside the
Brain. It does not assess security, approve architecture or change systems.
See the latest release-plan entry for this increment's precise local evidence
and remaining acceptance gates.
The [capabilities, resources and assets component](VENTURE_CAPABILITIES_ASSETS.md)
covers 24 qualitative planning topics; it does not calculate readiness, asset
value, legal ownership or procurement decisions. Its scoped local backend,
frontend and production-build checks are recorded in the latest release-plan
entry; full backend, browser/API and release acceptance remain open.
The [organisation, people and culture component](VENTURE_ORGANISATION_PEOPLE.md)
covers all 26 requested topics at team/organisation level. Person-level HR data,
employment classification and workforce-metric calculations are out of scope.
Its scoped frontend checks pass; a dependency-complete local Python 3.12 selection
passed 122 backend tests and 9 subtests across discovery, quality, architecture
and knowledge, while the full backend suite and browser/API acceptance remain open.
The [quality and consistency component](VENTURE_QUALITY_MANAGEMENT.md) retains
all 20 original topics and keeps its framework logic behind a founder-facing
flow. Its focused local tests and browser checks pass; see the latest release-
plan entry for exact evidence and limitations.
The [performance measures and learning component](VENTURE_PERFORMANCE_LEARNING.md)
adds a bilingual register that connects a decision question to measure definition,
source, method, limitations, privacy boundary and follow-up. It distinguishes plans
from reports and does not produce a success score, infer causality or evaluate
individual performance. See the latest release-plan entry for scoped verification.
The risk/control/audit component now captures scoped uncertainty, possible
consequences, existing measures, an accountable role, response planning,
reported observations and review. It calculates no likelihood or impact score,
verifies no control or compliance state, and authorizes no risk acceptance.
ISO risk-management concepts remain internal to the Brain, with NIST used only
as bounded information-security/privacy context; founders see plain-language
questions. See the latest release-plan entry for verification.
The [operations/delivery contract](VENTURE_OPERATIONS_DELIVERY.md) retains all 21
original topics and separates plans, reported delivery and recipient acceptance.
Its bounded local regression gate passed; this is not complete-architecture or
production acceptance. Counts in the chronological increments below describe
their own historical boundaries, not today's total. The latest release-plan
entry is authoritative for actual checks, repaired expectations and open gates.
The [supply-chain/partner-delivery component](VENTURE_SUPPLY_CHAIN.md) preserves
all 22 original topics, independently scoped reports and non-executing
boundaries. Local API, frontend and browser gates passed; deployment and full
architecture acceptance remain open.

For subsequent whole-backend, native PostgreSQL, recovery, dependency and browser
verification on 2026-09-19–20, see the authoritative
[release-plan update](PRODUCT_RELEASE_PLAN.md#completion-work-and-verified-boundary--2026-09-19).
Those checks advance runtime evidence without completing the semantic scope
below. Historical test counts and open gates retain their dated context.

The [subsequent component history review](PRODUCT_RELEASE_PLAN.md#component-history-review--2026-09-20)
adds a read-only founder UI for retained post-change snapshots and adjacent-version
comparisons. It closes that specific UI gap, not the longer-term retention,
semantic event history or full component-reasoning requirements.

The [typed component connections increment](PRODUCT_RELEASE_PLAN.md#component-connections-and-downstream-review--2026-09-20)
adds owner-scoped dependency, information and reported-conflict relationships
across all 44 components, with explicit target review and transitive review
impact. This closes the basic typed-relation workflow, not semantic contradiction
detection or full lifecycle reasoning. The table below is a dated baseline;
its open typed-relation and history-UI statements are superseded by these updates.

The [problem/customer discovery increment](PRODUCT_RELEASE_PLAN.md#problem-and-customer-discovery--2026-09-20)
adds two substantive registers, scoped versioned links and source-aware review.
Current coverage is **six component-specific evaluators**, **38 generic forms**,
and **38 individually documented concepts across 45 rows**, leaving **2,409
index-only rows**. The dated table below predates this increment; its four-
evaluator and 30-concept counts are historical, not current completion claims.

The subsequent [value-proposition workflow](VENTURE_VALUE_PROPOSITION.md) adds
the seventh substantive evaluator and all 21 original value/positioning topics,
with reviewed customer snapshots and explicit test design/observation distinctions.
Current coverage is therefore **seven component-specific evaluators**, **37 generic
forms**, and **44 documented concepts across 52 rows**, leaving **2,402 index-only
rows**. Its bounded checks do not establish narrative truth, fit or legal claim
substantiation. See the latest release-plan entry for verification of this candidate.

The [offering and portfolio workflow](VENTURE_OFFERING_PORTFOLIO.md) subsequently
adds the eighth component-specific evaluator and all 29 original offering topics.
Current coverage becomes **eight evaluators**, **36 generic forms**, and **48
documented concepts across 59 rows**, leaving **2,395 index-only rows**. Its
reported lifecycle is not an automatic launch/retirement executor or inferred
market stage. The release plan records the verification state of this increment.

The subsequent [business-model workflow](VENTURE_BUSINESS_MODEL.md) adds the ninth
component-specific evaluator and all 21 original value-architecture topics,
reviewed offering dependencies and descriptive resource/information/money flows.
Coverage is now **nine evaluators**, **35 generic forms**, and **55 documented
concepts across 68 rows**, leaving **2,386 index-only rows**. Declared flows do
not execute transfers, and structural checks do not prove financial viability.
Use the release plan for the current candidate's dated verification boundary.

The subsequent [market and demand workflow](VENTURE_MARKET_DEMAND.md) adds the
tenth component-specific evaluator and all 22 original market topics, with
reviewed customer dependencies and bounded decimal estimate comparisons.
Coverage becomes **ten evaluators**, **34 generic forms**, and **60 documented
concepts across 73 rows**, leaving **2,381 index-only rows**. Numerical consistency
does not validate a market, prove demand or forecast sales. The release plan
records actual verification; the full semantic and production scope remains open.

The [competition and ecosystem workflow](VENTURE_COMPETITION_ECOSYSTEM.md) adds
the eleventh component-specific evaluator and all 24 original topics, reviewed
market dependencies and optional categorized alternative comparisons. Coverage
becomes **eleven evaluators**, **33 generic forms**, and **64 documented concepts
across 78 rows**, leaving **2,376 index-only rows**. Differences are reported
judgments, not rankings or proven advantage. The latest release-plan entry is
authoritative for verification; this remains a bounded increment, not completion
of the full knowledge, lifecycle or operator-acceptance requirements.

The [external-environment workflow](VENTURE_EXTERNAL_ENVIRONMENT.md) subsequently
adds the twelfth component-specific evaluator and all 18 original topics, with
separate watch plans, observations and proposed responses. Per-signal evidence
is independent of account evidence; review dates never imply an event occurred.
Coverage is now **twelve evaluators**, **32 generic forms**, and **67 documented
concepts across 82 rows**, leaving **2,372 index-only rows**. These are bounded
context/source checks, not forecasts or automated monitoring. The latest release
plan records verified results and open acceptance gates.

The subsequent [strategic-choice workflow](VENTURE_STRATEGIC_CHOICES.md) adds
the thirteenth component-specific evaluator and all 22 original topics, explicit
option selection, separate decision conditions and references to the existing
canonical component graph. Coverage becomes **thirteen evaluators**, **31 generic
forms**, and **71 documented concepts across 88 rows**, leaving **2,366 index-only
rows**. These checks do not rank alternatives, prove fit, calculate economic
opportunity costs or execute a pivot/abandonment. The latest release-plan entry
records the actual verification boundary; the broader objective is incomplete.

The [competitive-advantage workflow](VENTURE_COMPETITIVE_ADVANTAGE.md) adds the
fourteenth component-specific evaluator and all 23 original topics, separating
claims, abilities, comparisons, copying/substitution routes, durability and
observations. It reuses the canonical graph without automatic connections.
Coverage becomes **fourteen evaluators**, **30 generic forms**, and **74 documented
concepts across 91 rows**, leaving **2,363 index-only rows**. These bounded checks
do not score a moat, certify superiority or establish IP/regulatory validity.
Consult the latest release-plan entry for verification of this candidate.

The subsequent [economic-model extension](VENTURE_ECONOMIC_MODEL.md) preserves
the existing exact scenario calculator while adding declared pricing, payment
and funding arrangements. It adds two documented pricing concepts, not another
specialized component: **14 evaluators, 30 generic forms, 76 documented concepts
across 93 rows, and 2,361 index-only rows**. The release plan is authoritative
for the verification state; the broader assignment remains incomplete.

This audit covers the user-supplied `goal-objective.md`, SHA-256
`E544BD898FDDA45EBB0D5CA5FDF7BB1FA7AEBAF28D88AFF4316627CF7E882BBD`.
The requested outcome is the production-ready app incorporating the complete
MBA index, all 44 venture components, the 13-point venture kernel, and a living
component record. The frameworks belong inside the Brain; founders should see
connected decisions, evidence and actions rather than a curriculum.

The inspected base is `9344cfdeba972fe16908ac1c779d7556637bb0ad`, with local
website changes and the component integrity fixes described below. Historical
Phase 116 results cover a different specification and candidate; they cannot
establish completion of this objective. Nothing in this audit claims a deployed
environment, provider/payment acceptance, or a completed broad release audit.

## Evidence and remaining requirements

| Requirement | Current direct evidence | Classification / proof still needed |
| --- | --- | --- |
| Complete supplied MBA name index | `src/data/mba_master_concepts.json` contains 2,454 rows. Both source and catalog contain 2,269 exact names, or 2,268 case-insensitive names; Product owner/Product Owner explains the difference. Every supplied name is present. Some names recur across disciplines. | Name coverage demonstrated; not semantic or functional coverage. |
| Concept, discipline, definition, formula, diagnostic question, phase, example, prerequisites, related concepts | Raw JSON remains a preserved name index. A source-checked runtime overlay now documents **230 concepts across 250 exact rows**, with individual definitions, formula status/scope, questions, phases, original examples, prerequisites, relationships and sources. The remaining **2,204 rows** are explicitly `index_only`. The negotiation increment source-checks nine concepts; game-theory foundations cover ten rows and behavioural-decision concepts eleven rows, for **21/54** exact rows in that family. These are internal context, not a founder curriculum. The separate family summaries are not individual concept definitions. | Still incomplete. Extend concept-specific content and verification to the remaining concepts. Non-quantitative concepts in the overlay explicitly mark formulas not applicable rather than inventing an equation. Source checking is not expert approval or proof of executed functionality. |
| Frameworks materially inform component decisions | Economics, cash planning, optional observed-test review, dated goal review, risk/control response planning and security/privacy/continuity review use private component-specific evaluators and source bindings. The economic scenario now binds its exact fixed-cost, variable-cost and price-times-volume revenue concepts in addition to contribution margin, break-even and cost-volume-profit analysis. Its revenue scope explicitly excludes recognition/cash claims, and it does not bind “profit” or cash-flow concepts. Purpose/direction reviews declared intent presence, and build capacity reviews declared planning context. On 2026-10-15, initiative planning began checking the founder's existing priority rationale alongside capacity assumptions and routes one source-scoped bounded-decision concept to the private Brain. Missing context yields one plain-language prompt; no person is diagnosed and work is not ranked or allocated. Framework language and applied concept IDs remain private. Exploratory samples do not receive wider-population intervals; source data are not independently verified. | Still incomplete. Extend reviewed component-specific analysis and cross-component consequences; selected IDs alone remain insufficient proof. This bounded economic binding does not establish economic sustainability or user outcomes. |
| All 44 persistent components | `VentureArchitectureService.SPECS` defines the 44 components; route tests create and reload all 44 owner-scoped records. | Persistence demonstrated in SQLite tests. Individual component inputs, outputs and all of the supplied component subtopics still need semantic coverage and integrated tests. |
| Component-specific guidance without information overload | Current source coverage is **44 component-specific evaluation paths across all 44 components**; none relies only on the four generic inputs. The industry-context component now captures sector, geography and activity scope, specialist questions, source references, accountable roles and review dates; specialist reports require dates and current linked evidence, and records can connect to legal-compliance and risk components. It supplies no sector rulebook, legal determination, safety assessment or authorization. Venture identity records founder-described venture purpose and included/excluded scope, flags multiple candidates for human resolution, and explicitly does not determine legal status or authorize launch. Purpose/direction captures why, intended change and choice principles with optional context; goals are its downstream component. Build capacity captures venture-scoped capacity, constraints and support, not a founder score or sensitive personal profile. Performance/learning ties a decision question to the measure, source, limits and follow-up without a success score, causal claim or individual appraisal. Economics adds six scenario inputs; finance adds seven cash inputs to the four common fields. Assumptions/evidence adds six optional observed-test fields in a collapsed group, with no default sampling declaration and no forced numerical treatment of qualitative work. Goals adds a one-goal-at-a-time register with dated observations, source links, prerequisites and advisory decision conditions. Governance adds role-based questions with separate dated/source-scoped decision and implementation reports. Risk/control and security/privacy/continuity distinguish plans from dated, sourced reports; neither verifies controls, compliance, incident response or recovery. Ownership records connect role-based contributions and described economic/decision terms to scoped sources and review, without establishing title or legal effect. Physical-footprint planning handles broad operating setting, access, resources and continuity without collecting exact addresses or calculating emissions. Scaling/lifecycle review now separates founder-described plans from sourced transition reports and supports multiple non-growth directions without assigning stages or authorizing actions. The UI renders component-specific calculations, uncertainty, null meanings, validation errors and saved results. Domain grouping and one selected component remain. | Partial. Need progressive, context-relevant collection and analysis for every supplied subtopic, not a generic form alone. |
| Deliberate applicability for every component | A collapsed Builder management editor now persists all nine statuses, accountable ownership and current situation through a strict owner-scoped coverage endpoint. Not applicable requires a nonblank explanation. Required base_version and ORM checks reject stale writes; failed saves retain the UI draft. | Scoped API and desktop/mobile round trips demonstrated. This records a founder decision, not independent readiness evidence. Complete lifecycle and all common-record UI fields remain open. |
| Complete common record | `VentureComponentRecord` persists the common fields and JSON sections; existing tests exercise additional boundaries, activities, rules, thresholds and dates. | Schema presence is partial proof. Need typed validation, controlled relations, complete UI/API round trips, experiment semantics and semantic audit history. |
| Evidence-led confidence and lifecycle | Composition does not increase confidence, change applicability or overwrite established maturity. A complete scenario may move unknown maturity only to defined. Foundation reports now recheck actual ledger references for ownership/scope, content changes, dates, expiry and weak strength, requiring renewed review when a linked source fails. | Foundation-source checks demonstrated; confidence remains a manually stored label, not a validated evidence calculation. Full component lifecycle transitions, semantic contradiction detection and cross-component propagation remain open. |
| Preservation of accumulated venture knowledge | Recomposition preserves existing assumptions, dependencies, decisions, actions and custom outputs; attributable generated additions are deduplicated. History retains up to 30 nonrecursive post-change snapshots, excluding private Brain context. Updates to decision inputs invalidate generated results; canonical owner/current/desired state updates synchronize the resumable draft. | Scoped API regressions demonstrated. Older history is not reconstructed. Typed relations, semantic evidence validation, full UI history review and longer-term retention remain incomplete. |
| Connected next-action selection | `_next_focus()` checks static dependencies and unknown maturity in catalog order, now excluding not-applicable components from both initial choice and fallback. If every component is excluded it returns null, not an invented next component. The foundation evaluator separately prioritizes changed, expired, contradictory or uncertain reports before missing reports. | Partial. Acknowledging an excluded dependency for work suggestions does not satisfy a foundation. Full venture action/risk/dependency propagation remains incomplete. |
| 13-point irreducible venture kernel | All thirteen requirements map to canonical component facts. Owner-scoped reports now link reviewed versions of authoritative ledger entries. Read-time changes, expiry or loss of access require renewed review without erasing the report. Only thirteen documented assessments with current linked sources yield ready_for_review; launch_authorized remains false. Text-only reports remain saved but cannot satisfy this gate. | Ledger integration and current-source gates implemented; see [source contract](FOUNDATION_EVIDENCE.md). Source truth, relevance and sufficiency, qualified legal/ethical review, PostgreSQL concurrent-source-change acceptance and operational readiness gates remain incomplete. |
| Pay-per-usage with attributable usage and 2.5x markup, no subscription tiers | Exact rational token pricing and ledger storage now preserve aggregate cost x2.5 without per-action rounding/minimum. A 320-test selection demonstrates split/single-call equality, exact reservation/settlement/refund, legacy preservation, fractional JSON/export, SQLite migration guards and local provider/Stripe recovery. Additional extreme storage regressions pass in a 28-test focused run. Receipt UI preserves small costs and marks legacy approximations; checkout return links do not assert payment confirmation. | New purchase reversals are cent-exact and policy-versioned; historical purchases retain original rounding. The expanded local selection passes469 tests, including16 lifecycle and11 migration cases. **Incomplete:** legacy pending-reservation operator handling, PostgreSQL migration/concurrency/recovery, full billing error-state and real-API UI acceptance, and authorized provider/payment proof remain open. Browser display checks use controlled HTTP responses only. See [billing audit](VENTURE_USAGE_BILLING_AUDIT.md). |
| Production-ready application | The write-version increment passes 390 selected backend tests, 196 frontend tests, lint/build and twelve real-API Chromium version/coverage/cash/foundation/economics flows at 1280px and 390px, including conflicts and delayed responses. | Not established. These are scoped local checks, not full backend, PostgreSQL/migration, security, dependency, recovery, deployment, provider, payment or independent-user acceptance. |

Source paths in the table are relative to `changepreneurship-backend/`, except
the named frontend page, which is under `changepreneurship-enhanced/src/pages/`.

## Verified integrity repair in this candidate

### Goal register and component identity repair — 2026-09-06

Goals now connect dated targets/milestones, accountable owners, priorities,
observations, evidence versions, prerequisite goals and linked components.
Comparisons use exact decimals; missing observations are not invented.
Continue/pivot/stop reports request human review, never automatic execution.
Read-time reviews recheck dates and source condition without changing saved
facts. Missing common inputs and legacy absent/empty goal registers cannot keep
a stale ready result. Eight source-backed concepts inform the private Brain;
the founder UI shows one goal at a time and collapsed decision details.

A real-browser persistence failure uncovered duplicate component initialization.
Four concurrent SQLite connections reproduced 176 rows instead of 44. Partial
unique indexes and explicitly targeted conflict-safe inserts now protect both
default and venture-specific identities. The migration aborts on duplicates
without deleting or choosing records. Existing databases require a backed-up,
maintenance-mode upgrade; no user database was migrated here. See
[goals and migration contract](VENTURE_GOALS.md).

The final local selection passes **431 backend tests** (17,209 warnings,
73.01 seconds), including 40 goal cases, identity/concurrency/migration,
foundations, coverage, optimistic versions, route contracts and release guards.
This is Python 3.13.14/SQLite evidence. The previous whole-backend run has no
confirmed terminal result and its process was no longer running when resumed;
it is not counted as a pass. Full backend and native PostgreSQL acceptance
remain open. The earlier Docker listing failed with HTTP 500.

**202 frontend tests**, full ESLint and the production build pass (15.35 seconds,
1,846 modules; existing 508.90 kB shared-chunk warning remains). **Eight Chromium
cases pass in 29.7 seconds** using Vite at 127.0.0.1:5184 and a dedicated test API
at 127.0.0.1:5185. They cover real authentication, evidence/goal persistence,
reload, goal selection/stop prioritization, stale-version rejection, source
refresh/explicit version acknowledgment, refresh failure and malformed-history
recovery. Source-failure/version-change and malformed-read lanes inject
controlled responses; their UI proof is not independent source validation.
The malformed-draft test also confirms the real API rejects the invalid write
and retains the user's edit without silently clearing other fields.

At 1280px and 390px the tests confirm the page URL/title, meaningful controls,
no error overlay, no page or console errors, successful interactions and no
horizontal overflow. Both final review screenshots were inspected. The named
Browser plugin/skill is absent; installed Playwright is the recorded fallback.
Outputs are outside the repo under `outputs/goals-recovery-final-accepted-20260906`
and `outputs/goals-recovery-verified-20260906-build` in the task workspace.
No dependencies, tracked distribution assets, public content, commits, pushes,
provider operations or payment operations were changed by this increment.

The full concept set, all component subtopics, longitudinal observations,
semantic evidence validation, broad lifecycle propagation and production gates
remain required. This increment is not completion of the objective.

### Foundation reports linked to current ledger sources — 2026-09-06

The foundation editor now selects actual evidence records, stores their IDs and
reviewed content digests in report history, and preserves those choices after
reload. Fifty-record keyset pages keep older sources accessible. Saved sources
outside the first page remain visible; changed versions require explicit
acknowledgment. The source query uses the real Venture-to-VentureRecord
relationship, never coincidental numeric IDs. Foreign/unavailable IDs are
opaque, and source descriptions are not copied into report history.

Changed, expired, unavailable, undated or weak linked sources put the report
into needs_review and change the next review action. A legacy text-only report
can remain documented without counting as current linked evidence. No source
label becomes independent validation, and no launch permission is granted.

The selected backend suite passes **357 tests**, including all **33 new source
integration cases**, existing kernel/component/version/coverage tests and the
route-error/authentication contract (12,271 warnings, 44.97 seconds). The source
feature first failed 22 of its initial 30 tests; an additional nine red cases
confirmed that source problems also needed to invalidate the overall review.
Existing malformed-link rejection cases already passed before implementation.
This is Python 3.13.14/SQLite evidence, not a PostgreSQL concurrency result.

Final UI verification passes **6 Chromium browser cases** in 1.4 minutes
against the isolated local API at 127.0.0.1:5185 and Vite at 127.0.0.1:5184.
It exercises real test-account authentication, evidence creation, report
persistence/reload/unlinking, source-version rejection, older-source pagination
and the expired-source review state. One additional failure lane within these
six cases deliberately injects a malformed saved-reference response; that
crash was reproduced before its repair. Desktop/mobile captures at 1280/390px
were inspected, and the responsive cases have no horizontal overflow or page
errors. The Browser plugin is unavailable; installed Playwright supplied QA.

The final frontend unit run passes **199 tests**, ESLint reports no findings,
and the production build succeeds in 32.52 seconds. Its existing 508.90 kB
shared-chunk warning remains. Outputs stay outside the repository; tracked
distribution assets and dependency manifests/lockfiles are untouched. No
provider, payment, public account, publication, commit or push was performed.

The [source contract](FOUNDATION_EVIDENCE.md) records behavior, identity mapping,
privacy boundaries and remaining requirements. The full MBA semantics, all
component-specific subtopics, evidence-driven lifecycle and production gates
remain required. This increment does not complete the original objective.

### Billing failures are not empty financial records — 2026-09-06

The usage page now separates failed/invalid reads from valid empty receipts,
with an accessible retry and no fallback current pricing. Valid exact balances
and loaded receipts survive a separate checkout failure. The14 routed browser
cases passed after reproducing the original defects, including malformed
refund/net-purchase receipt fields. Existing24 exact-display checks, lint and
the final build pass. Auth and HTTP responses in these browser checks are
controlled fixtures; real-API and external acceptance remain unclaimed.
See the billing audit for remaining retry/session and runtime acceptance gates.

### Exact usage and honest receipts — 2026-09-05

Subsequent purchase reversal work adds an independent cent-exact policy for
new purchases while preserving historical calculations.469 selected backend
tests pass;5 native PostgreSQL amount/migration cases and the full supported
migration-path test pass. New receipt reversal display passes24 controlled-HTTP
desktop/mobile checks;199 frontend unit tests, lint and build pass. A full
backend run found2 failures alongside2,566 passes/75 skips. The whole-amount
privacy-export regression and stale migration-head guard are repaired, with65
focused tests passing. The fresh full rerun completed:2,568 passed,75 skipped,
zero failed,34,624 warnings in805.28seconds on Python3.13.14/SQLite. Runtime concurrency,
backup/restore, authenticated real-API and external acceptance remain open.

The local exact-usage increment removes the old whole-credit minimum. See the
current evidence and remaining gates in the billing audit above. This advances
one commercial requirement; the complete knowledge base, component semantics,
living architecture and production acceptance remain required and incomplete.

Expanded verification:442 selected backend tests passed (2,546 warnings,
119.82seconds);199 frontend tests passed; lint and the final disclosure build
passed. Sixteen controlled-HTTP browser checks at1280/390px cover exact costs,
legacy approximations, purchase labels, untrusted checkout-return links,
long-balance disclosure and layout/runtime health. This is not authenticated
real-API, production PostgreSQL, provider or payment acceptance.

### Historical interim token-rate arithmetic — 2026-09-05

This subsection records the earlier implementation, now superseded by exact
usage storage and settlement. Its results are historical.

The existing intermediate float calculation turned100,000 tokens at EUR4.60 per
million into0.45999999999999996 instead of0.46, yielding11 rather than12 credits
under the existing whole-credit half-up rule. Four new numeric regression cases
and a real SQLite reservation/settlement regression failed before the fix.
Configured decimal prices are now aggregated as exact rational values before
one conversion at the existing float receipt boundary. Five table cases and a
reservation/repeated-settlement/refund case cover the correction.

The affected selection passed322 tests with1,314 warnings in102.08seconds on
Python3.13.14/isolated SQLite. It includes runtime pricing/readiness gates and
provider-failure/consent/cache tests using local doubles, not paid calls.

This repairs arithmetic, **not the full commercial requirement**. A newly
verified design gap is that the legacy minimum/rounding policy can bill EUR0.10
for EUR0.001 of direct cost instead of the requested EUR0.0025. Billing storage
still uses whole credits and float provider costs. Accumulated attributable
costs must be preserved at sufficient precision, with explicit settlement and
migration invariants, before exact2.5x billing can be claimed. No existing
balances, historical receipts, payment configuration or real accounts changed.

### Observed-test evidence review — 2026-09-05

The assumptions/evidence component now offers an optional, resumable six-field
review of a completed binary-outcome test. Qualitative work is not forced into
this path. Exploratory or uncertain sampling produces descriptive counts only;
a founder-declared fixed random independent design permits an approximate95%
interval. Its relation to a preselected target changes the next action. Even
favorable results remain needs_review and never promote confidence or launch.
See [the observed-test contract and boundaries](VENTURE_EXPERIMENT_REVIEW.md).

Three individually sourced knowledge units (Sample, Sampling bias, Confidence
interval) bring semantic coverage to22 concepts/26 rows. Internal applied
provenance names only the executed branch. Input changes, including clearing
all optional data, remove current results/provenance; manual evidence and
foundation reports survive. Changed foundation bases require renewed review.

A reviewer identified a real orchestration defect: numeric validation could
report needs_input but persist the earlier generic ready action. The raw API
regression reproduced it; the composer now retains the evaluator's corrective,
blocked guidance. Decimal comparisons use unrounded limits while public limits
round outward to three places. The reviewer independently checked3,000 numeric
cases and reported no remaining important backend finding in this scope.

Verification performed in this increment:

- Initial API tests failed on missing evaluation/validation. The new test module
  now has41 passing cases, including the final clear-analysis/manual-evidence
  and foundation-preservation cases (3,595 warnings,15.33sec).
- The broader affected selection passed431 tests (18,407 warnings,101.70sec),
  before the final additional preservation regression. Production code did not
  change after that backend run. SQLite/Python3.13.14 only.
- 196 frontend tests passed; lint and isolated production build passed. The
  existing508.90kB main-chunk warning remains; tracked dist files are unchanged.
- Final real-API Chromium run:14 passed, none skipped,2.8minutes, at1280px and
  390px. Includes cash/economics/coverage/foundations/stale-write regressions and
  two new observed-test flows. The optional fields start collapsed, no sampling
  declaration is preselected, source-method details open/close, and successful,
  inconclusive, exploratory, resumed and invalid results render correctly.
- Browser plugin not available; used the repository's Playwright workflow.
  API5190 used isolated synthetic accounts/database; UI5191 used that API.
  Screenshots under `outputs/experiment-disclosure-final/` were visually checked
  for decision/action order, cautions, readable rounded figures, disclosure,
  labels and responsive width. A pre-existing floating mobile navigation toggle
  can overlap the left warning icon when scrolled to the result's top edge;
  no broader navigation redesign is claimed.

This is not a full experiment registry, preregistration verification, raw-data
audit, causal inference, all-component semantic implementation, or a production
release. Remaining supplied subtopics,2,428 index-only rows, full common-record
behavior and all external acceptance gates stay open.

### Mandatory versions for every component writer — 2026-09-05

The previous coverage-only stale-client boundary is closed for component
composition and general record PUT. Both require the positive integer
base_version actually displayed to the caller. Missing/malformed versions fail
before record creation; stale versions fail before analysis, history mutation
or a record update. Both routes use fixed400/409 responses and reject malformed
non-object bodies safely. Coverage delegates with its captured version.
See [the component write contract](VENTURE_COMPONENT_WRITES.md) for client
migration and conflict recovery; clients must not silently fetch a current
version and retry stale answers.

The checked ORM instance is retained through general update, and both writers
recheck records discovered during initialization. Independent review and local
two-session regression tests reproduced two race categories before these fixes:
discarding a weakly referenced checked object could reload another writer's
version as the baseline; concurrent initial creation could do the same after
checking an absent record. The three regression cases now preserve the other
writer's saved scope and return409.

The analysis editor keeps its own captured version separate from catalog
refreshes. Its own confirmed composition advances that version. A confirmed
coverage save advances it only when based on the same version; a management
reload instead marks the old analysis stale. Conflicts retain all draft answers
and remove misleading displayed results. An explicit analysis reload replaces
answers and version together; a failed reload preserves the draft. Navigation
and management pause while reloading. No automatic field merge is implied.

Verification:

- Initial raw-client tests reproduced missing version checks and unsafe body
  handling. The final new test module contains **38 cases**, including three
  two-session race regressions and protection after a foundation report.
  Three initial cases assumed a nonexistent unversioned `/api` alias; inspection
  confirmed these Builder routes use `/api/v1`, and those erroneous cases were
  removed rather than expanding the API. A foundation test's local-date fixture
  was corrected to the service's UTC date contract.
- **390 backend tests passed**, **14,904 warnings**, **89.39 seconds** in isolated
  Python3.13.14/SQLite. This includes coverage, knowledge, cash, economics,
  foundations, architecture and route-error contracts. Existing ordinary-write
  tests use explicit fresh-reader helpers; the new concurrency tests use raw
  clients and retain old versions, so no global test fixture bypasses the guard.
- **196 frontend tests**, lint and isolated build passed. The pre-existing
  508.90kB main-chunk warning remains. Output is under ignored
  `graphify-out/write-versions-build`; tracked dist assets were not changed.
- **12 real-API Chromium flows passed**, none skipped/flaky, at 1280px/390px.
  New flows exercise stale analysis, retained draft, failed reload, explicit
  reload, successive saves and persistence. Existing financial, coverage and
  foundation flows also pass. The delayed foundation-response scenario now
  explicitly reloads the new component version before composing changed facts.
  Screenshots of failed-reload draft retention were visually inspected.
  Initial artifacts are under `outputs/write-versions-qa/`. Its live-output tool
  handle expired after execution; process inspection confirmed the run had ended
  and its report independently reported total12/expected12/skipped0. After the
  two-session fixes, the final restarted backend again passed all12 in 1.5 minutes,
  including the added coverage-to-analysis reload assertion. Final artifacts:
  `outputs/write-versions-final/`.
- Read-only review independently reproduced both race categories and confirmed
  the fixes and separation of version-aware helpers from concurrency tests.

These remain local synthetic-account checks with browser-test rate limiting
disabled only in the isolated API process. No billing/provider calls, schema,
dependencies, .env, commit, push or deployment changed. Cross-browser,
PostgreSQL, full-app and external production acceptance remain unproved.
Full concept content, component-specific semantics, evidence-led transitions,
complete common-record editing and immutable history remain incomplete.

### Component arrangement management — 2026-09-05

The Builder now provides a collapsed management panel for each of the 44
components. Founders can record internally handled, partner-provided,
outsourced, automated, planned, experimenting, deliberately deferred,
not-applicable or unknown arrangements, plus accountable owner and current
situation. Status choices come from the backend catalog. Existing confidence
and maturity are never promoted by a management save.

`PUT /api/v1/venture-builder/components/<component_id>/coverage` requires a
positive integer base_version, one of the nine statuses, a textual owner of
at most 160 characters and a current-situation field of at most 4,000 characters.
Unknown fields and malformed bodies are rejected atomically. Not-applicable
requires a nonblank explanation in current_state. Foreign and nonexistent
ventures receive the same 404; auth is required. Stale versions return 409.
The existing ORM version guard also covers overlapping database transactions.

Management edits reuse component history and invalidate stale calculations and
current applied provenance when applicability, owner or situation changes.
Manual outputs remain. Exclusions no longer appear in needs-definition counts
or next-focus suggestions, including the all-excluded fallback. This is work
navigation only: an excluded area does not establish a venture foundation.

The UI captures the version actually opened. Analysis editing and component
navigation pause during management; management cannot open during composition.
Failed saves retain the draft. Reloading explicitly replaces that draft with
the latest saved version. Successful saves synchronize shared current-state and
owner answers without discarding unrelated unsaved analysis fields, clear the
displayed result and refresh foundation review. No framework metadata is exposed.

Verification:

- Initial 30 API cases failed against the absent route; the final coverage
  selection contains 34 tests. The read-only reviewer found the excluded
  performance-learning fallback, reproduced with two additional failing cases
  before correction, and independently confirmed the fix.
- The combined coverage/knowledge/cash/economics/kernel/architecture/
  phase009-route-error suite passed **352 tests**, with **12,606 warnings**, in
  **49.69 seconds**. An earlier invocation used a nonexistent test filename and
  ran no tests; it is not evidence. The first correct combined run caught the
  project's raw-exception guard; typed unknown-component errors now preserve
  the fixed 404 response without converting an exception to text in the route.
- **196 frontend tests**, lint and production build passed. The existing
  **508.90 kB** main-chunk warning remains. Build output is preserved outside
  the checkout under `outputs/coverage-build-20260905`; tracked dist assets were
  returned to their verified clean pre-build state and are not part of the change.
- The browser test first failed at the missing management control. The two
  desktop/mobile coverage flows then passed: required explanation, save/reload,
  editor locks, preservation of unrelated analysis answers, real server conflict,
  retained draft and explicit reload. Screenshots were visually inspected.
- The combined **10 real-API Chromium tests passed**, none skipped, covering
  coverage, cash, economics and foundations at 1280px/390px. Artifacts are outside
  source control in `outputs/coverage-combined-qa/`; all ten passed again against
  the restarted final backend after the typed-error fix, with fresh artifacts
  in `outputs/coverage-final-qa/`. Synthetic accounts only;
  no provider, payment or production endpoint was used.

Environment remains isolated Python 3.13.14/SQLite and local API5190/Vite5191.
Rate limiting was disabled only for this isolated browser test process; this
does not establish rate-limit acceptance. No .env, schema, dependencies, billing,
commit, push or deployment changed.

At this increment's close, mandatory client-version checks applied only to
coverage and foundation review. The following write-version increment above
closes that gap for general PUT/compose. Complete typed records, evidence
semantics, lifecycle transitions, scheduling and history review remain open.

### Individual financial knowledge — 2026-09-05

`src/data/financial_concept_details.py` now supplies nineteen source-checked
financial concepts: fixed/variable cost, cost driver, relevant-range assumption,
contribution margin/ratio, break-even, cost-volume-profit analysis, margin of
safety, operating leverage, revenue, expense, profit, cash-flow statement,
cash budget, burn rate, runway, liquidity and working capital.

Definitions and formula boundaries draw on OpenStax managerial accounting
[cost behavior](https://openstax.org/books/principles-managerial-accounting/pages/2-2-identify-and-apply-basic-cost-behavior-patterns),
[contribution](https://openstax.org/books/principles-managerial-accounting/pages/3-1-explain-contribution-margin-and-calculate-contribution-margin-per-unit-contribution-margin-ratio-and-total-contribution-margin),
[break-even](https://openstax.org/books/principles-managerial-accounting/pages/3-2-calculate-a-break-even-point-in-units-and-dollars),
[operating risk](https://openstax.org/books/principles-managerial-accounting/pages/3-5-calculate-and-interpret-a-companys-margin-of-safety-and-operating-leverage),
[cash budgets](https://openstax.org/books/principles-managerial-accounting/pages/7-3-prepare-financial-budgets),
the [SEC financial statements guide](https://www.sec.gov/about/reports-publications/beginners-guide-financial-statements),
and BDC's [runway](https://www.bdc.ca/en/articles-tools/entrepreneur-toolkit/templates-business-guides/glossary/cash-runway),
[liquidity](https://www.bdc.ca/en/articles-tools/entrepreneur-toolkit/templates-business-guides/glossary/liquidity)
and [working capital](https://www.bdc.ca/en/articles-tools/entrepreneur-toolkit/templates-business-guides/glossary/working-capital) references.
Examples, diagnostic questions and component mappings are original applications.

The overlay preserves every original row identity and discipline, and retains
all source-index IDs for concepts repeated across disciplines. Runtime validation
rejects unknown fields, identity overrides, unresolved concept/source/component
references and contradictory formula status. The 44 component specifications
were moved unchanged into `src/data/venture_component_specs.py` so the service
and knowledge validation use one canonical inventory; exact tuple preservation
was checked before rerunning the existing component tests.

`documented_concepts` provides detached private component-relevant content.
`applied_knowledge` additionally records source references, content version,
analysis version and the actual application scope for the six existing
economic/cash bindings. The runway binding explicitly identifies the cash
model's reserve/horizon adaptation rather than claiming a generic ratio.
Descriptive formula strings are never executed. No operating-leverage or
working-capital calculator is claimed merely because its definition exists.

Current applied provenance is cleared when invalid/incomplete inputs prevent a
result or when subsequent record edits invalidate it. Reference content remains.
If an expected knowledge binding is absent, composition returns a safe failure
and leaves the previous saved record unchanged. Private definitions, formulas,
source references and applied metadata do not appear in component responses,
catalog results or public version-history snapshots.

Limits: this is current-result provenance, not an immutable historical archive
of prior internal analyses. Stored older private contexts are not migrated
automatically; new composition refreshes them. Existing lexical routing remains
unchanged alongside the explicit documented component mappings. Richer analysis,
remaining knowledge and full semantic lifecycle/history requirements stay open.

Verification: the initial nine knowledge tests failed on missing content and
integration. Later tests reproduced stale applied metadata and unsafe overlay
identity/component references before fixes. The final knowledge/cash/economics/
kernel/architecture/error-contract selection passed **318 tests**, with **9,950
warnings**, in isolated Python 3.13.14/SQLite. `git diff --check` passed (existing
line-ending notices only). No frontend, schema, provider or billing changes;
no commit, push or deployment. Browser evidence above remains from the preceding
cash increment and is not represented as a new full-stack acceptance run.

### Cash planning increment — 2026-09-05

`venture_cash.py` adds constant monthly cash planning to `finance_capital`.
Inputs explicitly distinguish unrestricted opening cash, actual expected cash
receipts, recurring cash payments, a month-zero payment, minimum reserve and a
1–60 month planning period. Decimal strings preserve precision. Balances equal
to the reserve meet the threshold; the first breach is strictly below it.
The largest reserve gap includes the initial payment, so later recovery cannot
hide an immediate shortfall. Funded whole months are capped to the plan.

Founders receive actionable cash-specific explanations rather than formula or
framework names. No breach means only no breach within the selected period.
The UI no longer applies the economic offering-unit/null wording to cash
metrics. Inputs, custom outputs and results survive reload; invalid input
replaces stale calculations. Changed cash facts invalidate the sustainability
foundation while retaining its prior report; identical recomposition does not.

The basic cash roll-forward follows [OpenStax financial budgets](https://openstax.org/books/principles-managerial-accounting/pages/7-3-prepare-financial-budgets);
runway context uses [BDC cash runway](https://www.bdc.ca/en/articles-tools/entrepreneur-toolkit/templates-business-guides/glossary/cash-runway).
The selected reserve and month-zero convention are explicit product assumptions.
This does not implement variable monthly cash flows, intramonth payment capacity,
accounting, tax, fundraising, solvency certification or the complete finance
component. The individual MBA knowledge records remain incomplete.

Verification performed:

- The initial 26 API tests failed against the missing evaluator; all 27 cash
  tests now pass, including the added sustainability propagation regression.
- The combined cash, economics, kernel, architecture and route-contract suite:
  **300 passed**, 9,319 warnings. Dedicated Python 3.13.14 / isolated SQLite;
  this is not PostgreSQL or canonical Python 3.12 acceptance.
- Frontend: **196 passed**, lint passed, build passed. The pre-existing
  508.90 kB main-chunk warning remains.
- The browser first reproduced the wrong null/unit display. After correction,
  **8 real-API Chromium tests passed**, none skipped, covering cash, economics
  and foundations at desktop/mobile sizes. An earlier combined invocation
  omitted `FOUNDATIONS_API_BASE` and skipped four tests; that run is not the
  acceptance evidence. The corrected run set both API variables explicitly.
- Browser testing used only synthetic local accounts, API5190/Vite5191, with
  rate limiting disabled only in the isolated test process. No provider, payment
  or production endpoint was used; no rate-limit acceptance is implied.
- A read-only reviewer independently compared the six cash metrics against
  integer-micro-unit arithmetic for 2,000 deterministic cases without finding a
  mismatch. No claim of full model validation follows from these sampled cases.

Browser artifacts are outside source control in `outputs/cash-combined-qa/`.
No schema migration, commit, push, deployment or provider mutation was performed.

### Earlier integrity repair evidence

The new regression cases were first run against the unmodified implementation:
11 failed and the 7 existing architecture cases passed. Failures reproduced
confidence inflation, overwritten operating status and missing applicability
explanations (including malformed values causing server errors).

After the repair, this selection passed **198 tests**:

```text
python -m pytest tests/test_venture_architecture_service.py tests/test_phase009_route_error_contract.py -q --tb=short --disable-warnings
```

The run used a separate Python 3.13.14 environment, repository requirements,
explicit non-production settings and isolated SQLite fixtures. The initial
host Python lacked Flask-Migrate; the first in-memory bootstrap URI also
conflicted with the app's pool options. A dedicated local SQLite bootstrap
file allowed the existing fixture to create its isolated in-memory database.
No existing application database or `.env` was used. This is not PostgreSQL
or the canonical Python 3.12 release evidence. The run emitted 1,337 warnings;
passing tests do not imply those warnings have been resolved.

The applicability explanation uses the existing `current_state` field. Partial
updates may retain it; clearing it while the status remains `not_applicable`
returns a safe HTTP 400. Rejected updates roll back the transaction. No schema
migration, external call, payment, commit, push or deployment was performed.

## Economic component and mobile integrity follow-up

The economic scenario uses one offering, one currency and one month. It
calculates contribution, revenue, variable cost, operating result and the
minimum whole-unit volume to cover the supplied costs. Decimal strings preserve
amounts and large whole-unit counts without JavaScript integer rounding.
Incomplete, nonfinite, malformed or oversized inputs produce no metrics;
nonpositive contribution and insufficient volume produce review actions.
Scenario results explicitly do not establish validated demand, cash flow,
financing, tax treatment or guaranteed profit.

Fresh verification of the combined repair and economic implementation:

```text
python -m pytest tests/test_venture_economic_decisions.py tests/test_venture_architecture_service.py tests/test_phase009_route_error_contract.py -q --tb=short --disable-warnings
223 passed, 3496 warnings

npm run lint
npm test
196 passed

npm run build -- --outDir ../graphify-out/website-build
Build passed; the existing 508.90 kB main-chunk warning remains.

npx playwright test --config=landing.config.js tests/venture-economics.spec.js --reporter=line
2 passed
```

These use the isolated Python 3.13.14/SQLite test environment described above.
The browser tests use dedicated local API and Vite ports 5190/5191, synthetic
accounts, real registration/intake/composition/persistence and no paid provider
calls. They verify input, calculation, reload, changed-price review and invalid
input without stale metrics. A form-bounds regression first reproduced an
846px grid track inside a 390px screen; explicitly defining the mobile grid
column fixed the cause. Both final screenshots were visually inspected.
The UI also guards against late responses after editing/selecting a component;
that race guard has not yet been exercised by a delayed-response browser test.

The public site at local port 5184 also passed a fresh selection of **8 Chromium
tests** (`tests/landing.spec.js`): interactive venture explanations, existing
authentication dialogs, Escape dismissal, cost/readiness FAQs, keyboard mobile
navigation and responsive checks at 320, 390, 768 and 1536 pixels. Browser-plugin
skills were unavailable; the repository's installed Playwright workflow was
used. The site is a local development preview, not a published deployment.

The evaluator has source-level formula provenance, but this does **not** fill
the missing concept definitions, examples or relationships in the MBA catalog.
No commit, push, deployment or production-readiness claim accompanies this work.

## Next implementation sequence, preserving the full objective

1. Complete the decision/evidence contract consumed by component composition.
   A freshness safeguard now preserves prior analysis and founder-authored
   outputs, marks changed facts for review by field name, and clears the marker
   on recomposition. Remaining work: calibrate uncertainty, ground decisions
   and next actions in verified substantive evidence, and cover all components.
2. Populate and validate concept-level knowledge across **all 30 supplied MBA
   families**, including specialist electives. Track content provenance and
   explicit formula applicability. Do not replace missing content with generic
   sentence templates or equate name-count tests with implementation.
3. Connect that knowledge to the full subtopic inventory of **all 44
   components**, their applicability workflows, typed records, experiments,
   histories and cross-component effects. Keep this machinery private while
   exposing useful plain-language decisions through the real founder UI.
4. Extend the new **13 kernel requirement** review layer with substantive
   evidence verification and the evidence-based transitions for building,
   operating, changing and retiring a venture. Founder reports are not proof.
5. Re-run the complete candidate acceptance gates and separately establish
   authorised external production evidence. Reconcile this audit against the
   full original requirement list, not just the work completed so far.

None of these remaining steps is waived by the scoped integrity repair or by
the new public website. The full goal remains active.

## Thirteen-foundation review implementation (2026-09-05)

The original thirteen requirements are mapped as follows. Alternatives such as
funding instead of sales and an intervention instead of a commercial product
remain valid. The evaluator does not require profitable sales for every venture.

| Requirement | Connected component IDs |
| --- | --- |
| Identifiable boundary | venture_identity |
| Accountable actors | governance_decisions, founder_readiness |
| Purpose or intended outcome | purpose_mission_vision, goals_outcomes |
| Problem, need or opportunity | problem_opportunity |
| Customer, user, beneficiary or stakeholder | customer_system, stakeholder_system |
| Value proposition | value_proposition |
| Offering or intervention | offering_portfolio |
| Creating and delivering value | value_streams, operations_delivery |
| Necessary resources and capabilities | capabilities_assets |
| Transaction, funding or sustainability mechanism | economic_model, business_model, finance_capital |
| Governance and decisions | governance_decisions |
| Evidence and feedback | assumptions_evidence, performance_learning |
| Legal and ethical operating boundary | legal_compliance, ethics_impact_sustainability, venture_identity, industry_modules |

The first listed component owns the report, stored under a reserved
`outputs.kernel_claims` namespace. Reports require a statement, observations,
source reference, observation date, future review date and a supporting,
contradicting or uncertain assessment. Server-recorded actor/time are separate
from the supplied observation date. Dates use the server's UTC calendar.

Every report captures a versioned digest of relevant facts from all connected
components. A stale editor cannot silently attest newer facts: mismatched
digests or owner versions return 409. Generic output updates preserve reports
and reject attempts to write the reserved namespace. ORM optimistic version
checks also protect existing compose/update writers from lost concurrent
updates; no schema migration or new dependency was required.

The Builder displays one next review, an optional thirteen-criterion selector,
one editor and expandable connected facts. Drafts survive save conflicts;
explicit reload replaces them with the saved record. Late save responses may
acknowledge persistence but cannot overwrite a newer assessment.

Verification completed so far for this candidate:

- **272 backend tests passed**, including the kernel, economic, architecture and
  route-error-contract selections; 6,892 warnings remain. The initial kernel
  test selection failed 42 cases because the new API did not exist. Additional
  metadata tests reproduced two invalid-provenance classifications before repair.
- **196 frontend tests passed**, with lint and production build successful.
  Main-chunk size warning remains at 508.90 kB. Build output is isolated under
  ignored `graphify-out/foundations-build`, not tracked production assets.
- **6 real-API Chromium browser tests passed**: economics and foundation entry,
  save/reload, contradictory evidence and form bounds on desktop/mobile, stale
  editor conflict without draft loss, and the delayed-response regression.
  That regression first reproduced an old 1/13 documented display replacing a
  newer 0/13 assessment after connected facts changed. The request-revision
  guard then passed the same case. Desktop/mobile screenshots were inspected.
- Read-only review checked criterion fidelity, ownership, protected report
  storage, concurrency and UI response ordering. Its concrete findings were
  fixed and covered by the scoped regressions above.

Environment boundaries remain Python 3.13.14, SQLite, synthetic users and isolated
local API/Vite ports 5190/5191. An initial combined browser run hit the local
rate limit on catalogue entry (confirmed HTTP 429). For the final flow run only,
`RATELIMIT_ENABLED=false` was supplied to that dedicated development process;
repository and production defaults were not changed. This run cannot establish
rate-limit acceptance or production readiness. No provider, payment, commit,
push or deployment was performed.
