import { isEconomicArrangementReview } from '../../lib/economicReview'
import { ECONOMIC_COPY, ECONOMIC_LABELS } from '../../lib/economicCopy'
import { StrategyDependencyReview } from './StrategyDependencyLinks'
const COPY = {
  en: { needs_input: 'More information needed', needs_review: 'Review needed — not financial approval', current: 'Current recorded sources — not independent verification', unlinked: 'No sources linked', unavailable: 'Source unavailable', changed: 'Source changed since review', stale: 'Source is out of date', undated: 'Source dates need review', weak: 'Source does not establish direct support', sources: 'Sources', inspect: 'Inspect linked source records', dateUnknown: 'Date unknown', missing: 'Details to revisit', next: 'Suggested next review', title: 'Short name', finding: 'Reported interpretation', finding_reason: 'Interpretation and its limits', observed_on: 'Observation date', review_on: 'Review date', evidence_links: 'Source references', dependency_relation_ids: 'Connection references' },
  nl: { needs_input: 'Meer informatie nodig', needs_review: 'Herbeoordeling nodig — geen financiële goedkeuring', current: 'Actuele vastgelegde bronnen — geen onafhankelijke verificatie', unlinked: 'Geen bronnen gekoppeld', unavailable: 'Bron niet beschikbaar', changed: 'Bron gewijzigd sinds beoordeling', stale: 'Bron is verouderd', undated: 'Brondata vragen herbeoordeling', weak: 'Bron toont geen directe ondersteuning aan', sources: 'Bronnen', inspect: 'Gekoppelde brondossiers bekijken', dateUnknown: 'Datum onbekend', missing: 'Te herzien details', next: 'Voorgestelde volgende beoordeling', title: 'Korte naam', finding: 'Gerapporteerde interpretatie', finding_reason: 'Interpretatie en beperkingen', observed_on: 'Waarnemingsdatum', review_on: 'Herbeoordelingsdatum', evidence_links: 'Bronverwijzingen', dependency_relation_ids: 'Verwijzingen naar verbanden' },
}
export default function EconomicArrangementReview({ review, locale, issueLabels }) {
  const language = locale === 'nl' ? 'nl' : 'en'
  const copy = COPY[language], economic = ECONOMIC_COPY[language], index = language === 'nl' ? 1 : 0
  if (!isEconomicArrangementReview(review)) return <section data-testid="economic-review"><p role="alert">{economic.unsafe}</p></section>
  return <section className="cp-discovery-review" data-testid="economic-review"><h3>{economic.review}</h3><p>{economic.reviewIntro}</p>
    {review.items.map((row, position) => <details key={row.id} data-testid={`economic-review-${row.id}`}><summary>{row.title || `${economic.unnamed} ${position + 1}`} — {copy[row.status]}</summary>
      <p>{copy.sources}: {copy[row.evidence_status]}.</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="economic" />
      {!!row.issues.length && <ul>{row.issues.map((issue, issueIndex) => <li key={`${issue}-${issueIndex}`}>{issueLabels[issue]?.[index] || copy.needs_review}</li>)}</ul>}
      {!!row.linked_evidence.length && <details><summary>{copy.inspect}</summary><ul>{row.linked_evidence.map(source => <li key={source.id}>{source.description} — {source.collected_at || copy.dateUnknown} — {copy[source.condition]}</li>)}</ul></details>}
      {!!Object.keys(row.field_errors).length && <div><h4>{copy.missing}</h4><ul>{Object.keys(row.field_errors).map(key => <li key={key}>{ECONOMIC_LABELS[key]?.[index] || copy[key] || copy.needs_input}</li>)}</ul></div>}
      <p><strong>{copy.next}:</strong> {row.next_action}</p>
    </details>)}
  </section>
}
