# Growth, change and continuity choices

## Founder-facing purpose

This component helps a founder describe a chosen direction for a venture or a
defined activity. Growth is optional: the record may instead concern
maintaining, adapting, pivoting, pausing, recovering, transferring, winding down
or closing. The founder describes the venture's current phase in their own
terms; the system does not assign a universal lifecycle stage.

The progressive English/Dutch register captures scope, the desired change,
reasons and review conditions, an indicative sequence and horizon, capacity and
investment considerations, operating-model changes, dependencies, affected
stakeholders, quality or impact guardrails, continuity/handover and an
accountable review role. A separate reported-transition or reported-review
record needs a date, finding, explanation and current evidence. A plan is not a
report that the change happened.

## Brain boundary

The private knowledge overlay connects only explicitly relevant records to
bounded, source-checked concepts. The founder sees the venture question and its
review context, not the background framework list. The system does not calculate
a growth rate, set targets, forecast performance, score readiness, classify a
venture or industry stage, rank or recommend a path, trigger financing, select
a successor, authorize a transfer or closure, execute a transition, or verify
the outcome. Formal legal, tax, employment, financing and transaction choices
need qualified human advice.

Growth paths differ by venture purpose and context. The OECD's 2025 SME report
describes varied scale-up pathways and transformation needs; its 2021 report
also treats growth as heterogeneous. Lifecycle research cautions against
assuming one deterministic stage sequence. These sources inform questions, not
predictions or obligations:

- [OECD, *Unleashing SME Potential to Scale Up* (2025)](https://www.oecd.org/en/publications/unleashing-sme-potential-to-scale-up_ea948a58-en.html)
- [OECD, *Understanding Firm Growth: Helping SMEs Scale Up* (2021)](https://www.oecd.org/en/publications/understanding-firm-growth_fc60b04c-en.html)
- [Organization life-cycle models: a design perspective (2021)](https://doi.org/10.1186/s41469-021-00090-7)

## Local verification and remaining acceptance

Six focused backend tests cover enum/schema boundaries, plan/report separation,
dated current-evidence requirements, future dates, internal source bindings and
owner-scoped versioned draft persistence. They pass in the combined
scaling/physical-footprint/ownership selection (18 tests). Three frontend
regression files pass 24 tests; targeted ESLint passes. These are local checks,
not proof of production behavior. A focused interactive browser/API journey for
this component, PostgreSQL acceptance, hosted CI, deployment and operator
acceptance remain open.
