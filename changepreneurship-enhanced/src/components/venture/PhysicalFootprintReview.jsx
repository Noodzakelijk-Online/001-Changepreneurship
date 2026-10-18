import { isPhysicalFootprintResult } from '../../lib/physicalFootprintReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en: { title: 'Physical footprint planning review', intro: 'A structured summary of the declared plan or report, not a footprint calculation or site assessment.', invalid: 'The summary could not be displayed safely.', notProvided: 'Not provided', needsInput: 'Needs input', needsReview: 'Needs review', plan: 'Plan or proposal', observation: 'Reported observation', change: 'Reported change', scope: 'Operating scope defined', geography: 'Broad geography declared', control: 'Control context declared', work: 'Work pattern described', access: 'Access considered', resources: 'Resources considered', continuity: 'Continuity context described', date: 'Observation date', reviewDate: 'Review date', yesNo: ['Yes', 'Not yet'], boundary: 'This summary does not calculate emissions, verify site safety or accessibility, determine legal or environmental compliance, or collect exact addresses.' },
  nl: { title: 'Beoordeling fysieke voetafdruk', intro: 'Een gestructureerd overzicht van het opgegeven plan of de melding, geen voetafdrukberekening of locatie-inspectie.', invalid: 'Het overzicht kan niet veilig worden getoond.', notProvided: 'Niet opgegeven', needsInput: 'Invoer nodig', needsReview: 'Te beoordelen', plan: 'Plan of voorstel', observation: 'Gemelde waarneming', change: 'Gemelde wijziging', scope: 'Operationele scope bepaald', geography: 'Globale geografie opgegeven', control: 'Beheercontext opgegeven', work: 'Werkvorm beschreven', access: 'Toegankelijkheid overwogen', resources: 'Middelen overwogen', continuity: 'Continuïteitscontext beschreven', date: 'Datum waarneming', reviewDate: 'Beoordelingsdatum', yesNo: ['Ja', 'Nog niet'], boundary: 'Dit overzicht berekent geen emissies, controleert geen gebouwveiligheid of toegankelijkheid, stelt geen wettelijke of milieunaleving vast en verzamelt geen exacte adressen.' },
}

export default function PhysicalFootprintReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'; const text = copy[language]
  if (!isPhysicalFootprintResult(review)) return <section className="cp-discovery-review" data-testid="physical-footprint-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="physical-footprint-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map(row => { const data = row.physical_footprint_review
      return <details key={row.id} data-testid={`physical-footprint-review-${row.id}`}><summary>{row.title || text.notProvided} — {text[data.status === 'needs_input' ? 'needsInput' : 'needsReview']}</summary>
        <ul>{[['scope', data.scope_defined], ['geography', data.geographic_scope_declared], ['control', data.control_context_declared], ['work', data.work_pattern_described], ['access', data.access_considered], ['resources', data.resources_considered], ['continuity', data.continuity_context_described]].map(([key, value]) => <li key={key}>{text[key]}: {text.yesNo[value ? 0 : 1]}</li>)}
          <li>{text[data.record_type === 'plan' ? 'plan' : data.record_type === 'reported_change' ? 'change' : 'observation']}: {data.footprint_state.replaceAll('_', ' ')}</li>
          {data.observation_on && <li>{text.date}: {data.observation_on}</li>}{data.review_on && <li>{text.reviewDate}: {data.review_on}</li>}
        </ul>{!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_', ' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field, message]) => <li key={field}>{field.replaceAll('_', ' ')}: {issueLabels[`field_${field}`]?.[language === 'nl' ? 1 : 0] || message}</li>)}</ul>}
        <p>{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="physical_footprint" /><h4>{language === 'nl' ? 'Volgende stap' : 'Next step'}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
