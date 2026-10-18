import { isLegalComplianceResult } from '../../lib/legalComplianceReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en: { title: 'Legal and regulatory review', intro: 'A structured view of declared scope and human review needs, not a legal determination.', invalid: 'The summary could not be displayed safely.', notProvided: 'Not provided', needsInput: 'Needs input', needsReview: 'Needs review', plan: 'Plan or question', obligation: 'Reported obligation or change', report: 'Reported review', scope: 'Venture and activity scope defined', jurisdiction: 'Jurisdiction defined', source: 'Official authority or source recorded', question: 'Question recorded', response: 'Response described', owner: 'Accountable role defined', yesNo: ['Yes', 'Not yet'], boundary: 'This review does not interpret law, determine applicability or compliance, submit filings, authorize permits, review legal documents or provide legal advice.' },
  nl: { title: 'Juridische en regelgevende beoordeling', intro: 'Een gestructureerd overzicht van opgegeven scope en menselijke beoordelingsbehoeften, geen juridische vaststelling.', invalid: 'Het overzicht kan niet veilig worden getoond.', notProvided: 'Niet opgegeven', needsInput: 'Invoer nodig', needsReview: 'Te beoordelen', plan: 'Plan of vraag', obligation: 'Gemelde verplichting of wijziging', report: 'Gemelde beoordeling', scope: 'Scope onderneming en activiteit bepaald', jurisdiction: 'Rechtsgebied bepaald', source: 'Officiële instantie of bron vastgelegd', question: 'Vraag vastgelegd', response: 'Reactie beschreven', owner: 'Verantwoordelijke rol bepaald', yesNo: ['Ja', 'Nog niet'], boundary: 'Deze beoordeling interpreteert geen wet, stelt geen toepasselijkheid of naleving vast, dient geen meldingen in, keurt geen vergunningen goed, beoordeelt geen juridische documenten en geeft geen juridisch advies.' },
}

export default function LegalComplianceReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'
  const text = copy[language]
  if (!isLegalComplianceResult(review)) return <section className="cp-discovery-review" data-testid="legal-compliance-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="legal-compliance-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map(row => { const data = row.legal_compliance_review
      const record = data.record_type === 'plan' ? 'plan' : data.record_type === 'reported_obligation' ? 'obligation' : 'report'
      return <details key={row.id} data-testid={`legal-compliance-review-${row.id}`}><summary>{row.title || text.notProvided} — {text[data.status === 'needs_input' ? 'needsInput' : 'needsReview']}</summary>
        <ul>{[['scope', data.venture_scope_defined], ['jurisdiction', data.jurisdiction_scope_defined], ['source', data.authority_or_source_recorded], ['question', data.obligation_question_recorded], ['response', data.response_described], ['owner', data.accountable_role_defined]].map(([key, value]) => <li key={key}>{text[key]}: {text.yesNo[value ? 0 : 1]}</li>)}
          <li>{text[record]}: {data.requirement_area.replaceAll('_', ' ')}; {data.declared_applicability.replaceAll('_', ' ')}; {data.declared_state.replaceAll('_', ' ')}</li>
          {data.due_on && <li>{language === 'nl' ? 'Uiterste datum' : 'Due date'}: {data.due_on}</li>}{data.observation_on && <li>{language === 'nl' ? 'Datum melding' : 'Report date'}: {data.observation_on}</li>}{data.review_on && <li>{language === 'nl' ? 'Beoordelingsdatum' : 'Review date'}: {data.review_on}</li>}
        </ul>{!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_', ' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field, message]) => <li key={field}>{field.replaceAll('_', ' ')}: {issueLabels[`field_${field}`]?.[language === 'nl' ? 1 : 0] || message}</li>)}</ul>}
        <p>{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="legal_compliance" /><h4>{language === 'nl' ? 'Volgende stap' : 'Next step'}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
