import { useState } from 'react'
import { secureUuid } from '../../lib/secureUuid.js'
import { exchangeFlowView, updateExchangeFlow, removeExchangeFlow, FLOW_FIELDS, FLOW_KINDS } from '../../lib/exchangeFlows'

const COPY = {
  en: {
    title: 'Individual exchanges (optional)', intro: 'Describe one planned or reported exchange at a time. Partial answers can be saved. This does not move money, resources or information.',
    add: 'Add exchange', choose: 'Exchange to work on', unnamed: 'Unnamed exchange', kind: 'What is exchanged?',
    unknown: 'Not yet established', resource: 'Resource', information: 'Information', money: 'Money or funding',
    from_party: 'Sender or provider', to_party: 'Recipient', description: 'What is provided?', condition: 'Under what conditions?', risk_owner: 'Who carries the stated risk?',
    sender: 'Sender not yet recorded', recipient: 'Recipient not yet recorded', descriptionMissing: 'Exchange not yet described',
    repair: 'Saved exchanges contain details this editor cannot safely change. They remain intact; repair is needed before editing or removing exchanges.',
    preview: 'Reported exchange, not an executed transaction', remove: 'Remove this exchange from the draft', removeHint: 'Removal only takes effect when you save this model. No external transaction is cancelled.',
    limit: 'exchanges; maximum 50',
  },
  nl: {
    title: 'Afzonderlijke uitwisselingen (optioneel)', intro: 'Beschrijf één geplande of gerapporteerde uitwisseling tegelijk. Tussentijdse antwoorden kun je opslaan. Dit verplaatst geen geld, middelen of informatie.',
    add: 'Uitwisseling toevoegen', choose: 'Uitwisseling om aan te werken', unnamed: 'Uitwisseling zonder naam', kind: 'Wat wordt uitgewisseld?',
    unknown: 'Nog niet vastgesteld', resource: 'Middel', information: 'Informatie', money: 'Geld of financiering',
    from_party: 'Afzender of leverancier', to_party: 'Ontvanger', description: 'Wat wordt geleverd?', condition: 'Onder welke voorwaarden?', risk_owner: 'Wie draagt het genoemde risico?',
    sender: 'Afzender nog niet vastgelegd', recipient: 'Ontvanger nog niet vastgelegd', descriptionMissing: 'Uitwisseling nog niet beschreven',
    repair: 'Opgeslagen uitwisselingen bevatten gegevens die deze editor niet veilig kan wijzigen. Ze blijven behouden; herstel is nodig vóór bewerken of verwijderen.',
    preview: 'Gerapporteerde uitwisseling, geen uitgevoerde transactie', remove: 'Deze uitwisseling uit het concept verwijderen', removeHint: 'Verwijderen wordt pas opgeslagen als je dit model opslaat. Er wordt geen externe transactie geannuleerd.',
    limit: 'uitwisselingen; maximaal 50',
  },
}
export default function ExchangeFlowEditor({ value, onChange, locale, disabled }) {
  const copy = locale === 'nl' ? COPY.nl : COPY.en
  const [selectedId, setSelectedId] = useState(null)
  const { flows, needsRepair } = exchangeFlowView(value)
  const selected = flows.find(flow => flow.id === selectedId) || flows[0]
  const locked = disabled || needsRepair
  const add = () => {
    if (locked || flows.length >= 50) return
    const id = secureUuid()
    onChange([...(value ?? []), { id, kind: 'unknown' }]); setSelectedId(id)
  }
  return <section className="cp-exchange-flows" data-testid="exchange-flows" aria-label={copy.title}>
    <h4>{copy.title}</h4><p>{copy.intro}</p>
    {needsRepair && <p role="alert" className="cp-discovery-warning">{copy.repair}</p>}
    <fieldset disabled={locked} className="cp-discovery-item">
      {!!flows.length && <label className="cp-discovery-field"><span>{copy.choose}</span><select data-testid="exchange-flow-select" value={selected.id} onChange={event => setSelectedId(event.target.value)}>
        {flows.map((flow, index) => <option key={flow.id} value={flow.id}>{flow.description || `${copy.unnamed} ${index + 1}`}</option>)}
      </select></label>}
      <div className="cp-discovery-add"><button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="exchange-flow-add" disabled={locked || flows.length >= 50} onClick={add}>{copy.add}</button><span>{flows.length} {copy.limit}</span></div>
      {selected && <>
        <label className="cp-discovery-field"><span>{copy.kind}</span><select data-testid="exchange-flow-kind" value={selected.kind} onChange={event => onChange(updateExchangeFlow(value, selected.id, 'kind', event.target.value))}>
          {FLOW_KINDS.map(kind => <option key={kind} value={kind}>{copy[kind]}</option>)}
        </select></label>
        <div className="cp-discovery-fields">{FLOW_FIELDS.map(field => <label key={field} className="cp-discovery-field"><span>{copy[field]}</span><textarea rows={2} maxLength={2000} data-testid={`exchange-flow-${field}`} value={selected[field]} onChange={event => onChange(updateExchangeFlow(value, selected.id, field, event.target.value))} /></label>)}</div>
        <div className="cp-exchange-preview" data-testid="exchange-flow-preview" aria-label={copy.preview}><p>{copy.preview}</p><ol><li>{selected.from_party || copy.sender}</li><li><span aria-hidden="true">→ </span>{selected.description || copy.descriptionMissing}</li><li><span aria-hidden="true">→ </span>{selected.to_party || copy.recipient}</li></ol></div>
        <details className="cp-discovery-remove"><summary>{copy.remove}</summary><p>{copy.removeHint}</p><button type="button" className="cp-builder-text-button" data-testid="exchange-flow-remove" onClick={() => onChange(removeExchangeFlow(value, selected.id))}>{copy.remove}</button></details>
      </>}
    </fieldset>
  </section>
}
