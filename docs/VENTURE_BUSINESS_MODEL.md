# Business model and value architecture

Original component 18 describes how the venture creates, delivers and sustains
value. It connects a proposed arrangement to reviewed offerings, keeping funding,
delivery, exchanges and responsibilities distinct. Descriptions are not proof of
profitability, enforceable obligations or operational readiness.

## Original topic coverage

All 21 original topics remain separate saved fields in each model:

| Progressive group | Original topics |
| --- | --- |
| Value architecture | Value-creation logic; value-delivery logic; value-capture logic |
| Activities and relationships | Customer relationships; key activities; key resources; key partners; channels; partner incentives |
| Costs and funding | Cost structure; revenue or funding streams; cross-subsidisation |
| Exchanges and platforms | Transaction structure; resource flows; information flows; money flows; platform sides; network effects; marketplace mechanics |
| Dependencies and observations | Risk allocation; business-model dependencies |

Additional fields record funding type and conditions, transaction parties,
delivery responsibility, dependency fallback, dated observations and evidence.
Commercial, non-commercial and mixed funding are distinct reported choices; no
grant or donation is presumed awarded. Platform-specific detail is optional for
ventures that do not use it. Missing answers can be saved as unfinished work.

## Declared exchanges

Each model can additionally describe up to 50 individual exchanges. A flow has a
stable identity, resource/information/money type (or unknown), sender, recipient,
description, condition and risk owner. These structured records supplement rather
than replace the three original narrative flow fields.

Incomplete flows remain saveable and receive explicit review conditions. An
exchange with the same sender and recipient requires clarification rather than
being rejected outright: an internal transfer may be legitimate. The names are
descriptions, not verified identities. No flow creates a payment, transfers data,
supplies a resource, sends a message or delegates contractual responsibility.
There is no implied currency, amount, balance, accounting entry or reconciliation.

The evaluator checks missing core value logic, activities, resources, channels,
relationships, funding context, participants, responsibilities and risk context.
Declared partners need incentive context; dependencies need a fallback account.
Platform and network-effect claims receive conditional context/evidence checks.
Text presence cannot determine whether those meanings are consistent or those
claims are correct. Complete structure is not demonstrated viability.

## Reviewed dependencies and preservation

An offering link belongs to the same owner and venture. Its readable snapshot
includes all offering fields, common context, applicability, evidence condition,
underlying value-promise condition and reported operational state. The review
basis is separated by record type and includes owner, venture, saved item and
common context. Changed content requires explicit acknowledgment of the new
snapshot. An offering reported as deprecating or retired continues to require
business-model review even when its withdrawal documentation is complete.

Problem, customer, value-promise and offering conditions are re-evaluated through
the dependency chain on reads. They can request a downstream review without
rewriting downstream answers, versions or retained history. Optimistic locking
protects the edited component, not an atomic snapshot transaction spanning every
linked record. A later related change is detected on the next read.

Omitting the whole register preserves its saved value. An explicitly submitted
register replaces its items; an explicitly submitted item is a full replacement,
so omitted exchange flows become an empty array. The editor retains the raw item
while editing and sends its existing flows. Malformed legacy values must remain
visible as unavailable for safe editing rather than being silently discarded.
Invalid submissions fail without a partial write. Failed refreshes, malformed
successful responses and version conflicts preserve unsaved drafts; source
acknowledgment is disabled until a complete readable snapshot is available.

For all five discovery components, an unreadable stored input container (invalid
JSON, null, a list or another non-object value) is not treated as an empty draft.
Compose and update reject writes, including unrelated common-field updates.
Reads replace a stale successful result with a blocked/malformed review without
altering the original stored bytes, version or history. A legitimate empty object
remains a writable new draft. This guard does not itself repair corrupted data.

Existing ownership checks, component-identity migration requirements, private
no-store responses and no-referrer policies continue to apply. No external
permission changes, provider calls or payment actions are part of this workflow.

## Private knowledge and provenance

Seven existing index concepts have concise authored definitions, original
questions/examples and explicit bounded applications: Value creation, Value
delivery, Value capture, Business Model Canvas, Revenue model, Multi-sided
platform and Network effects. Primary sources read on 2026-09-20:

- [Strategyzer: What is a business model?](https://www.strategyzer.com/library/what-is-a-business-model)
- [Strategyzer: Business Model Canvas public overview](https://www.strategyzer.com/library/the-business-model-canvas)
- [OECD: Understanding digital transformation, section 1.6](https://www.oecd.org/en/publications/going-digital-shaping-policies-improving-lives_9789264312012-en/full-report/component-6.html)
- [OECD: SMEs in the online platform economy, network effects](https://www.oecd.org/en/publications/the-digital-transformation-of-smes_bdb9256a-en/full-report/component-7.html)

These sources inform definitions, not reproduced diagrams, templates, paid
playbooks or copied commercial cases. Only actually executed bounded checks
receive private application metadata. Selecting a concept is not executing a
method. Non-commercial funding support is an explicit Changepreneurship extension,
not a claim that such funding is sales revenue. Founders see relevant questions
and actions, not the framework catalogue.

See [the release plan](PRODUCT_RELEASE_PLAN.md) for dated verification and remaining
scope. Local tests do not establish production acceptance.
