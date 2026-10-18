import { isSupplyChainReview } from '../../lib/supplyChainReview'
import { SUPPLY_CHAIN_COPY, SUPPLY_CHAIN_ENUMS, SUPPLY_CHAIN_LABELS } from '../../lib/supplyChainCopy'
import { SUPPLY_CHAIN_SCOPES } from '../../lib/supplyChainDraft'
import { SUPPLY_CHAIN_CONTEXT_FIELDS, SUPPLY_CHAIN_AREA_FIELDS, SUPPLY_CHAIN_AREA_TOPICS } from '../../lib/supplyChainContract'
import { StrategyDependencyReview } from './StrategyDependencyLinks'
const COPY={
  "en": {
    "needs_input": "More information needed",
    "needs_review": "Review needed — no authority to act",
    "current": "Current recorded sources — not independent verification",
    "unlinked": "No own sources linked",
    "unavailable": "Source unavailable",
    "changed": "Source changed since review",
    "stale": "Source is out of date",
    "undated": "Source dates need review",
    "weak": "Source does not establish direct support",
    "notSet": "Not specified",
    "noReport": "No observation reported",
    "noState": "No status classification",
    "active": "Context is described",
    "inactive": "Not yet described",
    "observed": "Observation reported — not verified",
    "unobserved": "Planning or context only",
    "context": "Declared relationship and scope",
    "contextSources": "Context sources only — not support for every area",
    "inspect": "Inspect this area’s own sources",
    "date": "Observation date",
    "condition": "Own-source condition",
    "facts": "Declared context",
    "observation": "Reported observation",
    "attention": "Conditions to revisit",
    "next": "Suggested next review",
    "ended": "The declared period has ended; no relationship is terminated automatically.",
    "expired": "The declared terms date has been reached; no legal validity or termination is inferred.",
    "due": "Human review is due; no automatic monitoring or action has started.",
    "selection": "Supplier selection",
    "contract": "Terms and agreement",
    "onboarding": "Partner onboarding",
    "delivery": "Delivery",
    "acceptance": "Recipient acceptance",
    "offboarding": "Partner exit",
    "disruption": "Disruption",
    "recovery": "Recovery",
    "ethical": "Ethical claim",
    "performance": "Supplier performance",
    "risk": "Third-party risk",
    "finding": "Reported context finding",
    "unknown": "Not established",
    "supports": "Reported finding supports",
    "mixed": "Reported mixed finding",
    "contradicts": "Reported contradictory finding",
    "evidence_links": "Context source references",
    "dependency_relation_ids": "Connection references"
  },
  "nl": {
    "needs_input": "Meer informatie nodig",
    "needs_review": "Herbeoordeling nodig — geen bevoegdheid tot handelen",
    "current": "Actuele vastgelegde bronnen — geen onafhankelijke verificatie",
    "unlinked": "Geen eigen bronnen gekoppeld",
    "unavailable": "Bron niet beschikbaar",
    "changed": "Bron gewijzigd sinds beoordeling",
    "stale": "Bron is verouderd",
    "undated": "Brondata vragen herbeoordeling",
    "weak": "Bron toont geen directe ondersteuning aan",
    "notSet": "Niet opgegeven",
    "noReport": "Geen waarneming gemeld",
    "noState": "Geen statusclassificatie",
    "active": "Context is beschreven",
    "inactive": "Nog niet beschreven",
    "observed": "Waarneming gemeld — niet geverifieerd",
    "unobserved": "Alleen planning of context",
    "context": "Opgegeven relatie en afbakening",
    "contextSources": "Alleen contextbronnen — niet de onderbouwing voor elk onderdeel",
    "inspect": "Eigen bronnen van dit onderdeel bekijken",
    "date": "Waarnemingsdatum",
    "condition": "Toestand van de eigen bronnen",
    "facts": "Opgegeven context",
    "observation": "Gemelde waarneming",
    "attention": "Te herzien voorwaarden",
    "next": "Voorgestelde volgende beoordeling",
    "ended": "De opgegeven periode is voorbij; geen relatie wordt automatisch beëindigd.",
    "expired": "De opgegeven voorwaardendatum is bereikt; geen juridische geldigheid of beëindiging wordt afgeleid.",
    "due": "Menselijke herbeoordeling is nodig; er is geen automatische bewaking of actie gestart.",
    "selection": "Leveranciersselectie",
    "contract": "Voorwaarden en afspraken",
    "onboarding": "Partnerintroductie",
    "delivery": "Levering",
    "acceptance": "Acceptatie door de ontvanger",
    "offboarding": "Vertrek van de partner",
    "disruption": "Verstoring",
    "recovery": "Herstel",
    "ethical": "Ethische claim",
    "performance": "Leveranciersprestaties",
    "risk": "Risico’s van derden",
    "finding": "Gemelde contextbevinding",
    "unknown": "Niet vastgesteld",
    "supports": "Gemelde bevinding ondersteunt",
    "mixed": "Gemengde bevinding gemeld",
    "contradicts": "Tegenstrijdige bevinding gemeld",
    "evidence_links": "Contextbronverwijzingen",
    "dependency_relation_ids": "Verwijzingen naar verbanden"
  }
}
function Facts({rows}){return <dl className="cp-supply-chain-facts">{rows.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl>}
function Sources({sources,copy}){return sources.length>0&&<details><summary>{copy.inspect}</summary><ul>{sources.map(source=><li key={source.id}>{source.description} — {source.collected_at||copy.notSet} — {copy[source.condition]}</li>)}</ul></details>}
export default function SupplyChainReview({review,locale,issueLabels}){
 const language=locale==='nl'?'nl':'en',index=language==='nl'?1:0,copy=COPY[language],chain=SUPPLY_CHAIN_COPY[language]
 if(!isSupplyChainReview(review))return <section className="cp-supply-chain-review" data-testid="supply-chain-review"><p role="alert">{chain.unsafe}</p></section>
 const label=key=>SUPPLY_CHAIN_LABELS[key]?.[index]||copy[key]||copy.needs_input
 return <section className="cp-discovery-review cp-supply-chain-review" data-testid="supply-chain-review"><h3>{chain.review}</h3><p>{chain.reviewIntro}</p>
 {review.items.map((row,position)=>{const data=row.supply_chain_review
 return <details key={row.id} data-testid={'supply-chain-review-'+row.id}><summary>{row.title||chain.unnamed+' '+(position+1)} — {copy[row.status]}</summary>
 <section data-testid={'supply-chain-context-'+row.id}><h4>{copy.context}</h4><Facts rows={[[label('record_type'),SUPPLY_CHAIN_ENUMS.record_type[data.record_type][index]],...SUPPLY_CHAIN_CONTEXT_FIELDS.map(key=>[label(key),data.context[key]||copy.notSet]),...['starts_on','ends_on','contract_until','observed_on','review_on'].map(key=>[label(key),data[key]||copy.notSet]),[copy.finding,copy[data.finding]]]} />
 {data.period_ended&&<p className="cp-supply-chain-attention">{copy.ended}</p>}{data.contract_expired&&<p className="cp-supply-chain-attention">{copy.expired}</p>}{data.review_due&&<p className="cp-supply-chain-attention">{copy.due}</p>}</section>
 <section><h4>{copy.contextSources}</h4><p>{copy[row.evidence_status]}</p><Sources sources={row.linked_evidence} copy={copy}/></section>
 {SUPPLY_CHAIN_SCOPES.map(scope=>{const area=data.areas[scope],state=area.state===null?copy.noState:SUPPLY_CHAIN_ENUMS[scope+'_state'][area.state][index]
 return <details className="cp-supply-chain-area" key={scope} data-testid={'supply-chain-'+scope+'-'+row.id}><summary>{copy[scope]} — {state}</summary>
 <p>{area.active?copy.active:copy.inactive}. {area.observed?copy.observed:copy.unobserved}.</p>
 <h4>{copy.facts}</h4><Facts rows={[...SUPPLY_CHAIN_AREA_TOPICS[scope],...SUPPLY_CHAIN_AREA_FIELDS[scope]].map(key=>[label(key),area.context[key]||copy.notSet])}/>
 <h4>{copy.observation}</h4><Facts rows={[[label(scope+'_observation'),area.observation||copy.noReport],[copy.date,area.observed_on||copy.notSet],[copy.condition,copy[area.evidence_status]]]} />
 <Sources sources={area.linked_evidence} copy={copy}/></details>})}
 <p className="cp-supply-chain-boundary">{chain.disclaimer}</p>
 <StrategyDependencyReview value={row.dependency_review} locale={locale} context="supply_chain"/>
 {!!row.issues.length&&<section><h4>{copy.attention}</h4><ul>{row.issues.map(issue=><li key={issue}>{issueLabels[issue]?.[index]||copy.needs_review}</li>)}</ul></section>}
 {!!Object.keys(row.field_errors).length&&<ul>{Object.keys(row.field_errors).map(key=><li key={key}>{label(key)}</li>)}</ul>}
 <section><h4>{copy.next}</h4><p>{row.next_action}</p></section>
 </details>})}
 </section>
}
