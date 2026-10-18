# Strategic choices, alternatives and decision review

Original component 14 records a founder's strategic intent, alternatives and
explicit choices. It checks completeness, sources and dependency conditions;
it does not rank options, prove strategic fit or execute a decision.

## Original scope and progressive entry

All 22 original topics remain individually addressable:

| Area | Original topics |
| --- | --- |
| Intent and scope | Strategic intent; target market; beachhead segment; geographic scope; product scope; customer scope; position in value chain |
| Direction | Competitive strategy; growth strategy; market entry strategy; build, buy or partner choices; make-or-buy choices; vertical integration choices |
| Priorities | Resource allocation; strategic priorities; sequencing; strategic trade-offs |
| Alternatives and review | Strategic options; contingencies; pivot triggers; abandonment conditions; strategic roadmap |

The English/Dutch editor begins with the decision question, accountable person,
intent and deliberate exclusions. Additional scope, alternatives, dependencies
and observations are progressively disclosed rather than presented as a list of
frameworks. Account observations, dates, findings and sources stay explicit.

## Alternatives and explicit selection

Each account can contain up to 50 `decision_options`, each with its own stable
ID, approach, expected outcome, sacrifices, resources, dependencies, risks,
reversibility, selection criteria and versioned evidence links. One option is
edited at a time. Structurally valid incomplete options remain saveable drafts.
An account's evidence does not automatically support its individual options.

`selected_option_id` records a single explicit preference, with a separate
selection reason and explanation when alternatives were not compared. The
system never chooses a winner, changes selection when other rows are removed,
infers approval or acts on a preference. No monetary opportunity-cost or
make-or-buy calculation is performed by this qualitative workflow.

A blank selection is a valid draft. A submitted nonempty selection must identify
one of that account's submitted options; otherwise the whole submission fails
with a structural validation error. The editor therefore requires the person to
clear or change their selection before removing the selected option. A saved
unresolved ID is displayed as unavailable, not silently replaced or erased.

## Decision conditions are not automatic triggers

Each account supports up to 50 `decision_conditions`. Each retains a condition,
intended decision, reported observation state, dated observation, source
description, uncertainty, owner, review date and independent evidence links.
Intended decisions are unknown, continue, reconsider, pivot and abandon.
Reported states are unknown, not observed, observed and mixed.

A watch condition can remain unknown without an invented observation or source.
Other reported states require their own dated observations and evidence. Neither
a reported occurrence nor a reached review date executes a pivot, abandonment,
purchase, external action or continuation. A deadline requests human review;
it does not change what was observed. Future or inconsistent dates require
review; impossible calendar dates are structural errors.

## One canonical dependency graph

`dependency_relation_ids` references up to 50 unique existing outgoing typed
connections of the same owner/venture's Strategic choices component. It does
not create a second graph or duplicate reviewed target snapshots. The existing
Review connections workflow remains authoritative for creating a connection,
inspecting its full current target and explicitly acknowledging changes.

The account picker preserves those references and shows current review
conditions. A malformed refresh retains the last list and draft, blocks new
selection and permits recovery. Submitted references to missing, malformed,
foreign or otherwise unavailable relations fail validation; historical
unavailable references stay visible until explicitly repaired or removed.

Dependency review propagates changed targets, deeper upstream review needs,
reported tensions and cycles without rewriting the account's history or choice.
Graph construction uses a base-only strategy evaluation with identity checks,
then enriches the normal review from the canonical graph. It must not recursively
construct another graph. A current reference means the recorded version and
review conditions are current, not that the decision is approved or correct.

## Evidence, concurrency and preservation

Account, option and condition links together have a maximum of 1,000 reference
occurrences per register. Repeated use counts toward that bound. Unique source
IDs are fetched once, but every reviewed version is checked. An outdated basis
rejects the complete save atomically. Direct and behavioural records retain the
existing eligibility policy; the external-environment-only desk-research
exception does not apply to strategy. Eligibility does not verify truth or
prove adequate support for the strategic decision.

The component's `base_version` fences concurrent edits, including canonical
connection edits. The connection UI preserves an unsaved analysis draft while
updating its base only when the original base is compatible. Upstream records
are re-evaluated on reads; they are not locked together in an atomic venture-wide
snapshot.

Unknown top-level inputs preserve their raw JSON types under the existing
storage-only compatibility contract. Known submitted registers and rows use
complete replacement semantics. Malformed saved containers are preserved and
blocked, not silently normalized. No migration, provider call, payment,
permission grant, publication or deployment is introduced.

## Private knowledge and provenance

Four authored concept definitions enrich six original index rows: Strategic
choice, Strategic trade-offs, Opportunity cost (two disciplines), and
Make-or-buy decision (two disciplines). Exact index identities remain intact.
The Brain receives the bindings privately; founders receive plain-language
questions and specific review actions, not framework names or scoring claims.

Definitions are concise paraphrases of primary sources read on 2026-09-20:
[Harvard Business School's strategy explanation](https://www.isc.hbs.edu/strategy/Pages/strategy-explained.aspx),
[the Federal Reserve Bank of St. Louis on opportunity cost](https://www.stlouisfed.org/publications/page-one-economics/2019/10/01/money-and-missed-opportunities),
and [OpenStax's make-or-buy discussion](https://openstax.org/books/principles-managerial-accounting/pages/10-3-evaluate-and-determine-whether-to-make-or-buy-a-component).
Questions, synthetic examples and bounded software checks are authored
applications, not copies or complete implementations of those methods.
They do not impose shareholder-return objectives on social/nonprofit ventures,
identify the economically best alternative or establish a viable strategy.

See the [release plan](PRODUCT_RELEASE_PLAN.md) for dated candidate verification
and the remaining full-product and production-acceptance scope.
