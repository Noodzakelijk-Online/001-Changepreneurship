# Economic model: scenarios and declared arrangements

Original component 19 covers transaction and sustainability mechanics. Its
existing exact, single-offering monthly calculator remains distinct from the
new arrangement register. A declaration is not a payment, a forecast is not
actual profit, and a favorable calculation does not establish demand.

## Original topic inventory

All 32 topics remain separately addressable; none is replaced by a composite
score or a compulsory course in financial frameworks:

- Pricing basis, charging unit, usage unit, metering method and cost aggregation.
- Markup, margin, price floors and ceilings, minimum charge and free allowances.
- Discounts, commissions, rebates, refunds and partner economics.
- Prepayment, wallet or credit balance, payment methods, payment timing,
  billing frequency, invoicing, payment terms and credit risk.
- Tax and VAT, currency and revenue recognition.
- Unit economics, contribution margin, break-even point, customer acquisition
  payback, subsidies/donations/grants and economic sustainability.

Progressive entry separates pricing/usage, costs/adjustments, payment terms,
accounting scope and sustainability/observations. Each arrangement has its own
identity, owner, finding, explanation, dates and sources. An incomplete record
remains a draft, not a reason to discard a valid numeric scenario.

## Arithmetic boundary

The six existing inputs describe one offering unit, one currency and one month:
unit label, currency, unit selling price, unit variable cost, monthly fixed
costs and monthly sales units. Exact decimal strings avoid a JavaScript floating
point round trip. The five outputs retain their established meaning:
contribution per unit, revenue, variable costs, operating result and minimum
whole units needed to cover the stated costs.

For example, a price of 20, variable cost of 8, fixed costs of 1,000 and volume
of 100 yield an operating result of 200 and a break-even volume of 84 whole
units. This is not a cash-flow, tax, financing or demand-validation model.
Zero or negative contribution retains its explicit warning and special cases.

Narrative terms never silently enter this calculation. Discounts, tax,
commissions, grants and partner payments must not be inferred from prose or
summed across arrangements. Arrangement currency does not overwrite scenario
currency, and no exchange rate is assumed. A valid scenario and an uncertain
arrangement can coexist without presenting either as verified fact.

Calculated outputs are server-owned. Ordinary record edits cannot inject a
replacement calculation, and saved calculations are checked against the exact
scenario contract before being displayed. Changing the scenario through the
record editor invalidates its results: reading the page does not silently
publish a new calculation. An explicit analysis is required. Unrelated metadata
and narrative-only changes retain an unchanged valid scenario and manual notes.

## Review boundary

Usage-based declarations need distinguishable usage and charge units, a
measurement method, conversion and aggregation context. Cost-plus declarations
need a defined cost base and unambiguous markup interpretation. A total cost
multiplier, percentage added to cost and percentage margin are not synonymous.
Funding conditions and the distinction between promised and received support
stay explicit; neither a promise nor a recorded receipt is independently
verified by the application.

Sources and existing outgoing component connections retain owner and version
boundaries. Selecting a connection is not acknowledging a changed target.
Clock-driven review needs are distinct from concurrent-edit conflicts. An
upstream change requests reconsideration without rewriting historical inputs.
Malformed legacy containers must not be silently normalized into empty data.

Tax/VAT and revenue-recognition entries record the founder's stated policy,
scope, uncertainty and sources. They are not jurisdiction-specific advice,
compliance certification, journal entries or permission to invoice.

## Private reasoning and platform separation

Two narrowly documented pricing concepts supplement the three existing
arithmetic bindings. Usage-based pricing relates charges to usage; the concise
definition was checked against [Stripe's usage-based billing documentation](https://docs.stripe.com/billing/subscriptions/usage-based).
Cost-plus pricing adds a specified adjustment to unit cost; its concise
definition was checked against [Monash Business School's dictionary](https://www.monash.edu/business/marketing/marketing-dictionary/c/cost-plus-pricing).
Both source bodies were read on 2026-09-20. Diagnostic questions, synthetic
examples and software limitations are authored applications, not imported
vendor instructions or complete theoretical implementations.

The platform's own attributable token-cost multiplier of 2.5 is separate from
the founder's venture model. This extension does not change platform pricing,
add subscription tiers, call payment providers, meter real usage, spend credits,
create invoices or execute refunds. It also does not automatically satisfy the
venture's sustainability foundation.

This expands an already specialized component, so it does not increase the
specialized-component count. See the [release plan](PRODUCT_RELEASE_PLAN.md)
for dated verification and remaining full-product obligations.
