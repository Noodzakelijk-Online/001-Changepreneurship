import { isOwnershipRightsResult } from '../../lib/ownershipRightsReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en: { title: 'Ownership arrangement review', intro: 'This is a structured summary of what was entered, not a cap table or legal opinion.', invalid: 'The summary could not be displayed safely.', notProvided: 'Not provided', needsInput: 'Needs input', needsReview: 'Needs review', plan: 'Plan or proposal', arrangement: 'Reported arrangement', change: 'Reported change', scope: 'Scope described', contribution: 'Contribution described', economic: 'Economic rights described', decisions: 'Decision and information rights described', changeTerms: 'Change conditions described', observation: 'Reported status', date: 'Observation date', reviewDate: 'Review date', source: 'Source status', yesNo: ['Yes', 'Not yet'], status: { unknown: 'Not yet known', being_discussed: 'Being discussed', proposed: 'Proposed', reported_agreed: 'Reported as agreed', under_review: 'Under review', disputed: 'Reported as disputed', ended: 'Reported as ended' }, sourceStatus: { current: 'Available and current', unlinked: 'No source linked', changed: 'Source changed', expired: 'Source expired', unavailable: 'Unavailable', weak: 'Needs review', needs_review: 'Needs review' }, boundary: 'This summary does not verify legal ownership, signatures, enforceability, tax treatment, decision authority or financing terms.' },
  nl: { title: 'Beoordeling eigendomsafspraak', intro: 'Dit is een gestructureerd overzicht van de invoer, geen cap table of juridisch oordeel.', invalid: 'Het overzicht kan niet veilig worden getoond.', notProvided: 'Niet opgegeven', needsInput: 'Invoer nodig', needsReview: 'Te beoordelen', plan: 'Plan of voorstel', arrangement: 'Gemelde afspraak', change: 'Gemelde wijziging', scope: 'Scope beschreven', contribution: 'Bijdrage beschreven', economic: 'Economische rechten beschreven', decisions: 'Besluit- en informatierechten beschreven', changeTerms: 'Wijzigingsvoorwaarden beschreven', observation: 'Gemelde status', date: 'Datum waarneming', reviewDate: 'Beoordelingsdatum', source: 'Bronstatus', yesNo: ['Ja', 'Nog niet'], status: { unknown: 'Nog niet bekend', being_discussed: 'In bespreking', proposed: 'Voorgesteld', reported_agreed: 'Gemeld als afgesproken', under_review: 'In beoordeling', disputed: 'Gemeld als betwist', ended: 'Gemeld als beëindigd' }, sourceStatus: { current: 'Beschikbaar en actueel', unlinked: 'Geen bron gekoppeld', changed: 'Bron gewijzigd', expired: 'Bron verlopen', unavailable: 'Niet beschikbaar', weak: 'Te beoordelen', needs_review: 'Te beoordelen' }, boundary: 'Dit overzicht verifieert geen juridisch eigendom, handtekeningen, afdwingbaarheid, fiscale behandeling, besluitbevoegdheid of financieringsvoorwaarden.' },
}
const types = { plan: 'plan', reported_arrangement: 'arrangement', reported_change: 'change' }

export default function OwnershipRightsReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'
  const text = copy[language]
  if (!isOwnershipRightsResult(review)) return <section className="cp-discovery-review" data-testid="ownership-rights-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="ownership-rights-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map(row => { const data = row.ownership_review
      return <details key={row.id} data-testid={`ownership-rights-review-${row.id}`}><summary>{row.title || text.notProvided} — {text[data.status === 'needs_input' ? 'needsInput' : 'needsReview']}</summary>
        <ul>{[['scope', data.scope_defined], ['contribution', data.contributions_described], ['economic', data.economic_rights_described], ['decisions', data.decision_rights_described], ['changeTerms', data.change_terms_described]].map(([key, value]) => <li key={key}>{text[key]}: {text.yesNo[value ? 0 : 1]}</li>)}
          <li>{text.observation}: {text.status[data.ownership_state] || text.notProvided} ({text[types[data.record_type]]})</li>
          {data.observation_on && <li>{text.date}: {data.observation_on}</li>}{data.review_on && <li>{text.reviewDate}: {data.review_on}</li>}
          <li>{text.source}: {text.sourceStatus[data.source_review.evidence_status] || text.sourceStatus.needs_review}</li></ul>
        {!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_', ' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field, message]) => <li key={field}>{field.replaceAll('_', ' ')}: {issueLabels[`field_${field}`]?.[language === 'nl' ? 1 : 0] || message}</li>)}</ul>}
        <p>{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="ownership_rights" />
        <h4>{language === 'nl' ? 'Volgende stap' : 'Next step'}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
