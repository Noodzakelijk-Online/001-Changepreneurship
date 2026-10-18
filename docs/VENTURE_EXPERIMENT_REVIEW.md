# Observed-test review

The assumptions/evidence component can now review a completed test with a binary
desired outcome. This is an optional analytical path, not a replacement for
interviews, documents, qualitative research or an experiment register.

## Founder workflow

In Venture Builder, select Market → Assumptions, evidence and scenarios. The
ordinary four component answers remain available. Expand **Review a completed
test (optional)** to add six facts:

| Input | Meaning and validation |
| --- | --- |
| `experiment_total` | Total observations, integer 1–1,000,000. |
| `experiment_successes` | Desired outcomes, integer 0–total. |
| `experiment_target_percent` | Minimum target selected beforehand, strictly between 0 and 100; at most six decimal places. |
| `experiment_source` | Owner-provided source reference, 1–2,000 characters. It is not fetched or independently verified. |
| `experiment_scope` | Population, period and desired-outcome definition, 1–2,000 characters. |
| `experiment_design` | Explicit `exploratory` or `fixed_random_independent`; no default attestation. |

The stronger sampling declaration means random independent observations with
target, sample size and stopping rule fixed before seeing the outcomes. Choose
exploratory when these conditions do not hold or are uncertain. Declaring them
does not prove they actually held.

The existing versioned compose endpoint persists the inputs and result. Leaving
all six blank, or omitting all six, removes the current numeric result and applied
analysis provenance. Manual evidence, notes and history survive. Partial inputs
produce corrective field errors and a blocked action, never a computed answer.

## Decisions and boundaries

- Exploratory data yield the observed rate and a sampling-review action, with
  no estimated population interval.
- The declared fixed design permits a private two-sided approximate 95% Wilson
  interval, following [NIST's proportion interval method](https://www.itl.nist.gov/div898/handbook/prc/section2/prc241.htm).
- An interval wholly above the chosen target calls for review before increasing
  commitment; wholly below calls for revisiting the assumption or offering. An
  interval crossing or touching the target is inconclusive.
- Internal comparisons use unrounded Decimal values. Displayed limits round
  outward to three decimal places; the observed percentage rounds to three.
- Every completed numeric review remains `needs_review`. It never increases
  confidence, establishes an operating status, certifies evidence, authorizes
  launch, infers causation, or establishes wider market demand.
- [OpenStax's sampling guidance](https://openstax.org/books/introductory-statistics-2e/pages/1-2-data-sampling-and-variation-in-data-and-sampling)
  informs the distinction between an observed sample and a defensible wider claim.

Source-checked Sample, Sampling bias and Confidence interval units include
individual definitions, formula applicability/scope, questions, examples,
prerequisites, relationships and source provenance. Their private application
bindings describe only the branch that ran. They do not turn source-checking
into independent verification of founder data.

## Integration and verification boundary

Changes to the test inputs invalidate the relevant evidence/feedback foundation
report's basis while preserving the report for review. Identical recomposition
does not invalidate it. Stale version writes remain rejected.

The UI places the action immediately after the decision, uses a non-currency
metric explanation, and keeps detailed interpretation collapsible. The
unverified-data/launch caution stays visible. Backend validation and browser
regressions cover both numeric and non-numeric paths; see the current
[full-goal audit](VENTURE_ARCHITECTURE_GOAL_AUDIT.md) for actual test evidence.

Not implemented here: persistent preregistration that verifies when a target was
chosen, raw-observation ingestion/deduplication, a multi-experiment registry,
evidence expiry, sequential or multi-arm experiments, multiple-testing control,
causal inference, expert statistical review, and production-provider acceptance.
These remain part of the broader objective where applicable; the optional
count-based review does not substitute for them.
