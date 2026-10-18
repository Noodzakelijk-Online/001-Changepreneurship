# Initiative, dependency and benefit review

## Founder experience

The `planning_projects_change` component offers five progressive groups:
purpose and intended benefit; scope, outputs and hand-off; dependencies and
capacity assumptions; people, adoption and change; and review and benefit
follow-up. It asks practical venture questions and reuses existing component
connections. Founders are not asked to complete a named project-management or
change framework.

## Brain behavior

The private knowledge layer maps source-checked project, portfolio, governance,
change-readiness, adoption and benefits-realization concepts to the evaluator.
Intended outcome, expected benefit, planned deliverable, reported state and a
later benefit observation remain separate. Each reported area, hand-off or
benefit observation requires its own date and scoped evidence; closure requires
a named post-handoff benefit owner. A current source means unchanged and
available under the platform's evidence rules, not independently verified.

When the dependencies-and-capacity group is in use, the Brain checks the
founder's existing priority rationale and capacity assumptions together. If
either is missing, it asks for that context in one plain-language next step.
This draws on a bounded decision-process concept internally, but does not label
the founder, infer a bias, compare or rank initiatives, or allocate resources;
it adds no new form fields. The Builder presents this next step in the selected
English or Dutch locale. The source-linked concept ID and explanatory framework
remain in private Brain context.

The component is a review and connection aid, not a work-management system. It
does not create tasks, assign or reserve capacity, approve or fund initiatives,
launch work, accept deliverables, notify participants, establish authority,
measure outcomes or independently verify benefit. A founder-reported closed or
handed-off state cannot prove that an expected benefit occurred.

## Source boundary

The internal prompts are based on the following PMI material, checked on
2026-10-14:

- [Benefits Realization Management](https://www.pmi.org/es-es/standards/benefits-realization)
- [Governance of Portfolios, Programs, and Projects](https://www.pmi.org/standards/governance)
- [Delivering project benefits: a practical plan for success](https://www.pmi.org/learning/library/delivering-project-benefits-model-overview-6904)

These materials inform review questions only. The product does not reproduce a
complete PMI method, promise universal applicability, or provide professional
project/programme governance advice.

## Verification

The focused backend test is
`changepreneurship-backend/tests/test_venture_planning_projects_change.py`.
It covers schema rejection, dated and source-scoped reports, closure versus
benefit, private concept routing, catalogue exposure and persistent component
composition. The 15 October 2026 focused planning, behavioural-knowledge and
architecture-service selection passes **33 tests**, including the priority
context check through the versioned compose API, its founder-facing next action
and private concept persistence. The localized next-action helper passes **2
focused frontend tests**, with targeted ESLint passing. These tests do not
establish decision-quality or user outcomes, PostgreSQL concurrency, hosted CI,
production behavior or independent operator acceptance.
