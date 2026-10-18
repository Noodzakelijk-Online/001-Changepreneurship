# Value promises and positioning

This component implements the original component 16. It describes proposed value
for a particular stakeholder, not a certified benefit or permission to advertise.
The private Brain uses methods to organize the questions and review conditions;
founders are not asked to complete a named business-framework curriculum.

## Original topic coverage

Every original topic remains a separate answer within each saved value promise:

| Progressive group | Original topics |
| --- | --- |
| People and promise | Target stakeholder; stakeholder job or desired outcome; value promise |
| Benefits | Functional, economic, emotional, social and impact benefits; pain relievers; gain creators |
| Position and alternatives | Differentiators; points of parity; points of difference; positioning statement; category position |
| Claims and support | Reason to believe; supporting proof; brand promise; claims; claim substantiation |
| Tests and observations | Value-proposition tests |

A name, comparison context, test stage, hypothesis, method, measurement, decision
rule, observed result, declared finding, observation/review dates and source links
make those topics actionable. Partial answers can be saved without being treated
as a completed analysis. Multiple promises remain separate; one is edited at a time.

## Connections and review

Each promise can cite reviewed customer-group snapshots from the same owner's
venture. The preview includes the saved group and its common component context.
Selecting a group is not an acknowledgment: the founder explicitly reviews the
displayed version. Changed content requires renewed review. Underlying problem
changes or weak/changed sources can require review even if the customer snapshot
itself did not change. No linked record is silently rewritten.

Both customer and problem fingerprints include their saved item, four common
context fields, applicability, owner, venture and record type. A change only to
common problem context therefore invalidates its prior acknowledgment and flows
through customer review to the promise. Older item-only problem acknowledgments
remain stale until explicitly reviewed against the readable expanded preview.
Malformed previews cannot be acknowledged; refresh errors retain existing drafts.

Evidence links reference the existing ledger. A current source means it remains
available, unchanged and within the applicable review conditions; it does not
establish that it substantiates every claim made in a narrative. Source relevance,
independent truth, representative demand, causation and legal sufficiency are not
automatically determined.

The evaluator checks missing promise/context details, missing comparison/support,
declared contradictory or mixed findings, dates, test stage, and the condition of
linked people and sources. A planned or running test is not an observed result.
Filled text is not scored for semantic fit. Actions request human review or the
next observation; they do not change confidence, claim market fit, publish a claim,
execute an experiment or authorize launch.

## Persistence and recovery

The existing authenticated component compose/update paths store `value_register`
under component inputs. Omission preserves an existing register. Invalid structure,
ambiguous identities and unavailable links cannot silently discard stored values.
Optimistic source-record versions protect writes. A stale customer/source snapshot
uses the linked-evidence conflict path: inspect, explicitly acknowledge and retry
without quietly rebasing the source record. A changed source-record version needs
separate source review.

Acknowledgment concerns an inspected snapshot, not a transaction locking all
customer, problem and evidence records. A concurrent related-record change after
the write-time check can require review on the next read. The existing unique
component-identity migration is a prerequisite; the workflow does not repair an
unmigrated database containing duplicate component records.

## Private knowledge and source boundary

Six individually documented concepts have private, versioned bindings to bounded
checks: Value proposition, Value Proposition Canvas, Positioning, Points of parity,
Points of difference and Assumption testing. Application scope describes the
checks actually executed, not full automated implementation of the literature.

Definitions are concise paraphrases; examples, questions and implementation
boundaries are original. No source diagram, paid article or template is reproduced.
Sources checked 2026-09-20:

- [OpenStax, customer-oriented value promises](https://openstax.org/books/principles-marketing/pages/1-1-marketing-and-the-marketing-process).
- [Strategyzer, customer profiles and value mapping](https://www.strategyzer.com/library/the-value-proposition-canvas).
- [OpenStax, product positioning](https://openstax.org/books/principles-marketing/pages/5-6-product-positioning).
- [Harvard Business Review, publisher summary of parity/difference and comparison context](https://store.hbr.org/product/three-questions-you-need-to-ask-about-your-brand/R0209F). Only the public publisher summary was used, not the paid article.
- [Strategyzer, test hypothesis, method, measure and decision criterion](https://www.strategyzer.com/library/validate-your-ideas-with-the-test-card).

The [release plan](PRODUCT_RELEASE_PLAN.md) records actual verification and the
remaining wider scope. Source checking is not expert certification, production
acceptance or evidence that a founder's venture will succeed.
