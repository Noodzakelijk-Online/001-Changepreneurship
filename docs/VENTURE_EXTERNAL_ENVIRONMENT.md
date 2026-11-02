# External environment and signals for review

Original component 12 records the external conditions relevant to a venture.
It separates reported observations from possible future developments and from
the decisions a person might take. It is not an external monitoring service,
forecast, legal opinion or automatic risk response.

## Original scope

All 18 original topics remain individually addressable:

| Area | Original topics |
| --- | --- |
| Public context | Political environment; public policy; legal and regulatory developments; industry standards; geopolitical risk |
| Economic context | Economic environment; macroeconomic conditions; interest rates and inflation; labour market conditions |
| People | Social and demographic change; cultural factors; social attitudes |
| Systems and surroundings | Technology developments; infrastructure; environmental conditions; climate risk |
| Possible changes | Scenario drivers; early-warning indicators |

Title, geographic scope and time horizon establish the account's scope.
Jurisdiction, observation method and limitations provide further context.
Describing policy, regulation or standards requests jurisdictional context;
the software does not determine which obligation applies. Findings, dates and
account sources remain separate from the narratives.

## Individual watch plans and observations

Each account supports up to 50 optional `early_warning_signals`. The editor
shows one selected signal, progressively separating the watch plan, reported
observations and possible response. Fields retain the driver, indicator, watch
condition, observation, dates, source description, limitations, possible
consequence, proposed response and responsible person.

Reported states are unknown, not observed, observed and mixed. A complete watch
plan can remain unknown without an actual observation, observation date or
source. Partial structurally valid plans save as drafts. Other reported states
need their own dated observation, source description and linked evidence.
Not observed is a scoped report, not proof that an event cannot happen.

Every signal has its own versioned evidence links. The account's sources do
not automatically support its signals. For this component only, declared desk
research can qualify as current source context alongside direct and behavioural
records. AI research and indirect records remain weak support. This policy does
not verify the publisher, research quality, observation or source sufficiency,
and does not change the stricter source policy of other discovery components.

Reaching a review date requests reconsideration, never changes the reported
state and never executes a response. Future observations and review dates
before observations remain saveable but require correction or review. Invalid
calendar dates, unsupported keys, bad types and duplicate IDs fail atomically.
No probabilities, aggregate risk scores or validated/approved status are inferred.

## Reviewed dependencies and safe refresh

Typed `market_links` reference explicitly reviewed, same-owner/venture market
accounts. Their basis includes common context and applicability. The full
normalized market preview includes the estimate and underlying source condition.
Changed content requires explicit acknowledgment. Customer/problem conditions
propagate as review needs without rewriting environment history or answers.
Optimistic concurrency protects the edited component, not an atomic lock over
all upstream records; later reads re-evaluate dependency conditions.

Each source link checks ownership, venture and exact version. There are at most
1,000 total account-plus-signal reference occurrences per register, including
repeated use of the same source. Fetching unique IDs once does not skip any
version comparison. An occurrence with an outdated reviewed version rejects the
entire submission; a time-expired source with unchanged content remains saveable
but requires review.
The editor reports the limit without trimming records or preventing removal.

The shared source picker validates the complete public source shape and bounded,
descending pagination. A failed or malformed successful refresh retains the
draft and existing list but blocks selecting or acknowledging sources until a
successful recovery. Request identity and cancellation prevent responses from
an old signal editor replacing the current editor's source state.

## Preservation and privacy

Unknown top-level environment inputs retain their raw JSON types under the
existing market/competition storage-only contract. Omission and full-draft echo
preserve objects, lists, null and booleans. Explicit replacements remain explicit;
extras do not enter the new knowledge selection or evaluation.

Known-field validation is unchanged. A submitted register replaces its items;
submitted items are complete replacements, so an omitted optional signal list
becomes empty for that submitted item. Invalid saved outer containers or
registers are preserved and blocked rather than silently repaired. No data
migration, permission grant, external provider call, payment or publication is
performed. Authenticated scoping and private no-store/no-referrer policy remain.

## Private knowledge and provenance

Three authored references enrich four original rows: PESTEL analysis, Scenario
planning (two disciplines) and Key risk indicator. Exact master-index identities
remain intact. Framework names and internal execution bindings stay in the Brain;
founders receive ordinary questions and specific next actions.

Definitions are concise paraphrases of sources read on 2026-09-20:
[CIPD's PESTLE factsheet](https://www.cipd.org/uk/knowledge/factsheets/pestle-analysis-factsheet/),
[UK Government Office for Science's scenario guidance](https://www.gov.uk/government/publications/futures-toolkit-for-policy-makers-and-analysts/the-futures-toolkit-html)
and [COSO's 2010 key-risk-indicator paper, pages 1–7](https://www.coso.org/_files/ugd/3059fc_6b2928dffbdf481dbf32971b3e9b9c85.pdf).
Questions, synthetic examples and software checks are Changepreneurship's own
bounded applications, not reproductions of those methods or templates.

Execution checks declared context, plan completeness, temporal consistency and
source conditions. It does not perform a complete environmental scan, generate
full scenarios, validate an indicator's predictive performance or establish
current economic, regulatory or environmental facts.
