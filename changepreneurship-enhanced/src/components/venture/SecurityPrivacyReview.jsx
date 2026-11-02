import { isSecurityPrivacyResult } from '../../lib/securityPrivacyReview.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'

const copy = {
  en: { title: 'Protection and continuity review', intro: 'This summarizes what was entered; it is not a security certification, privacy-law decision, incident response or proof of recovery.', invalid: 'The summary could not be displayed safely.', notProvided: 'Not provided', needsInput: 'Needs input', needsReview: 'Needs review', plan: 'Plan or design', event: 'Reported event', exercise: 'Reported exercise', scope: 'Scope described', objective: 'Expectation described', safeguards: 'Safeguards described', owner: 'Review role named', warning: 'Warning signal described', response: 'Response or recovery described', observation: 'Reported observation', date: 'Observation date', reviewDate: 'Review date', source: 'Source status', yesNo: ['Yes', 'Not yet'], current: 'Available and current', unlinked: 'No source linked', changed: 'Source changed', expired: 'Source expired', unavailable: 'Unavailable', weak: 'Needs review', boundary: 'Safeguards are founder-described, not verified. No alert, contact, containment, fallback or recovery action was executed.' },
  nl: { title: 'Beoordeling bescherming en continuïteit', intro: 'Dit vat de invoer samen; het is geen beveiligingscertificaat, privacybesluit, incidentrespons of bewijs van herstel.', invalid: 'Het overzicht kan niet veilig worden getoond.', notProvided: 'Niet opgegeven', needsInput: 'Invoer nodig', needsReview: 'Te beoordelen', plan: 'Plan of ontwerp', event: 'Gemelde gebeurtenis', exercise: 'Gemelde oefening', scope: 'Scope beschreven', objective: 'Verwachting beschreven', safeguards: 'Maatregelen beschreven', owner: 'Beoordelingsrol genoemd', warning: 'Waarschuwingssignaal beschreven', response: 'Reactie of herstel beschreven', observation: 'Gemelde waarneming', date: 'Datum waarneming', reviewDate: 'Beoordelingsdatum', source: 'Bronstatus', yesNo: ['Ja', 'Nog niet'], current: 'Beschikbaar en actueel', unlinked: 'Geen bron gekoppeld', changed: 'Bron gewijzigd', expired: 'Bron verlopen', unavailable: 'Niet beschikbaar', weak: 'Te beoordelen', boundary: 'Maatregelen zijn door de oprichter beschreven, niet geverifieerd. Er is geen melding, contact, beheersing, terugval- of herstelactie uitgevoerd.' },
}

const statusFor = { plan: 'plan', reported_event: 'event', reported_exercise: 'exercise' }
const sourceFor = { current: 'current', unlinked: 'unlinked', changed: 'changed', expired: 'expired', unavailable: 'unavailable', weak: 'weak', needs_review: 'weak' }

export default function SecurityPrivacyReview({ review, locale, issueLabels = {} }) {
  const language = locale === 'nl' ? 'nl' : 'en'
  const text = copy[language]
  if (!isSecurityPrivacyResult(review)) return <section className="cp-discovery-review" data-testid="security-privacy-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review" data-testid="security-privacy-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map(row => { const data = row.security_privacy_review
      return <details key={row.id} data-testid={`security-privacy-review-${row.id}`}><summary>{row.title || text.notProvided} — {text[data.status === 'needs_input' ? 'needsInput' : 'needsReview']}</summary>
        <ul>{[['scope', data.scope_defined], ['objective', data.objective_declared], ['safeguards', data.safeguards_described], ['owner', data.accountable_role_declared], ['warning', data.warning_signal_described], ['response', data.response_and_recovery_described]].map(([key, value]) => <li key={key}>{text[key]}: {text.yesNo[value ? 0 : 1]}</li>)}
          <li>{text.observation}: {text[data.reported_observation ? statusFor[data.record_type] : 'plan']}</li>
          {data.observation_on && <li>{text.date}: {data.observation_on}</li>}{data.review_on && <li>{text.reviewDate}: {data.review_on}</li>}
          <li>{text.source}: {text[sourceFor[data.source_review.evidence_status]] || text.weak}</li></ul>
        {!!row.issues?.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[language === 'nl' ? 1 : 0] || issue.replaceAll('_', ' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors || {}).length && <ul>{Object.entries(row.field_errors).map(([field, message]) => <li key={field}>{field.replaceAll('_', ' ')}: {issueLabels[`field_${field}`]?.[language === 'nl' ? 1 : 0] || message}</li>)}</ul>}
        <p>{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="security_privacy_resilience" />
        <h4>{language === 'nl' ? 'Volgende stap' : 'Next step'}</h4><p>{row.next_action}</p>
      </details>
    })}
  </section>
}
