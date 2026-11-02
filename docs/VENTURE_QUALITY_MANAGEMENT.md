# Quality, consistency and improvement

Updated: 2026-09-23. This component records what a venture expects, plans,
reports and reviews about the quality of its product or service. It is a
founder-facing record, not a certification, compliance determination or release
approval.

## Scope

The original twenty topics are retained as separate descriptive inputs:

- **Expectations:** quality policy, objectives, customer requirements, product
  and service standards, and acceptance criteria.
- **Preparation:** quality assurance, testing, verification, validation, and
  supplier quality.
- **Checking and response:** quality control, defect management, customer
  complaints, and quality records.
- **Learning:** corrective action, preventive action, root-cause analysis, and
  continuous improvement.
- **Oversight:** quality audits and management review.

These labels describe internal concepts. The app presents staged questions in
plain language and does not require a founder to select or apply a named
framework. The Brain keeps planned work separate from reported outcomes,
associates sources with their own subject area, and connects the record to
existing venture components when selected. A link is a reference, not proof or
approval.

The two source-defined concepts currently surfaced in the internal knowledge
catalogue are quality assurance and quality control. The distinction is
paraphrased from [ASQ's overview of quality assurance and quality control](https://asq.org/quality-resources/quality-assurance-vs-control):
assurance concerns planned, systematic activity intended to provide confidence
that requirements can be fulfilled; control concerns operational techniques
used to fulfil requirements and check results. This is a limited explanatory
source, not an imported standard or certification rule. It was checked on
2026-09-23.

The Brain binds these concepts only when the matching assurance or control
area is active. Other quality areas—such as direction, improvement or
oversight—still receive their generic review checks, but are not presented
internally as quality-assurance or quality-control applications.

## Evidence and review boundaries

- A plan is not a reported result. A reported effective state needs a dated,
  scoped observation and separately linked source material.
- Evidence links are limited by subject area; one area cannot inherit another
  area's sources. The Brain can report whether a linked source is available or
  current, but does not claim that a source proves its description.
- Unknown, planned, reported, mixed, change-needed and not-applicable states
  remain distinguishable. Invalid status values, dates, identities or
  cross-scope source references fail closed.
- Independent reviews and audits are recorded as reports; the app does not
  independently conduct an audit or verify conformity.
- The component does not calculate defect rates or quality scores, certify a
  quality system, confirm conformity, resolve causes, carry out improvements,
  or authorize product release.
- Existing component connections are shown for review, never created
  automatically. Changes to connected records require explicit review.

## Local verification boundary

The source-level contract is covered by `tests/test_venture_quality_management.py`
and `changepreneurship-enhanced/src/lib/qualityManagementReview.test.js`. Local
test and browser results, plus limitations on full-suite, provider, deployment
and independent acceptance, are recorded in the latest
[product release plan](PRODUCT_RELEASE_PLAN.md).
