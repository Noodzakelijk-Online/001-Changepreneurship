import { isIndustryModulesResult } from '../../lib/industryModulesReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en: { title: 'Industry context review', intro: 'A routing view of founder-reported sector questions, not a sector assessment.', invalid: 'The summary could not be displayed safely.', needsInput: 'Needs input', needsReview: 'Needs review', yesNo: ['Yes', 'Not yet'], sector: 'Industry or sector described', geography: 'Geography described', activity: 'Activity scope described', question: 'Specialist question described', source: 'Reference source recorded', owner: 'Accountable role defined', specialist: 'Specialist role recorded', sourceStatus: 'Linked source status', boundary: 'This register does not determine sector requirements, compliance, safety, authorization or legal applicability.' },
  nl: { title: 'Beoordeling van branchecontext', intro: 'Een routeringsoverzicht van gemelde branchevragen, geen branchebeoordeling.', invalid: 'Het overzicht kan niet veilig worden getoond.', needsInput: 'Invoer nodig', needsReview: 'Te beoordelen', yesNo: ['Ja', 'Nog niet'], sector: 'Branche of sector beschreven', geography: 'Geografie beschreven', activity: 'Activiteitsscope beschreven', question: 'Specialistische vraag beschreven', source: 'Referentiebron vastgelegd', owner: 'Verantwoordelijke rol bepaald', specialist: 'Specialistische rol vastgelegd', sourceStatus: 'Status gekoppelde bron', boundary: 'Dit register bepaalt geen branchevereisten, compliance, veiligheid, toestemming of juridische toepasselijkheid.' },
}

export default function IndustryModulesReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'; const text = copy[language]
  if (!isIndustryModulesResult(review)) return <section className="cp-discovery-review" data-testid="industry-modules-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="industry-modules-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map(row => { const data = row.industry_modules_review
      return <details key={row.id} data-testid={`industry-modules-review-${row.id}`}><summary>{row.title || row.id} — {text[data.status === 'needs_input' ? 'needsInput' : 'needsReview']}</summary>
        <ul>{[['sector', data.industry_scope_defined], ['geography', data.geography_scope_defined], ['activity', data.activity_scope_defined], ['question', data.specialist_question_defined], ['source', data.source_recorded], ['owner', data.accountable_role_defined], ['specialist', data.specialist_role_recorded]].map(([key, value]) => <li key={key}>{text[key]}: {text.yesNo[value ? 0 : 1]}</li>)}
          <li>{data.declared_state.replaceAll('_', ' ')}</li>{data.observation_on && <li>{language === 'nl' ? 'Datum melding' : 'Report date'}: {data.observation_on}</li>}{data.review_on && <li>{language === 'nl' ? 'Beoordelingsdatum' : 'Review date'}: {data.review_on}</li>}{data.reported_review && <li>{text.sourceStatus}: {data.source_review.evidence_status.replaceAll('_', ' ')} ({data.source_review.linked_evidence.length})</li>}
          <li>{language === 'nl' ? 'Branchevereisten bepaald: Nee' : 'Sector requirements determined: No'}</li>
        </ul>{!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_', ' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field, message]) => <li key={field}>{issueLabels[`field_${field}`]?.[language === 'nl' ? 1 : 0] || `${field.replaceAll('_', ' ')}: ${message}`}</li>)}</ul>}
        <p>{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="industry_modules" /><h4>{language === 'nl' ? 'Volgende stap' : 'Next step'}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
