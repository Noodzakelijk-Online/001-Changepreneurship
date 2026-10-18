import { isEthicsImpactResult } from '../../lib/ethicsImpactReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en: { title: 'People and impact review', intro: 'A structured view of founder-reported questions, not an impact assessment or certification.', invalid: 'The summary could not be displayed safely.', needsInput: 'Needs input', needsReview: 'Needs review', yesNo: ['Yes', 'Not yet'], scope: 'Activity scope described', people: 'Potentially affected groups described', effect: 'Possible effect described', perspectives: 'Perspectives described', response: 'Response or safeguard described', owner: 'Accountable role defined', outcome: 'Intended outcome described', measure: 'Measure or baseline described', boundary: 'This review does not assess rights, establish consent, certify suppliers, calculate impact or verify positive outcomes.' },
  nl: { title: 'Beoordeling van mensen en impact', intro: 'Een gestructureerd overzicht van vragen en meldingen, geen impactbeoordeling of certificering.', invalid: 'Het overzicht kan niet veilig worden getoond.', needsInput: 'Invoer nodig', needsReview: 'Te beoordelen', yesNo: ['Ja', 'Nog niet'], scope: 'Activiteitsscope beschreven', people: 'Mogelijk geraakte groepen beschreven', effect: 'Mogelijk effect beschreven', perspectives: 'Perspectieven beschreven', response: 'Reactie of waarborg beschreven', owner: 'Verantwoordelijke rol bepaald', outcome: 'Beoogde uitkomst beschreven', measure: 'Meting of uitgangspunt beschreven', boundary: 'Deze beoordeling stelt geen rechten of toestemming vast, certificeert geen leveranciers, berekent geen impact en verifieert geen positieve uitkomsten.' },
}

export default function EthicsImpactReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'; const text = copy[language]
  if (!isEthicsImpactResult(review)) return <section className="cp-discovery-review" data-testid="ethics-impact-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="ethics-impact-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map(row => { const data = row.ethics_impact_review
      return <details key={row.id} data-testid={`ethics-impact-review-${row.id}`}><summary>{row.title || row.id} — {text[data.status === 'needs_input' ? 'needsInput' : 'needsReview']}</summary>
        <ul>{[['scope', data.venture_scope_defined], ['people', data.affected_groups_described], ['effect', data.effect_described], ['perspectives', data.input_described], ['response', data.response_described], ['owner', data.accountable_role_defined], ['outcome', data.intended_outcome_described], ['measure', data.measure_described]].map(([key, value]) => <li key={key}>{text[key]}: {text.yesNo[value ? 0 : 1]}</li>)}
          <li>{data.focus_area.replaceAll('_', ' ')}; {data.declared_relevance.replaceAll('_', ' ')}; {data.declared_state.replaceAll('_', ' ')}</li>
          {data.observation_on && <li>{language === 'nl' ? 'Datum melding' : 'Report date'}: {data.observation_on}</li>}{data.review_on && <li>{language === 'nl' ? 'Beoordelingsdatum' : 'Review date'}: {data.review_on}</li>}
        </ul>{!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_', ' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field, message]) => <li key={field}>{field.replaceAll('_', ' ')}: {issueLabels[`field_${field}`]?.[language === 'nl' ? 1 : 0] || message}</li>)}</ul>}
        <p>{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="ethics_impact_sustainability" /><h4>{language === 'nl' ? 'Volgende stap' : 'Next step'}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
