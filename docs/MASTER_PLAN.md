# 001 — Changepreneurship (`001-Changepreneurship`): Master Business Plan & Technical Specification

| Field | Value |
| --- | --- |
| **Repo ID** | `001` |
| **Repository** | `Noodzakelijk-Online/001-Changepreneurship` ([GitHub](https://github.com/Noodzakelijk-Online/001-Changepreneurship)) |
| **Canonical GitHub Path** | `docs/MASTER_PLAN.md` |
| **Canonical Drive Doc** | `2026-11-23 \| NOB \| 001 \| Changepreneurship \| Master Business Plan & Technical Specification` ([Google Doc](https://docs.google.com/document/d/1JAzo2_4-bmlCtTN88pnzmV0ZP24aHb0MKgrGjMA-j0Q/edit?usp=drivesdk)) |
| **Document Track** | `Master Business Plan & Technical Specification` |
| **Authoritative Owner Classification (2026-11-20)** | `Commercial Flagship (Venture OS)` |
| **Consolidation / Portfolio Role** | Standalone Commercial Flagship (Venture OS); no cross-referenced partner repositories consolidate into or absorb it (Cross-Referenced Partner Repos: None) |
| **Pricing / Governance Model** | 100% pay-per-usage at actual aggregated AI token cost x 2.5 via non-expiring Stripe prepaid wallet (no monthly subscriptions; identical formula for solo founders and Dutch incubators/institutions); 100% commission-free advisor/mentor referrals |
| **Hosting Target** | Hetzner EU (`Flask 3 + PostgreSQL 18.6 + Redis 8.10.2 + React 19 SPA + ClamAV 1.5.4 + Caddy 2.11.7`) |
| **As-Of Date** | `2026-11-23` |
| **Current Stage & Readiness** | `11 - Roadmap Done, Needs 4-Pillar Suite & Sweeps` (`2026-11-23` GitHub dossier: `65%` composite readiness across unverified 4-pillar gates; `2026-11-15` pre-sweep build baseline: `85% [84-87%]`; Code Completeness: `Substantially Built`) |
| **Feature Completeness** | `65%` (`2026-11-23` GitHub dossier) / `85%` pre-sweep code baseline (`44` persisted Venture Brain components and `44` evaluation paths; `230` documented concepts across `250/2,454` indexed rows, `2,204` index-only) |
| **Codebase Scale** | `1,604` tracked files (`1,769` tree blobs), `341,464` LOC (`777` Python files, `809` frontend files, `73` Playwright files); `Flask 3 + SQLAlchemy 2 + Alembic (60+ migrations) + PostgreSQL 18.6 + Redis 8 + React 19 + Vite 8 + Tailwind CSS 4 + Radix UI` |
| **Merged Prior Sources** | `00_live_exec_summary_2026-11-20.md`; `2026-11-15 Exec Summary`; `2026-07-20 \| NOB \| Changepreneurship \| Business Plan`; `Changepreneurship \| Financieel model - behorend bij businessplan`; `2025-06-05 \| NOB \| Changepreneurship`; `2024-05-12 \| NOB \| Copy of Changepreneurship 2` (full script, Here's How, Problem, Solution); `2023-03-21 \| NOB \| Web Copy` & `Solution`; `2021-09-06 \| NOB \| [ROB] Find mentor to illustrate business development roadmap`; `2021-09-05 \| NOB \| Financial Forecast`; `2019-10-21 \| NOB \| Loom \| Ultimate startup Blueprint template`; `2020-10-05` `.mxfile` diagram; GitHub `PROJECT_DIRECTION.md`, `README.md`, `canonical_state_contract.md`, `PHASE_GATE_MATRIX.md`, `DEPLOYMENT_TARGET.md`, `docs/*.md`, `dev/FEATURES.md`, `dev/TEST-RESULTS.md` |

---

## 1. Executive Summary & Authoritative Owner Direction (2026-11-20)

Changepreneurship (`001-Changepreneurship`) is Noodzakelijk Online's **Commercial Flagship (Venture OS)**: a safety-first digital cofounder and governed venture-action platform designed to reduce preventable entrepreneurial failure, harm, and unequal access to rigorous venture guidance. Unlike generic AI chatbots, static courses, or document-first business-plan templates, Changepreneurship does not treat generated prose or completed questionnaires as readiness. Instead, it connects a structured **seven-phase venture journey**, a background **Venture Brain** (`44` persisted components and `44` evaluation paths), a **9-order deterministic blocker hierarchy** that executes strictly above AI, an **evidence ledger** separating real-world validation from beliefs, and an **approval-gated external action engine** with immutable audit trails and outcome feedback loops.

The platform's core thesis is that better venture outcomes come from a **governed action-and-evidence loop** rather than more generated text. Its theory of change follows five sequential stages: **Diagnose** (structured intake, contradiction checks, readiness profile) -> **Prepare** (next-action brief, draft, pre-execution cost and risk preview) -> **Approve and Act** (explicit human payload acknowledgement, connected-account execution, idempotency, audit logging) -> **Learn** (evidence ledger ingestion, response capture, automatic `VentureState` recomputation) -> **Escalate** (deterministic `Pause`, `Stabilize`, `Refer`, `Pivot`, or `Stop` recommendations when safety, financial-survival, legal, or demand gates fail). Five strategic principles resolve all product and commercial trade-offs: (1) evidence outranks confidence; (2) fixed safety and readiness rules outrank model fluency; (3) external action requires explicit authority and an audit trail; (4) the founder remains responsible for the venture while the platform remains responsible for its own representations and controls; and (5) the narrowest trustworthy workflow is more valuable than a broad but unverified feature set.

### Authoritative Owner Direction (`2026-11-20` `/grill-me` Locked Decisions)

On `2026-11-20`, the portfolio owner locked the authoritative commercial, product-wedge, and deployment rules for `001-Changepreneurship` (synchronized across Drive `00_live_exec_summary_2026-11-20.md` and GitHub `PROJECT_DIRECTION.md`). Where any historical draft, older pricing proposal, or exploratory script conflicts with these locked decisions, **these 2026-11-20 decisions govern**:

1. **Classification & Portfolio Role:** `001-Changepreneurship` is a **Standalone Commercial Flagship (Venture OS)** on the `Commercial Pre-Business` track. No sibling portfolio repository consolidates into or absorbs it (`Cross-Referenced Partner Repos: None`).
2. **Pricing & Governance Architecture (`100% Pay-Per-Usage`):** Revenue is generated strictly at **aggregated actual provider-billed AI token cost x 2.5** via a **non-expiring Stripe prepaid wallet** (hosted one-time Checkout and signed webhooks, or explicitly capped debit), plus VAT where required. There are **zero monthly subscriptions**, **zero feature-tier paywalls** (no Explorer/Builder/Pro subscriptions), **zero positive-action billing minimums**, and **zero institutional discounts or alternate multipliers** (solo founders and Dutch incubators/institutions pay under the exact same `2.5x` formula). Token-level contribution margin is fixed at **60.0%** (`EUR 1.00` provider token cost -> `EUR 2.50` customer charge excl. VAT -> `EUR 1.50` token contribution before non-token COGS).
3. **Onboarding Wedge (`Q1: Y`):** Although the codebase already houses deep post-incorporation breadth (`/startup-blueprint`, `/startup-toolkit`, `/va-dashboard`, and 44 Venture Brain modules), new users MUST enter through a disciplined narrow wedge: a **simple 15-minute diagnostic checkup + 1 explicitly approved real-world email action** first. All **7 phases and 44 Venture Brain modules** unlock progressively as real-world evidence passes `VALIDATED_COMPLETE` gates.
4. **Early Launch & Staged Funding (`Q2: Y`):** Pre-launch early on **Hetzner EU** (`Flask 3 + PostgreSQL 18.6 + Redis 8.10.2 + React 19 SPA + ClamAV + Caddy`) so solo founders and **1–3 paid Dutch incubator pilots** can pay per use immediately after production verification gates pass, while raising the **EUR 900k pre-seed** (`18-month` runway plan) behind the scenes, followed by an evidence-gated **~EUR 2.1m seed** (`~EUR 3.0m` total planning envelope).
5. **Commission-Free Referrals (`Q3: Y`):** Specialist, accountant, lawyer, and mentor referrals (including any MicroMentor-compatible directory or Dutch clinical/legal/wellbeing clinics) remain **100% commission-free**. Changepreneurship does not monetize referrals or distress escalations; revenue derives strictly from the `2.5x` compute usage formula.
6. **Safety & Gates:** Preserve strict deterministic evidence gating (`VALIDATED_COMPLETE` only; `DRAFT_COMPLETE` never unlocks downstream phases), valid `Pause / Stabilize / Refer / Pivot / Stop` decisions, and mandatory human approval before any outbound action.

### Executive Snapshot

| Dimension | Locked / Observed Reality (`2026-11-23`) | Evidence Status |
| --- | --- | --- |
| **Core Purpose** | Turn founder ideas into safer, evidence-backed decisions, real-world validation actions, and persistent venture state | Strategic Charter (`2026-07-20` / `2026-11-20`) |
| **Beachhead Market** | Netherlands (`197,710` provisional 2024 enterprise births; `2,424,297` active enterprises) before capability-led EU expansion (`3.5M` births / `34M` active) | Cited Stats (CBS/Eurostat) + Market Hypothesis |
| **Launch Wedge** | 15-minute diagnostic checkup -> `FounderReadinessProfile` -> 1 explicitly approved real-world email action -> outcome ledger update | `Q1: Y` Locked (`2026-11-20`); Code Present |
| **Revenue Model** | `Actual aggregated provider token cost x 2.5` via non-expiring Stripe prepaid wallet; 100% commission-free referrals | Locked (`2026-11-20`); Billing Code Local |
| **Year 5 Base Forecast** | `EUR 12.30m` usage revenue, `53.0%` blended gross margin, `EUR 1.719m` EBITDA, `22,000` direct + `15,000` institutional year-end paid-active users | `Planning Hypothesis` (Zero live paying users) |
| **Capital Envelope** | `EUR 900k` pre-seed (`18` months) + `~EUR 2.1m` gated seed (`~EUR 3.0m` total); Year 3 base cash funding need incl. 3-mo reserve = `EUR 2.51m` | `Planning Hypothesis` (Zero committed funding) |
| **Build Status (`2026-11-23`)** | Stage `11`; `65%` dossier score (`85%` pre-sweep baseline); `1,604` files / `341,464` LOC; CI `Passing` on `eaf881b`; `0/20` confirmed 4-pillar layers; `2` open issues (`#181`, `#117`) | Verified from GitHub Dossier (`001.json`) |
| **Primary Acceptance Gate** | Complete 4-Pillar Suite + Resource Sweep, close `#117` and `#181`, verify branch protection, pass live Groq/Stripe/SMTP + Hetzner + independent user validation | `Built Local / Unverified Live` |

---

## 2. Historical Source Reconciliation & Prior-Plan Assessment Ledger

All historical Google Drive documents, financial spreadsheets, multimedia blueprints, and repository specification files for `001-Changepreneurship` have been audited against the `2026-11-20` locked owner decisions and the `2026-11-23` codebase snapshot. No historical insight or financial calculation was discarded arbitrarily; superseded commercial mechanics (such as `$25/hour` service pricing, SaaS subscriptions, and speculative referral commissions) are explicitly marked and replaced, while valid founder workflows, behavioral rubrics, market statistics, and engineering contracts are carried forward.

### Historical Source Reconciliation & Prior-Plan Assessment Ledger

| Legacy Source (Title & Date) | Concept / Requirement / Figure | Assessment | Reconciliation Rationale & Where Integrated |
| --- | --- | --- | --- |
| `2019-10-21 \| NOB \| Loom \| General \| Ultimate startup \| Blueprint template` (`16BteXCy`) | External Loom screencast (`loom.com/share/3602ed1743e34c66a63a0db32cbe2593`) demonstrating earliest startup blueprint tree vision | **Adapted** | Earliest conceptual prototype of guided startup decomposition; evolved into the `/startup-blueprint` 6-stakeholder exporter and 7-phase UI (Section 5). |
| `2021-09-05 \| NOB \| Changepreneurship \| General \| Financial Forecast` (`1gsaF5S2.sheet.txt`, 19 tabs) | US-template 3-year `$` model: `$25/hr` pricing (`522 hrs/mo` = `$156,600` Yr1, `$172,260` Yr2, `$189,486` Yr3), `10%` YoY growth, `0%` COGS, 3 owners (`$13k/mo`) + 2 FT (`$9,339/mo`) + 2 contractors (`$2,600/mo`) = `$353,969` Yr1 payroll incl. `41.35%` US tax/benefits (Social Security/Medicare/FUTA/SUTA/Pension), `$36,337` Yr1 OpEx, `$239,840` Yr1 net loss, `$245,315` Yr1 / `$746,231` Yr3 LOC drawdown, `$150` founder equity (`Robert $20 owed/$30 left, Arindam $50, Stephan $50`) | **Superseded** | Superseded entirely by the `2026-10-14` EUR excl. VAT financial model (`1kpK6Ii_.sheet.txt`) and `2026-11-20` `2.5x` token-usage formula. Retained solely as historical origin context in Sections 2 and 4. |
| `2021-09-06 \| NOB \| [ROB] Find mentor to illustrate business development roadmap` (`1BpdYSr6`) | Robert Velhorst's outreach describing co-founder Arindam Biswas's original concept (`thechangepotential.com/changepreneurship`), "coach that also plays" execution thesis, and hyper-detailed video-game tech-tree decomposition of Marketing, Sales, Ops, HR, Management, SWOT/DESTEP/BMC | **Adapted** | "Coach that also plays" became the governed external action system (`actions.py`). Deep tree decomposition became the `44` Venture Brain modules & `2,454` knowledge-index rows kept in the background (`README.md`). Video-game gamification was **rejected** in Section 4.7 of the 2026 BP to prevent unsafe premature continuation (Sections 3, 5). |
| `2023-03-21 \| NOB \| Changepreneurship \| Web Copy` (`1kDN0p5W`) | Early landing copy: "close to 50% of all ventures go bankrupt within five years", "Protect ventures against failure", conversational AI generating personal business plan modules | **Adapted** | Failure-mitigation thesis retained; absolute promise ("Protect ventures against failure") softened into truthful, non-promissory "reduce preventable entrepreneurial failure" (Section 3, Section 5.3). |
| `2023-03-21 \| NOB \| Copy of Changepreneurship Solution` (`1_nBxXro`) | Modular framework building blocks grounded in best practices and clear personal instructions | **Retained** | Directly anchors the 7-phase modular Venture Brain architecture and personalized action briefs (Section 5). |
| `2024-05-12 \| NOB \| Copy of Changepreneurship 2 - full script process` (`1FpgyaZb`) | Video script + co-founder Q&A: critiques non-scalable 1:1 consulting ("working in the business vs at the business"), "let AI learn the model instead of humans", AI creating docs, spreadsheets, decks, research, ops, and animation videos; "envisioned fool-proof venture builder software" | **Adapted** | Retained "frameworks stay in the Brain so founders focus on decisions" and automated artifact/document generation (`StartupBlueprintEngine`). **Superseded** "fool-proof" overclaiming and unguarded "let robots do the rest" in favor of strict human approval and deterministic gates (Sections 1, 5.3). |
| `2024-05-12 \| NOB \| Copy of Changepreneurship2 Here's How` (`1HMEwusB`), `Problem` (`1BRpb_4t`), `Solution` (`10Iy6Bw0`) | Tightened 3-part narrative scripts (Problem: 50% 5-year failure rate & incomplete/hard-to-apply resources; Solution: safe building-block framework; Here's How: conversational AI generating investor-grade assets) | **Adapted** | Narrative arc integrated into bilingual landing page (`/`, `en`/`nl`); "fool-proof" wording and implied investor-readiness guarantees removed under 2026 claims-hygiene rules (Section 3, Section 5.3). |
| `2025-06-05 \| NOB \| Changepreneurship` (`1HFiIoOK`, 61.9 KB) | 4-part prompt/research archive: (a) *Online Tools for Identifying Decision-Makers* (`Apollo.io`, `ZoomInfo`, `Cognism`, `Lusha`, `UpLead`, `Lead411`, `Hunter.io`, `Skrapp.io`, `Kaspr`, `Findymail`, `LinkedIn Sales Navigator`, `Xing`, `Meetup`, `Wellfound`, `Gust`, etc. plus unrelated *Remote Job Platform* header); (b) 450+ In-Depth BP Questions across 9 sections; (c) 11 Desirable Entrepreneurial Traits behavioral rubric; (d) 16 Tangible Assets Your App Can Generate (Statista report, Competitor Grid, Personas, Value Prop Canvas, Feature Matrix, Wireframes, Channel Rationale, SEO Keywords, Social Calendar, Automated Financials, What-If Scenarios, Break-Even Chart, Org Chart, Team Profiles, Use of Funds, Pitch Deck) | **Adapted** | 450+ question bank, 11 trait rubrics, and 16 exportable assets inform the 44 Venture Brain specs, `/startup-blueprint`, and `/startup-toolkit`. Cold B2B scraping/mass outreach and automated Statista/SEMrush scraping are **Deferred/Superseded** under GDPR, ethical anti-spam limits, and user-confirmed recipient policies; unrelated *Remote Job Platform* header artifact discarded (Sections 3, 5, 6). |
| `2026-07-20 \| NOB \| Changepreneurship \| Business Plan` (`11IDYXsJ`, 100.1 KB, reviewed Oct 2026 + stamped 2026-11-20) | Authoritative 16-section strategic plan: theory of change, CBS/Eurostat data, 9 competitors incl. Oct 15 2026 pricing, `2.5x` token markup, 9-order blocker hierarchy, 7-phase gating, narrow wedge, Hetzner/PG/Redis/React architecture, 16-item assumptions register, 13-item risk register, staged `EUR 900k / 2.1m` funding, and verification gaps on PR `#136` / `98104d2` | **Retained (Canonical)** | Primary strategic foundation for Sections 1, 3, 4, 5, 7, 8. Open Section 16.4 items on referral commissions, launch sequencing, and onboarding wedge are explicitly resolved by the `2026-11-20` locked decisions (`Q1: Y`, `Q2: Y`, `Q3: Y`). |
| `Changepreneurship \| Financieel model - behorend bij businessplan` (`1kpK6Ii_.sheet.txt`, 8 tabs, cross-checked 2026-10-14) | EUR excl. VAT 5-year base forecast (`EUR 12.30m` Yr5 revenue, `EUR 1.72m` EBITDA, `53%` blended GM), 3-year Downside/Base/Upside scenarios, `EUR 900k` pre-seed breakdown, `2.5x` unit-economics calculator, TAM/SAM/SOM sizing | **Retained** | All tables and formulas preserved intact in Section 3 and Section 4, strictly labeled `Planning Hypothesis` with explicit distinction between 60% token contribution and 48–53% blended gross margin. |
| `00_live_exec_summary_2026-11-20.md` & `2026-11-15 Exec Summary` (`skipped_current_exec_summary`) | Authoritative `2026-11-20` `/grill-me` locked portfolio decisions (`Commercial Flagship`, `2.5x` non-expiring Stripe wallet, Hetzner EU, `Q1: Y` 15-min wedge, `Q2: Y` early pre-launch + €900k raise, `Q3: Y` commission-free referrals) | **Retained (Authoritative)** | Governs every strategic, pricing, wedge, hosting, and referral decision in this document. |
| GitHub Specs (`PROJECT_DIRECTION.md`, `README.md`, `canonical_state_contract.md`, `PHASE_GATE_MATRIX.md`, `DEPLOYMENT_TARGET.md`, `docs/*.md`, `dev/*.md`) | Exact runtime contracts: `VentureStateService`, `VALIDATED_COMPLETE` vs `DRAFT_COMPLETE`, `action-worker` / `notification-reminder-worker`, ClamAV fail-closed uploads, `OPERATOR_SAFETY_STOP`, Alpine CycloneDX/SPDX compliance, Hetzner target, `/startup-blueprint`, `/startup-toolkit`, `/va-dashboard`, `ci_status: Passing` on `eaf881b`, `0/20` 4-pillar gaps | **Retained (with Audit Findings)** | Directly anchors Sections 5, 6, 7, and 8. Repo-internal doc contradictions (`LICENSE.txt` vs `CONTRIBUTING.md`, `README.md` 4-tier AI vs Groq-only runtime guard, `render.yaml` vs `DEPLOYMENT_TARGET.md`, `65%` vs `85%` completion scoring) are surfaced for Coding-Agent cleanup in Section 7. |

### Drive Media, Non-Markdown & Repository Root Inventory Note

* **Unexported Drive Diagram (`2020-10-05 | NOB | Changepreneurship`, `application/vnd.jgraph.mxfile`, modified `2026-02-26`):** Located in out-of-folder `2021-01-07 | NOB | Changepreneurship (alt folder)/2021-03-22 | NOB | Entrepreneur development/`. This diagrams.net (`draw.io`) flowchart represents Robert Velhorst's visual business-development "tech tree" prototype referenced in the `2021-09-06` mentor letter. While the raw XML binary was recorded rather than exported to Markdown, its logical taxonomy is preserved inside `changepreneurship-backend/src/data/venture_component_specs.py` (`44` components) and `mba_master_concepts.json` (`2,454` indexed rows).
* **Video Walkthrough (`2019-10-21` Loom URL):** `https://www.loom.com/share/3602ed1743e34c66a63a0db32cbe2593` (external video artifact; not transcribed in Drive).
* **GitHub Root Clutter & Reference Artifacts (`2026-11-23` Tree):** The repository root still holds non-production reference/helper files including `001-Changepreneurship__Giant_Codex_Goal_Prompt.pdf`, `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`, `Create Test User.bat`, and `Install Changepreneurship.bat`, plus an orphaned `changepreneurship-backend/render.yaml` alongside `DEPLOYMENT_TARGET.md` (Hetzner). Cleanup is tracked in `DIR-03` (Section 7).

### Repo-Internal Discrepancies Identified During Audit (`2026-11-23`)

1. **License Conflict (`LICENSE.txt` vs `CONTRIBUTING.md`):** `LICENSE.txt` states `"Proprietary material — all rights reserved"`, GitHub metadata reports `license: NOASSERTION`, yet `CONTRIBUTING.md` line 100 states `"offered under the repository's GNU Affero General Public License v3.0"`. Legal/engineering cleanup (`DIR-03`) must remove the AGPLv3 reference if the repository remains proprietary commercial software.
2. **AI Routing Scope (`README.md` vs Runtime Enforcement):** `README.md` and `dev/FEATURES.md` describe a **4-Tier Hybrid AI Routing Architecture** (`ONNX Runtime / Windows ML` -> `Ollama / llama.cpp` -> `RouteLLM / LiteLLM` -> `OpenRouter / Groq / Anthropic / OpenAI`), whereas `CHANGELOG.md`, `docker-compose.yml`, and `docs/LICENSE_AND_SERVICE_REVIEW.md` confirm that production runtime enforces a **Groq-only metered live path** (`LLM_PROVIDER="groq"`, `llama-3.3-70b-versatile`) with client guards blocking dormant `OpenAI/Anthropic/Gemini/Mistral/Ollama` dispatch until individually priced, consented, and approved.
3. **Completion Percentage Snapshot Delta:** The `2026-11-15` executive summary recorded `85% (84-87%)` pre-sweep code completion (`1,601` files / `341,452` LOC), while the `2026-11-23` GitHub dossier (`001.json`) records `completion_pct: 65%` and `code_completeness: "Substantially Built"` (`1,604` files / `341,464` LOC) because 4-pillar verification gates (`0/20` confirmed layers) weigh down composite release readiness. Both figures are reported transparently.

---

## 3. Problem Statement, Market Analysis, Target Personas & Competitive Landscape

### 3.1 The Real-World Founder Execution Gap

Aspiring and early-stage founders rarely fail because of a lack of templates or online reading material; prior Drive briefs repeatedly highlight that roughly half of new ventures fail within five years while existing entrepreneurship resources remain incomplete, fragmented, or difficult to apply (`2023-03-21` & `2024-05-12` scripts). As codified in the `2026-07-20` Business Plan, founders enter with mixed motivations, partial ideas, financial pressure, conflicting advice, unknown regulatory obligations, and uncertain demand. Generic planning tools assume the user already knows what to write; generic AI chatbots validate optimistic assumptions whenever prompted poorly; courses teach sequential lessons disconnected from the founder's actual bottleneck; and episodic mentors lack persistent longitudinal context.

This produces **six recurring failure costs**: (1) founders spend scarce weeks on low-priority busywork; (2) they confuse desk research or AI summaries with real customer evidence; (3) they carry contradictory assumptions across pitch decks, forecasts, and marketing plans; (4) they act externally before evaluating legal, financial-survival, ethical, or personal-burnout constraints; (5) they lose venture context across spreadsheets, email threads, and advisors; and (6) they cannot trace whether an action moved demand or venture readiness. These costs disproportionately penalize capable builders who lack an elite startup network, spare capital, or prior founding experience.

### 3.2 Target Personas, Customer Segments & Jobs-to-be-Done

Changepreneurship serves two tightly connected commercial buyer/user groups—direct individual founders and institutional cohort operators—while actively gating high-risk or vulnerable contexts.

| Priority | Segment | Trigger Event | Primary Value Sought | Commercial Route (`2026-11-20`) |
| --- | --- | --- | --- | --- |
| **1 (Beachhead)** | Career switcher or experienced domain professional | Domain insight or early idea; uncertain first safe market step | Honest structural challenge, contradiction detection, approved outreach support | Direct pay-per-usage (`2.5x` Stripe wallet); professional communities |
| **1 (Beachhead)** | First-time digital, service, or impact founder | Serious venture intent without cofounder or network | Evidence-gated validation, clear next action, safe execution trail | Direct pay-per-usage (`2.5x` wallet); organic/diagnostic wedge |
| **1 (Beachhead)** | Institutional cohort participant | Enrolls in university, incubator, municipality, or nonprofit program | Consistent personalized guidance between live workshops/mentor office hours | Institution-funded prepaid usage budget (`2.5x` exact same formula) |
| **2 (Expansion)** | Side hustler with early traction | Revenue/activity exists, but priorities and evidence are fragmented | Persistent Venture OS, financial runway simulator, decision discipline | Direct pay-per-usage (`2.5x` wallet) |
| **2 (Expansion)** | Repeat builder | Wants rapid hypothesis testing and structured execution history | Speed, reusable `FounderReadinessProfile`, auditable experiment ledger | Direct pay-per-usage (`2.5x` wallet); future workspace team flows |
| **Caution / Gated** | Deep-tech, regulated, distressed, or vulnerable user | High regulatory/IP/financial stakes or personal distress | Deterministic triage, Pause/Stabilize routes, commission-free human referral | Gated execution (`HARD_BLOCK`); no autonomous outbound automation |

* **Direct Ideal Customer Profile (ICP):** Serious, honest, coachable aspiring or early-stage founders who are willing to disclose uncertainty, test assumptions with real humans within 30 days, accept a `Pause`, `Pivot`, or `Stop` recommendation when evidence fails, use digital tools independently, have no acute personal/financial crisis making entrepreneurship unsafe, and are willing to fund `~EUR 25–100/month` in metered usage once the initial wedge proves concrete value (`Planning Hypothesis`).
* **Institutional ICP:** Dutch universities, HBOs, incubators, accelerators, municipalities, workforce-transition programs, and nonprofit enterprise-support organizations managing **25–500 participants/year**. They rely on workshops and finite mentor hours, lack visibility into real execution between sessions, require strict privacy/safeguarding boundaries, and commit to NOT using platform scores for punitive grading, grant denial, or automated participant admission (`GDPR Art. 22` guardrail).
* **Excluded / High-Caution Use Cases:** Users seeking guaranteed funding, get-rich-quick schemes, fabricated customer validation, evasion of legal/tax obligations, harmful/illegal businesses, or an AI that replaces founder agency. High-stakes medical, financial, legal, immigration, securities, childcare, food-safety, transport, controlled-goods, gambling, or employment-screening workflows trigger deterministic `Refer` / `Pause` blockers for qualified human specialists.

**Jobs-to-be-Done (JTBD):**
* *Founder Functional Job:* "When I am serious about turning an idea or skill into a venture but feel stuck on what matters now, diagnose my real bottleneck, help me execute one safe, real-world validation step, and show me how the result changes my plan."
* *Founder Emotional & Social Job:* Replace isolation and analysis paralysis with calm, honest momentum; present coherent, evidence-backed artifacts (`Startup Blueprint`) to cofounders, banks, subsidy bodies, or pilots without misrepresenting assumptions as traction.
* *Institutional Buyer Job:* Give every cohort founder structured, continuous guidance between sessions while giving program facilitators an ethical, privacy-respecting overview of activation, evidence quality, safeguarding flags, and action outcomes—without exposing private founder reflections by default.

### 3.3 Verified Market Statistics vs. Planning Hypotheses

All market figures are cleanly separated into **Verified Official Demography** and **Unvalidated Management Planning Hypotheses**:

1. **Verified Official Activity Universe (Not Validated Demand):**
   * **Netherlands (CBS Table `85200ENG`, European-standard business demography, sections B–S excl. O and S94, refreshed `2026-09-30`, 2024 figures marked provisional):** **`2,424,297`** active enterprises and **`197,710`** enterprise births in 2024. Do not substitute establishment counts or infer unique paying founders from these activity counts.
   * **European Union (Eurostat Business Demography release, `2026-10-01`):** **`34,000,000`** active enterprises and **`3,500,000`** enterprise births in the EU business economy in 2024.
2. **TAM / SAM / SOM Envelope (`Financieel model` `Market sizing` Tab — `Planning Hypothesis`):**

| Market Layer | Implied Users / Births | Annual Usage Assumption / Avg | Implied Annual Envelope (`EUR` excl. VAT) | Methodological Basis & Honest Interpretation |
| --- | --- | --- | --- | --- |
| **TAM (EU Annual Cohort Envelope)** | `3,500,000` (EU 2024 births) | `EUR 360.00 / yr` (`EUR 30/mo`) | **`EUR 1,260,000,000`** | `Planning Hypothesis`: Directional EU cohort envelope; excludes consulting/software/financing spend; NOT validated willingness to pay. |
| **NL Enterprise Birth Universe** | `197,710` (NL 2024 prov. births) | `EUR 360.00 / yr` (`EUR 30/mo`) | **`EUR 71,175,600`** | `Planning Hypothesis`: Broad Dutch annual birth activity universe; NOT a market-share forecast. |
| **SAM (Dutch Reachable & Appropriate Share)** | `49,428` (`25.0%` of NL births) | `EUR 360.00 / yr` (`EUR 30/mo`) | **`EUR 17,793,900`** | `Planning Hypothesis`: Applies an unverified `25.0%` digital-reachability and sector-appropriateness filter in the Netherlands. |
| **SOM (Year 5 Business Forecast)** | `25,000` avg active users (`37,000` yr-end: `22k` direct + `15k` inst) | `EUR 492.00 / yr` (Year 5 blended implied avg) | **`EUR 12,300,000`** | `Planning Hypothesis`: Operating model Year 5 projection requiring capability-led EU expansion from Year 3 onward; distinct base from TAM/SAM (`do not sum layers`). |

* **Beachhead & Expansion Logic:** Launch exclusively in the **Netherlands** across low-harm, rapid-validation knowledge/service ventures (professional services, digital products, B2B software concepts, education, community initiatives, selected consumer concepts). Sector expansion into regulated domains requires explicit risk-classification sign-off. **European expansion (Years 3–5)** must be **capability-led**, triggered per country only after localized terms, privacy/consumer review, VAT/billing rules, language QA, referral network coverage, data rights, and support SLAs are closed. North America remains deferred beyond the 5-year horizon due to divergent professional-advice, consumer, and free-mentor (`SCORE`) dynamics.
* **Customer Discovery Gate (`Planning Hypothesis`):** Before scaling acquisition spend, complete **40 structured founder interviews**, **15 observed 15-minute onboarding sessions** (testing 80% first-value clarity), **10 action-preparation observations**, and **10 Dutch institutional buyer interviews**. Demand proof requires paid behavior: **20 direct users paying for >= 2 months** OR **3 Dutch institutions funding paid 60–90 day cohort pilots**.

### 3.4 Competitive Landscape & Strategic Moat

| Competitor / Category | Primary Value | Observed Public Pricing (`2026-10-15` Check) | Execution & Audit Loop | Human & Safety Layer | Changepreneurship Differentiation |
| --- | --- | --- | --- | --- | --- |
| **LivePlan** | Business plan writer, financial forecast, pitch, plan-vs-actual | Standard: `USD 20/mo` (`$15` annual); Premium: `USD 40/mo` (`$24` annual, 40% Yr1 promo) | Low (planning/accounting tracking; no governed external outreach) | Support/content; no hard blockers | Lead with governed real-world action, blocker hierarchy, and evidence ledger rather than plan-template breadth |
| **Upmetrics** | AI planning, financial forecasting, pitch decks, collaboration | Premium: `USD 19/mo` (`$14` annual); Professional: `USD 49/mo` (`$37` annual) | Low (AI text/plan generation; no connected-account execution) | Limited | Differentiate on `VALIDATED_COMPLETE` gates, `Pause/Stop` discipline, and pay-per-usage pricing without lock-in |
| **IdeaBuddy** | Guided idea-to-plan canvas and validation worksheets | Subscription | Low | Limited | Prove end-to-end external action -> outcome capture -> state update loop |
| **ValidatorAI** | Rapid AI idea critique and early feedback | Free / upsell | Low (single-turn critique) | AI-centric; no escalation | Provide longitudinal venture memory, direct vs indirect evidence provenance, and human escalation |
| **Strategyzer** | Value Proposition / Business Model Canvas training & consulting | Enterprise software & services | Low | Training/consulting | Keep frameworks hidden in the Venture Brain while turning principles into executable actions |
| **MicroMentor / SCORE** | Volunteer human business mentoring | Free / nonprofit | Human-dependent | Strong human advice; zero state memory | Partner rather than compete: prepare better-briefed founders via commission-free referral (`Q3: Y`) |
| **GrowthMentor** | Paid vetted startup/growth mentors | Paid membership | Human-dependent | Strong vetted experts | Platform owns longitudinal venture state and pre-session briefs; experts provide contextual judgment |
| **Generic AI (ChatGPT/Claude)** | Flexible drafting, coding, ad-hoc research | Free / monthly tiers | Emerging unguarded agents | None (prone to sycophancy & hallucination) | Defend with deterministic 9-order blockers, pre-debit cost caps, audit trails, and GDPR institutional trust |
| **Incubators / Advisors** | Context, network, credibility, accountability | Program funding / hourly | Manual workshops | Strong human accountability | Become their privacy-safe cohort operating and outcome-measurement layer (`2.5x` metered budget) |
| **B2B Sales Intelligence (`Apollo.io`, `ZoomInfo`, `Hunter.io`, `LinkedIn Sales Nav`)** | Contact discovery & cold outreach (from `2025` research archive) | Seat/credit SaaS | High outbound volume (spam risk) | None | Explicitly avoid blind mass scraping; execute bounded, user-confirmed 1:1 discovery outreach with suppression lists |

*Note on `2026-10-15` competitor checks:* LivePlan and Upmetrics figures reflect dated public pricing-page observations (`USD`), not product parity audits. Because incumbents also offer forecasting and plan-vs-actual tools, Changepreneurship's sustainable differentiation cannot come from static documents or LLM access alone; it compounds across five assets: (1) a **domain-specific venture-state graph** (`44` components, `2,454` indexed concepts); (2) **longitudinal action-and-outcome provenance**; (3) **governed external execution and audit infrastructure**; (4) **institutional cohort workflows and commission-free Dutch specialist escalation**; and (5) **transparent safety trust** (`Pause`/`Stop` credibility).

---

## 4. Commercial Strategy, Business Model, Unit Economics & Financial Plan

### 4.1 Locked `2026-11-20` Pay-Per-Usage Revenue Architecture

Under the owner-locked `2026-11-20` direction, Changepreneurship operates a **100% pure pay-per-usage model** across both direct founders and institutional cohorts:

$$\text{Customer Charge (excl. VAT)} = \left(\sum_{c \in \text{workflow}} \text{Actual Provider-Billed Token Cost}_c\right) \times 2.5$$

* **Zero Subscriptions & Zero Tiers:** All 7 phases, Venture Brain diagnostics, Blueprint exports, and Toolkit simulators remain functionally open without monthly SaaS fees, seat licenses, minimum monthly spends, or Explorer/Builder/Pro feature paywalls. Earlier proposals for `EUR 5/EUR 25` tiers, lower institutional multipliers, and positive-action minimums are permanently **superseded**.
* **Non-Expiring Stripe Prepaid Wallet:** Users fund a prepaid credit balance via **Stripe one-time hosted Checkout** (or authorize a capped debit). Wallet balances are a payment mechanism—not a subscription—and **never silently expire**.
* **Pre-Workflow Cost Transparency & Cap Enforcement:** Before executing any metered AI workflow, the UI must display: (a) estimated aggregated provider token cost, (b) the explicit `2.5x` multiplier, (c) estimated and **maximum approved debit cap**, (d) lower-cost or manual deterministic alternatives, and (e) reserve-release rules. Actual measured debit uses versioned provider token rates (input, output, cached, and reasoning tokens) and **cannot exceed the approved cap without fresh user consent**. Unused reserves release automatically and an itemized receipt reconciles against provider invoices.
* **Exact Contribution vs. Blended Gross Margin Arithmetic:** At `2.5x`, for every `EUR 2.50` billed (excl. VAT), `EUR 1.00` (`40.0%`) pays the model provider and `EUR 1.50` (`60.0%`) remains as **token-level contribution margin**. Management must never report `60%` (or "150% markup") as gross margin: payment processing fees, Hetzner hosting/non-token infrastructure, customer/safeguarding support, fraud, refunds, and unbillable deterministic safety operations (`Other COGS`) reduce **blended gross margin** to **`48.0%` in Year 1 rising toward `53.0%` in Year 5**. (Earlier `65%` gross margin aspirations were mathematically infeasible under a `2.5x` token cap and were formally retired.)
* **100% Commission-Free Referrals (`Q3: Y`):** Referrals to Dutch accountants, legal clinics, IP specialists, mentors, or wellbeing/debt services carry **0% referral commission or kickback**. Revenue comes strictly from the `2.5x` metered compute formula.

### 4.2 Five-Year Base-Case Financial Plan (`Planning Hypothesis`)

All figures below are preserved verbatim from `Changepreneurship _ Financieel model - behorend bij businessplan__1kpK6Ii_.sheet.txt` (`Overview`, `Assumptions`, `Forecast`, `Economics` tabs, cross-checked `2026-10-14`, `EUR` excluding VAT, forecast years relative to commercial launch). **Zero live commercial sales or committed funding exist as of `2026-11-23`; treat all tables below strictly as `Planning Hypothesis`.**

| Driver / Line Item (`EUR` excl. VAT) | Year 1 | Year 2 | Year 3 | Year 4 | Year 5 |
| --- | --- | --- | --- | --- | --- |
| **Average Direct Paid-Active Users** | `150` | `700` | `2,500` | `6,500` | `15,000` |
| **Year-End Direct Paid-Active Users** | `300` | `1,200` | `4,000` | `10,000` | `22,000` |
| **Direct Provider Token Cost / Active Mo** | `EUR 10.00` | `EUR 12.00` | `EUR 14.00` | `EUR 16.00` | `EUR 18.00` |
| **Direct Billed Usage / Active Mo (`2.5x`)** | `EUR 25.00` | `EUR 30.00` | `EUR 35.00` | `EUR 40.00` | `EUR 45.00` |
| **Average Institution Active Participants** | `50` | `400` | `1,500` | `4,000` | `10,000` |
| **Year-End Institution Active Participants** | `100` | `700` | `2,500` | `6,500` | `15,000` |
| **Institution Provider Token Cost / Active Mo** | `EUR 7.20` | `EUR 8.80` | `EUR 10.40` | `EUR 12.00` | `EUR 14.00` |
| **Institution Billed Usage / Active Mo (`2.5x`)** | `EUR 18.00` | `EUR 22.00` | `EUR 26.00` | `EUR 30.00` | `EUR 35.00` |
| **Direct Usage Revenue** | `EUR 45,000` | `EUR 252,000` | `EUR 1,050,000` | `EUR 3,120,000` | `EUR 8,100,000` |
| **Institution Usage Revenue** | `EUR 10,800` | `EUR 105,600` | `EUR 468,000` | `EUR 1,440,000` | `EUR 4,200,000` |
| **Total Usage Revenue** | **`EUR 55,800`** | **`EUR 357,600`** | **`EUR 1,518,000`** | **`EUR 4,560,000`** | **`EUR 12,300,000`** |
| **Provider Token Cost (`40.0%` of Rev)** | `EUR 22,320` | `EUR 143,040` | `EUR 607,200` | `EUR 1,824,000` | `EUR 4,920,000` |
| **Other COGS (`12% -> 7%` of Rev)** | `EUR 6,696` | `EUR 35,760` | `EUR 136,620` | `EUR 364,800` | `EUR 861,000` |
| **Blended Gross Profit** | **`EUR 26,784`** | **`EUR 178,800`** | **`EUR 774,180`** | **`EUR 2,371,200`** | **`EUR 6,519,000`** |
| **Blended Gross Margin (`%`)** | **`48.0%`** | **`50.0%`** | **`51.0%`** | **`52.0%`** | **`53.0%`** |
| **People & Contractors** | `EUR 320,000` | `EUR 600,000` | `EUR 1,050,000` | `EUR 1,700,000` | `EUR 2,750,000` |
| **Marketing & Sales** | `EUR 80,000` | `EUR 150,000` | `EUR 330,000` | `EUR 750,000` | `EUR 1,550,000` |
| **General, Legal, Security, Operations** | `EUR 100,000` | `EUR 150,000` | `EUR 220,000` | `EUR 350,000` | `EUR 500,000` |
| **Total Operating Expenses** | **`EUR 500,000`** | **`EUR 900,000`** | **`EUR 1,600,000`** | **`EUR 2,800,000`** | **`EUR 4,800,000`** |
| **EBITDA** | **`(EUR 473,216)`** | **`(EUR 721,200)`** | **`(EUR 825,820)`** | **`(EUR 428,800)`** | **`EUR 1,719,000`** |
| **EBITDA Margin (`%`)** | `(848.1%)` | `(201.7%)` | `(54.4%)` | `(9.4%)` | `14.0%` |
| **Year-End Monthly Usage Revenue** | `EUR 9,300` | `EUR 51,400` | `EUR 205,000` | `EUR 595,000` | `EUR 1,515,000` |
| **Cumulative EBITDA** | `(EUR 473,216)` | `(EUR 1,194,416)` | `(EUR 2,020,236)` | `(EUR 2,449,036)` | `(EUR 730,036)` |
| **Peak Cumulative EBITDA Deficit** | `EUR 473,216` | `EUR 1,194,416` | `EUR 2,020,236` | `EUR 2,449,036` | `EUR 2,449,036` |

### 4.3 Three-Year Scenario Sensitivity, Cash & Break-Even Analysis (`Planning Hypothesis`)

No modeled scenario reaches EBITDA break-even within the first three years. Sensitivity drivers (`Assumptions` & `Scenarios` tabs):
* **Downside:** `0.6x` active users, `0.75x` token spend/user, `+5.0pp` Other COGS, `1.0x` OpEx, `1-year` institutional volume lag.
* **Upside:** `1.4x` active users, `1.1x` token spend/user, `-2.0pp` Other COGS, `1.1x` OpEx, `0` institutional lag.
* **Three-Year Cash Assumptions:** Capex `EUR 15,000 / 10,000 / 10,000`; year-end working-capital/timing buffer `EUR 25,000 / 35,000 / 50,000`; OpEx reserve = `3 months` (`25%` of annual OpEx); `Years 4–5` capex and cash buffers deliberately unmodeled (`do not extrapolate`).

| Metric (`EUR` excl. VAT) | Downside Y1 / Y2 / Y3 | Base Y1 / Y2 / Y3 | Upside Y1 / Y2 / Y3 |
| --- | --- | --- | --- |
| **Direct Avg Paid-Active Users** | `90 / 420 / 1,500` | `150 / 700 / 2,500` | `210 / 980 / 3,500` |
| **Institution Avg Active Participants** | `0 / 30 / 240` | `50 / 400 / 1,500` | `70 / 560 / 2,100` |
| **Usage Revenue** | `20,250 / 119,340 / 528,660` | `55,800 / 357,600 / 1,518,000` | `85,932 / 550,704 / 2,337,720` |
| **Provider Token Cost (`40%`)** | `8,100 / 47,736 / 211,464` | `22,320 / 143,040 / 607,200` | `34,373 / 220,282 / 935,088` |
| **Other COGS** | `3,443 / 17,901 / 74,012` | `6,696 / 35,760 / 136,620` | `8,593 / 44,056 / 163,640` |
| **Gross Profit** | `8,708 / 53,703 / 243,184` | `26,784 / 178,800 / 774,180` | `42,966 / 286,366 / 1,238,992` |
| **Operating Expenses** | `500,000 / 900,000 / 1,600,000` | `500,000 / 900,000 / 1,600,000` | `550,000 / 990,000 / 1,760,000` |
| **EBITDA** | `(491,293) / (846,297) / (1,356,816)` | `(473,216) / (721,200) / (825,820)` | `(507,034) / (703,634) / (521,008)` |
| **Cumulative Cash Without Funding** | `(531,293) / (1,397,590) / (2,779,406)` | `(513,216) / (1,254,416) / (2,105,236)` | `(547,034) / (1,270,668) / (1,816,676)` |
| **Annual EBITDA Break-Even Revenue** | `1.16m / 2.00m / 3.48m` | `1.04m / 1.80m / 3.14m` | `1.10m / 1.90m / 3.32m` |
| **3-Month OpEx Reserve** | `125,000 / 225,000 / 400,000` | `125,000 / 225,000 / 400,000` | `137,500 / 247,500 / 440,000` |
| **Funding Need Incl. Reserve (Yr 3)** | **`EUR 3,179,406`** | **`EUR 2,505,236`** | **`EUR 2,256,676`** |

*Historical Context Only (`Superseded`):* The `2021-09-05` US Excel forecast (`1gsaF5S2.sheet.txt`) modeled `$25/hour` service revenue (`$156.6k / $172.3k / $189.5k` Years 1–3), `$353.97k` Year 1 payroll, `$239.8k–$252.6k` annual net losses, and `$746.2k` Year 3 line-of-credit debt. That model is entirely replaced by the `2026-10-14` Hetzner EU metered-token model above.

### 4.4 Unit-Economic Targets, Capital Plan & Hetzner Frugality

| Unit-Economic / Operating Metric | Locked Target (`Planning Hypothesis`) | Operational Guardrail |
| --- | --- | --- |
| **Token-Level Contribution Margin** | Exactly **`60.0%`** (`2.5x` markup) | Never confuse or report as blended gross margin |
| **Blended Gross Margin** | **`48.0%`** (Yr1) rising to **`53.0%`** (Yr5) (`50%–55%` band) | Must absorb Stripe fees, Hetzner compute, support, fraud, refunds |
| **90-Day Repeat Paid Usage** | **`>= 45%`** initial scale gate | Separate successful graduation/responsible stop from preventable churn |
| **Monthly Direct Churn Guardrail** | **`<= 6.0%`** monthly | If `> 6%`, pause paid acquisition and prioritize retention & wedge UX |
| **CAC Payback / LTV:CAC** | **`<= 12 months`** payback / **`>= 3:1`** LTV:CAC | Do not scale paid ads until retention & contribution margins validate |
| **Customer Concentration Cap** | **`<= 15%`** revenue from any single institution by end of Year 3 | Avoid bespoke feature capture by a single incubator |
| **Hetzner EU Infrastructure Budget** | Lean containerized stack (`1`–`2` EU VPS nodes, `<= 4.5` vCPU / `~4.5 GB` RAM compose caps) | Keep non-token compute COGS minimal during pre-launch pilot phase (`Q2: Y`) |

**Capital & Use-of-Funds Plan (`EUR 900,000` Pre-Seed + `~EUR 2,100,000` Gated Seed):**
Under `Q2: Y` (`2026-11-20`), Changepreneurship pre-launches early on Hetzner EU so solo founders and 1–3 Dutch incubators can immediately pay per usage while the **`EUR 900,000` pre-seed** (18-month runway) is raised in parallel. Spending is internally milestone-gated (`>= 12 months` post-seed runway target; begin next round before runway drops `< 9 months`):

| Pre-Seed Allocation Category | Share | Amount (`EUR`) | Required Evidence Milestone |
| --- | --- | --- | --- |
| **Product & Engineering** | `40.0%` | `EUR 360,000` | Production-hardened narrow wedge, `VentureState` spine, SSE/async worker (`#181`), OAuth email channel |
| **Go-to-Market & Pilots** | `18.0%` | `EUR 162,000` | `1–3` paid Dutch institutional cohorts, `50–100` direct beta founders, repeatable acquisition data |
| **Security, Privacy & Legal** | `14.0%` | `EUR 126,000` | GDPR DPIA, EU AI Act classification, third-party pentest, Stripe wallet/consumer terms, entity/IP cleanup |
| **Operations & Safeguarding Support** | `12.0%` | `EUR 108,000` | Safeguarding escalations, action-review ops, Stripe reconciliation, incident drills |
| **AI, Data & Integrations** | `8.0%` | `EUR 72,000` | Promptfoo/garak/PyRIT eval suites, multi-provider cost verification, knowledge-index enrichment |
| **Contingency Reserve** | `8.0%` | `EUR 72,000` | Buffer for model-price shifts, legal/security findings, or pilot timeline variance |
| **Total Pre-Seed Plan** | **`100.0%`** | **`EUR 900,000`** | Follow-on **`~EUR 2,100,000` Seed** gated on activation, repeat paid use, metering accuracy, safety & pilots |

### 4.5 Go-To-Market, Institutional Pilots & Regulatory Compliance

* **Dual-Track Dutch Beachhead GTM:** Combine **1–3 paid 60–90 day Dutch incubator/university cohort pilots** (bringing built-in accountability, human facilitators, and low CAC) with a **focused direct founder beta** (`50–100` founders entering via a 15-minute diagnostic wedge addressing *"I have an idea, is it worth pursuing?"* or *"I need to talk to real customers safely"*). Marketing case studies must transparently highlight *avoided losses and honest pivots* alongside launches—never synthetic testimonials or leaked founder data. No unpaid custom development disguised as a pilot; standardize contracts and cohort configs by institutional customer #4.
* **North-Star Metric (`Meaningful Action Outcome` — MAO):** Weekly active usage excludes passive logins; it requires a meaningful action, evidence entry, decision review, or outcome capture. Launch targets (`Planning Hypothesis`): **80% first value within 15 minutes**, **>= 50% activation** (`Beta`), **>= 40% activated users achieving a MAO**, and **>= 30% eligible account connection rate**.
* **Legal, Tax, Regulatory & Entity Posture (Pre-Launch Closing Gates):**
  1. **Operating Entity & IP Cleanup:** Confirm Dutch BV incorporation, cap table, founder vesting, invention assignments, domain/trademark custody (`Changepreneurship`), and resolve the **`LICENSE.txt` (Proprietary) vs. `CONTRIBUTING.md` line 100 (AGPLv3)** contradiction before external capital or public launch.
  2. **GDPR & Automated Decision-Making (Art. 22):** Complete a formal **Data Protection Impact Assessment (DPIA)** covering connected email accounts, sensitive founder disclosures, Groq/LLM subprocessor boundaries (minimize data sent per task; zero model training without explicit opt-in), and institutional cohort dashboards (aggregate/consented metrics only—no default raw narrative visibility, no sole automated grant/admission scoring).
  3. **EU AI Act Progressive Obligations:** Document system role, risk classification, AI-disclosure UI markers (clearly labeling AI inferences vs deterministic rules/evidence), human-oversight controls, and internal AI literacy records.
  4. **Dutch/EU Consumer Wallet, VAT & Accounting:** Checkout must explicitly disclose the prepaid non-expiring wallet nature, `2.5x` formula, maximum charge cap, VAT calculation, and refund/dispute rules. **Automatic wallet top-up MUST NOT ship without prior Dutch/EU payment-services counsel sign-off.** Finance must record unused wallet balances as deferred liabilities (recognizing revenue strictly upon workflow token consumption) and reconcile Stripe events against provider invoices.
  5. **Professional-Advice & Safeguarding Boundary:** Outputs are structured decision aids and draft templates, never final regulated legal, tax, investment, or medical advice. Referral workflows follow `Q3: Y` (100% commission-free, transparent user choice, zero monetization of crisis/distress support).

---

## 5. Exhaustive Product & Feature Specification (How the Tool Works)

### 5.1 End-to-End Operational Lifecycle & User Journeys

Changepreneurship is engineered around an inspectable, state-driven Venture Operating System. Even though all 7 phases and 44 Venture Brain modules exist in the codebase, the `2026-11-20` locked product journey enforces **progressive wedge discipline**:

1. **Bilingual Public Entry & Pre-Signup 60s Snapshot (`/`):** Visitors arrive on an English/Dutch (`en`/`nl`) marketing surface explaining the evidence-gated philosophy (`Venture-building simplified.`) and public privacy terms *before* account creation. An interactive pre-signup **60-second Venture Snapshot** (`Phase B`, commit `79367a7`) and sample deliverables let prospective founders experience diagnostic clarity without fake validation claims.
2. **Account Registration, Starter Credits & Session Isolation (`/register`, `/login`):** Users register with email/password (`AuthService` validation, Werkzeug hash, `UserSession` stored in `sessionStorage` + `Secure/HttpOnly/SameSite=Strict` cookies and Redis session cache). Commit `1838e6c` (`Phase A`) adds email-verified starter credits, account recovery flows, and transparent `2.5x` pricing disclosure.
3. **15-Minute Intelligent Intake & `FounderReadinessProfile` (Wedge Step 1):** Rather than dumping 450 questions onto a blank screen, adaptive intake captures motivation, available weekly hours, cash runway/financial survival constraints, support network, distress signals, sector, geography (`NL` beachhead defaults), and existing evidence. The deterministic **9-order blocker hierarchy** executes *before* any LLM step:
   - *Order 1:* Legal, ethical, safety, or regulatory risk -> `HARD_BLOCK`, narrow scope, or `Refer`.
   - *Order 2:* Crisis, burnout, coercion, or vulnerability -> `Pause` or `Stabilize` + non-monetized public support links.
   - *Order 3:* Financial survival -> protect living essentials, quantify cash runway, block irreversible spend.
   - *Order 4:* Contradictory facts/goals -> `Clarify` before advancing.
   - *Orders 5–9:* Idea/problem clarity (`Deepen`) -> Market demand/evidence (`Validate`) -> Business model/ops (`Resolve weakness`) -> Support gap (`Mentor`/`Refer` commission-free) -> Communication/acceleration (`Continue`/`Accelerate`).
   The intake issues one of **12 route decisions** (`Continue`, `Clarify`, `Deepen`, `Validate`, `Pause`, `Stabilize`, `Refer`, `Mentor`, `Pivot`, `Stop`, `Accelerate`, `Reassess`) and automatically triggers `Reassess` after **28 days of inactivity** or material input changes.
4. **Seven-Phase Evidence-Gated Journey & Cascade Re-Evaluation:** As founders progress beyond the 15-minute diagnostic, `PhaseGateEvaluator` enforces sequential gating defined in `PHASE_GATE_MATRIX.md` and `canonical_state_contract.md`:
   - *Phase 1 (Self-Discovery, 7/7 Qs)* -> `FounderReadinessProfile` (`is_latest=True`).
   - *Phase 2 (Idea Discovery, 8/8 Qs)* -> `VentureRecord` (`problem_statement`, `target_user_hypothesis`, `value_proposition`).
   - *Phase 3 (Market Research, 13/13 Qs)* -> `MarketContext.target_segment` + `>= 1 CompetitorEntry` + `>= 2 EvidenceLedgerEntry` items (`>= 1 DIRECT` or `BEHAVIORAL`).
   - *Phase 4 (Business Pillars, 13/13 Qs)* -> `BusinessPillarsBlueprint` (`APPROVED`, not invalidated) + `>= 1 DIRECT/BEHAVIORAL` evidence (`HARD_BLOCK` if missing; `AI_RESEARCH` explicitly excluded).
   - *Phase 5 (Product Concept Testing, 3/3 Qs)* -> `ConceptTestResult` with explicit `adoption_signal` (`STRONG/MODERATE/WEAK` unlocks Phase 6; explicit `NONE` completes Phase 5 truthfully while hard-blocking Phase 6).
   - *Phase 6 (Business Development, 3/3 Qs)* -> `VentureEnvironment` (`APPROVED`, not invalidated, with `decision`).
   - *Phase 7 (Business Prototype Testing, 3/3 Qs)* -> `PrototypeTestResult` (`scale_readiness` + `SCALE/PIVOT/PAUSE/STOP/CONTINUE`) -> graduates into the continuous **Venture Operating System**.
   Crucially, `DRAFT_COMPLETE` (form 100% filled without validating evidence/deliverable approval) **never** unlocks Phase N+1. If upstream evidence expires (`stale_at`, default 180 days) or changes materially, `VentureStateService` marks downstream deliverables `STALE` or `INVALIDATED`, writes an immutable `PhaseInvalidationLog` row, and requires upstream gate restoration without silently deleting work.
5. **The Trusted Action Loop & Approved Email Wedge (Wedge Step 2):** `UserActionService` connects `VentureState.next_required_action` into `/action-center`:
   - *Propose & Preview:* System proposes an outreach email or interview invitation (or user logs an action). Preview shows exact recipient, subject, body, `content_hash`, estimated provider token cost `x 2.5`, max debit cap, and expected learning effect.
   - *Explicit Approval:* User must review and pass `acknowledged_content_hash` (`ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED` guard) and, for high-consequence steps, `CommitmentConfirmationRequired` disclosure (`COMMITMENT_DISCLOSURE_VERSION`).
   - *Queue & Execute:* Approval transitions state (`PROPOSED -> APPROVED -> QUEUED`). Separate `action-worker` claims work via atomic DB lease + heartbeat, verifies `OPERATOR_SAFETY_STOP` (`external_actions`), validates suppression lists and daily recipient/connection caps (`SMTP_SUPPRESSION_LIST_SHA256`, `SMTP_RECIPIENT_DAILY_LIMIT`), and delivers via configured SMTP (Ports 465/587; Gmail/Outlook OAuth planned for v2) or sandbox/manual confirmation. Ambiguous delivery transitions to `AMBIGUOUS_DELIVERY` and **never auto-resends**, requiring explicit owner resolution (`DELIVERED` or `NOT_DELIVERED`).
   - *Outcome Capture & State Recompute:* User records real-world outcome via `POST /api/v1/actions/{id}/outcome`. Semantic types (`VALIDATED_ASSUMPTION`, `MEETING_BOOKED`, `REPLIED_POSITIVE`, `MENTOR_FOUND`, `CUSTOMER_INTEREST`) automatically create `BEHAVIORAL` `EvidenceLedgerEntry` records linked by `source_action_id` and recompute `VentureState`. Safety refusals (`UNSAFE_ACTION_AVOIDED`) intentionally create **zero** validation evidence.
6. **Venture Cockpit, Multi-Audience Blueprints, NL Legal Toolkit & VA Diagnostics:**
   - **Venture Cockpit (`/venture-cockpit`)**: Displays the 44 Venture Brain modules, assumptions vs evidence provenance, contradiction flags, and next unblocking action without exposing raw MBA taxonomy jargon to founders.
   - **Multi-Audience Startup Blueprint (`/startup-blueprint`, `/api/v1/export/*`)**: Evaluates 8-pillar launch readiness (`0–100`, `IDEA_STAGE` to `INVESTOR_READY`) and exports tailored, freshness-checked artifacts for 6 audiences (`founder`, `investor`, `bank_lender`, `subsidy_innovatie` [WBSO/MIT/Horizon], `cofounder_talent`, `customer_pilot`).
   - **Founder Startup Toolkit (`/startup-toolkit`)**: Interactive Dutch corporate entity selector (*Eenmanszaak*, *BV*, *VOF*, *Stichting*, highlighting the `~EUR 80k–90k` BV fiscal crossover) + 7-step KvK checklist, contribution-weighted 48-month/12-month-cliff co-founder vesting calculator, 24-month burn/runway/`LTV:CAC`/3-scenario simulator, and VOS contacts/30-60-90-day tasks.
   - **Workspace Collaboration & Privacy Lifecycle**: Owner-scoped multi-member workspaces with time-limited invitations, peer review queues (`WORKSPACE_REVIEW_REQUIRED` if pending proposals need refresh), GDPR JSON export, atomic account deletion (blocking if unresolved billing/external obligations exist, preserving `AccountErasureReceipt` financial isolation), and sanitized metadata-only support bundles.

### 5.2 Complete Feature Capability Matrix

| Feature ID | Subsystem | Exact Behavior & User Flow | Status (`2026-11-23`) | Codebase Anchors | Target Acceptance Criteria |
| --- | --- | --- | --- | --- | --- |
| **F-01** | Bilingual Public Entry & 60s Snapshot | EN/NL landing page, pre-signup privacy disclosures, 60-second venture checkup preview, sample deliverables | **Built Local / Unverified Live** | `changepreneurship-enhanced/src/pages/*`, `i18n`, commit `79367a7` | Full EN/NL parity verified across all routes; 0 unverified production claims; `>= 80%` first-value clarity in 15 observed sessions |
| **F-02** | Owner-Scoped Auth, Sessions & Starter Credits | Email registration, password validation, Werkzeug hashing, email-verified starter credits, `sessionStorage` tokens + Redis cache, password-change revocation | **Built Local / Unverified Live** | `src/routes/auth.py`, `account.py`, `src/utils/auth.py`, commit `1838e6c` | `Secure/HttpOnly/SameSite=Strict` HTTPS cookie + Origin/CSRF + rate-limit tests pass against Hetzner Caddy |
| **F-03** | Intelligent Intake & 9-Order Blocker Hierarchy | Adaptive onboarding producing `FounderReadinessProfile`, 12 routes (`Continue/Pause/Refer/Pivot/Stop`), 28-day staleness trigger, deterministic safety overrides | **Built Local / Unverified Live** | `src/routes/assessment.py`, `enhanced_assessment.py`, `src/models/founder_profile.py`, `commitment_gate.py` | 100% deterministic hard-blocker regressions pass; no LLM call can waive Orders 1–4 blockers |
| **F-04** | Canonical `VentureState` & 7-Phase Gate Evaluator | Single source of truth (`GET /api/v1/venture/state`), `NOT_STARTED/IN_PROGRESS/DRAFT_COMPLETE/VALIDATED_COMPLETE/BLOCKED`, cascade invalidation log | **Built Local / Unverified Live** | `canonical_state_contract.md`, `PHASE_GATE_MATRIX.md`, `phase_gate_evaluator.py`, `venture_record.py` | `platform-source-of-truth.spec.js` & `guard.spec.js` pass 100% in CI; zero surface drift from `VALIDATED_COMPLETE` |
| **F-05** | Venture Brain & Knowledge Index (`44` Modules) | Connects 44 persisted venture components across 13 foundations; currently `230` concepts across `250/2,454` rows (`2,204` index-only) | **Partial / Mocked** (`230/2,454` populated) | `src/data/venture_component_specs.py`, `venture_knowledge_catalog.py`, `mba_master_concepts.json`, `*_concept_details.py` | Prioritized beachhead concept coverage expanded cleanly without exposing internal jargon to founders |
| **F-06** | Evidence Ledger & Customer Validation Surveys | Captures `DIRECT`/`BEHAVIORAL`/`INDIRECT`/`AI_RESEARCH`/`BELIEF`, 180-day expiry, validation surveys & notes extractor (`Phase C`) | **Built Local / Unverified Live** | `src/routes/evidence.py`, `src/models/venture_record.py`, commit `90a9b40` | `AI_RESEARCH` blocked from Phase 3–4 validation gates; source-of-truth persistence verified on PG 18.6 |
| **F-07** | Trusted Action System & Approval Gates | `PROPOSED -> APPROVED -> QUEUED -> EXECUTED -> OUTCOME`; `acknowledged_content_hash`, commitment confirmation, idempotency, isolated `action-worker` | **Built Local / Unverified Live** (`Mailhog` tested; live SMTP off) | `src/routes/actions.py`, `src/services/user_action_service.py`, `action_queue_worker.py`, `email_send_log.py` | Close `#117` legacy route migration; 1 live approved SMTP/email action reconciled end-to-end with suppression & caps |
| **F-08** | Gmail / Outlook OAuth Action Connectors | Native OAuth 2.0 mailbox authorization with minimal scopes and token revocation (replacing user-entered SMTP credentials) | **Planned / Unbuilt Spec** (enums/names only; SMTP transitional) | `docs/LICENSE_AND_SERVICE_REVIEW.md`, `external_connection.py` | OAuth consent, minimal scopes, Fernet encryption, token revocation, and delivery webhooks verified before broad rollout |
| **F-09** | Metered AI Insights & Fail-Closed Guard | Consented metered `POST /api/ai/insights-report` (`Groq` only active), `AI_CONTEXT_UNAVAILABLE` fail-closed context check, HTML sanitizer (`playwright`), legacy HTTP `410` tombstones | **Built Local / Unverified Live** (Groq live check unverified) | `src/routes/ai_routes.py`, `ai_recommendations.py`, `provider_readiness.py`, `insight-sanitizer.spec.js` | Live Groq token-usage receipt reconciles to provider invoice; hostile HTML & promptfoo/garak/PyRIT red-team gates pass |
| **F-10** | 4-Tier Hybrid AI Routing Engine | `ONNX/Windows ML` (`all-MiniLM-L6-v2`) -> `Ollama/llama.cpp` -> `RouteLLM/LiteLLM` (`0.65` threshold) -> Cloud (`Groq/OpenRouter/OpenAI/Anthropic`) | **Partial / Mocked** (Dormant clients blocked by runtime guard) | `README.md`, `provider_readiness.py`, `docs/LICENSE_AND_SERVICE_REVIEW.md` | Either implement/meter local ONNX/Ollama/LiteLLM paths under `2.5x` rules or align README/UI docs strictly to active Groq scope |
| **F-11** | Stripe Prepaid Wallet & `2.5x` Ledger | Non-expiring prepaid credit wallet via Stripe one-time Checkout, `CREATING` lock fence, signed webhooks, refund/dispute negative liability, `ExactAmount` decimal precision | **Built Local / Unverified Live** (Stripe real-event runbook open) | `src/routes/billing.py`, `credits.py`, `src/models/credits.py`, `20260905_01_exact_usage_amounts.py` | Pass `STRIPE_VERIFICATION_RUNBOOK.md` live test-mode proof (`CREDITED` once, replay, refund, dispute) + `backfill-stripe-purchase-identities` |
| **F-12** | Multi-Audience Startup Blueprint Exporter | 8-pillar readiness (`0–100`), 6 stakeholder PDFs/links (`founder`, `investor`, `bank_lender`, `subsidy_innovatie`, `cofounder_talent`, `customer_pilot`), shareable links | **Built Local / Unverified Live** | `src/routes/deliverables.py`, `startup_blueprint_engine.py`, `StartupBlueprintPage.jsx`, commit `90a9b40` | Share links respect privacy/staleness markers; `DRAFT_COMPLETE` artifacts never marked external-ready |
| **F-13** | NL Legal, Equity Vesting & Runway Toolkit | Dutch entity comparator (*Eenmanszaak/BV/VOF/Stichting*, `~EUR 80k–90k` crossover), 7-step KvK guide, 48-mo/12-mo cliff vesting, 24-mo burn/`LTV:CAC`, VOS CRM | **Built Local / Unverified Live** | `StartupToolkitPage.jsx`, `venture_toolkit_engine.py`, `vos_records.py` | Disclaimers mark tax/legal outputs as non-binding planning aids; persisted records survive PG 18.6 restart |
| **F-14** | Commission-Free Mentor & Specialist Referrals | Blocker/user-type-derived tags (`_USER_TYPE_MENTOR_TAGS`), optional MicroMentor API client (`unconfigured` in Compose), outreach drafting, `100%` commission-free (`Q3: Y`) | **Partial / Mocked** (MicroMentor URL unconfigured; NL network unbuilt) | `actions.py`, `mentor_sources.py`, `micromentor_integration.py` | Commission-free disclosures enforced in UI; curated Dutch legal/tax/accounting/wellbeing referral directory populated |
| **F-15** | Workspace Collaboration & Institutional Cohorts | Owner-scoped workspaces, expiring invite tokens, peer-review queue (`WORKSPACE_REVIEW_REQUIRED`), institutional privacy boundary | **Built Local / Unverified Live** (Cohort admin dashboard partial) | `src/models/workspace.py`, `institutional_verification.py`, `20260728_02..04` migrations | Cohort facilitator view exposes aggregate/consented metrics only (`0` private founder narrative leakage) |
| **F-16** | Autonomous VA Diagnostics & 4-Pillar Catalog | `/va-dashboard`, `system_self_healer.py`, 4-pillar scanner UI & AI catalog | **Partial / Mocked** (`0/20` CI/CLI layers confirmed in `001.json`) | `VADashboardPage.jsx`, `system_self_healer.py`, `.benchmarks/*` | Wire real Prometheus/Grafana/4-pillar checks into CI & operator alerts; keep platform diagnostics admin-only |
| **F-17** | Durable Notifications, Reminders & Async SSE | Separate `notification-reminder-worker` (Redis heartbeat), in-app reminders, retention holds | **Partial / Built Local** (`#181` SSE/async 202 open) | `notification_reminder_worker.py`, `20260728_01/04` migrations, issue `#181` | Worker heartbeat monitored; resolve `#181` multiplexed SSE/WebSocket push & non-blocking `202` AI/export offloading |
| **F-18** | GDPR Export, Atomic Erasure & Support Bundles | Owner JSON export, blocking checks on active Stripe obligations, `AccountErasureReceipt`, metadata-only out-of-repo support bundles, ClamAV fail-closed uploads | **Built Local / Unverified Live** | `src/routes/account.py`, `account_erasure_receipt.py`, `data_consent_log.py`, `clamav` service | `5/5` deletion-race & ClamAV failure tests pass on PG 18.6; zero PII in support bundles or logs |
| **F-19** | AI Adoption Roadmap Deterministic Module | Rule-based AI readiness scorer (`data/tech/team/financial/strategic` weights), industry opportunity matrix, phased roadmap | **Built Local / Unverified Live** | `src/routes/ai_adoption_roadmap.py` | Ensure roadmap route is cleanly documented in `API_RETENTION_MANIFEST.json` or surfaced in founder toolkit |

### 5.3 Trust, Safety, Approval Gates & Non-Negotiable Boundaries

1. **Deterministic Rules Outrank Model Fluency:** An LLM may explain blockers, summarize evidence, and draft outreach, but **can never waive** a Phase 1–7 gate, bypass Orders 1–4 blockers (legal/regulatory, crisis/burnout, financial survival, contradiction), or mark `AI_RESEARCH` / `UNSAFE_ACTION_AVOIDED` as validating evidence.
2. **Explicit Approval Before Any Outbound Side Effect:** Email sends require explicit payload review (`acknowledged_content_hash`), active external connection, non-suppressed recipient, rate-cap compliance, and `OPERATOR_SAFETY_STOP` clearance. Ambiguous delivery outcomes freeze automatic retries until resolved by the owner.
3. **No Silent Expiration or Hidden Fees:** Prepaid Stripe wallet credits never expire silently; pre-execution estimates display token cost, `2.5x` multiplier, max cap, and manual alternatives; actual debits never exceed approved caps without re-consent. Automatic top-up is forbidden until payment counsel approves EU/NL mandates.
4. **No Fake Validation, Impersonation, or Referral Steering:** The platform must never fabricate interviews/traction/metrics, send deceptive urgency or mass cold spam, claim "fool-proof" or guaranteed business/funding success, deliver regulated legal/tax/medical rulings, or collect referral commissions (`Q3: Y`).
5. **Fail-Closed Operational Posture:** Production startup (`FLASK_ENV=production`) fails closed if `ENABLE_TEST_HELPERS=true`, if `CADDY_ADMIN_HASH`/`ENCRYPTION_KEY`/`SECRET_KEY` contain placeholders, if ClamAV is unreachable on upload, if `LLM_INPUT_EUR_PER_M_TOKEN` / `LLM_OUTPUT_EUR_PER_M_TOKEN` are missing on metered AI calls, or if legacy Stripe purchase identities fail verification.

---

## 6. Technical Architecture & Coding-Agent Implementation Blueprint

### 6.1 System Architecture, Runtime Stack & Component Topology

```text
+-----------------------------------------------------------------------------------+
|                             HETZNER EU PRODUCTION HOST                            |
|                                                                                   |
|  [Internet / HTTPS 80,443]                                                        |
|         |                                                                         |
|         v                                                                         |
|  +-----------------------+     SPA Assets      +-------------------------------+  |
|  |   Caddy 2.11.7-alpine | ------------------> | React 19 + Vite 8 + Nginx SPA |  |
|  |   Auto ACME TLS, CSP, |                     | Tailwind 4, Radix UI, EN/NL   |  |
|  |   HSTS, HTTP/3, CORS  |                     +-------------------------------+  |
|  +-----------------------+                                     |                  |
|         | /api/* (127.0.0.1:5000 internal)                     | JSON / SSE (#181)|
|         v                                                      v                  |
|  +-----------------------------------------------------------------------------+  |
|  |          Flask 3 + Gunicorn API (Python 3.15, static_folder=None)           |  |
|  |  Auth/Session Guard -> Rate Limiter -> OPERATOR_SAFETY_STOP -> Blueprints   |  |
|  |  * VentureStateService / PhaseGateEvaluator (9-Order Deterministic Rules)   |  |
|  |  * UserActionService (Hash Ack, Idempotency, Commitment Gate)               |  |
|  |  * Billing & ExactAmount Token Ledger (Cost x 2.5, Stripe Webhook Verify)   |  |
|  |  * StartupBlueprintEngine (6 Audiences) & VentureToolkitEngine (NL Legal)   |  |
|  +-----------------------------------------------------------------------------+  |
|         |                          |                         |                    |
|         v                          v                         v                    |
|  +----------------+      +-------------------+     +---------------------------+  |
|  | PostgreSQL 18.6|      | Redis 8.10.2      |     | ClamAV 1.5.4 (Port 3310)  |  |
|  | 106+ Tables    |      | Session Cache,    |     | Fail-Closed Malware Scan  |  |
|  | 60+ Alembic    |      | Worker Heartbeats,|     | (Uploads bounded in-mem)  |  |
|  | Revisions      |      | Rate Limits       |     +---------------------------+  |
|  +----------------+      +-------------------+                                    |
|         ^                          ^                                              |
|         |   Atomic Claim / Lease   |                                              |
|  +------+--------------------------+-------------------------------------------+  |
|  | Background Workers (Separate Containers, Heartbeat Healthchecked)           |  |
|  |  1. action-worker (src.services.action_queue_worker) -> SMTP / Sandbox      |  |
|  |  2. notification-reminder-worker (src.services.notification_reminder_worker)|  |
|  +-----------------------------------------------------------------------------+  |
+-----------------------------------------------------------------------------------+
          |                              |                            |
          v (Strict Consent + Cap)       v (Signed Webhooks)          v (Optional)
  [Groq API: llama-3.3-70b]       [Stripe Hosted Checkout]   [User SMTP / MicroMentor]
  (Other LLMs Guarded/Dormant)    (One-time Wallet Top-Up)   (OAuth Email Planned v2)
```

### 6.2 Repository & Module Ownership Map

| Top-Level Path | Files (`2026-11-23`) | Primary Ownership & Key Anchors |
| --- | --- | --- |
| `changepreneurship-backend/` | `770` | Flask 3 API (`src/main.py`), `Dockerfile`, `gunicorn.conf.py`, `migrate_upgrade.py`, `provider_readiness.py`, `constraints-py315.txt`, `PHASE_GATE_MATRIX.md`, `canonical_state_contract.md` |
| `changepreneurship-backend/src/routes/` | `28+` routers | `auth.py`, `account.py`, `actions.py`, `ai_routes.py`, `ai_recommendations.py`, `ai_adoption_roadmap.py`, `assessment.py`, `enhanced_assessment.py`, `billing.py`, `credits.py`, `commitment_gate.py`, `dashboard.py`, `data_import.py`, `deliverables.py`, `evidence.py`, `graduation.py`, `growth_strategy.py`, `institutional_verification.py`, `llm_status.py`, `mentor_sources.py`, `metrics.py`, `mind_map_v1.py`, `mind_mapping.py`, `mvp_infrastructure.py`, `mvp_logic.py`, `mvp_success_metrics.py`, `test_helpers.py` |
| `changepreneurship-backend/src/models/` | `34+` model modules | `assessment.py`, `venture.py`, `venture_record.py`, `founder_profile.py`, `business_pillars.py`, `market_research.py`, `concept_testing.py`, `business_development.py`, `prototype_testing.py`, `user_action.py`, `credits.py`, `subscription.py`, `external_connection.py`, `email_send_log.py`, `workspace.py`, `ecosystem.py`, `vos_records.py`, `commitment_gate.py`, `data_consent_log.py`, `owner_audit_event.py`, `owner_http_operation.py`, `account_erasure_receipt.py`, `ai_execution.py`, `venture_outcomes.py`, `notification.py`, `onboarding.py`, `startup_growth.py` |
| `changepreneurship-backend/src/data/` | `48+` files | `venture_component_specs.py` (44 components), `venture_knowledge_catalog.py`, `mba_master_concepts.json` (2,454 indexed rows), `principles.json`, `discovery_fields.py`, 41 `*_concept_details.py` modules (230 documented concepts) |
| `changepreneurship-backend/migrations/versions/` | `65` migrations | `479a67b65e65_init_schema.py` through `20261113_01_startup_readiness_foundations.py` (covering Ecosystem Sprint E1, Stripe exact decimals & reversals, workspace RBAC, consent append-only, longitudinal outcomes, prevented harm, AI execution registry) |
| `changepreneurship-enhanced/` | `809` | React 19, Vite 8, Tailwind CSS 4, Radix UI, `lucide-react`, bilingual `en`/`nl` SPA, `VentureCockpitPage.jsx`, `StartupBlueprintPage.jsx`, `StartupToolkitPage.jsx`, `VADashboardPage.jsx`, `node --test` suites (`197/197` historical baseline), `dist/` Nginx bundle |
| `playwright/` | `73` | Isolated browser E2E suites (`CF-A` through `CF-H`, `guard.spec.js` Guards `AQ–AX`, `platform-source-of-truth.spec.js`, `ecosystem-source-of-truth.spec.js`, `insight-sanitizer.spec.js`), `Dockerfile`, `run-e2e.ps1` |
| `docs/` & `compliance/` & `.github/` | `16` + `15` + `12` | Canonical runbooks (`OPERATOR_RUNBOOK.md`, `LIVE_LAUNCH_RUNBOOK.md`, `DEPLOYMENT_VERIFICATION_RUNBOOK.md`, `LICENSE_AND_SERVICE_REVIEW.md`, `NON_TECHNICAL_USER_VALIDATION.md`), `API_RETENTION_MANIFEST.json`, CycloneDX/SPDX notice bundles, 5 GitHub workflows, `.codex/` agent TOMLs |
| `<root>` & `scripts/` & `.benchmarks/` | `27` + `33` + `4` | `docker-compose.yml`, `Caddyfile`, `AGENTS.md`, `PROJECT_DIRECTION.md`, `DEPLOYMENT_TARGET.md`, `CHANGELOG.md`, `CONTRIBUTING.md`, `LICENSE.txt`, `SECURITY.md`, `VERSION`, `scripts/generate_compliance_artifacts.py`, `scripts/postgres_backup_restore_drill.py`, `.benchmarks/{jscpd,semgrep,quality_trends,latest_diagnostic_report}` |

### 6.3 Data Model, Persistence, Encryption & Privacy/Erasure Contracts

* **Database Engines:** Production runs strictly on **PostgreSQL 18.6-alpine** (`PGDATA=/var/lib/postgresql/18/docker` with `postgres18-volume-preflight.sh` refusing unsafe direct attachment of PostgreSQL 16 volumes). In-memory SQLite is supported exclusively for isolated local development/unit tests (where connection recycling is disabled). Migrations MUST execute via `python migrate_upgrade.py` (which holds a PostgreSQL advisory lock, verifies schema lineage at or above `workspace_action_review_queue`, and fails closed on drifted/unversioned schemas).
* **Core Venture State & Provenance Schema:**
  - `user` (`id`, `username`, `email`, `password_hash`, `user_type`, `user_type_detected_at`, `user_type_confirmed`) & `user_session` (`session_token`, `expires_at`, `is_active`, synced with Redis cache).
  - `assessment` & `assessment_response` (form state only—never overrides `phase_gates`).
  - `venture_state_snapshot` (`user_id` unique, `venture_id`, `snapshot_data`, `blockers`, `stale_items`, `invalidated_items`, `next_action`, `computed_at`).
  - `7` phase deliverable tables (`founder_readiness_profile`, `venture_record`, `market_validity_report`, `business_pillars_blueprint`, `concept_test_result`, `venture_environment`, `prototype_test_result`), each carrying `deliverable_status` (`DRAFT | APPROVED | STALE | INVALIDATED`), `confidence_score`, `evidence_count_at_generation`, `invalidated_at`, `invalidated_reason`.
  - `phase_invalidation_log` (append-only cascade audit trail) & `evidence_ledger_entry` (`phase`, `evidence_type`, `strength` [`DIRECT`, `BEHAVIORAL`, `INDIRECT`, `DESK_RESEARCH`, `AI_RESEARCH`, `BELIEF`, `OPINION`], `source_url`, `collected_at`, `externally_validated`, `validated_by`, `changes_decision`, `stale_at`).
  - `user_action` (`action_type`, `action_data`, `content_hash`, `approval_status`, timestamps across `proposed -> reviewed -> approved -> queued -> executed -> outcome_recorded -> rejected`, `outcome_data`, `outcome_summary`, `venture_state_impact`, `audit_trail`) + `email_send_log` + `external_connection` + `legacy_action_migration_map`.
  - Financial & Compliance Ledgers: `credit_ledger`, `token_usage_receipt`, `stripe_credit_replenishment`, `credit_purchase_reversals`, `ExactAmount` decimal columns (`20260905_01/02` avoiding `_pydecimal` digit limits on Python 3.15), `data_consent_log` (append-only), `owner_audit_event`, `account_erasure_receipt`, `ai_execution`, `prevented_harm_records`, `longitudinal_outcomes`, `workspace_memberships`, `workspace_action_review_queue`, `notification_reminders`.
* **Encryption, Secrets & Privacy/Erasure Guarantees:**
  - Connected-account credentials (`external_connection` SMTP passwords/tokens) encrypted at rest via `ENCRYPTION_KEY` (32-byte Base64 Fernet key validated fail-closed at startup).
  - Passwords hashed via Werkzeug; session tokens stored strictly in browser `sessionStorage` (`AGENTS.md`: never `localStorage`) backed by `Secure`, `HttpOnly`, `SameSite=Strict` cookies and strict `ALLOWED_ORIGINS` / Referer checks.
  - **GDPR Erasure (`AccountErasureReceipt`):** Deletion blocks safely whenever unresolved Stripe obligations (`CREATING` / `RECONCILIATION_REQUIRED`) or pending external actions exist. Once clear, deletion atomically purges user-owned workspace, connection, assessment, and evidence records while preserving anonymized financial reconciliation liabilities (`never` recreating or crediting an erased account if a delayed Stripe webhook or dispute later arrives).
  - **Uploads & Retention:** File uploads stream bounded in-memory to **ClamAV 1.5.4** (`port 3310`, `5s` timeout) and **fail closed** if clamd is unreachable. Dry-run-first retention cleanup jobs respect legal holds; support bundles allowlist operational metadata only and reject paths inside the source repository.

### 6.4 API, IPC, CLI, Webhook & External Integration Contracts

* **Fail-Closed Authentication & Route Hygiene:** Every route under `/api/*` and `/api/v1/*` enforces `verify_session_token()` except explicitly allowlisted public auth/health/webhook routes audited by `tests/test_phase009_route_error_contract.py` and `docs/API_RETENTION_MANIFEST.json` (`tests/test_api_usage_audit.py`). Raw `str(e)` exception strings are strictly prohibited in 4xx/5xx responses. Retired endpoints (such as legacy AI consensus aliases) return deterministic **HTTP `410`** tombstones directing callers to `POST /api/ai/insights-report`.
* **Key REST Endpoints Verified in Source:**
  - *State & Intake:* `GET /api/v1/venture/state`, `assessment.py`, `enhanced_assessment.py`, `evidence.py`, `commitment_gate.py`.
  - *Trusted Actions:* `GET /api/v1/actions/pending`, `GET /api/v1/actions/history` (bounded pagination `1..100`), `POST /api/v1/actions/propose` (`20/hr`, idempotent duplicate return), `POST /api/v1/actions/{id}/approve` (`120/hr`, requires `acknowledged_content_hash` -> `409 ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED`, or `409 COMMITMENT_CONFIRMATION_REQUIRED`, returns `post_approval_state`), `POST /api/v1/actions/{id}/reject`, `POST /api/v1/actions/{id}/cancel`, `POST /api/v1/actions/{id}/outcome` (maps `VALIDATED_ASSUMPTION`/`MEETING_BOOKED`/`REPLIED_POSITIVE`/`MENTOR_FOUND`/`CUSTOMER_INTEREST` -> `BEHAVIORAL`; `INSIGHT_COLLECTED`/`INVALIDATED_ASSUMPTION` -> `BELIEF`; `SENT`/`NO_RESPONSE`/`BLOCKED`/`USER_ABANDONED`/`UNSAFE_ACTION_AVOIDED` -> zero evidence).
  - *Account & Security:* `POST /api/v1/auth/change-password` (`5/min; 20/hr`, `SELECT ... FOR UPDATE`, revokes all active sessions + Redis keys), `PATCH /api/v1/users/me`.
  - *Billing & Stripe Webhooks:* `POST /api/v1/billing/*` (durable `CREATING` purchase record created *before* Stripe API call; second lock fence prevents duplicate sessions; conflicts return `409 CREDIT_CHECKOUT_CONFLICT`). `POST /api/v1/billing/stripe/webhook` verifies `STRIPE_WEBHOOK_SECRET` and processes `checkout.session.completed`, `checkout.session.async_payment_succeeded`, `checkout.session.async_payment_failed`, `checkout.session.expired`, `refund.created/updated/failed`, `charge.refunded`, `charge.dispute.created/updated/closed/funds_withdrawn/funds_reinstated`. Credits are granted **only** via signed webhook—never via browser redirect.
  - *Exports, Toolkit, VA & AI:* `/api/v1/export/*`, `/api/v1/venture/*`, `/api/v1/vos/*`, `/api/v1/system/diagnostics/*`, `POST /api/ai/insights-report`, `ai_adoption_roadmap.py`.
  - *Health & Probes:* `GET /api/health` (process liveness) and `GET /api/readiness` (DB + Redis + ClamAV fail-closed HTTP `503` `{"status":"not_ready"}`).
* **AI Routing & Provider Readiness Boundary:** `provider_readiness.py` and startup validation currently enforce a **Groq-only metered live path** (`LLM_PROVIDER="groq"`, `LLM_MODEL="llama-3.3-70b-versatile"`, mandatory `LLM_INPUT_EUR_PER_M_TOKEN` and `LLM_OUTPUT_EUR_PER_M_TOKEN`). Dormant `OpenAI`, `Azure OpenAI`, `Anthropic`, `Gemini`, `Mistral`, and `Ollama` adapters are guarded against non-mock dispatch (`LICENSE_AND_SERVICE_REVIEW.md`).
* **Operator Flask CLI Gates (`changepreneurship-backend`):**
  - `python -m flask --app src.main doctor` (dependency/env safety check without secret leakage)
  - `python migrate_upgrade.py` (advisory-locked schema bootstrap/upgrade)
  - `python -m flask --app src.main backfill-stripe-purchase-identities` (read-only startup gate requiring `stripe_identity_missing_after: 0`)
  - `python -m flask --app src.main reconcile-credits [--apply --confirm RECONCILE_CREDITS]`
  - `python -m flask --app src.main audit-data-integrity`
  - `python -m flask --app src.main operator-safety-stop-status`
  - `python validate_external_evidence.py {deployment|provider|stripe|non_technical_user} <file> --expected-commit-sha <sha> --max-age-seconds 86400`

### 6.5 Packaging, Hosting, CI/CD, Observability & 4-Pillar Quality Gates

* **Hetzner EU Container Packaging (`docker-compose.yml`):** Eight production services with explicit CPU/RAM limits and digest pins (`@sha256:...`): `postgres:18.6-alpine` (`1.0 CPU / 512m`), `redis:8.10.2-alpine` (`0.5 CPU / 384m`, `256mb volatile-lru`), `clamav:1.5.4-debian13-slim` (`1.0 CPU / 1536m`), `backend` (`1.0 CPU / 1g`), `action-worker` (`0.5 CPU / 512m`), `notification-reminder-worker` (`0.5 CPU / 512m`), `frontend` (`0.5 CPU / 256m`), `caddy:2.11.7-alpine` (`0.5 CPU / 256m`), plus internal `redisinsight:3.8.0` (protected behind Caddy Basic Auth at `/redis-ui/`) and dev/test-only `mailhog` & isolated `e2e` profile (`10.253.189.0/24` internal subnet). Total baseline default stack footprint fits comfortably within `~5.5` vCPUs / `~4.6 GB` RAM peak.
* **CI/CD & Supply-Chain Compliance:** Five workflows in `.github/workflows/`: `ci.yml` (`60-min` backend timeout with `pytest -n auto`), `compliance.yml` (executes `scripts/generate_compliance_artifacts.py --require-alpine-runtime` inside built Alpine backend/frontend containers, producing CycloneDX 1.6 & SPDX 2.3 SBOMs across `188` components [`129` npm, `59` Python], banning GPL/AGPL/SSPL/BUSL while enforcing exact-version LGPL dynamic-import exceptions for `psycopg==3.2.10` / `psycopg-binary==3.2.10` / `psycopg2-binary==2.9.11`), `docker-publish.yml`, `mvp-infra-checks.yml`, and `release-please.yml` (`0.1.0-rc.2`).
* **4-Pillar Quality & Resource Matrix Status (`2026-11-23` GitHub Dossier):** While `ci_status` reports `Passing` on commit `eaf881b`, **0 of 20 required 4-Pillar layers are fully confirmed** (`9` partial CI, `1` not built yet, `10` not carried out yet, `1` N/A):
  - **Pillar 1 (Code Quality — `0/5` Confirmed, `3` Partial, `2` Not Run):** ESLint/tsc/knip partial (missing Prettier, stylelint); mypy/pytest partial (missing `ruff`, `pytest-cov`); `squawk` SQL migration linter not run; `shellcheck`/`PSScriptAnalyzer`/`hadolint`/`actionlint`/`yamllint` not run; `jscpd` + Dependabot partial (missing `typos`/`markdownlint`/`lychee`/Renovate).
  - **Pillar 2 (Speed & Responsiveness — `0/3` Confirmed, `1` Partial, `2` Not Run):** Speed-sweep commit (`fd8d8df`, `ae5f0bd` SWR/304/HTTP3) exists, but `0` OTel/Jaeger/`k6` load traces verified; Playwright CI partial (missing Lighthouse CI / `web-vitals` / `source-map-explorer`); `pg_stat_statements` / `auto_explain` / `pgBadger` / `HypoPG` / `pgbench` not run.
  - **Pillar 3 (Resource, Cost & AI Routing — `0/5` Confirmed, `1` Not Built, `4` Not Run):** Hardware profiling (`gopsutil`/WPR/PerfMon), container profiling (`docker stats`/cAdvisor/`dive`), Python profiling (`py-spy`/Scalene/`memray`), and local AI benchmarking (`Ollama`/`llama-bench`/`ONNX`/`LiteLLM`/`RouteLLM`) not run; **Prometheus / Grafana / `postgres_exporter` monitoring stack is Not Built Yet**.
  - **Pillar 4 (Security, Safety & Privacy — `0/7` Confirmed, `5` Partial, `2` Not Run):** `Semgrep` / `gitleaks` / `pip-audit` / `npm audit` / `Trivy` / `compliance.yml` partial (missing `bandit`, `trufflehog`, `OSV-Scanner`, `syft`, `Dockle`); **`OWASP ZAP`/`Nuclei` DAST scans** and **`promptfoo`/`garak`/`PyRIT` AI safety red-teaming** have **Not Carried Out Yet**.

---

## 7. Build Reality (`2026-11-23`), Gap Analysis & Coding-Agent Build Roadmap

### 7.1 Honest Build Reality Snapshot (`2026-11-23`)

| Layer / Check | Observed Reality (`2026-11-23`) | Honesty Verdict |
| --- | --- | --- |
| **Repository & Codebase** | `1,604` files, `341,464` LOC, `65` Alembic migrations, `44` Venture Brain components, 6-audience blueprint, NL legal toolkit, Stripe exact-decimal ledger, worker leases | **Built Local / Substantially Built** (`65%` dossier composite / `85%` pre-sweep baseline) |
| **GitHub CI & Tests** | `001.json` reports `ci_status: Passing` on `main` (`eaf881b`, `2026-11-22`); earlier `0.1.0-rc.2` (`2026-08-08`) recorded `2,259` Pytest, `197/197` frontend, `668` historical Playwright; frozen commit `98104d2` recorded `6,475 passed / 6 failed` backend + `144 passed / 2 failed` PG tests | **Partial / Historical Drift** (Full local exact-candidate PG 18.6 + Playwright `@critical` + 4-pillar suite rerun required on current `HEAD`) |
| **4-Pillar Quality & Resource Suite** | `0/20` layers confirmed (`P1: 0/5`, `P2: 0/3`, `P3: 0/5`, `P4: 0/7`); Prometheus/Grafana monitoring unbuilt; DAST & AI red-team unrun | **Missing / Not Carried Out** |
| **Branch Governance (`Phase 068`)** | `branch_protection: Unprotected` in `001.json`; private repo plan lacks GitHub branch rulesets; relies on manual `@nikolaops` PR review (`CONTRIBUTING.md`) | **Unprotected / Procedural Only** |
| **Live External Integrations** | Groq (`llama-3.3-70b`), Stripe Checkout/Webhooks, Live SMTP (`EMAIL_EXECUTOR_ENABLED=false`), Hetzner EU production host, Retained-Backup ACL restore, MicroMentor API | **Unverified Live** (`OPERATOR_SAFETY_STOP` must block live AI/Stripe/SMTP until runbook proofs complete) |
| **Open GitHub Issues** | `#181` (`[SPEED-02] Multiplexed SSE/WebSocket live delta push and non-blocking 202 async worker offloading`, opened `2026-11-13`) and `#117` (`[S8 audit] Complete legacy action migration gates before route retirement`, opened `2026-10-19`) | **2 Open Engineering Issues** |
| **Commercial & User Validation** | `0` paying direct users, `0` paid incubator pilots, `0` raised pre-seed EUR, `0/16` Phase `081` non-technical human usability tests performed | **Pre-Commercial / Pre-Business Validation Pending** |

### 7.2 Coding-Agent Implementation Directives

Any AI coding agent or engineer reading `docs/MASTER_PLAN.md` should execute the following prioritized, self-contained work packages in strict order before Hetzner production cutover:

#### `DIR-01`: Close Issue `#117` — Legacy Action Migration Gates & Route Retirement Audit
* **Objective:** Complete Sprint 8 audit gates for migrating legacy action routes/records and safely retire obsolete endpoints without breaking active callers.
* **Target Files:** `changepreneurship-backend/src/routes/actions.py`, `changepreneurship-backend/src/models/legacy_action_migration.py`, `changepreneurship-backend/migrations/versions/20261017_03_legacy_action_migration_map.py`, `docs/API_RETENTION_MANIFEST.json`, `changepreneurship-backend/tests/test_api_usage_audit.py`, `changepreneurship-enhanced/src/`.
* **Implementation Spec:** Audit every caller in `changepreneurship-enhanced/src` against `actions.py` (`sync-from-state`, `execute`, `mentors`, `outreach/draft` vs active endpoints); verify idempotent migration of any remaining legacy `UserAction` payloads into canonical `ActionVentureBinding` + `VentureOperatingRecordService`; convert retired endpoints into deterministic HTTP `410` tombstones in `RETIRED_ENDPOINTS` and update `API_RETENTION_MANIFEST.json`.
* **Verification:** `Set-Location changepreneurship-backend; $env:FLASK_SKIP_DOTENV="1"; python -m pytest tests/test_api_usage_audit.py tests/test_phase009_route_error_contract.py -q`.

#### `DIR-02`: Close Issue `#181` — `[SPEED-02]` Multiplexed SSE/WebSocket Live Delta Push & Non-Blocking `202` Async Worker Offloading
* **Objective:** Eliminate blocking request threads on slow AI synthesis, multi-audience blueprint PDF rendering, and `VentureState` recomputation.
* **Target Files:** `changepreneurship-backend/src/routes/ai_routes.py`, `deliverables.py`, `src/services/action_queue_worker.py`, `src/models/owner_http_operation.py` / `automation_job_records`, `changepreneurship-enhanced/src/utils/api.js` (SWR/SSE client), `Caddyfile`.
* **Implementation Spec:** Return HTTP `202 Accepted` with owner-scoped `operation_id` (`OwnerHttpOperation`) for long-running AI insights and deliverable generation; execute work in `action-worker` / dedicated async consumer; stream state/progress deltas over multiplexed Redis Pub/Sub -> Flask SSE (`/api/v1/stream/events` with `VerifySessionToken`, `X-Accel-Buffering: no` in Caddy/Nginx, and automatic reconnect/backoff). Preserve `2.5x` reserve-then-reconcile wallet atomicity on async job completion or cancellation.
* **Verification:** `python -m pytest tests -k "async or stream or ai_routes or deliverables" -q`, `Set-Location changepreneurship-enhanced; pnpm run test; pnpm run lint; pnpm run build`, plus Playwright concurrency/reconnect regression.

#### `DIR-03`: Resolve Repo Governance, License Conflict, Root Clutter & Hetzner Alignment
* **Objective:** Eliminate legal/governance contradictions and clean repository root before external audit or pre-seed due diligence.
* **Target Files:** `LICENSE.txt`, `CONTRIBUTING.md`, `changepreneurship-backend/render.yaml`, `DEPLOYMENT_TARGET.md`, `.github/repository-governance.json`, root files (`001-Changepreneurship__Giant_Codex_Goal_Prompt.pdf`, `FULL - CHANGEPRENEURSHIP PLATFORM (1).txt`, `Create Test User.bat`, `Install Changepreneurship.bat`).
* **Implementation Spec:** (1) Obtain owner confirmation and update `CONTRIBUTING.md` line 100 to align contributor assignment with `LICENSE.txt` (`Proprietary material — all rights reserved` or explicit dual/commercial CLA—never leave `AGPLv3` contradicting `All Rights Reserved`); (2) archive or remove `changepreneurship-backend/render.yaml` and stale root `.bat`/prompt artifacts into `docs/archive/` or delete cleanly per `AGENTS.md`; (3) run Phase 068 branch-protection verification and configure GitHub rulesets (`main` protected, PR + `@nikolaops` + CI required) when plan tier permits.
* **Verification:** `git status --short`, compliance license check, `yamllint`/`actionlint` pass.

#### `DIR-04`: Execute Complete 4-Pillar Quality, Speed, Resource & Security Sweep + Monitoring Stack
* **Objective:** Move from `0/20` confirmed 4-Pillar layers to `20/20` verified (or explicitly accepted) before Hetzner launch.
* **Implementation Spec:**
  - *P1 Quality:* Add `ruff` + `pytest-cov` to Python CI; add `Prettier` + `stylelint` to frontend CI; run `squawk` on all 65 Alembic migrations; run `shellcheck`, `PSScriptAnalyzer`, `hadolint`, `actionlint`, `yamllint`, `typos`, `markdownlint`, `lychee`; evaluate `Renovate` alongside Dependabot.
  - *P2 Speed:* Instrument Flask + workers with `OpenTelemetry` traces; run `k6` load benchmarks against Hetzner-sized Docker limits; add `Lighthouse CI` + `web-vitals` + `source-map-explorer` on `dist/`; benchmark PostgreSQL 18.6 query plans with `pg_stat_statements`, `auto_explain`, `HypoPG`, and `pgbench`.
  - *P3 Resource & Monitoring:* Build internal **Prometheus + Grafana + `postgres_exporter` + Redis exporter + cAdvisor** compose profile (loopback/Caddy-protected); profile memory/CPU with `memray`, `py-spy`, `Scalene`, `docker stats`, and `dive` image analysis to validate container limits (`512m` PG / `1g` backend / `1536m` ClamAV).
  - *P4 Security & AI Safety:* Wire `bandit`, `trufflehog`, `OSV-Scanner`, `syft`, and `Dockle` into `compliance.yml` + 17-image Trivy/Scout scan; run **OWASP ZAP / Nuclei** DAST against isolated E2E stack; build and run **`promptfoo` / `garak` / `PyRIT`** adversarial prompt-injection, safety-blocker override, and PII-leakage suites against the exact pinned Groq system prompt.
* **Verification:** Archive sanitized 4-pillar pass reports and SBOM `SHA256SUMS` in the release evidence store (never commit raw logs/secrets).

#### `DIR-05`: Reconcile 4-Tier Hybrid AI Router & Progressive Wedge Entry UX
* **Objective:** Align `README.md` / `/va-dashboard` promises with live runtime reality and lock the `Q1: Y` onboarding wedge.
* **Target Files:** `changepreneurship-backend/provider_readiness.py`, `src/routes/ai_routes.py`, `changepreneurship-enhanced/src/pages/*`, `README.md`, `docs/LICENSE_AND_SERVICE_REVIEW.md`.
* **Implementation Spec:** (1) Enforce first-run UX routing straight into the **15-minute diagnostic -> `FounderReadinessProfile` -> 1 approved email action** before exposing advanced `/startup-blueprint` / `/startup-toolkit` tabs progressively as `VALIDATED_COMPLETE` gates clear; (2) either implement & verify Tier 0 local `ONNX` embeddings (`all-MiniLM-L6-v2`) / Tier 1 `Ollama` / Tier 2 `RouteLLM` under explicit privacy consent and `2.5x` cost accounting, OR clearly label Tier 0–2 & multi-cloud providers as `v2 Roadmap (Guarded)` in `README.md` and `/va-dashboard` while shipping **Groq-only metered live execution** at v1 launch.
* **Verification:** `.\run-e2e.ps1 -Suite all` with Playwright verifying progressive wedge UX and truthful provider fallback states.

#### `DIR-06`: Hetzner EU Pre-Launch, Live External Proofs & OAuth Email Roadmap
* **Objective:** Execute the 4 authorized external proof runbooks on Hetzner EU (`Q2: Y`) before opening real founder/incubator traffic.
* **Target Artifacts:** `docs/DEPLOYMENT_VERIFICATION_RUNBOOK.md`, `docs/STRIPE_VERIFICATION_RUNBOOK.md`, `docs/PROVIDER_VERIFICATION_RUNBOOK.md`, `docs/NON_TECHNICAL_USER_VALIDATION.md`, `scripts/postgres_backup_restore_drill.py`.
* **Implementation Spec:** Provision Hetzner EU host; run `migrate_upgrade.py` and `backfill-stripe-purchase-identities`; prove **retained encrypted backup retrieval + ACL + PG 18.6 application-role restore**; execute Stripe test-mode real-event reconciliation; execute single authorized Groq call + invoice reconciliation; verify live SMTP with suppression/daily caps; record 8 exact `sha256:` service digests; remove `OPERATOR_SAFETY_STOP` tokens sequentially (`ai_provider`, `stripe_checkout`, `external_actions`) only after each gate passes `validate_external_evidence.py`. For v1.1+, implement **Gmail & Microsoft Graph OAuth 2.0** action connectors to retire user-entered app-password SMTP.

### 7.3 30 / 60 / 90-Day & `v1 -> v2` Release Roadmap

| Horizon | Engineering & Security Milestones | Commercial & Validation Milestones (`Q1/Q2/Q3`) | Decision Gate |
| --- | --- | --- | --- |
| **Days 0–30 (Harden & Sweep)** | Close `#117` & `#181`; resolve `LICENSE.txt`/`CONTRIBUTING.md` & root clutter (`DIR-03`); run full PG 18.6 Pytest + Playwright `@critical` + 4-Pillar sweep (`DIR-04`); build Prometheus/Grafana & `promptfoo`/`OWASP ZAP` suites | Conduct `15` observed 15-min wedge usability tests + `10` Dutch incubator interviews (`NON_TECHNICAL_USER_VALIDATION.md`); finalize GDPR DPIA, EU AI Act notice, and Stripe wallet legal terms | Proceed to Hetzner staging only when `0` Critical/High findings & `8/10` unassisted usability pass |
| **Days 31–60 (Hetzner Pre-Launch)** | Deploy pinned 8-container Compose stack to Hetzner EU; pass 27-step deployment verification, retained-backup restore, live Stripe test-mode & Groq invoice reconciliation, and live SMTP cap tests | Onboard **`1–3` paid Dutch incubator/university cohorts** + `20–50` curated direct NL founders onto the 15-min diagnostic + 1 approved email wedge (`2.5x` wallet, 0% referral fee); launch `EUR 900k` pre-seed data room | Open paid traffic sequentially as `validate_external_evidence.py` clears each stop token |
| **Days 61–90 (Early Proof)** | Expand knowledge-index coverage beyond `230/2,454` for beachhead NL sectors; ship anonymized institutional cohort progress view (zero private narrative leak); verify `< 6%` churn & margin ledger accuracy | Validate **`>= 40%` MAO rate** among activated users, **`>= 90%` `2.5x` price comprehension**, **`>= 95%` estimate-to-actual accuracy**, and `>= 1` incubator renewal commitment; close `EUR 900k` pre-seed | Scale GTM only after cohort retention and support-minutes/MAO hold `48%+` blended GM |
| **v1.1 -> v2 (Months 4–24, Scale)** | Ship Gmail/Outlook OAuth 2.0 action connectors; activate evaluated Tier 0–2 local ONNX/Ollama/RouteLLM hybrid routing; harden Phases 5–7 & multi-country EU compliance packs | Expand from NL (`197k` births) to English-speaking/EU cohorts (`Years 2–3`, targeting `EUR 1.5m+` ARR & `10` institutions); trigger `~EUR 2.1m` gated Seed round | Country expansion strictly capability-gated per Section 3.3 |

---

## 8. Risk Register, Validation Gates & Ecosystem Cross-References

### 8.1 Comprehensive Risk Register

| Category | Risk & Evidence | Severity | Mitigation & Hard Release Gate |
| --- | --- | --- | --- |
| **Safety & AI** | **Unsafe/inappropriate recommendation** or hallucinated traction bypassing founder scrutiny | **Critical** | 9-order deterministic blocker hierarchy executes above AI; `AI_RESEARCH` excluded from Phase 3–4 gates; `promptfoo`/`garak`/`PyRIT` regression suites; sampling review |
| **Execution Safety** | **Unauthorized, duplicate, or wrong-recipient external email** (`SMTP` transitional risk; `#117` open) | **Critical** | `ACTION_PAYLOAD_ACKNOWLEDGEMENT_REQUIRED` hash check, idempotency keys, `action-worker` lease, `AMBIGUOUS_DELIVERY` stop, suppression list + daily caps, `OPERATOR_SAFETY_STOP` |
| **Security & Auth** | **OAuth/SMTP credential or sensitive founder-data breach**; unprotected `main` branch (`001.json`) | **Critical** | Fernet `ENCRYPTION_KEY`, `sessionStorage` + `HttpOnly/Secure/SameSite=Strict`, ClamAV fail-closed, DAST/pentest before live PII, upgrade GitHub plan for branch protection (`Phase 068`) |
| **Legal & IP** | **License/CLA ambiguity (`LICENSE.txt` Proprietary vs `CONTRIBUTING.md` AGPLv3)** & unconfirmed entity/IP assignment | **Critical** | Resolve `CONTRIBUTING.md` vs `LICENSE.txt` (`DIR-03`), confirm Dutch BV cap table, founder vesting, trademark, and contributor IP assignments prior to pre-seed/launch |
| **Advice Boundary** | **Professional-advice liability** (users mistaking `/startup-toolkit` tax/legal outputs or "AI cofounder" for regulated advice) | **High** | Explicit draft/planning disclaimers, scoped outputs, commission-free referral to qualified NL attorneys/accountants (`Q3: Y`), claims audit |
| **Regulatory & Payment** | **GDPR Art. 22, EU AI Act, or Dutch/EU wallet noncompliance** (especially around refunds or auto-top-up) | **High** | Counsel-led DPIA & AI Act classification; durable receipts & non-expiring wallet; **prohibit auto-top-up** until Dutch/EU payment counsel signs off |
| **Financial & Billing** | **Metered `2.5x` ledger drift, Stripe chargebacks, or blended gross margin `< 48%`** | **High** | `ExactAmount` decimals, pre-workflow debit caps, `CREATING` lock fence, negative-liability reversal handling, `reconcile-credits`, `backfill-stripe-purchase-identities` |
| **Commercial Demand** | **Low willingness to pay under `2.5x` token pricing** or comprehension friction (`Low` confidence in register) | **High** | `>= 90%` price-comprehension & `>= 95%` estimate-accuracy tests; `15` observed wedge sessions; validate `20` direct payers or `3` paid Dutch incubator pilots before scaling spend |
| **Retention & Wedge** | **Post-planning drop-off** (`High` likelihood) or **feature bloat hiding the 15-min wedge** (`44` Brain modules vs `Q1: Y`) | **High** | Enforce progressive wedge (`15-min checkup + 1 email`) at first run; measure Month-2/3 repeat paid usage & MAO (`>= 40%`); cap paid acquisition if churn `> 6%/mo` |
| **Institutional Sales** | **Bespoke incubator customization delaying core roadmap** or punitive participant scoring misuse | **Medium** | Contractually forbid sole-basis grant/admission scoring; no private narrative in cohort dashboards; standardize contracts/configs by customer `#4`; `<= 15%` concentration cap |
| **Vendor & Model** | **Groq-only single-provider concentration**, price changes, or 4-tier hybrid AI expectation mismatch | **Medium** | Versioned rate table + transparent `2.5x` pass-through; keep dormant multi-provider adapters ready behind evaluation gates; fix `README.md` vs runtime scope (`DIR-05`) |
| **Operations & Monitoring** | **`0/20` confirmed 4-Pillar layers & unbuilt Prometheus/Grafana stack**; single-founder key-person risk | **High** | Build monitoring/alerting & run complete 4-Pillar + retained PG 18.6 backup-restore drill (`DIR-04`, `DIR-06`); hire fractional Security/Privacy/Legal & early Ops lead on pre-seed |
| **Claims & Reputation** | **Overclaiming production readiness or "fool-proof" success** (`2024` copy remnants) | **High** | Pre-release homepage/deck claims audit; label all unverified forecasts `Planning Hypothesis`; document limitations openly in Trust Center |

### 8.2 Pre-Business Validation Gates & Technical Release Gates

| Gate Category | Mandatory Pass Criteria (`Zero Exceptions Before Full Public Launch`) | Accountable Owner |
| --- | --- | --- |
| **1. Wedge & Usability (`Phase 081`)** | `15` observed onboarding sessions: **`>= 80%`** reach credible route within `15` minutes; `8/10` unassisted non-technical testers pass all `16` protocol tasks (`NON_TECHNICAL_USER_VALIDATION.md`) | Product / Research Lead |
| **2. Action & Demand Proof** | **`>= 40%`** activated users reach `Meaningful Action Outcome`; **`>= 30%`** eligible users connect outreach channel; **`>= 90%`** `2.5x` price comprehension; `20` direct 2-mo payers OR `3` paid Dutch incubator pilots | CEO / Growth |
| **3. Technical & 4-Pillar Suite** | Issues `#117` & `#181` closed; complete PG 18.6 backend, frontend, Playwright `@critical` runs green on clean `HEAD`; `20/20` (or documented N/A) 4-Pillar checks + Prometheus/Grafana + `promptfoo` AI safety pass; `LICENSE.txt`/`CONTRIBUTING.md` fixed | Technical Lead |
| **4. External Proof & Hetzner Ops** | All `4` external evidence JSONs (`deployment`, `provider`, `stripe`, `non_technical_user`) pass `validate_external_evidence.py` against exact 8 `sha256:` Hetzner digests; retained-backup PG 18.6 restore verified; `OPERATOR_SAFETY_STOP` cleared per verified capability | Security / Ops Lead |
| **5. Privacy, AI & Legal Sign-Off** | Dutch BV incorporation & IP assignments signed; GDPR DPIA, EU AI Act disclosure records, Stripe non-expiring wallet terms, VAT accounting policy, and `100%` commission-free referral policy approved by qualified counsel | CEO / Legal Counsel |

### 8.3 Cross-Repo Integration & Portfolio Boundaries

* **Portfolio Posture:** Within Noodzakelijk Online's portfolio, `001-Changepreneurship` is a **Standalone Commercial Flagship (Venture OS)**. There are **zero** upstream or downstream sibling repository integrations or consolidations (`Cross-Referenced Partner Repos: None`).
* **External Boundary Contracts:** External interactions are strictly delimited to: (1) **Groq API** (metered live LLM synthesis under user consent and token caps, with dormant adapters for OpenAI/Anthropic/Gemini/Mistral/Ollama isolated behind readiness guards); (2) **Stripe Checkout & Webhooks** (non-expiring prepaid wallet top-ups, refunds, disputes); (3) **User-Authorized SMTP / Future OAuth 2.0** (bounded external outreach behind `EMAIL_EXECUTOR_ENABLED`, suppression lists, and daily caps); and (4) **Optional MicroMentor-compatible API** (unconfigured in production Compose; `100%` commission-free under `2026-11-20 Q3: Y`). Any future cross-portfolio capability must treat `001`'s PostgreSQL 18.6 owner-scoped `VentureStateService` and `AccountErasureReceipt` privacy boundaries as authoritative and non-bypassable.
