import { useEffect, useRef, useState } from 'react'
import apiService from '../../services/api'
import { acknowledgeValue, isValueOptions, valuePreviewFacts } from '../../lib/offeringValueSources'

const COPY = {
  en: {
    title: 'Promises this offering is intended to deliver', hint: 'Inspect a saved value promise before linking it. A current reference is not proof of fit, a delivery guarantee or permission to launch.',
    select: 'Value promise to review', choose: 'Choose a saved promise', refresh: 'Refresh saved promises (keep my answers)', loading: 'Loading…',
    error: 'Saved promises could not be loaded safely. Your links and answers are unchanged; retry before acknowledging a version.',
    empty: 'No saved promises are available. Save a value promise first, then refresh.', inspect: 'Review this promise’s saved information',
    acknowledge: 'I reviewed this promise; link this version', acknowledged: 'This offering references the displayed version.',
    changed: 'The saved promise changed. Review it again before using its new version.', unavailable: 'Linked promise unavailable',
    remove: 'Remove this link from the draft', linked: 'Promises already linked', status: 'Saved promise condition',
    current: 'Current recorded sources — not independent validation', needs_review: 'Review needed',
    evidence_status: 'Source condition', customer_status: 'Linked stakeholder group condition', unlinked: 'No linked records', unknown: 'Not established',
    supports: 'Reported support', mixed: 'Mixed observations', contradicts: 'Reported contradiction',
    sourceReview: 'Sources require review', sourceUnavailable: 'Source unavailable', sourceChanged: 'Source changed since review', stale: 'Source is out of date', undated: 'Source dates need review', weak: 'Source does not establish direct support',
    current_state: 'Saved promise context', desired_state: 'Intended outcome', accountable_owner: 'Responsible person', key_assumption: 'Key assumption',
    applicability: 'How this component is handled', active_internally: 'Handled internally', partner_provided: 'Provided by a partner', outsourced: 'Outsourced', automated: 'Automated', planned: 'Planned', experimenting: 'Being tested', deliberately_deferred: 'Deliberately deferred', not_applicable: 'Not applicable',
    plannedTest: 'Planned, not yet run', running: 'In progress', observed: 'Observations recorded',
    sourceRecords: 'Linked source record IDs', customerRecords: 'Linked stakeholder group IDs',
  },
  nl: {
    title: 'Beloften die dit aanbod moet waarmaken', hint: 'Bekijk een opgeslagen waardebelofte voordat je die koppelt. Een actuele verwijzing bewijst geen aansluiting, gegarandeerde levering of toestemming om te lanceren.',
    select: 'Waardebelofte om te beoordelen', choose: 'Kies een opgeslagen belofte', refresh: 'Opgeslagen beloften vernieuwen (antwoorden behouden)', loading: 'Laden…',
    error: 'Opgeslagen beloften konden niet veilig worden geladen. Koppelingen en antwoorden zijn behouden; probeer opnieuw voordat je een versie bevestigt.',
    empty: 'Er zijn nog geen opgeslagen beloften beschikbaar. Sla eerst een waardebelofte op en vernieuw daarna.', inspect: 'Opgeslagen informatie over deze belofte beoordelen',
    acknowledge: 'Ik heb deze belofte beoordeeld; koppel deze versie', acknowledged: 'Dit aanbod verwijst naar de getoonde versie.',
    changed: 'De opgeslagen belofte is gewijzigd. Beoordeel die opnieuw voordat je de nieuwe versie gebruikt.', unavailable: 'Gekoppelde belofte niet beschikbaar',
    remove: 'Deze koppeling uit het concept verwijderen', linked: 'Al gekoppelde beloften', status: 'Toestand van de opgeslagen belofte',
    current: 'Actuele vastgelegde bronnen — geen onafhankelijke validatie', needs_review: 'Herbeoordeling nodig',
    evidence_status: 'Toestand van de bronnen', customer_status: 'Toestand van de gekoppelde doelgroep', unlinked: 'Geen dossiers gekoppeld', unknown: 'Niet vastgesteld',
    supports: 'Gerapporteerde steun', mixed: 'Gemengde waarnemingen', contradicts: 'Gerapporteerde tegenspraak',
    sourceReview: 'Bronnen vragen herbeoordeling', sourceUnavailable: 'Bron niet beschikbaar', sourceChanged: 'Bron gewijzigd sinds beoordeling', stale: 'Bron is verouderd', undated: 'Brondata vragen herbeoordeling', weak: 'Bron toont geen directe ondersteuning aan',
    current_state: 'Opgeslagen context van de belofte', desired_state: 'Gewenste uitkomst', accountable_owner: 'Verantwoordelijke', key_assumption: 'Belangrijkste aanname',
    applicability: 'Hoe deze component is geregeld', active_internally: 'Intern geregeld', partner_provided: 'Geleverd door een partner', outsourced: 'Uitbesteed', automated: 'Geautomatiseerd', planned: 'Gepland', experimenting: 'Wordt getoetst', deliberately_deferred: 'Bewust uitgesteld', not_applicable: 'Niet van toepassing',
    plannedTest: 'Gepland, nog niet uitgevoerd', running: 'In uitvoering', observed: 'Waarnemingen vastgelegd',
    sourceRecords: 'Nummers van gekoppelde brondossiers', customerRecords: 'Nummers van gekoppelde doelgroepen',
  },
}

function factValue(key, value, copy) {
  if (['evidence_status', 'customer_status'].includes(key)) return value === 'unavailable' ? copy.sourceUnavailable : value === 'changed' ? copy.sourceChanged : copy[value] || copy.sourceReview
  if (key === 'test_stage' && value === 'planned') return copy.plannedTest
  return ['finding', 'applicability', 'test_stage'].includes(key) ? copy[value] || copy.unknown : value
}

export default function OfferingValueLinks({ options: supplied, links, onChange, disabled, locale, labels }) {
  const copy = locale === 'nl' ? COPY.nl : COPY.en
  const [options, setOptions] = useState(() => isValueOptions(supplied) ? supplied : [])
  const [selection, setSelection] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(() => !isValueOptions(supplied))
  const request = useRef(null)
  useEffect(() => {
    request.current?.abort(); setLoading(false)
    if (isValueOptions(supplied)) { setOptions(supplied); setError(false) }
    else setError(true)
  }, [supplied])
  useEffect(() => () => request.current?.abort(), [])
  const refresh = async () => {
    if (disabled || loading) return
    const controller = new AbortController()
    request.current?.abort(); request.current = controller
    setLoading(true); setError(false)
    try {
      const response = await apiService.get('/v1/venture-builder/components', { signal: controller.signal })
      if (controller.signal.aborted || request.current !== controller) return
      const components = response.data?.components
      const matches = Array.isArray(components) ? components.filter(item => item?.id === 'offering_portfolio') : []
      const inputs = matches.length === 1 && matches[0].inputs
      const registers = Array.isArray(inputs) ? inputs.filter(input => input?.key === 'offering_register') : []
      const rows = registers.length === 1 ? registers[0].value_options : null
      if (!response.success || !isValueOptions(rows)) setError(true)
      else setOptions(rows)
    } catch { if (!controller.signal.aborted && request.current === controller) setError(true) }
    finally { if (!controller.signal.aborted && request.current === controller) setLoading(false) }
  }
  const option = options.find(row => row.id === selection)
  const linked = option && links.find(row => row.id === option.id)
  const locked = disabled || loading || error
  return <section className="cp-discovery-links" data-testid="value-links" aria-label={copy.title}>
    <h4>{copy.title}</h4><p>{copy.hint}</p>
    <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="value-refresh" disabled={disabled || loading} onClick={refresh}>{loading ? copy.loading : copy.refresh}</button>
    {error && <p role="alert">{copy.error}</p>}
    {!options.length && !error && <p>{copy.empty}</p>}
    {!!options.length && <label className="cp-discovery-field cp-discovery-customer-select"><span>{copy.select}</span><select data-testid="offering-value-select" disabled={disabled || loading} value={selection} onChange={event => setSelection(event.target.value)}>
      <option value="">{copy.choose}</option>{options.map(row => <option key={row.id} value={row.id} data-testid={`value-option-${row.id}`}>{row.title || row.id}</option>)}
    </select></label>}
    {option && <details key={`${option.id}-${option.basis}`} className="cp-discovery-customer-preview" data-testid={`value-preview-${option.id}`}>
      <summary>{copy.inspect}</summary><p>{copy.status}: {copy[option.status] || copy.needs_review}.</p>
      <dl>{valuePreviewFacts(option.preview).map(([key, value]) => <div key={key}><dt>{copy[key] || (locale === 'nl' ? labels[key] : null) || key.replaceAll('_', ' ')}</dt><dd>{factValue(key, value, copy)}</dd></div>)}</dl>
      {!!option.preview.evidence_links.length && <p>{copy.sourceRecords}: {option.preview.evidence_links.map(link => link.id).join(', ')}</p>}
      {!!option.preview.customer_links.length && <p>{copy.customerRecords}: {option.preview.customer_links.map(link => link.id).join(', ')}</p>}
      {linked?.basis === option.basis ? <p data-testid="offering-value-acknowledged">{copy.acknowledged}</p> : <>
        {linked && <p>{copy.changed}</p>}
        <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid={`value-acknowledge-${option.id}`} disabled={locked || (!linked && links.length >= 50)} onClick={() => onChange(acknowledgeValue(links, option))}>{copy.acknowledge}</button>
      </>}
    </details>}
    {!!links.length && <div className="cp-discovery-linked-customers"><h5>{copy.linked}</h5><ul>{links.map(link => {
      const current = options.find(row => row.id === link.id)
      return <li key={link.id}><span>{current?.title || `${copy.unavailable}: ${link.id}`}</span>
        {current && <span> — {link.basis === current.basis ? copy[current.status] || copy.needs_review : copy.changed}</span>}
        <button type="button" className="cp-builder-text-button" disabled={disabled || loading} onClick={() => onChange(links.filter(row => row.id !== link.id))}>{copy.remove}</button>
      </li>
    })}</ul></div>}
  </section>
}
