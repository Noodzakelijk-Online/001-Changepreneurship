import { isValueStreamsReview } from '../../lib/valueStreamsReview'
import { VALUE_STREAMS_COPY, VALUE_STREAMS_ENUMS, VALUE_STREAMS_LABELS } from '../../lib/valueStreamsCopy'
import { StrategyDependencyReview } from './StrategyDependencyLinks'
const COPY = {
  "en": {
    "needs_input": "More information needed",
    "needs_review": "Review needed — no operational approval",
    "current": "Current recorded sources — not verified process performance or authority",
    "unlinked": "No sources linked",
    "unavailable": "Source unavailable",
    "changed": "Source changed since review",
    "stale": "Source is out of date",
    "undated": "Source dates need review",
    "weak": "Source does not establish direct support",
    "sources": "Evidence for this process record",
    "inspect": "Inspect this record’s own sources",
    "dateUnknown": "Date unknown",
    "missing": "Conditions to revisit",
    "next": "Suggested next review",
    "evidence_links": "Source references",
    "dependency_relation_ids": "Connection references",
    "record": "Declared scope and timing",
    "document": "Reported document review — not authority to operate",
    "observations": "Reported work — separate from intended design",
    "control": "Reported checks — no effectiveness verified here",
    "exception": "Reported exceptions — no response executed",
    "automation": "Declared automation — no connection or authorization",
    "improvement": "Proposed change and reported result",
    "notSet": "Not specified",
    "ended": "The declared effective period has ended. Review it; the process has not been retired automatically.",
    "due": "The human review date has been reached. No task, reminder or notification has been triggered."
  },
  "nl": {
    "needs_input": "Meer informatie nodig",
    "needs_review": "Herbeoordeling nodig — geen operationele goedkeuring",
    "current": "Actuele vastgelegde bronnen — geen geverifieerde procesprestaties of bevoegdheid",
    "unlinked": "Geen bronnen gekoppeld",
    "unavailable": "Bron niet beschikbaar",
    "changed": "Bron gewijzigd sinds beoordeling",
    "stale": "Bron is verouderd",
    "undated": "Brondata vragen herbeoordeling",
    "weak": "Bron toont geen directe ondersteuning aan",
    "sources": "Onderbouwing voor dit procesdossier",
    "inspect": "Eigen bronnen van dit dossier bekijken",
    "dateUnknown": "Datum onbekend",
    "missing": "Te herzien voorwaarden",
    "next": "Voorgestelde volgende beoordeling",
    "evidence_links": "Bronverwijzingen",
    "dependency_relation_ids": "Verwijzingen naar verbanden",
    "record": "Opgegeven afbakening en planning",
    "document": "Gemelde documentbeoordeling — geen bevoegdheid tot uitvoering",
    "observations": "Gemeld werk — los van het beoogde ontwerp",
    "control": "Gemelde controles — hier geen effectiviteit geverifieerd",
    "exception": "Gemelde uitzonderingen — geen reactie uitgevoerd",
    "automation": "Opgegeven automatisering — geen koppeling of toestemming",
    "improvement": "Voorgestelde verandering en gemeld resultaat",
    "notSet": "Niet opgegeven",
    "ended": "De opgegeven werkingsperiode is verstreken. Beoordeel die; het proces is niet automatisch buiten gebruik gesteld.",
    "due": "De datum voor menselijke herbeoordeling is bereikt. Er is geen taak, herinnering of melding gestart."
  }
}
const GROUPS = {
  "record": [
    "record_type",
    "process_category",
    "effective_on",
    "ends_on",
    "review_on"
  ],
  "document": [
    "document_state",
    "version_label",
    "document_reference",
    "review_basis",
    "review_scope",
    "document_reviewed_on"
  ],
  "observations": [
    "observed_activity",
    "observed_outcome",
    "handoff_observation",
    "decision_observation",
    "observed_on",
    "measurement_definition",
    "measurement_window"
  ],
  "control": [
    "control_state",
    "control_observation",
    "control_observed_on"
  ],
  "exception": [
    "exception_state",
    "exception_observation",
    "exception_observed_on"
  ],
  "automation": [
    "automation_state",
    "automation_scope",
    "automation_system"
  ],
  "improvement": [
    "improvement_state",
    "proposed_change",
    "expected_effect",
    "improvement_result",
    "improvement_observed_on",
    "rollback_plan"
  ]
}
function Facts({ rows }) { return <dl className="cp-value-streams-facts">{rows.map(([label,value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl> }
export default function ValueStreamsReview({ review, locale, issueLabels }) {
 const language = locale === 'nl' ? 'nl' : 'en', index = language === 'nl' ? 1 : 0
 const copy = COPY[language], process = VALUE_STREAMS_COPY[language]
 if (!isValueStreamsReview(review)) return <section className="cp-value-streams-review" data-testid="value-streams-review"><p role="alert">{process.unsafe}</p></section>
 return <section className="cp-discovery-review cp-value-streams-review" data-testid="value-streams-review"><h3>{process.review}</h3><p>{process.reviewIntro}</p>
 {review.items.map((row,position) => { const data=row.value_streams_review
 const fact=key=>[VALUE_STREAMS_LABELS[key]?.[index] || copy[key],VALUE_STREAMS_ENUMS[key] ? VALUE_STREAMS_ENUMS[key][data[key]][index] : data[key] || copy.notSet]
 return <details key={row.id} data-testid={'value-streams-review-'+row.id}><summary>{row.title || process.unnamed+' '+(position+1)} — {copy[row.status]}</summary>
 {Object.entries(GROUPS).map(([group,keys])=><section key={group} data-testid={'value-streams-'+group+'-'+row.id}><h4>{copy[group]}</h4><Facts rows={keys.map(fact)} />
 {group==='record' && data.effective_period_ended && <p className="cp-value-streams-attention">{copy.ended}</p>}
 {group==='record' && data.review_due && <p className="cp-value-streams-attention">{copy.due}</p>}
 </section>)}
 <p className="cp-value-streams-boundary">{process.disclaimer}</p>
 <section><h4>{copy.sources}</h4><p>{copy[row.evidence_status]}.</p>{!!row.linked_evidence.length && <details><summary>{copy.inspect}</summary><ul>{row.linked_evidence.map(source=><li key={source.id}>{source.description} — {source.collected_at || copy.dateUnknown} — {copy[source.condition]}</li>)}</ul></details>}</section>
 <StrategyDependencyReview value={row.dependency_review} locale={locale} context="value_streams" />
 {!!row.issues.length && <section><h4>{copy.missing}</h4><ul>{row.issues.map(issue=><li key={issue}>{issueLabels[issue]?.[index] || copy.needs_review}</li>)}</ul></section>}
 {!!Object.keys(row.field_errors).length && <ul>{Object.keys(row.field_errors).map(key=><li key={key}>{VALUE_STREAMS_LABELS[key]?.[index] || copy[key] || copy.needs_input}</li>)}</ul>}
 <section><h4>{copy.next}</h4><p>{row.next_action}</p></section>
 </details> })}
 </section>
}
