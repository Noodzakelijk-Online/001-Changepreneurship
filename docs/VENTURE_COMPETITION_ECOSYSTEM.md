# Competition, substitutes and ecosystem

Original component 11 considers alternative ways of addressing a stakeholder's
need, together with the wider participants and conditions around a venture.
It is a founder-reported investigation, not automatic competitor intelligence,
a ranking, an exhaustive landscape or permission to publish claims.

## Original scope

All 24 original topics have separately addressable narrative answers:

| Area | Original topics |
| --- | --- |
| Alternatives | Direct competitors; indirect competitors; substitutes; internal customer solutions; doing nothing |
| Participants | Complementors; platforms; ecosystem actors; competitive groups |
| Competitor accounts | Positioning; capabilities; economics; strengths and weaknesses; market shares |
| Conditions | Entry barriers; exit barriers; switching costs; network effects; supplier power; buyer power; rivalry; threat of entry |
| Responses and opportunities | Competitive responses; white spaces |

Title, stakeholder job, comparison scope, observation method and limitations
provide context. Finding direction, dates and account-level evidence remain
separate from the narrative claims. An empty list does not establish an absence
of competition, and a described white space does not establish demand.

## Optional individual comparisons

An account can contain up to 50 `alternative_comparisons`. Each row has a unique
ID, a name, a declared role, a criterion, a description of the proposed offering,
a description of the alternative, a reported comparison, a source, observation
date and limitations. No row is downloaded or researched automatically.

Roles distinguish unknown, direct competitor, indirect competitor, substitute,
internal solution, doing nothing, complementor, platform and ecosystem actor.
They describe the role in this comparison, not an independently verified or
permanent classification of the organisation. Complementors and ecosystem
participants are not automatically rivals.

Comparison judgments distinguish unknown, similar, different and not comparable.
Different does not mean better. Row counts describe entered records only, not
market share, distinct companies, competitive intensity or completeness.
No ranking, winner, weighted score or financial outcome is calculated.

Partial rows can be saved. Missing details request more input; completed rows
still require review. Invalid types, unsupported keys, duplicate IDs and invalid
calendar dates fail validation without a partial write. A structurally valid
future observation date remains a draft with an evaluation error, following the
existing observation convention. Source descriptions and dates are declarations;
they do not verify the source or the comparison. Linked evidence belongs to the
account, not automatically to every claim in every comparison.

## Reviewed market context

`market_links` identify explicitly reviewed market records in the same owner's
venture. Their version basis includes the record, common component context and
applicability, with a distinct market type. The preview exposes the complete
normalized market account, optional estimate, evidence and underlying customer
condition before the founder acknowledges it.

Changed content requires a new acknowledgment. Current content can still have
unresolved source conditions. Deeper customer or problem changes propagate a
review condition without rewriting competition answers, versions or history.
Acknowledging an unchanged market does not repair its upstream evidence.
Optimistic concurrency protects the edited component, not an atomic transaction
across all source records; subsequent reads re-evaluate the dependencies.

Refresh errors, malformed successful responses and save conflicts must retain
drafts and existing links. Incomplete snapshots cannot be acknowledged.
Authenticated owner/venture scoping and private no-store/no-referrer policies
remain in force. The workflow does not contact competitors, call paid providers,
change permissions, initiate payments or publish anything.

## Existing data

Unknown top-level legacy inputs remain storage-only raw JSON for this component,
using the market component's preservation contract. Omitted fields retain their
saved values; explicit replacements retain their actual JSON types, including
null, objects, lists and booleans. This includes the normal full-draft UI echo.
Legacy extras do not enter new private knowledge selection or evaluation.

Known fields retain validation and replacement semantics. Omitting the entire
register preserves it; a submitted register replaces its items, and submitted
items are complete replacements. An omitted optional comparison list becomes
empty for that submitted item. Malformed saved registers or outer input
containers are preserved and blocked rather than silently normalized or repaired.
This is not an automatic recovery or semantic migration of historical data.

## Private knowledge provenance

Four authored references enrich five existing index rows: Competitor, Threat of
substitutes, Porter's Five Forces and Switching costs (the last appears in two
disciplines). Original IDs, names and discipline relationships stay intact.
References are private to the Brain; founder-facing controls use ordinary
questions. Selecting a reference is not proof of executing the complete method.

Definitions are concise paraphrases of the primary sources checked on
2026-09-20: [SBA's competitive analysis guidance](https://www.sba.gov/counseling/plan-your-business/)
and [Harvard Business School's Five Forces explanation](https://www.isc.hbs.edu/strategy/business-strategy/Pages/the-five-forces.aspx).
Questions, examples and software checks are Changepreneurship applications.
The explicit internal-solution and do-nothing categories broaden investigation;
they are not represented as independently established substitutes.

Execution is bounded to declared context and completeness checks, categorized
comparison records and reviewed dependencies. It does not perform a complete
industry analysis, measure force strength, validate competitor facts, infer
retention or approve restrictive practices.
