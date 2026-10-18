import { isOrganisationPeopleReview } from '../../lib/organisationPeopleReview.js'
import { ORGANISATION_PEOPLE_AREA_LABELS } from '../../lib/organisationPeopleContract.js'
import { StrategyDependencyReview } from './StrategyDependencyLinks.jsx'
import './QualityManagementReview.css'
const copy = {
  en:{title:'Organisation overview',intro:'This reflects the plan and reports entered here; it does not assess individuals or establish legal employment status.',invalid:'The organisation summary could not be displayed safely.',scope:'Organisation scope',role:'Accountable role',status:'Reported status',observation:'Report date',source:'Source status',planned:'Planned',needs_review:'Needs review',needs_input:'Needs input',boundary:'Source links are references, not independent confirmation. This summary does not calculate workforce metrics or make employment decisions.'},
  nl:{title:'Organisatie in beeld',intro:'Dit geeft het plan en de meldingen weer die hier zijn ingevuld; het beoordeelt geen personen en stelt geen juridische arbeidsstatus vast.',invalid:'De organisatiesamenvatting kan niet veilig worden getoond.',scope:'Organisatiescope',role:'Verantwoordelijke rol',status:'Gemelde status',observation:'Datum van melding',source:'Bronstatus',planned:'Gepland',needs_review:'Te beoordelen',needs_input:'Invoer nodig',boundary:'Bronkoppelingen zijn verwijzingen, geen onafhankelijke bevestiging. Deze samenvatting berekent geen personeelscijfers en neemt geen arbeidsbesluiten.'},
}
const statuses={unknown:['Not established','Niet vastgesteld'],planned:['Planned','Gepland'],reported_in_place:['Reported in place','Gemeld als aanwezig'],needs_change:['Change needed','Aanpassing nodig'],mixed:['Mixed report','Gemengd beeld'],not_applicable:['Not applicable','Niet van toepassing']}
const sources={current:['Available and current','Beschikbaar en actueel'],unlinked:['No source linked','Geen bron gekoppeld'],changed:['Source has changed','Bron is gewijzigd'],expired:['Source has expired','Bron is verlopen'],unavailable:['Source is unavailable','Bron niet beschikbaar'],needs_review:['Check this source','Controleer deze bron'],weak:['Source needs review','Bron vraagt om beoordeling']}
export default function OrganisationPeopleReview({review,locale,issueLabels}) {
  const language=locale==='nl'?'nl':'en', index=language==='nl'?1:0, text=copy[language]
  if(!isOrganisationPeopleReview(review)) return <section className="cp-quality-review" data-testid="organisation-people-review"><p role="alert">{text.invalid}</p></section>
  return <section className="cp-discovery-review cp-quality-review" data-testid="organisation-people-review"><h3>{text.title}</h3><p>{text.intro}</p>
    {review.items.map((row,position)=>{const data=row.organisation_people_review; return <details key={row.id} data-testid={`organisation-people-review-${row.id}`}><summary>{row.title||`${language==='nl'?'Organisatieplan':'Organisation plan'} ${position+1}`} — {text[row.status]||row.status}</summary>
      <dl className="cp-quality-facts"><div><dt>{text.scope}</dt><dd>{data.organisation_scope||'—'}</dd></div><div><dt>{text.role}</dt><dd>{data.accountable_role||'—'}</dd></div></dl>
      {Object.entries(data.areas).map(([area,detail])=><section className="cp-quality-area" key={area}><h4>{ORGANISATION_PEOPLE_AREA_LABELS[area][index]}</h4><p>{text.status}: {statuses[detail.reported_state]?.[index]||'—'} · {detail.status==='planned'?text.planned:text.needs_review}</p>{detail.observation_on&&<p>{text.observation}: {detail.observation_on}</p>}<p>{text.source}: {sources[detail.source_review.evidence_status]?.[index]||text.needs_review}</p>
        {!!detail.source_review.linked_evidence.length&&<ul>{detail.source_review.linked_evidence.map(item=><li key={item.id}>{item.description} — {item.collected_at||'—'}</li>)}</ul>}</section>)}
      {!!row.issues.length&&<section><h4>{language==='nl'?'Aandachtspunten':'Items to review'}</h4><ul>{row.issues.map(issue=><li key={issue}>{issueLabels[issue]?.[index]||issue.replaceAll('_',' ')}</li>)}</ul></section>}
      {!!Object.keys(row.field_errors).length&&<ul>{Object.entries(row.field_errors).map(([key,message])=><li key={key}>{message}</li>)}</ul>}
      <p className="cp-quality-boundary">{text.boundary}</p><StrategyDependencyReview value={row.dependency_review} locale={locale} context="organisation_people" />
      <section><h4>{language==='nl'?'Volgende stap':'Next step'}</h4><p>{row.next_action}</p></section>
    </details>})}
  </section>
}
