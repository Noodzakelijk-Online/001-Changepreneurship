import { isOperationsReview } from '../../lib/operationsReview'
import { OPERATIONS_COPY, OPERATIONS_ENUMS, OPERATIONS_LABELS } from '../../lib/operationsCopy'
import { StrategyDependencyReview } from './StrategyDependencyLinks'
const COPY = {
  "en": {
    "needs_input": "More information needed",
    "needs_review": "Review needed — no authority to execute",
    "current": "Current recorded sources — not verified delivery or performance",
    "unlinked": "No sources linked",
    "unavailable": "Source unavailable",
    "changed": "Source changed since review",
    "stale": "Source is out of date",
    "undated": "Source dates need review",
    "weak": "Source does not establish direct support",
    "sources": "Evidence for this operations record",
    "inspect": "Inspect this record’s own sources",
    "dateUnknown": "Date unknown",
    "missing": "Conditions to revisit",
    "next": "Suggested next review",
    "evidence_links": "Source references",
    "dependency_relation_ids": "Connection references",
    "planning": "Declared scope and timing",
    "resource": "Reported resource availability",
    "delivery": "Reported delivery — separate from acceptance",
    "acceptance": "Recipient acceptance as reported",
    "maintenance": "Maintenance as reported",
    "control": "Reported checks and exceptions",
    "improvement": "Reported improvement and measurement context",
    "notSet": "Not specified",
    "ended": "The declared period has ended. This does not complete a delivery or retire an arrangement.",
    "due": "The human review date has been reached. No work or reminder has been triggered.",
    "metrics": "Optional scoped quantities",
    "not_provided": "Not provided",
    "calculated": "Calculated from declared quantities",
    "planned": "Plan: demand versus capacity",
    "observed": "Observation: output per reported work hour",
    "shortfall": "Planned shortfall in output units",
    "load": "Planned load as a percentage of capacity",
    "productivity": "Reported output units per work hour",
    "noValue": "Not calculated",
    "metricNote": "The same declared work, unit, resource scope and period apply to these quantities. Planned load is not actual utilization. Output per hour does not measure quality, value, effort intensity or causation."
  },
  "nl": {
    "needs_input": "Meer informatie nodig",
    "needs_review": "Herbeoordeling nodig — geen uitvoeringsbevoegdheid",
    "current": "Actuele vastgelegde bronnen — geen geverifieerde levering of prestaties",
    "unlinked": "Geen bronnen gekoppeld",
    "unavailable": "Bron niet beschikbaar",
    "changed": "Bron gewijzigd sinds beoordeling",
    "stale": "Bron is verouderd",
    "undated": "Brondata vragen herbeoordeling",
    "weak": "Bron toont geen directe ondersteuning aan",
    "sources": "Onderbouwing voor dit operationele dossier",
    "inspect": "Eigen bronnen van dit dossier bekijken",
    "dateUnknown": "Datum onbekend",
    "missing": "Te herzien voorwaarden",
    "next": "Voorgestelde volgende beoordeling",
    "evidence_links": "Bronverwijzingen",
    "dependency_relation_ids": "Verwijzingen naar verbanden",
    "planning": "Opgegeven afbakening en planning",
    "resource": "Gemelde beschikbaarheid van middelen",
    "delivery": "Gemelde levering — los van acceptatie",
    "acceptance": "Acceptatie door de ontvanger zoals gemeld",
    "maintenance": "Onderhoud zoals gemeld",
    "control": "Gemelde controles en uitzonderingen",
    "improvement": "Gemelde verbetering en meetcontext",
    "notSet": "Niet opgegeven",
    "ended": "De opgegeven periode is verstreken. Dit voltooit geen levering en stelt geen inrichting buiten gebruik.",
    "due": "De datum voor menselijke herbeoordeling is bereikt. Er is geen werk of herinnering gestart.",
    "metrics": "Optionele afgebakende aantallen",
    "not_provided": "Niet opgegeven",
    "calculated": "Berekend uit opgegeven aantallen",
    "planned": "Planning: vraag tegenover capaciteit",
    "observed": "Waarneming: uitvoer per gemeld werkuur",
    "shortfall": "Gepland tekort in uitvoereenheden",
    "load": "Geplande belasting als percentage van capaciteit",
    "productivity": "Gemelde uitvoereenheden per werkuur",
    "noValue": "Niet berekend",
    "metricNote": "Dezelfde opgegeven werkzaamheden, eenheid, middelen en periode gelden voor deze aantallen. Geplande belasting is geen werkelijke bezetting. Uitvoer per uur meet geen kwaliteit, waarde, inspanningsintensiteit of oorzakelijk verband."
  }
}
const GROUPS = {
  "planning": [
    "record_type",
    "work_scope",
    "output_unit",
    "resource_scope",
    "reporting_window",
    "starts_on",
    "ends_on",
    "review_on"
  ],
  "resource": [
    "resource_state",
    "resource_observation",
    "resource_observed_on"
  ],
  "delivery": [
    "delivery_state",
    "delivery_observation",
    "delivery_on"
  ],
  "acceptance": [
    "acceptance_state",
    "acceptance_party",
    "acceptance_criteria",
    "acceptance_scope",
    "acceptance_observation",
    "acceptance_on"
  ],
  "maintenance": [
    "maintenance_state",
    "maintenance_observation",
    "maintenance_on",
    "maintenance_due_on"
  ],
  "control": [
    "control_state",
    "control_observation",
    "control_observed_on",
    "exception_observation"
  ],
  "improvement": [
    "improvement_state",
    "improvement_observation",
    "improvement_on",
    "measurement_method",
    "observation_limits",
    "version_label",
    "document_reference",
    "observed_on"
  ]
}
const FINDINGS={unknown:['Not established','Niet vastgesteld'],supports:['Reported supporting finding','Gemeld ondersteunende bevinding'],mixed:['Reported mixed finding','Gemeld gemengde bevinding'],contradicts:['Reported contradictory finding','Gemeld tegenstrijdige bevinding']}
function Facts({ rows }) { return <dl className="cp-operations-facts">{rows.map(([label,value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}</dl> }
export default function OperationsReview({ review, locale, issueLabels }) {
 const language = locale === 'nl' ? 'nl' : 'en', index = language === 'nl' ? 1 : 0
 const copy = COPY[language], process = OPERATIONS_COPY[language]
 if (!isOperationsReview(review)) return <section className="cp-operations-review" data-testid="operations-review"><p role="alert">{process.unsafe}</p></section>
 return <section className="cp-discovery-review cp-operations-review" data-testid="operations-review"><h3>{process.review}</h3><p>{process.reviewIntro}</p>
 {review.items.map((row,position) => { const data=row.operations_review
 const fact=key=>[OPERATIONS_LABELS[key]?.[index] || copy[key],OPERATIONS_ENUMS[key] ? OPERATIONS_ENUMS[key][data[key]][index] : data[key] || copy.notSet]
 return <details key={row.id} data-testid={'operations-review-'+row.id}><summary>{row.title || process.unnamed+' '+(position+1)} — {copy[row.status]}</summary>
 {Object.entries(GROUPS).map(([group,keys])=><section key={group} data-testid={'operations-'+group+'-'+row.id}><h4>{copy[group]}</h4><Facts rows={keys.map(fact)} />
 {group==='planning' && data.period_ended && <p className="cp-operations-attention">{copy.ended}</p>}
 {group==='planning' && data.review_due && <p className="cp-operations-attention">{copy.due}</p>}
 </section>)}
 <section data-testid={'operations-metrics-'+row.id}><h4>{copy.metrics}</h4><p>{copy.metricNote}</p>
 <Facts rows={['work_scope','output_unit','resource_scope','reporting_window'].map(key=>[OPERATIONS_LABELS[key][index],data.quantities.scope[key]||copy.notSet])} />
 <h5>{copy.planned} — {copy[data.quantities.planning_status]}</h5>
 <Facts rows={['demand_basis','planning_assumptions'].map(key=>[OPERATIONS_LABELS[key][index],data[key]||copy.notSet])} />
 <Facts rows={['demand_units','capacity_units'].map(key=>[OPERATIONS_LABELS[key][index],data.quantities.values[key]||copy.notSet])} />
 <Facts rows={[[copy.shortfall,data.quantities.planned_shortfall_units??copy.noValue],[copy.load,data.quantities.planned_load_percent===null?copy.noValue:data.quantities.planned_load_percent+'%']]} />
 <h5>{copy.observed} — {copy[data.quantities.observed_status]}</h5>
 <Facts rows={[[OPERATIONS_LABELS.finding[index],FINDINGS[data.finding][index]]]} />
 <Facts rows={['observed_output_units','observed_work_hours'].map(key=>[OPERATIONS_LABELS[key][index],data.quantities.values[key]||copy.notSet])} />
 <Facts rows={[[copy.productivity,data.quantities.observed_output_per_hour??copy.noValue]]} />
 </section>
 <p className="cp-operations-boundary">{process.disclaimer}</p>
 <section><h4>{copy.sources}</h4><p>{copy[row.evidence_status]}.</p>{!!row.linked_evidence.length && <details><summary>{copy.inspect}</summary><ul>{row.linked_evidence.map(source=><li key={source.id}>{source.description} — {source.collected_at || copy.dateUnknown} — {copy[source.condition]}</li>)}</ul></details>}</section>
 <StrategyDependencyReview value={row.dependency_review} locale={locale} context="operations" />
 {!!row.issues.length && <section><h4>{copy.missing}</h4><ul>{row.issues.map(issue=><li key={issue}>{issueLabels[issue]?.[index] || copy.needs_review}</li>)}</ul></section>}
 {!!Object.keys(row.field_errors).length && <ul>{Object.keys(row.field_errors).map(key=><li key={key}>{OPERATIONS_LABELS[key]?.[index] || copy[key] || copy.needs_input}</li>)}</ul>}
 <section><h4>{copy.next}</h4><p>{row.next_action}</p></section>
 </details> })}
 </section>
}
