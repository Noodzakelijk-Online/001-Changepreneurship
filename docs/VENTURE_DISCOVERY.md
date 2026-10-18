# Problem and customer discovery

The Brain now has two structured, founder-facing registers: `problem_register`
for `problem_opportunity`, and `customer_register` for `customer_system`.
Each stores at most 50 independently identified cases. The interface works on
one case at a time, with five collapsible question groups. Partial answers are
saveable; a reported finding is never independent validation or launch approval.

## Scope and source

The original instruction's 21 problem topics and 28 customer topics are mapped
individually in `src/data/discovery_fields.py`. Needs/pains/gains and willingness/
ability to pay have distinct fields. Users, beneficiaries, buyers, decision makers,
economic buyers, budget holders and payers remain separate roles that may overlap.
The coverage test transcribes the original topic lists rather than merely testing
their counts. This is inventory and persistence coverage, not complete semantic
reasoning for all 49 topics.

Eight individually sourced concepts now inform concrete conditional checks:
problem statement, root-cause analysis, problem validation, customer discovery,
jobs to be done, customer pain point, customer gain and buying centre. Sources,
definitions, application limits and examples remain private Brain knowledge.
The founder sees questions, source conditions and review actions, not framework IDs.
In particular, paired cause/symptom fields are checked for presence; the system
does not prove a causal relationship or automatically establish market demand.

## Persistence and links

Both compose and generic update validate the register shape, dates, choices,
unique IDs and bounded text. Invalid shapes are rejected without silently
dropping rows. Omission preserves an existing register; explicitly submitting
`items: []` deliberately clears it. Missing optional choices mean `unknown`.
An explicit invalid choice or null list is not silently normalized.

Evidence links identify same-owner, same-venture ledger records and their reviewed
content hashes. Customer problem links identify a saved problem and a hash of
its reviewed item, four common context fields (current state, desired state,
accountable owner and key assumption), applicability, owner, venture and record
type. Changed hashes return conflict (409);
unavailable/foreign references return validation failure (400). Component writes
also require the existing optimistic `base_version` contract.

Reads re-evaluate linked source dates, source strength, availability and content,
and propagate changed problem/source conditions to customer review. Reads do not
rewrite saved answers or history. An unchanged but expired source can remain in
a saved draft as stale; it does not count as current evidence. Current direct
sources still do not prove the reported interpretation.

The UI requires explicit acknowledgment before replacing a changed problem/source
version. Failed writes retain the draft. Malformed legacy rows stay intact;
ambiguous IDs and malformed link fields are disabled instead of editing hidden
duplicates or silently deleting unrenderable data. No automatic legacy repair
or deletion is provided.

Problem previews show normalized saved details, common context, applicability
and source condition before acknowledgment. Invalid preview types or choices
disable acknowledgment; failed refreshes preserve the last loaded facts and the
unsaved draft. Historical item-only acknowledgment hashes remain stale until
explicitly reviewed. Reads never silently replace them with the expanded hash.
Changing common problem context propagates through customer review into linked
value promises even when those downstream answers are unchanged.

409 responses retain the existing `VENTURE_COMPONENT_CONFLICT` error code and
include `conflict_kind`: `linked_evidence` permits correcting a reviewed reference
and retrying with the unchanged component base version; `component` requires
reloading the saved analysis. Unknown or missing conflict kinds remain fail-closed.
Neither source review nor a catalogue refresh clears an existing component conflict.

## Review limits

Review prioritizes reported contradictions and mixed findings, then problem-link
condition, source condition, dates and missing detail. Commercial funding checks
separate willingness from ability to pay. Noncommercial/mixed funding requests
review of the funding route. Every result remains `needs_input` or `needs_review`,
with `launch_authorized: false`; composition does not raise confidence or establish
validated fit. No provider call is required for these deterministic checks.

This adds two substantive workflows, not a complete 44-component Brain. The
remaining component-specific analysis, semantic relationships and contradictions,
full lifecycle, independently reviewed knowledge and operator acceptance remain
in the [release plan](PRODUCT_RELEASE_PLAN.md).
