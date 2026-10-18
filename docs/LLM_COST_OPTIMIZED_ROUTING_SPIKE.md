# Cost-optimized model routing: design spike

**Scope:** Changepreneurship issue #48 (`[S3-08] Cost-optimized model routing`)
**Status:** Design proposal; no routing behavior or provider configuration changed.
**Review boundary:** Checked against the current metered-insights, pricing,
  credit, and provider-readiness code. Independent product/engineering review
  and owner approval are still required before implementation.

## Recommendation

Introduce a deterministic, policy-constrained model selector for metered AI
work. It may minimize the conservative quoted cost only among models explicitly
approved for the task's privacy, safety, capability, context, and quality
requirements. Unknown, stale, or incomplete model metadata must exclude a model;
there is no implicit provider fallback.

The first implementation should select one model before dispatch and make one
provider call. Do not add automatic quality escalation or cross-provider retry
until each attempt can be durably reserved, metered, settled, and reconciled.
An ambiguous timeout can still be billable, so retrying on another model without
attempt-level accounting could exceed both the user's cap and the reserved
credits.

## Current baseline

- `src/services/token_pricing.py` quotes conservative token bounds from one
  configured input/output rate pair (`LLM_INPUT_EUR_PER_M_TOKEN` and
  `LLM_OUTPUT_EUR_PER_M_TOKEN`); it does not identify a model-specific rate.
- `src/routes/ai_routes.py` meters the live insights path, reserves credits
  before dispatch, and currently pins the request to the Groq insights model.
- `src/services/insights_report_service.py` owns the live insights provider and
  model identity. Generic `LLMClient` calls are deliberately blocked for live,
  unmetered use. `provider_readiness.py` likewise authorizes only the current
  metered provider path.
- `CreditAccount.monthly_cap` is an owner-selected maximum. Routing must not
  bypass or silently raise this limit, and should report a no-call outcome if
  no eligible model fits the existing reservation policy.

## Proposed policy and request flow

1. A metered feature declares a versioned task profile: required output format,
   maximum input/output tokens, context window, safety class, data-handling
   class, latency ceiling, and the minimum evaluated quality tier. These are
   internal policy inputs, not choices or framework details shown to founders.
2. A server-owned, validated catalog lists exact provider/model identifiers,
   input/output rates, capability claims, context limits, allowed data class,
   evaluation version, availability status, and price-source/effective dates.
   Do not discover models dynamically at request time or trust client-supplied
   model names, prices, or capability claims.
3. Filter candidates by every hard requirement first. Missing credentials,
   unapproved retention/data terms, unsupported structured output, inadequate
   context, stale pricing, failed safety/quality evaluation, or the operator
   stop removes a candidate rather than weakening the requirement.
4. Estimate a conservative token bound for the exact prepared prompt and
   output limit. Compute each eligible candidate's cost from its own rates,
   then choose the lowest-cost eligible candidate; use a stable configured
   priority as a tie-breaker. Persist the catalog/evaluation version and the
   chosen provider/model with the durable billing receipt.
5. Reserve the credit amount before contacting the provider and re-check the
   user's monthly cap. If no eligible candidate exists or the reservation is
   denied, return a truthful no-result response with no provider call. Settle
   from the provider's reported usage; preserve the existing refund and
   reconciliation behavior for safe failures.
6. Apply the same output validation, consent, redaction, audit, request
   idempotency, and public-error rules regardless of the selected model. Keep an
   operator kill switch and a single-model pinned mode for rollback.

### Escalation is a separate decision

“Cheapest-capable first” is not permission to send the same founder content to
additional providers after an ambiguous failure. A later escalation phase needs
all of the following before it is safe:

- A durable attempt record per provider call, idempotency key, quote, usage,
  outcome, and settlement/reconciliation state.
- A conservative pre-dispatch budget that covers worst-case billable attempts
  under the configured retry limit, without exceeding the user's monthly cap.
- Retry classes that exclude policy blocks, invalid requests, authorization
  failures, consent changes, account deletion, and ambiguous outcomes unless
  the first attempt has been reconciled.
- A versioned, deterministic output-quality evaluator that does not expose
  founder data to another provider merely to improve style or preference.
- Explicit provider data-handling eligibility for every retry candidate.

Until these conditions and evaluation gates are met, use one selected model and
fail closed rather than escalating.

## Follow-up work if this proposal is approved

1. **Catalog and governance:** Define the supported task profiles, approved
   providers/models, authoritative rate source, price refresh/expiry policy,
   capabilities, data classes, and minimum quality evidence. Validate at
   startup/readiness without printing secrets or making provider calls.
2. **Deterministic selection:** Add a pure selector and unit tests proving
   cheapest eligible selection, stable ties, and exclusion on every missing or
   stale hard requirement. No network calls in selector tests.
3. **Metering integration:** Integrate one selected model with quote, credit
   reservation, cap enforcement, durable model identity, actual-usage settlement,
   idempotency, refunds, and reconciliation. Test that every denied/invalid
   selection has zero provider and ledger side effects.
4. **Evaluation and rollout:** Run a representative offline quality/safety,
   latency, and cost comparison across the exact candidate set; document sample
   limits and uncertainty. Roll out behind a disabled-by-default flag with
   canary thresholds and a tested pinned-model rollback.
5. **Escalation (separate ticket):** Only after durable attempt accounting and
   budget semantics are reviewed, propose bounded escalation and recovery
   behavior with fault-injection tests.

## Acceptance gates

Implementation must not start until the model/rate source, allowed data classes,
quality gate, and maximum reservation policy are approved. Before enabling it,
tests must show: (a) no ineligible model is selected; (b) quotes and actual
settlements are model-specific; (c) monthly caps are never exceeded; (d) no
provider contact occurs before durable reservation; (e) every ambiguous attempt
is recoverable without a duplicate charge or unreserved retry; and (f) the
operator can force the prior pinned model or stop all provider dispatch.

## Review notes

The proposal deliberately does not implement routing. It follows the existing
fail-closed metering boundary and records the key unresolved trade-off: retries
may improve availability, but only if all possible billed attempts can be
reserved and reconciled without widening the user's spending authority. The
codebase review is internal to this work session; it is not represented as an
independent review or an approved product decision.
