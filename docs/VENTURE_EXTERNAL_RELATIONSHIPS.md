# External relationships — scope and source boundaries

Updated: 2026-10-14. Implemented locally; live and production acceptance remain open.

The External relationships component helps a founder keep one organization-to-
organization or institutional relationship legible: purpose and boundaries,
each side's reported contributions, governance, arrangement observations,
dependencies, possible adverse impacts and review or transition plans. It
connects this record to related venture components and distinct evidence scopes.

It is deliberately distinct from:

- **Stakeholder system:** people and groups who may be affected by the venture.
- **Supply chain:** specific sourcing, procurement, supplier and delivery cases.
- **Business model:** value exchanges and economic arrangements.

The private brain uses the relational-view lens to prompt attention to
relationship-specific assets, knowledge-sharing routines, complementary
resources or capabilities, and governance. These are possible mechanisms, not
a quality score, evidence of mutual benefit, or a promise that an alliance will
create value. The component does not expose named frameworks to the founder.

## Evidence and status boundaries

Proposed or selected counterparties are not reported-active relationships.
Planned arrangements are not evidence of an executed agreement. A reported
relationship or arrangement needs its own dated observation and scoped source;
the system preserves the report but does not independently verify it or
determine legal effect. The form asks for summaries, not contract text or
personal contact profiles. There is no automatic personal-data scanner, so
free-text answers must remain organization-level and non-sensitive. It does not
authorize outreach, agreement execution, funding, access, or delivery.

Possible adverse impacts are prompts for human review, not a due-diligence,
compliance, suitability, or legal assessment. OECD guidance describes
risk-based due diligence covering actual and potential impacts in operations,
supply chains, and business relationships; applicability and required action
depend on the organization and context. See the [OECD due-diligence guidance](https://www.oecd.org/en/topics/sub-issues/due-diligence-guidance-for-responsible-business-conduct.html).

## Source-backed internal concept

The internal `venture_relational_view` concept connects the component to three
exact index records for “Strategic alliance.” Source context: the [Copenhagen
Business School Research Portal chapter abstract](https://research.cbs.dk/en/publications/the-relational-view/)
and the [EBSCO article abstract for Dyer and Singh (1998)](https://openurl.ebsco.com/contentitem/doi:10.2307/259056).
The abstracts describe four potential sources of relational rents; the
application here turns those into neutral prompts about contributions, sharing,
dependencies and governance. It does not assert that any specific relationship
has those characteristics.

## Verification boundary

The local source catalogue now imports 159 source-checked concepts across 179
of 2,454 exact MBA index records; 2,275 records remain index-only. Python syntax
compilation and the knowledge-catalogue import were verified locally. Focused
backend tests are present but were not run in this environment because pytest
and Flask-SQLAlchemy are unavailable. Frontend focused and full-suite test
results are recorded in the release plan. Hosted CI, live API behavior,
deployment, source-owner review, legal review and release acceptance remain
open.
