# Technology, systems and architecture component

Status: implemented locally on 2026-09-23; production acceptance remains open.

## Purpose

Help founders make technology choices visible in the context of the venture:
what systems support the intended outcomes, which boundaries and dependencies
matter, and what should trigger a review. The Brain connects this information
to venture components; founders do not need to learn or select the internal
frameworks used to organize the reasoning. This follows Changepreneurship's
motto: **Venture-building simplified**.

## Founder-facing scope

The progressive English/Dutch flow has five groups and 23 topics:

1. Purpose and scope: outcomes, systems in scope, users and service boundaries,
   and technical constraints.
2. Design and dependencies: system components, architecture choices and
   rationale, technical conventions, and critical dependencies.
3. Information and integration: system connections, information flows and
   boundaries, information responsibilities, interoperability needs, and
   technology partners.
4. Delivery and operation: hosting/environment choices, release and change
   approach, observability, support and maintenance, and continuity assumptions.
5. Review and connections: technology cost context, design compromises,
   technology risks and constraints, and architecture review triggers.

Each group records a plan separately from a dated report, with group-scoped
evidence links and a reported state. Unknown, planned, reported in place,
change needed, mixed, and not applicable remain distinguishable; none is an
automatic approval or verified fact. Existing component relationships can be
reviewed without treating a link as evidence or silently creating/approving a
relationship.

## Internal Brain guidance

Three individually documented concepts are bound to their exact source-index
identities and the technology component's executed paths:

- Systems integration: surface purpose, boundaries, information
  responsibilities, dependencies and failure/change conditions.
- IT governance: surface decision ownership, constraints and review triggers.
- Technical debt: record the compromise, its possible consequence and the
  condition for reconsideration; do not invent a universal score.

Sources are limited to official primary documentation: [NIST SP 800-160 Vol. 1,
Systems Security Engineering](https://csrc.nist.gov/pubs/sp/800/160/v1/upd2/final),
[AWS Well-Architected Framework pillars](https://docs.aws.amazon.com/wellarchitected/2024-06-27/framework/the-pillars-of-the-framework.html),
and [AWS Well-Architected definitions](https://docs.aws.amazon.com/wellarchitected/2023-10-03/framework/definitions.html).
These sources inform internal prompts; they are not presented as a mandatory
framework, certification, legal standard, or evidence that the founder's
technology is safe or fit for purpose.

## Boundaries and remaining acceptance

This component does not inspect systems, validate diagrams or configurations,
test security/reliability/performance, calculate architecture or readiness
scores, authorize integrations, change supplier access, execute deployments or
releases, or guarantee continuity. Do not enter credentials, API keys,
vulnerability details, confidential contracts or personal data. Link only to
an approved protected source when appropriate.

Local automated tests and build evidence are recorded in
[`PRODUCT_RELEASE_PLAN.md`](PRODUCT_RELEASE_PLAN.md). Browser/API user-flow
acceptance, full backend suite, hosted CI, independent source review and
release/operator acceptance are separate open gates.
