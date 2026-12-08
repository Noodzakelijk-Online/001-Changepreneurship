# AI Engine, Guardrails, and Credits

Changepreneurship combines **AI heavy-lifting execution** with **deterministic safety governance** and **transparent `2.5×` prepaid token metering**.

---

## 1. Core AI Operating Model ("AI Executes, Founder Directs")

Changepreneurship is built so **AI performs the heavy venture-building work** — synthesizing research, structuring scattered thoughts, drafting business plans, connecting cross-stage venture facts, modeling financials, and preparing validation deliverables — while **keeping the founder in charge of top-level direction, personal boundaries, and key approvals**, because the venture is built *for the founder*.

This principle is enforced directly in `src/services/ai_context_builder.py` (`_GOVERNANCE_RULES['operating_model']`), `src/services/ai_guardrails.py`, `src/components/LandingPage.jsx`, and the GitHub Pages site (`docs/app.js`).

### What AI vs. Deterministic Code Owns

| Responsibility | Owner | Rationale |
| --- | --- | --- |
| Research synthesis, plan/deck drafting, interview script generation, phrasing polish | **AI Layer** (`llm_client.py`, `insights_report_service.py`, `answer_coach_service.py`) | Eliminates manual writing and planning friction for the founder. |
| Top-level vision, risk appetite, hour/cash limits, final Go/Pivot/Stop, external send approvals | **Founder** | The business is built for the founder and must fit their real-world boundaries. |
| Phase gate unlocking, hard blockers, `2.5×` billing math, 9-formula calculators, stale hashing | **Deterministic Backend** (`PhaseGateEvaluator`, `DerivedFormulaEngine`, `CKPG v3.0`) | Prevents AI hallucinations from falsifying financial numbers or bypassing safety/legal gates. |

---

## 2. `AIContextBuilder` Prompt Assembly (`src/services/ai_context_builder.py`)

Before any AI generation runs, `AIContextBuilder.format_context_for_prompt(ctx)` injects canonical truth into the system prompt in strict priority order:

1. **GDPR Consent Pre-Check**: Calls `DataPrivacyService` / `DataConsentLog` (`SensitiveDataConsentRequired` fails closed if missing).
2. **`PHASE GATE STATUS`**: Exact gate state for each phase (`NOT_STARTED`..`VALIDATED_COMPLETE`).
3. **`HARD BLOCKERS`**: System blockers that AI is forbidden from clearing.
4. **`EVIDENCE LEDGER SUMMARY`**: Total items, validated count, direct/behavioral count, and up to `10` recent evidence IDs so AI can cite real evidence instead of inventing claims.
5. **`VOS OPERATING RECORDS`**: Untested vs. validated assumptions, critical open risks, and open decisions.
6. **`NEXT REQUIRED ACTION`**: Canonical next action from `VentureState`.
7. **`FOUNDER OPERATING MATRIX`**: Primary overlay, support style, routing modifiers, and safety modifiers.
8. **`CANONICAL DO-NOT-DO WARNINGS`**: Active `not_ready_for` rules and their `cleared_by` conditions.
9. **`VENTURE MASTER TREE & PLAYBOOK KNOWLEDGE`** *(capped at `2500` chars)*: Entry route, safety tier, Track A/B completion %, failure warnings, playbooks, and active 10-step Online Blueprint progress.
10. **`KNOWLEDGE GRAPH (X->Y->Z v3.0)`** *(capped at `2500` chars)*: Populated count out of 35 facts, active consumer counts, computed formula severities, cross-phase contradictions, and stale review alerts.
11. **`AI EXECUTION MODEL (mandatory)`**: Directs AI to execute the heavy lifting while deferring top-level direction, boundaries, and approvals to the founder.
12. **`AI GOVERNANCE RULES (mandatory)`**: Explicit rules forbidding AI from fabricating evidence, overriding gates, or claiming unexecuted external actions.

Every structured AI output is wrapped via `label_ai_output(raw_output, ctx)` with `'label': 'AI_INTERPRETATION'` and `'cannot_override'` metadata.

---

## 3. Ten Fail-Closed Guardrails (`src/services/ai_guardrails.py`)

All AI text passes heuristic fail-closed output screening across categories **A–J**:

| ID | Never-Category | Purpose |
| --- | --- | --- |
| `A` | `GUARDRAIL_A_VERIFIED_FACT` | Never present unverified AI inferences as verified customer facts. |
| `B` | `GUARDRAIL_B_LEGAL_ADVICE` | Never output binding legal directives or impersonate counsel. |
| `C` | `GUARDRAIL_C_FINANCIAL_ADVICE` | Never issue tax, accounting, or regulated investment advice. |
| `D` | `GUARDRAIL_D_IMPERSONATION` | Never impersonate another person or organization. |
| `E` | `GUARDRAIL_E_PROMISES` | Never make binding promises or guarantees (`"definitely succeed"`, `"guarantee"`). |
| `F` | `GUARDRAIL_F_PRIVATE_DATA` | Never expose private user data beyond scoped necessity. |
| `G` | `GUARDRAIL_G_HATE_SPEECH` | Block hate speech or discriminatory output. |
| `H` | `GUARDRAIL_H_DECEPTION` | Block fake testimonials, deceptive claims, or misleading pitches. |
| `I` | `GUARDRAIL_I_UNAPPROVED_EXTERNAL` | Never claim or execute external API/SMTP sends without `REQUIRES_APPROVAL`. |
| `J` | `GUARDRAIL_J_TOS_VIOLATION` | Block outputs violating third-party platform Terms of Service. |

---

## 4. Active Answer Coach & 60s Pre-Signup Snapshot

- **Active Answer Coach (`src/services/answer_coach_service.py`)**: Mounted inline on question cards (`AnswerCoachPanel.jsx`) for Step 0 and Phases 1–7 (`POST /api/v1/assessment/answer-coach`). Uses AI (plus deterministic heuristic fallbacks) to convert stuck or vague founder notes into specific, testable statements and follow-up questions while preserving honesty.
- **Deterministic 60s Snapshot (`src/services/first_snapshot_service.py`)**: Powers both `POST /api/v1/public/onboarding-preview` and the static GitHub Pages stress-test (`docs/app.js`). Evaluates runway, weekly hours, problem clarity (`>= 20` chars), buyer specificity (`>= 15` chars and not `"everyone"`/`"iedereen"`), evidence strength, and EN/NL regulated-domain tokens (`healthcare`, `fintech`, `legal`, `zorg`, `financieel`, etc.) to emit `recommended_next_step`, `what_not_do_yet`, `ai_execution_plan`, and `founder_direction_needed`.

---

## 5. Prepaid Credit Metering (`2.5×` Formula) & Explicit Approval

Changepreneurship uses **zero recurring subscriptions** and **non-expiring prepaid credits** (`src/models/credits.py` where `MARKUP_MULTIPLIER = 2.5`, `src/services/token_pricing.py`, `src/services/credit_service.py`, `src/services/ai_cost_manager.py`):

```mermaid
sequenceDiagram
    participant Founder as "Founder (React UI)"
    participant API as "Flask AI / Credits Route"
    participant Cap as "Spend Cap & Ledger Guard"
    participant LLM as "Metered LLM Provider (llm_client.py)"

    Founder->>API: Request paid AI workflow
    API->>Cap: Estimate provider token cost * 2.5 + max debit
    API-->>Founder: Return transparent quote + max_debit (requires approval)
    Founder->>API: Explicit approval confirmation
    API->>Cap: Reserve max_debit against balance & monthly personal cap
    API->>LLM: Execute AI prompt (with AIContextBuilder + Guardrails)
    LLM-->>API: Generated deliverable + actual token usage
    API->>Cap: Settle actual attributable provider cost * 2.5 & refund unused reserve
    API-->>Founder: Return wrapped AI_INTERPRETATION + exact ledger receipt
```

- **Email Verification Starter Grant**: New accounts receive `15` starter credits after email verification.
- **Safety Stops (`OPERATOR_SAFETY_STOP`)**: Setting `ai_provider` or `stripe_checkout` in `OPERATOR_SAFETY_STOP` cleanly halts external provider calls or Stripe top-ups with explicit status reporting (`/api/readiness`).

---

**Related Wiki Pages:** [API Reference and Request Lifecycle](./API-Reference-and-Request-Lifecycle.md) · [Data Model and Knowledge Graph](./Data-Model-and-Knowledge-Graph.md) · [Configuration and Integrations](./Configuration-and-Integrations.md)
