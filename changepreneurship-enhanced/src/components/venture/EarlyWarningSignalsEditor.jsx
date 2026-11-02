import { useState } from 'react'
import { secureUuid } from '../../lib/secureUuid.js'
import { GoalSources } from './GoalSources'
import { validComparisonDate } from '../../lib/alternativeComparisons'
import { SIGNAL_FIELDS, SIGNAL_OBSERVATION_FIELDS, SIGNAL_PLAN_FIELDS, SIGNAL_RESPONSE_FIELDS, SIGNAL_STATES, isSignalReview, removeSignal, signalView, updateSignal } from '../../lib/earlyWarningSignals'
import { SIGNAL_ISSUES } from '../../lib/earlyWarningSignalCopy'

const COPY = {
  en: { title: 'Signals to review (optional)', intro: 'Work on one signal at a time. Separate your watch plan, reported observations and possible response. This does not monitor external events or predict what will happen.', add: 'Add signal', choose: 'Signal to work on', unnamed: 'Untitled signal', limit: 'signals; maximum 50', plan: 'What to watch', observations: 'Reported observations and their own sources', response: 'Possible consequence and planned response',
    titleField: 'Signal name', driver: 'What external change matters?', indicator: 'What would you observe?', watch_condition: 'What would prompt you to review the situation?', latest_observation: 'What did you actually observe?', observed_on: 'Observation date', source: 'Describe where this observation came from', limitations: 'Limits and uncertainty', reported_state: 'What are you reporting now?', possible_consequence: 'What could this mean for the venture?', planned_response: 'What response would you review?', responsible_person: 'Who is responsible for reviewing it?', review_on: 'When will you review it?',
    unknown: 'Watch plan — no observation established', not_observed: 'Reported not observed', observed: 'Reported observed', mixed: 'Mixed reported observations', sources: 'Sources for this signal', sourceHint: 'Link sources for this specific signal. Sources for the overall environment account are not automatically evidence for this observation.',
    repair: 'Some saved signal details cannot be edited safely. Original data is retained; repair is required before editing or removing signals.', invalidDate: 'Use a real date as YYYY-MM-DD, or leave it blank. Invalid saved date text is retained until corrected.', invalidLength: 'Keep each answer within 2,000 characters.', remove: 'Remove this signal from the draft', removeHint: 'This changes the draft until you save. It does not remove source records or saved history.',
    review: 'Your signal review', not_provided: 'No signals supplied', needs_input: 'More details needed', needs_review: 'Review needed', due: 'Review date reached — this does not mean an event happened', unsafe: 'The signal review could not be read safely. Refresh before relying on it.', evidence: 'This signal’s source condition', current: 'Current linked sources — not independent verification', unlinked: 'No sources linked', unavailable: 'Source unavailable', stale: 'Source is out of date', undated: 'Source dates need review', weak: 'Source support needs review', changed: 'Source changed since acknowledgment', inspect: 'Inspect this signal’s linked source records', dateUnknown: 'Date unknown', },
  nl: { title: 'Signaleringen om te beoordelen (optioneel)', intro: 'Werk aan één signalering tegelijk. Houd het volgplan, gerapporteerde waarnemingen en een mogelijke reactie uit elkaar. Dit volgt geen externe gebeurtenissen en voorspelt niet wat er gaat gebeuren.', add: 'Signalering toevoegen', choose: 'Signalering om aan te werken', unnamed: 'Signalering zonder naam', limit: 'signaleringen; maximaal 50', plan: 'Wat wil je volgen?', observations: 'Gerapporteerde waarnemingen en eigen bronnen', response: 'Mogelijk gevolg en geplande reactie',
    titleField: 'Naam van de signalering', driver: 'Welke externe verandering is relevant?', indicator: 'Wat zou je waarnemen?', watch_condition: 'Wat geeft aanleiding om de situatie te beoordelen?', latest_observation: 'Wat heb je daadwerkelijk waargenomen?', observed_on: 'Datum van de waarneming', source: 'Beschrijf waar deze waarneming vandaan komt', limitations: 'Beperkingen en onzekerheid', reported_state: 'Wat rapporteer je nu?', possible_consequence: 'Wat kan dit betekenen voor de onderneming?', planned_response: 'Welke reactie zou je overwegen?', responsible_person: 'Wie is verantwoordelijk voor de beoordeling?', review_on: 'Wanneer beoordeel je dit opnieuw?',
    unknown: 'Volgplan — nog geen waarneming vastgesteld', not_observed: 'Gerapporteerd niet waargenomen', observed: 'Gerapporteerd waargenomen', mixed: 'Gemengde gerapporteerde waarnemingen', sources: 'Bronnen voor deze signalering', sourceHint: 'Koppel bronnen voor deze specifieke signalering. Bronnen voor het algemene omgevingsdossier gelden niet automatisch als onderbouwing van deze waarneming.',
    repair: 'Sommige opgeslagen signaleringsgegevens kunnen niet veilig worden bewerkt. De oorspronkelijke gegevens blijven behouden; herstel is nodig vóór bewerken of verwijderen.', invalidDate: 'Gebruik een echte datum als JJJJ-MM-DD of laat het veld leeg. Ongeldige opgeslagen datumtekst blijft bewaard totdat je die corrigeert.', invalidLength: 'Gebruik maximaal 2.000 tekens per antwoord.', remove: 'Deze signalering uit het concept verwijderen', removeHint: 'Dit wijzigt het concept totdat je opslaat. Brondossiers en opgeslagen geschiedenis worden niet verwijderd.',
    review: 'Beoordeling van je signaleringen', not_provided: 'Geen signaleringen opgegeven', needs_input: 'Meer informatie nodig', needs_review: 'Herbeoordeling nodig', due: 'Herbeoordelingsdatum bereikt — dit betekent niet dat een gebeurtenis heeft plaatsgevonden', unsafe: 'De beoordeling van de signaleringen kon niet veilig worden gelezen. Vernieuw voordat je die gebruikt.', evidence: 'Toestand van de bronnen voor deze signalering', current: 'Actuele gekoppelde bronnen — geen onafhankelijke verificatie', unlinked: 'Geen bronnen gekoppeld', unavailable: 'Bron niet beschikbaar', stale: 'Bron is verouderd', undated: 'Brondata vragen controle', weak: 'Onderbouwing vraagt controle', changed: 'Bron gewijzigd sinds bevestiging', inspect: 'Gekoppelde brondossiers van deze signalering bekijken', dateUnknown: 'Datum onbekend', },
}
function SignalField({ name, selected, update, copy }) {
  const date = ['observed_on', 'review_on'].includes(name)
  return <label className="cp-discovery-field"><span>{name === 'title' ? copy.titleField : copy[name]}</span>{date
    ? <input type="text" maxLength={2000} placeholder="YYYY-MM-DD" data-testid={`signal-${name}`} aria-invalid={!validComparisonDate(selected[name])} value={selected[name]} onChange={event => update(name, event.target.value)} />
    : <textarea rows={2} maxLength={2000} data-testid={`signal-${name}`} aria-invalid={selected[name].length > 2000} value={selected[name]} onChange={event => update(name, event.target.value)} />}</label>
}
export default function EarlyWarningSignalsEditor({ value, onChange, locale, disabled }) {
  const copy = COPY[locale === 'nl' ? 'nl' : 'en']
  const [selectedId, setSelectedId] = useState(null)
  const { items, needsRepair } = signalView(value)
  const selected = items.find(item => item.id === selectedId) || items[0]
  const locked = disabled || needsRepair
  const add = () => {
    if (locked || items.length >= 50) return
    const id = secureUuid()
    onChange([...(value ?? []), { id, reported_state: 'unknown', evidence_links: [] }]); setSelectedId(id)
  }
  const update = (field, answer) => onChange(updateSignal(value, selected.id, field, answer))
  return <section className="cp-early-warning-signals" data-testid="early-warning-signals" aria-label={copy.title}>
    <h4>{copy.title}</h4><p>{copy.intro}</p>{needsRepair && <p role="alert">{copy.repair}</p>}
    <fieldset disabled={locked} className="cp-discovery-item">
      {!!items.length && <label className="cp-discovery-field"><span>{copy.choose}</span><select data-testid="signal-select" value={selected.id} onChange={event => setSelectedId(event.target.value)}>{items.map((item, index) => <option key={item.id} value={item.id}>{item.title || `${copy.unnamed} ${index + 1}`}</option>)}</select></label>}
      <div className="cp-discovery-add"><button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="signal-add" disabled={locked || items.length >= 50} onClick={add}>{copy.add}</button><span>{items.length} {copy.limit}</span></div>
      {selected && <div key={selected.id} data-testid={`signal-row-${selected.id}`}>
        {SIGNAL_FIELDS.some(key => selected[key].length > 2000) && <p role="alert">{copy.invalidLength}</p>}
        {['observed_on', 'review_on'].some(key => !validComparisonDate(selected[key])) && <p role="alert">{copy.invalidDate}</p>}
        <details className="cp-discovery-section" data-testid="signal-plan" open><summary>{copy.plan}</summary><div className="cp-discovery-fields">{SIGNAL_PLAN_FIELDS.map(name => <SignalField key={name} name={name} selected={selected} update={update} copy={copy} />)}</div></details>
        <details className="cp-discovery-section" data-testid="signal-observations" open={selected.reported_state !== 'unknown' || SIGNAL_OBSERVATION_FIELDS.some(key => selected[key].trim()) || selected.evidence_links.length ? true : undefined}><summary>{copy.observations}</summary>
          <label className="cp-discovery-field"><span>{copy.reported_state}</span><select data-testid="signal-reported_state" value={selected.reported_state} onChange={event => update('reported_state', event.target.value)}>{SIGNAL_STATES.map(state => <option key={state} value={state}>{copy[state]}</option>)}</select></label>
          <div className="cp-discovery-fields">{SIGNAL_OBSERVATION_FIELDS.map(name => <SignalField key={name} name={name} selected={selected} update={update} copy={copy} />)}</div>
          <p>{copy.sourceHint}</p><div data-testid="signal-sources"><GoalSources key={`signal-sources-${selected.id}`} links={selected.evidence_links} onChange={links => update('evidence_links', links)} disabled={locked} label={`${copy.sources}: ${selected.title || copy.unnamed}`} locale={locale} /></div>
        </details>
        <details className="cp-discovery-section" data-testid="signal-response" open={SIGNAL_RESPONSE_FIELDS.some(key => selected[key].trim()) ? true : undefined}><summary>{copy.response}</summary><div className="cp-discovery-fields">{SIGNAL_RESPONSE_FIELDS.map(name => <SignalField key={name} name={name} selected={selected} update={update} copy={copy} />)}</div></details>
        <details className="cp-discovery-remove"><summary>{copy.remove}</summary><p>{copy.removeHint}</p><button type="button" className="cp-builder-text-button" data-testid="signal-remove" onClick={() => onChange(removeSignal(value, selected.id))}>{copy.remove}</button></details>
      </div>}
    </fieldset>
  </section>
}
export function EarlyWarningSignalReview({ value, locale }) {
  const copy = COPY[locale === 'nl' ? 'nl' : 'en']
  if (!isSignalReview(value)) return <p role="alert">{copy.unsafe}</p>
  return <section className="cp-signal-review" data-testid="signal-review"><h4>{copy.review}</h4><p>{copy[value.status]}</p>
    {value.items.map((item, index) => <details key={item.id}><summary>{item.title || `${copy.unnamed} ${index + 1}`} — {copy[item.status]}</summary><p>{copy[item.reported_state]}</p>{item.review_due && <p>{copy.due}</p>}<p>{copy.evidence}: {copy[item.evidence_status]}.</p>
      {!!item.issues.length && <ul>{item.issues.map((issue, issueIndex) => <li key={`${issue}-${issueIndex}`}>{SIGNAL_ISSUES[issue]?.[locale === 'nl' ? 1 : 0] || copy.needs_review}</li>)}</ul>}
      {!!item.linked_evidence.length && <details><summary>{copy.inspect}</summary><ul>{item.linked_evidence.map(source => <li key={source.id}>{source.description} — {source.collected_at || copy.dateUnknown} — {copy[source.condition]}</li>)}</ul></details>}
      {SIGNAL_FIELDS.filter(key => Object.hasOwn(item.field_errors, key)).map(key => <p key={key}>{key === 'title' ? copy.titleField : copy[key]}: {copy.needs_input}</p>)}
    </details>)}
  </section>
}
