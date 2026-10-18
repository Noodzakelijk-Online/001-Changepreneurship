# Market, category and demand

Original component 10 connects a venture's market account to explicitly reviewed
customer records. It distinguishes an estimated opportunity, access constraints
and observed behaviour. None of these is automatically proof of demand or a
permission to launch.

## Preserved original scope

All 22 original topics remain separately addressable. The compound size topic
has three narrative answers; optional numerical estimates do not replace them.

| Progressive group | Original topics |
| --- | --- |
| Market scope | Market definition; category definition; market boundaries; market segments |
| Size and estimates | TAM, SAM and SOM (three distinct scopes); market size; growth rate |
| Demand patterns | Demand drivers; demand constraints; buying frequency; market maturity; seasonality; geographic variation; customer concentration |
| Access and category | Market accessibility; route-to-market availability; pricing norms; market standards; category language |
| Observations and opportunities | Market evidence; adoption curve; emerging opportunities |

Additional questions record observed demand, its method and limitations, finding
direction, observation/review dates and evidence. A declaration of support is an
interpretation, not independently verified market fit. Existing phase-three
market notes and evidence-strength heuristics are not imported as market facts.

## Comparable estimate contract

Each market account can optionally hold one `market_estimate` object. The total,
serviceable and obtainable amounts share one declared unit, population, geographic
boundary and time period. A source, method and assumptions describe how the
figures were obtained. The common context is a founder declaration: software does
not establish that its wording is semantically comparable or its source is true.

Units distinguish people, organisations, transactions and currency. Counts and
monetary values are not interchangeable. Monetary amounts use one explicit
three-uppercase-letter currency label; the application does not verify the label
against a currency registry, perform conversions or fetch prices. Population
subsets and access limits are described in the separate scope answers.

Amounts are canonical unsigned decimal strings without redundant leading zeros,
at most 1,000,000,000,000,000 with six fractional places. Empty means unknown,
not zero. Signs, exponents, separators,
non-finite values and JSON numeric/boolean values are rejected. Fractional counts
can represent estimates; they must not be mistaken for discrete measured people.
Partial estimates can be saved. Missing context or amounts suppresses ratios.

For fully described, ordered estimates, `obtainable <= serviceable <= total`, the
backend calculates serviceable/total, obtainable/serviceable and obtainable/total
percentages with decimal arithmetic and two-place half-up rounding. A zero
denominator yields no percentage and requests review. An invalid hierarchy
suppresses the ratios. These are arithmetic shares of entered estimates, not
measured market share, sales, adoption, growth or a validated forecast. Records
are never summed: overlapping populations must not be silently double-counted.

## Dependencies and preservation

Customer links require an explicit review of the full saved customer snapshot,
common component context, applicability, evidence and underlying problem
condition. Links are owner/venture/type scoped. Changed source content requires
a new acknowledgment; current content with unresolved source conditions still
requires review. Upstream problem changes can trigger a market review without
changing market answers, component version or history.

Omitting the entire register preserves it. A submitted register replaces its
items; submitted items are complete replacements, so omitting the optional
estimate yields an empty object. The editor retains raw saved values, including
malformed legacy data, rather than normalising corruption away. Explicit null,
unsupported shape and unknown nested keys fail validation without a partial
write. Unreadable stored input containers are blocked by the shared preservation
guard, including common-field-only updates. This does not automatically repair
corrupted data.

Failed loads, malformed successful responses and conflicting saves must retain
draft answers and reviewed links. Optimistic concurrency protects the edited
component; it is not an atomic lock across every dependency. The next read
re-evaluates linked conditions. Authentication, ownership, private no-store and
no-referrer response policies remain unchanged. No provider, payment, permission
grant, launch or publication action is executed.

For this market component, unknown top-level legacy fields remain storage-only
raw JSON. Omitted fields retain their saved values; explicitly supplied values
replace them without coercion, including null, booleans, lists and objects. This
also covers the normal UI echo of a complete saved draft. These fields do not
enter the new private knowledge selection or market calculations. Known common
fields and the register retain their existing validation/replacement contracts;
this is not an automatic semantic migration or deletion mechanism.

## Private knowledge provenance

Five existing concepts receive bounded, authored definitions and examples:
Total Addressable Market, Serviceable Available Market, Serviceable Obtainable
Market, Market segmentation and Market potential. Their exact original index
identities remain intact. Sources read on 2026-09-20:

- [SBA market research guidance](https://www.sba.gov/counseling/plan-your-business/), market research section.
- [DARPA TCSP: Determining Market Size](https://www.darpa.mil/sites/default/files/attachment/2024-12/TCSP-Info-Sheet-Determining-Market-Size-082124.pdf), a public awardee guide, not official government policy.
- [USAID CII: Discerning Demand (2023)](https://beamexchange.org/documents/5832/2303_Discerning-Demand_A-Guide-to-Scale-driven-Product-Development-and-Introduction.pdf), original report hosted by BEAM Exchange, sections 1.1–1.2.

The USAID report discusses health-product introduction; keeping estimates,
constraints and observations separate across other venture types is an explicit
Changepreneurship application, not a claim of universal forecast validity. No
medical decision method, commercial template or paid method has been reproduced.
Only executed bounded checks receive private application metadata. Reference
selection alone is not method execution. Founder-facing results show questions,
conditions and next actions rather than the private framework catalogue.

See the [release plan](PRODUCT_RELEASE_PLAN.md) for actual verification evidence
and remaining work. This contract does not establish production acceptance.
