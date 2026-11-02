import { isQualityManagementReview } from '../../lib/qualityManagementReview.js'
import { QUALITY_AREA_LABELS } from '../../lib/qualityManagementContract.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'
import './QualityManagementReview.css'

const copy = {
  en: { title:'Quality summary', intro:'This summary reflects what was entered here. It does not independently confirm results or approve a product release.', invalid:'The quality summary could not be displayed safely.', none:'No quality details reported yet.', planned:'Planned', needs_review:'Needs review', needs_input:'Needs input', not_provided:'Not provided', owner:'Person responsible', scope:'What is covered', status:'Reported status', observation:'Date observed', sources:'Sources for this area', boundary:'A linked source is not independent confirmation of a result.' },
  nl: { title:'Kwaliteit in beeld', intro:'Deze samenvatting geeft weer wat hier is ingevuld. Ze bevestigt resultaten niet onafhankelijk en keurt geen productvrijgave goed.', invalid:'De kwaliteitssamenvatting kan niet veilig worden getoond.', none:'Nog geen kwaliteitsgegevens gemeld.', planned:'Gepland', needs_review:'Te beoordelen', needs_input:'Invoer nodig', not_provided:'Niet opgegeven', owner:'Verantwoordelijke', scope:'Wat valt hieronder', status:'Gemelde status', observation:'Datum waarneming', sources:'Bronnen bij dit onderwerp', boundary:'Een gekoppelde bron is geen onafhankelijke bevestiging van een resultaat.' },
}
const stateCopy = {
  unknown:['Not established','Niet vastgesteld'], planned:['Planned','Gepland'], reported_effective:['Reported as working','Gemeld als werkend'], needs_change:['Change needed','Aanpassing nodig'], mixed:['Mixed report','Gemengd beeld'], not_applicable:['Not applicable','Niet van toepassing'],
}
const sourceStatusCopy = {
  current:['Available and current','Beschikbaar en actueel'], unlinked:['No source linked','Geen bron gekoppeld'],
  changed:['Source has changed','Bron is gewijzigd'], expired:['Source has expired','Bron is verlopen'],
  unavailable:['Source is unavailable','Bron niet beschikbaar'], needs_review:['Check this source','Controleer deze bron'],
}
export default function QualityManagementReview({ review, locale, issueLabels }) {
  const language = locale === 'nl' ? 'nl' : 'en', index = language === 'nl' ? 1 : 0, text = copy[language]
  if (!isQualityManagementReview(review)) return <section className="cp-quality-review" data-testid="quality-management-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review cp-quality-review" data-testid="quality-management-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map((row, position) => { const data = row.quality_management_review
      return <details key={row.id} data-testid={`quality-review-${row.id}`}><summary>{row.title || `${language === 'nl' ? 'Kwaliteitsrecord' : 'Quality record'} ${position + 1}`} — {text[row.status]}</summary>
        <dl className="cp-quality-facts"><div><dt>{text.scope}</dt><dd>{data.quality_scope || text.not_provided}</dd></div><div><dt>{text.owner}</dt><dd>{data.accountable_owner || text.not_provided}</dd></div></dl>
        {Object.entries(data.areas).map(([area, detail]) => <section className="cp-quality-area" key={area}><h4>{QUALITY_AREA_LABELS[area][index]}</h4><p>{text.status}: {stateCopy[detail.reported_state][index]} · {detail.status === 'planned' ? text.planned : text.needs_review}</p>
          {detail.observation_on && <p>{text.observation}: {detail.observation_on}</p>}
          <p>{text.sources}: {sourceStatusCopy[detail.source_review.evidence_status]?.[index] || text.needs_review}</p>
          {!!detail.source_review.linked_evidence.length && <ul>{detail.source_review.linked_evidence.map(source => <li key={source.id}>{source.description} — {source.collected_at || '—'}</li>)}</ul>}
        </section>)}
        {!!row.issues.length && <section><h4>{language === 'nl' ? 'Aandachtspunten' : 'Items to review'}</h4><ul>{row.issues.map(issue => <li key={issue}>{issueLabels[issue]?.[index] || issue.replaceAll('_',' ')}</li>)}</ul></section>}
        {!!Object.keys(row.field_errors).length && <ul>{Object.entries(row.field_errors).map(([field, message]) => <li key={field}>{message}</li>)}</ul>}
        <p className="cp-quality-boundary">{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="quality_management" />
        <section><h4>{language === 'nl' ? 'Volgende stap' : 'Next step'}</h4><p>{row.next_action}</p></section>
      </details>
    })}
  </section>
}
