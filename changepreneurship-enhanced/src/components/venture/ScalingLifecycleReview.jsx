import { isScalingLifecycleResult } from '../../lib/scalingLifecycleReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en: { title: 'Growth, change and continuity review', intro: 'A structured summary of the founder-described direction, not a growth forecast or maturity classification.', invalid: 'The summary could not be displayed safely.', notProvided: 'Not provided', needsInput: 'Needs input', needsReview: 'Needs review', plan: 'Plan or option', transition: 'Reported transition', report: 'Reported review', scope: 'Venture scope defined', conditions: 'Decision conditions described', sequence: 'Sequence or horizon described', capacity: 'Capacity considered', operations: 'Operating-model change described', guardrails: 'Quality or impact guardrails described', continuity: 'Continuity or handover described', observation: 'Report date', reviewDate: 'Review date', yesNo: ['Yes', 'Not yet'], boundary: 'This review does not forecast growth, assign a lifecycle stage, recommend or execute a transition, authorize an exit or verify outcomes.' },
  nl: { title: 'Beoordeling groei, verandering en continuïteit', intro: 'Een gestructureerd overzicht van de door de oprichter beschreven richting, geen groeiprognose of volwassenheidsclassificatie.', invalid: 'Het overzicht kan niet veilig worden getoond.', notProvided: 'Niet opgegeven', needsInput: 'Invoer nodig', needsReview: 'Te beoordelen', plan: 'Plan of optie', transition: 'Gemelde overgang', report: 'Gemelde beoordeling', scope: 'Scope onderneming bepaald', conditions: 'Beslisvoorwaarden beschreven', sequence: 'Volgorde of tijdshorizon beschreven', capacity: 'Capaciteit overwogen', operations: 'Verandering bedrijfsvoering beschreven', guardrails: 'Kwaliteits- of impactwaarborgen beschreven', continuity: 'Continuïteit of overdracht beschreven', observation: 'Datum melding', reviewDate: 'Beoordelingsdatum', yesNo: ['Ja', 'Nog niet'], boundary: 'Deze beoordeling voorspelt geen groei, wijst geen levensfase toe, adviseert of voert geen overgang uit, autoriseert geen beëindiging en verifieert geen uitkomsten.' },
}

export default function ScalingLifecycleReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'
  const text = copy[language]
  if (!isScalingLifecycleResult(review)) return <section className="cp-discovery-review" data-testid="scaling-lifecycle-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="scaling-lifecycle-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map(row => { const data = row.scaling_lifecycle_review
      const record = data.record_type === 'plan' ? 'plan' : data.record_type === 'reported_transition' ? 'transition' : 'report'
      return <details key={row.id} data-testid={`scaling-lifecycle-review-${row.id}`}><summary>{row.title || text.notProvided} — {text[data.status === 'needs_input' ? 'needsInput' : 'needsReview']}</summary>
        <ul>{[['scope', data.scope_defined], ['conditions', data.decision_conditions_described], ['sequence', data.sequence_described], ['capacity', data.capacity_considered], ['operations', data.operating_model_change_described], ['guardrails', data.guardrails_described], ['continuity', data.continuity_described]].map(([key, value]) => <li key={key}>{text[key]}: {text.yesNo[value ? 0 : 1]}</li>)}
          <li>{text[record]}: {data.transition_intent.replaceAll('_', ' ')} ({data.transition_state.replaceAll('_', ' ')})</li>
          {data.observation_on && <li>{text.observation}: {data.observation_on}</li>}{data.review_on && <li>{text.reviewDate}: {data.review_on}</li>}
        </ul>{!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_', ' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field, message]) => <li key={field}>{field.replaceAll('_', ' ')}: {issueLabels[`field_${field}`]?.[language === 'nl' ? 1 : 0] || message}</li>)}</ul>}
        <p>{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="scaling_lifecycle" /><h4>{language === 'nl' ? 'Volgende stap' : 'Next step'}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
