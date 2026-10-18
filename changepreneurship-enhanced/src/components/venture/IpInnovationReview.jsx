import { isIpInnovationReview } from '../../lib/ipInnovationReview.js'
import { IP_INNOVATION_AREA_LABELS } from '../../lib/ipInnovationContract.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'
import './QualityManagementReview.css'

const copy = {
  en: { title: 'Innovation and IP overview', intro: 'Plans and founder reports remain separate. This is not a legal assessment.', invalid: 'The overview could not be displayed safely.', scope: 'Venture scope', role: 'Accountable role', status: 'Reported status', date: 'Report date', source: 'Source status', planned: 'Planned', review: 'Needs review', boundary: 'Source links are references, not independent confirmation. No ownership, rights status, patentability, clearance or legal advice is determined; no filing, licence or commercial action is executed.', next: 'Next step', attention: 'Items to review' },
  nl: { title: 'Innovatie en intellectueel eigendom', intro: 'Plannen en meldingen blijven gescheiden. Dit is geen juridische beoordeling.', invalid: 'Het overzicht kan niet veilig worden getoond.', scope: 'Ondernemingsscope', role: 'Verantwoordelijke rol', status: 'Gemelde status', date: 'Datum van melding', source: 'Bronstatus', planned: 'Gepland', review: 'Te beoordelen', boundary: 'Bronkoppelingen zijn verwijzingen, geen onafhankelijke bevestiging. Eigendom, rechten, octrooieerbaarheid, vrijgave of juridisch advies worden niet vastgesteld; er wordt geen aanvraag, licentie of commerciële actie uitgevoerd.', next: 'Volgende stap', attention: 'Aandachtspunten' },
}
const states = { unknown: ['Not established', 'Nog niet vastgesteld'], planned: ['Planned', 'Gepland'], reported_in_place: ['Reported in place', 'Gemeld als aanwezig'], needs_change: ['Change needed', 'Aanpassing nodig'], mixed: ['Mixed report', 'Gemengd beeld'], not_applicable: ['Not applicable', 'Niet van toepassing'] }
const sources = { current: ['Available and current', 'Beschikbaar en actueel'], unlinked: ['No source linked', 'Geen bron gekoppeld'], changed: ['Source has changed', 'Bron is gewijzigd'], expired: ['Source has expired', 'Bron is verlopen'], unavailable: ['Source is unavailable', 'Bron niet beschikbaar'], needs_review: ['Check this source', 'Controleer deze bron'], weak: ['Source needs review', 'Bron vraagt om beoordeling'] }

export default function IpInnovationReview({ review, locale, issueLabels }) {
  const language = locale === 'nl' ? 'nl' : 'en', i = language === 'nl' ? 1 : 0, text = copy[language]
  if (!isIpInnovationReview(review)) return <section className="cp-quality-review" data-testid="ip-innovation-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review cp-quality-review" data-testid="ip-innovation-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map((row, n) => {
      const data = row.ip_innovation_review
      return <details key={row.id} data-testid={`ip-innovation-review-${row.id}`}><summary>{row.title || `${text.title} ${n + 1}`} — {row.status}</summary>
        <dl className="cp-quality-facts"><div><dt>{text.scope}</dt><dd>{data.venture_scope || '—'}</dd></div><div><dt>{text.role}</dt><dd>{data.accountable_role || '—'}</dd></div></dl>
        {Object.entries(data.areas).map(([key, value]) => <section className="cp-quality-area" key={key}><h4>{IP_INNOVATION_AREA_LABELS[key][i]}</h4><p>{text.status}: {states[value.reported_state]?.[i] || '—'} · {value.status === 'planned' ? text.planned : text.review}</p>
          {value.observation_on && <p>{text.date}: {value.observation_on}</p>}<p>{text.source}: {sources[value.source_review.evidence_status]?.[i] || text.review}</p>
          {!!value.source_review.linked_evidence.length && <ul>{value.source_review.linked_evidence.map(item => <li key={item.id}>{item.description} — {item.collected_at || '—'}</li>)}</ul>}
        </section>)}
        {!!row.issues.length && <section><h4>{text.attention}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[i] || issue.replaceAll('_', ' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors).length && <ul>{Object.entries(row.field_errors).map(([key, message]) => <li key={key}>{message}</li>)}</ul>}
        <p className="cp-quality-boundary">{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="ip_innovation" />
        <section><h4>{text.next}</h4><p>{row.next_action}</p></section>
      </details>
    })}
  </section>
}
