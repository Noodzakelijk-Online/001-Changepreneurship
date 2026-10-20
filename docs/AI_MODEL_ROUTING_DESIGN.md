# Cost-optimized model routing — design spike

Status: proposed design; implementation and model-price approval not yet
authorized. Related: GitHub issue #48.

## Current state

- The metered Insights Report path uses one provider (`InsightsReportService.PROVIDER`)
  and one default model (`llama-3.3-70b-versatile`). It reserves credits before
  dispatch and requires reported usage for settlement.
- `token_pricing.py` accepts one global input and output rate. Those values are
  not keyed by provider/model, so the application cannot currently compare the
  cost of candidate models honestly.
- `LLMClient` has a provider fallback chain, but its generic `generate` method
  refuses live unmetered provider calls. That chain does not implement
  model-tier routing for the metered report endpoint.
- Model authorization, provider health, safety stops, exact cost receipts, and
  credit settlement already exist. Routing must preserve those controls; it
  must not create a second unmetered path.

## Proposed behavior

Add a deterministic router only to an explicitly opted-in, metered task path.
For each request, construct a finite candidate set from server-owned
configuration. A candidate is eligible only when all of the following hold:

1. Its provider and exact model identifier are allowlisted and enabled.
2. Current, operator-approved input/output prices are present for that exact
   provider/model pair; missing, stale, invalid, or ambiguous rates make the
   candidate ineligible.
3. Its declared context, output, structured-response, tool, language, and data
   handling capabilities satisfy the request.
4. It is compatible with the request's data classification, consent, region,
   retention, safety and operator-stop requirements.
5. Its worst-case quoted cost fits the remaining user-authorized budget.

Select the least expensive eligible model for the task's predeclared quality
class. Do not infer a task's stakes from free text alone. Keep an explicit
`standard` or `high-assurance` class for work that needs stronger validated
quality or review; cheapest does not mean capable when the task fails a quality
or safety requirement.

## Retry and escalation rules

- Initially, route once. Do not automatically escalate after a completed but
  unsatisfactory answer: there is no calibrated, task-specific quality signal
  that can safely authorize an extra paid generation.
- A future fallback may retry only a bounded, explicitly classified failure
  when the provider confirms no billable generation occurred. Treat timeout,
  connection loss after dispatch, and unverified usage as ambiguous: do not
  silently call another model.
- Before enabling multiple attempts, reserve the maximum cost of all possible
  attempts (or a rigorously tested staged reservation) and settle each provider
  receipt exactly. Refund only when no billable usage is evidenced. The request
  must stay within one user-scoped credit transaction and one disclosed limit.
- Record provider, exact model, price-table version, eligibility result,
  attempt number, usage, quoted/settled cost, and fallback reason in the
  existing server-side usage/audit record. Do not place prompts, answers, or
  secrets in routing diagnostics.

## Configuration and governance

Use a reviewed, versioned server-side model catalogue rather than client
selection. Each entry needs exact provider/model ID, input/output EUR per
million-token rates, effective timestamp/source, context and output limits,
supported features, eligible data classes/regions, and availability status.
Prices must be refreshed from the authorized provider account before effective
use. A price change must create a new catalogue version and a regression
fixture; no public/production model is enabled by this design document.

## Delivery sequence and acceptance

1. **Catalogue and quote tests:** validate exact model/provider keys, price
   provenance and freshness; prove unknown/stale prices fail closed and quotes
   use the selected model's rate.
2. **Deterministic selection:** use fake candidates to prove capability and
   privacy exclusions happen before cost sorting; the lowest-cost eligible
   model wins; equal-cost tie-breaking is stable; no provider is contacted by
   selection tests.
3. **Metered single-attempt integration:** route one approved task through the
   existing reservation/settlement path; verify the receipt identifies the
   selected provider/model and the correct model-specific quote. Verify
   operator stops, insufficient balance, missing usage, and provider errors
   remain fail-closed.
4. **Evaluation before quality escalation:** build a representative Dutch and
   English task set with correctness, completeness, safety, privacy, and
   latency measures. Human review sets per-task quality floors. Only then may a
   separately reviewed ticket enable bounded model escalation.

No live provider call, automatic model fallback, new model price, user-facing
model selector, or change to production secrets is part of this spike. The
implementation should remain disabled until catalogue prices and task-specific
quality floors have an accountable operator approval.

## Recommended follow-up tickets

- #48.1: versioned, provenance-backed provider/model catalogue and exact quote.
- #48.2: deterministic capability/price router for the metered Insights path.
- #48.3: offline quality evaluation and human-approved task floors; separately
  decide whether bounded quality escalation is warranted.

