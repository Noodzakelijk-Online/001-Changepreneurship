# Operations and delivery system

Original component 26 connects intended work to capacity planning and scoped
reports of delivery. Its bounded local regression gate passed on 20 September
2026. Verification details and remaining work belong in the
[release plan](PRODUCT_RELEASE_PLAN.md); this contract is not a release certificate.

## Scope and record boundary

One record is either an operational arrangement or a scoped delivery case.
An arrangement describes how work, resources and responsibility are organized;
a delivery case records one intended or reported delivery. Neither executes an
order, reserves capacity or establishes recipient acceptance.

All 21 original topics remain separate editable fields:

- Production, service delivery, fulfilment and scheduling.
- Capacity, demand planning, resource planning and work allocation.
- Facilities, equipment, maintenance, inventory and logistics.
- Delivery confirmation, operational controls and exception handling.
- Operational documentation, productivity, cost control, operational performance
  and continuous improvement.

Progressive sections keep the initial questions short while preserving partial
answers and making existing optional answers visible. Framework names and
private reasoning sources stay behind the founder-facing guidance.

The canonical dependency is the venture's value-stream/process component.
Changed or unresolved upstream records need review; a new connection review
cannot clear their own unresolved conditions. Supply-chain/procurement and
quality management remain separately scoped components, not capabilities implied
by mentioning inventory, logistics or controls here.

## Plans and observations

Resource availability, delivery, recipient acceptance, maintenance, operational
control and improvement each retain their own reported state. Unknown is a valid
draft state. A schedule does not prove allocation, delivery does not establish
acceptance, and internal approval of process documentation proves neither.

Observation details activate context, dated-source and limitation checks even
when the associated state is unknown. Observations cannot be future-dated;
intended work and review dates may be future plans. A due date requests attention
without scheduling reminders, making a purchase or changing a state elsewhere.

Recipients and acceptance criteria remain distinct from the accountable party
and delivery description. Maintenance planning does not certify equipment safety.
Reported controls and improvements do not prove effectiveness or causation.

## Optional bounded calculations

All quantities belong to a declared output unit, resource/work scope and reporting
window. Missing optional quantities remain unknown, never implicit zero. Inputs
are bounded decimal strings, not executable formulas or locale-dependent numbers.
Accepted quantities range from zero through 1,000,000,000,000,000, with at most
six fractional digits and a decimal point. Signs, exponents, grouping commas,
leading zeros, booleans and non-finite numbers are rejected. Ratios are rounded
half-up to two decimal places; a displayed `0.00` rate can therefore represent
a small positive rate. The shortfall retains its exact supported precision.

| Calculation | Preconditions | Meaning and limits |
| --- | --- | --- |
| Planned shortfall = max(demand − capacity, 0) | Comparable declared scope, demand basis and planning assumptions | Uncovered planned volume; not overdue actual orders |
| Planned load % = 100 × demand / capacity | Same planning context and positive capacity | Scenario load, not observed resource utilization; zero capacity has no ratio |
| Reported output per work hour = output / hours | Positive work hours, own dated current source, measurement method and limits | Scoped reported labor output rate; zero output is valid; not quality, causal improvement or an individual's performance score |

The planning and observation calculations are independent. A valid capacity
comparison cannot repair an unsupported output observation, establish delivery
or mark a recipient as having accepted the result. Noncanonical or inconsistent
server metrics must not be displayed as trustworthy calculations.

## Persistence and safety

- Use existing owned venture/component versions, evidence versions and canonical
  dependency relations; do not create a separate operations graph.
- Retain partial drafts, unknown legacy fields and malformed historical raw
  content. Invalid input does not replace a valid prior record.
- Concurrent component edits and changed evidence fail atomically. Inputs,
  versions, previous review and history remain available for recovery.
- Publish only fresh allowlisted evaluation fields, not cached top-level claims,
  private knowledge identities or inferred execution authority.
- Plans, scheduling text, work allocation, inventory/logistics descriptions,
  controls and improvements never dispatch, buy, reserve resources, alter stock,
  operate equipment, send messages, or mutate accounts, consent or credits.
- Compose, update, history and dependency review do not prepare, approve, enqueue
  or execute external actions. URLs, filenames and instructions entered into
  descriptions are inert data, not fetched or evaluated.

## Private knowledge provenance

Four exact supplied index identities have narrow authored applications. The
source checks concern their definitions, not the truth of a founder's reports:

- [IBM capacity planning](https://www.ibm.com/think/topics/capacity-planning)
  supports capacity and capacity-planning context. The bounded comparison above
  is original application logic, not an IBM planning algorithm.
- [APQC supply-chain forecasting](https://www.apqc.org/resources/blog/what-supply-chain-forecasting-0)
  supports the demand-planning distinction between anticipated demand,
  assumptions and observations. No benchmark target or member dataset is used.
- [BLS labor productivity](https://www.bls.gov/k12/productivity-101/content/what-is-productivity/what-is-labor-productivity.htm)
  supports output relative to work hours. Only that narrow labor-rate application
  is implemented under the broader productivity index entry; total-factor
  productivity and national real-output indexes are not implemented.

These public articles were read on 20 September 2026. Definitions, questions and
synthetic examples are original concise applications; no article, diagram,
template or licensed dataset is reproduced. Source presence does not itself
constitute an applied binding: the matching evaluator branch must execute.
Production planning, scheduling and inventory concepts remain index-only unless
separately documented and implemented.
