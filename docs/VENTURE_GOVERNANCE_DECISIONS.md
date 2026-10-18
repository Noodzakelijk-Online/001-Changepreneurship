# Venture governance and decision records

## Purpose

The `governance_decisions` component gives a founder one progressive place to
describe how this venture scopes decisions, assigns roles, reviews its work and
records reported decisions. It links these accounts to related venture
components so the founder can see how governance choices interact with
strategy, ownership, goals, stakeholders, external relationships and planned
change.

The end-user workflow asks about the venture and its roles; internal frameworks
and concept mappings stay in the Changepreneurship knowledge layer. It does not
require a board or committee, prescribe a universal startup structure or
collect named-person profiles.

## Records and review boundaries

The register separates six topics: scope and principles; decision roles and
escalation; oversight and accountability; an individual decision record;
implementation observations; and review and learning. Each reported area has
its own date and source links. A plan is not treated as evidence that the
arrangement exists. A reported decision is distinct from its implementation,
which requires a separate dated report and source. Related component links use
the existing, versioned component-relationship mechanism.

Evaluation is a review prompt, not a determination. It does not establish legal
authority, ownership, fiduciary duties, decision validity, compliance,
governance effectiveness, execution, or consent. Local legal requirements and
formal instruments depend on venture form and jurisdiction and must be checked
with a qualified adviser. Current linked sources mean only that a selected
source record remains current in the app; they do not prove its interpretation.

Free text is intended for venture-level roles and organizational practices.
The interface warns against personal profiles; it does not claim an automatic
personal-data scanner. It excludes legal-validity and authority scores,
framework-name assignments, and execution or approval controls.

## Internal knowledge scope

The internal, source-linked concepts are `venture_governance_design`,
`venture_decision_rights` and `venture_startup_governance`, mapped to three exact
index records. A differently named corporate-governance index row is not
silently conflated with the general governance concept. These are supporting
knowledge for the component, not concepts the founder must select. No governance
formula or score is calculated.

The source boundary is the [G20/OECD Principles of Corporate Governance
2023](https://www.oecd.org/en/publications/g20-oecd-principles-of-corporate-governance-2023_ed750b30-en/full-report/component-8.html).
The principles are used as general guidance for clear responsibility,
accountability, oversight and review, not as local legal rules or a mandatory
structure for every venture. Governance arrangements vary by jurisdiction,
entity and context.

## Local validation boundary

Focused backend tests cover progressive schema and source groups, planned versus
reported states, separate decision and implementation evidence, future dates,
knowledge binding and a versioned component write. Frontend tests cover schema
acceptance, recoverable malformed fields, source-group preservation and
component-connection metadata. Passing local tests does not establish hosted
API, database, authentication, deployment or release acceptance.
