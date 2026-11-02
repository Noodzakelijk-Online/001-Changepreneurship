import { useState } from 'react'
import { secureUuid } from '../../lib/secureUuid.js'
import { ALTERNATIVE_KINDS, COMPARISON_FIELDS, COMPARISON_RESULTS, comparisonView, isComparisonReview, removeComparison, updateComparison, validComparisonDate } from '../../lib/alternativeComparisons'

import { COMPARISON_ISSUES } from '../../lib/alternativeComparisonCopy'

const COMPARISON_COPY = {
  en: { title: 'Individual alternatives (optional)', intro: 'Compare one alternative on one stated criterion at a time. Partial answers are saved as drafts. These are reported observations, not verified competitive facts or a ranking.', add: 'Add alternative', choose: 'Alternative to work on', unnamed: 'Unnamed alternative',
    kind: 'What kind of alternative is it?', unknown: 'Not yet established', direct: 'Direct competitor', indirect: 'Indirect competitor', substitute: 'Substitute', internal: 'Internal solution', do_nothing: 'Do nothing', complementor: 'Complementary provider', platform: 'Platform', ecosystem: 'Other ecosystem actor',
    name: 'Alternative name', criterion: 'What are you comparing?', own_offer: 'Your offering on this criterion', alternative_offer: 'The alternative on this criterion', comparison: 'What does the comparison indicate?', similar: 'Reported similarity', different: 'Reported difference', not_comparable: 'Not comparable on this basis', source: 'Source for this comparison', observed_on: 'Observation date', limitations: 'Limits, uncertainty and missing information',
    repair: 'Saved comparisons contain data this editor cannot safely change. All original details are retained; repair is needed before editing or removing them.', invalidDate: 'Enter a real date as YYYY-MM-DD or leave it blank. An invalid saved date is retained until you correct it.', invalidLength: 'Keep each answer within 2,000 characters.', preview: 'Your reported comparison', unrecorded: 'Not yet recorded', remove: 'Remove this alternative from the draft', removeHint: 'This only changes the draft until you save. It does not remove source records or saved history.', limit: 'records; maximum 50',
    review: 'Comparison records to review', counts: 'Number of records by type — not market share', not_provided: 'No individual comparisons recorded', needs_input: 'More detail needed', needs_review: 'Review needed', unsafe: 'The comparison review could not be read safely. Refresh before relying on it.', record: 'Comparison record', },
  nl: { title: 'Afzonderlijke alternatieven (optioneel)', intro: 'Vergelijk één alternatief tegelijk op één benoemd criterium. Tussentijdse antwoorden blijven concepten. Dit zijn gerapporteerde waarnemingen, geen vastgestelde concurrentiefeiten of ranglijst.', add: 'Alternatief toevoegen', choose: 'Alternatief om aan te werken', unnamed: 'Alternatief zonder naam',
    kind: 'Wat voor alternatief is dit?', unknown: 'Nog niet vastgesteld', direct: 'Directe concurrent', indirect: 'Indirecte concurrent', substitute: 'Vervangend alternatief', internal: 'Interne oplossing', do_nothing: 'Niets doen', complementor: 'Aanvullende aanbieder', platform: 'Platform', ecosystem: 'Andere partij in het ecosysteem',
    name: 'Naam van het alternatief', criterion: 'Wat vergelijk je?', own_offer: 'Jouw aanbod op dit criterium', alternative_offer: 'Het alternatief op dit criterium', comparison: 'Wat laat de vergelijking zien?', similar: 'Gerapporteerde overeenkomst', different: 'Gerapporteerd verschil', not_comparable: 'Niet vergelijkbaar op deze basis', source: 'Bron voor deze vergelijking', observed_on: 'Datum van de waarneming', limitations: 'Beperkingen, onzekerheid en ontbrekende informatie',
    repair: 'Opgeslagen vergelijkingen bevatten gegevens die deze editor niet veilig kan wijzigen. Alle oorspronkelijke details blijven bewaard; herstel is nodig vóór bewerken of verwijderen.', invalidDate: 'Vul een geldige datum in als JJJJ-MM-DD of laat het veld leeg. Een ongeldige opgeslagen datum blijft bewaard totdat je die corrigeert.', invalidLength: 'Gebruik maximaal 2.000 tekens per antwoord.', preview: 'Jouw gerapporteerde vergelijking', unrecorded: 'Nog niet vastgelegd', remove: 'Dit alternatief uit het concept verwijderen', removeHint: 'Dit wijzigt alleen het concept totdat je opslaat. Brondossiers en opgeslagen geschiedenis worden niet verwijderd.', limit: 'dossiers; maximaal 50',
    review: 'Vergelijkingen om te beoordelen', counts: 'Aantal dossiers per type — geen marktaandeel', not_provided: 'Geen afzonderlijke vergelijkingen vastgelegd', needs_input: 'Meer informatie nodig', needs_review: 'Herbeoordeling nodig', unsafe: 'De beoordeling van de vergelijkingen kon niet veilig worden gelezen. Vernieuw voordat je die gebruikt.', record: 'Vergelijkingsdossier', },
}
export default function AlternativeComparisonsEditor({ value, onChange, locale, disabled }) {
  const copy = COMPARISON_COPY[locale === 'nl' ? 'nl' : 'en']
  const [selectedId, setSelectedId] = useState(null)
  const { items, needsRepair } = comparisonView(value)
  const selected = items.find(item => item.id === selectedId) || items[0]
  const locked = disabled || needsRepair
  const add = () => {
    if (locked || items.length >= 50) return
    const id = secureUuid()
    onChange([...(value ?? []), { id, kind: 'unknown', comparison: 'unknown' }]); setSelectedId(id)
  }
  const update = (field, answer) => onChange(updateComparison(value, selected.id, field, answer))
  return <section className="cp-alternative-comparisons" data-testid="alternative-comparisons" aria-label={copy.title}>
    <h4>{copy.title}</h4><p>{copy.intro}</p>{needsRepair && <p role="alert">{copy.repair}</p>}
    <fieldset disabled={locked} className="cp-discovery-item">
      {!!items.length && <label className="cp-discovery-field"><span>{copy.choose}</span><select data-testid="comparison-select" value={selected.id} onChange={event => setSelectedId(event.target.value)}>{items.map((item, index) => <option key={item.id} value={item.id}>{item.name || `${copy.unnamed} ${index + 1}`}</option>)}</select></label>}
      <div className="cp-discovery-add"><button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="comparison-add" disabled={locked || items.length >= 50} onClick={add}>{copy.add}</button><span>{items.length} {copy.limit}</span></div>
      {selected && <div data-testid={`comparison-row-${selected.id}`}>
        {COMPARISON_FIELDS.some(key => selected[key].length > 2000) && <p role="alert">{copy.invalidLength}</p>}
        {!validComparisonDate(selected.observed_on) && <p role="alert">{copy.invalidDate}</p>}
        <div className="cp-discovery-fields"><label className="cp-discovery-field"><span>{copy.kind}</span><select data-testid="comparison-kind" value={selected.kind} onChange={event => update('kind', event.target.value)}>{ALTERNATIVE_KINDS.map(kind => <option key={kind} value={kind}>{copy[kind]}</option>)}</select></label>
          {COMPARISON_FIELDS.map(field => <label key={field} className="cp-discovery-field"><span>{copy[field]}</span>{field === 'observed_on'
            ? <input type="text" placeholder="YYYY-MM-DD" maxLength={2000} data-testid={`comparison-${field}`} aria-invalid={!validComparisonDate(selected[field])} value={selected[field]} onChange={event => update(field, event.target.value)} />
            : <textarea rows={2} maxLength={2000} data-testid={`comparison-${field}`} aria-invalid={selected[field].length > 2000} value={selected[field]} onChange={event => update(field, event.target.value)} />}</label>)}
          <label className="cp-discovery-field"><span>{copy.comparison}</span><select data-testid="comparison-comparison" value={selected.comparison} onChange={event => update('comparison', event.target.value)}>{COMPARISON_RESULTS.map(result => <option key={result} value={result}>{copy[result]}</option>)}</select></label>
        </div>
        <div className="cp-comparison-preview" data-testid="comparison-preview"><h5>{copy.preview}</h5><p>{selected.criterion || copy.unrecorded}</p><dl><div><dt>{copy.own_offer}</dt><dd>{selected.own_offer || copy.unrecorded}</dd></div><div><dt>{selected.name || copy.alternative_offer}</dt><dd>{selected.alternative_offer || copy.unrecorded}</dd></div></dl><p>{copy[selected.comparison]}</p></div>
        <details className="cp-discovery-remove"><summary>{copy.remove}</summary><p>{copy.removeHint}</p><button type="button" className="cp-builder-text-button" data-testid="comparison-remove" onClick={() => onChange(removeComparison(value, selected.id))}>{copy.remove}</button></details>
      </div>}
    </fieldset>
  </section>
}

export function AlternativeComparisonReview({ value, locale }) {
  const copy = COMPARISON_COPY[locale === 'nl' ? 'nl' : 'en']
  if (!isComparisonReview(value)) return <p role="alert">{copy.unsafe}</p>
  return <section className="cp-comparison-review" data-testid="comparison-review"><h4>{copy.review}</h4><p>{copy[value.status]}</p>
    {!!value.items.length && <><p>{copy.counts}</p><dl>{ALTERNATIVE_KINDS.filter(kind => value.counts[kind] > 0).map(kind => <div key={kind}><dt>{copy[kind]}</dt><dd>{value.counts[kind]}</dd></div>)}</dl>
      {value.items.map((item, index) => <details key={item.id}><summary>{copy.record} {index + 1} — {copy[item.kind]} — {copy[item.status]}</summary>{!!item.issues.length && <ul>{item.issues.map((issue, issueIndex) => <li key={`${issue}-${issueIndex}`}>{COMPARISON_ISSUES[issue]?.[locale === 'nl' ? 1 : 0] || copy.needs_review}</li>)}</ul>}</details>)}</>}
  </section>
}
