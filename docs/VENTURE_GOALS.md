# Goals, observations and decision conditions

Local implementation, 2026-09-06. Full venture architecture and production
acceptance remain incomplete. This is component 3 of the supplied objective,
not a replacement for the other 43 components.

## Founder workflow

Open **Venture Builder → Foundation → Goals, objectives and outcomes**.
Add a goal, identify its owner, horizon, priority, target date and review date.
Choose a measured target or a dated milestone. Define what is measured and
which population, period and collection method apply.

Numeric goals retain baseline, target, unit, direction and latest observation.
The gap is actual minus target. For percentage indicators the gap is reported
in percentage points; it is not a relative percentage change. Missing actuals
stay missing. No trend or expected pace is inferred from one observation.

Milestones retain planned and reported completion dates. A reported result
dated after its target triggers a timing review, not an on-time success claim.

Decision conditions and component connections are collapsed. Capture success,
failure, continue, pivot and stop conditions, plus the rule for conflicting
priorities. A founder can report a triggered condition with a reason. The Brain
prioritizes stop/pivot reports and dated review issues, but does not execute a
shutdown, pivot, commitment or launch.

Goals can depend on other goals. Unknown, duplicate and cyclic dependencies are
rejected. Unresolved prerequisites propagate regardless of list order. Within
the same urgency, declared priority and target date determine the next goal.
Strategic, operational, financial, customer, product, impact and capability
categories and long-term, next-stage and current-cycle horizons are supported.

## Sources and persistence

Select up to 20 evidence-register sources per goal. Selection binds each
source's ID and reviewed content digest. Available options are loaded on
demand in 50-record keyset pages through the existing foundation-source API.
A changed digest must be acknowledged explicitly. Failed source loading keeps
existing selections and the unsaved draft.

Both component compose and generic update enforce source ownership, venture
mapping, shape and version checks. Catalogue reads reevaluate dates and source
condition from current records without rewriting the saved report or history.
Changed, expired, weak, undated or unavailable sources remain review issues.
Current source condition is not proof of relevance, validity or sufficiency.

The structured `inputs.goal_register` contains `trade_off_rule` and up to 50
`goals`. Stable goal IDs, typed text fields and relationship lists are validated
by `venture_goals.validate_register`. Partial answers can be saved and are
returned with field-level errors. No calculation raises evidence confidence,
operating applicability or launch authorization. Standard component versions
prevent stale writes; the existing component history retains its last 30
snapshots. A complete longitudinal observation/decision history remains future
work, not an implied feature of this increment.

## Private knowledge

Eight original, source-referenced entries now support this work: Goal,
Objective, Target, Key performance indicator, Milestone, Baseline, Variance
analysis and Management control. Applied knowledge bindings record exact scope
and source provenance privately. The founder response does not expose the
internal framework catalogue.

Sources checked for these entries:

- [OpenStax: goals and outcome statements](https://openstax.org/books/principles-management/pages/17-4-goals-or-outcome-statements).
- [OECD results-management glossary, 2023](https://www.oecd.org/content/dam/oecd/en/publications/reports/2023/06/glossary-of-key-terms-in-evaluation-and-results-based-management-for-sustainable-development-second-edition_2767e14e/632da462-en-fr-es.pdf), baseline p21, objective p44, KPI p47 and target p59.
- [PMI: milestone terminology](https://www.pmi.org/learning/library/time-management-9094).
- [OpenStax: variance analysis](https://openstax.org/books/principles-managerial-accounting/pages/8-5-describe-how-companies-use-variance-analysis).
- [OpenStax: planning and control](https://openstax.org/books/principles-management/pages/17-2-the-planning-process).

Definitions are compact original paraphrases; scenarios, questions and software
rules are authored applications, not imported textbooks or universal thresholds.

## Required database upgrade

The browser test exposed a pre-existing initialization race: four concurrent
catalogue requests could create 176 component rows instead of 44. Reads and
writes then selected different copies. The repair adds partial unique indexes
for both the default (`venture_id IS NULL`) and explicit venture scopes, and
uses explicitly targeted SQLite/PostgreSQL conflict-safe inserts.

Migration `20260906_01_component_identity.py` follows `exact_credit_reversals`;
the new head is `component_identity`. Stop application writers and back up the
database before applying the normal upgrade workflow. Existing SQLite startup
does **not** retrofit these indexes. An unmigrated insert now fails closed.

The migration locks before duplicate preflight and aborts if any duplicate
identity exists. It never deletes or chooses a winner. Reconcile existing
duplicates with a preserving, owner-reviewed recovery procedure before retrying.
No production or existing user database was migrated in this increment.
The synthetic browser databases were retained, including the first one
that reproduced duplicates, for diagnosis; no original report was deleted.

## Verification and open gates

The source picker can refresh a fully loaded list. Refreshing retains selected
versions; changed content still requires explicit acknowledgment. A failed
refresh preserves the displayed sources and selected links. The goal selector
has an explicit accessible label. Malformed historical nested values render
with a repair warning instead of crashing. This is a display-only projection:
editing a title does not silently clear unrelated malformed source/owner data,
and server validation still refuses an invalid draft. Records with invalid
identities or unrepairable shapes require a preserving operator repair; the UI
does not automatically delete them. Legacy goals lacking a structured register
are reevaluated as needing input instead of retaining a stale ready result.

Regression tests live in `test_venture_goals.py`, `test_component_identity.py`
and `test_component_identity_migration.py`. They cover comparisons, dates,
prerequisites, private knowledge bindings, read-time reevaluation, optimistic
versions, four concurrent independent SQLite connections, uniqueness in both
scopes, clean migration round trips and duplicate-preserving refusal.

The isolated browser suite is `playwright/tests/venture-goals.spec.js`, tagged
`@goals`. It requires an explicit loopback `GOALS_API_BASE`, creates synthetic
accounts, forwards all page API requests only to that server, and does not use
the default development proxy's backend. It is not silently treated as generic
CI acceptance without this test environment.

PostgreSQL runtime/migration/concurrency acceptance remains open: the local
Docker engine returned HTTP 500 while listing containers. SQLite proof is not
PostgreSQL proof. Also open: multiple measurements per metric, independently
validated collection methods, automatic interpretation of free-text conditions,
broader cross-component actions and the complete production/provider/payment
release gates. The current implementation requests founder review honestly.
