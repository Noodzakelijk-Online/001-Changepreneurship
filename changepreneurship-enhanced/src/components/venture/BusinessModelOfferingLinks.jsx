import { useEffect, useRef, useState } from 'react'
import apiService from '../../services/api'
import { acknowledgeOffering, isOfferingOptions, offeringPreviewFacts } from '../../lib/businessModelOfferingSources'

const COPY = {
  en: {
    title: 'Offerings this model is intended to support', hint: 'Inspect saved offerings before linking them. Current references do not establish delivery, funding, profitability or permission to operate.',
    select: 'Offering to review', choose: 'Choose a saved offering', refresh: 'Refresh saved offerings (keep my answers)', loading: 'Loading…',
    error: 'Saved offerings could not be loaded safely. Your links and answers are unchanged; retry before acknowledging a version.',
    empty: 'No saved offerings are available. Save an offering first, then refresh.', inspect: 'Review this offering’s saved information',
    acknowledge: 'I reviewed this offering; link this version', acknowledged: 'This model references the displayed version.',
    changed: 'The saved offering changed. Review it again before using its new version.', unavailable: 'Linked offering unavailable',
    remove: 'Remove this link from the draft', linked: 'Offerings already linked', status: 'Saved offering condition',
    current: 'Current recorded sources — not independent validation', needs_review: 'Review needed',
    evidence_status: 'Source condition', value_status: 'Linked promise condition', unlinked: 'No linked records', unknown: 'Not established',
    supports: 'Reported support', mixed: 'Mixed observations', contradicts: 'Reported contradiction',
    sourceReview: 'Sources require review', sourceUnavailable: 'Source unavailable', sourceChanged: 'Source changed since review', stale: 'Source is out of date', undated: 'Source dates need review', weak: 'Source does not establish direct support',
    current_state: 'Saved offering context', desired_state: 'Intended outcome', accountable_owner: 'Responsible person', key_assumption: 'Key assumption',
    applicability: 'How this component is handled', active_internally: 'Handled internally', partner_provided: 'Provided by a partner', outsourced: 'Outsourced', automated: 'Automated', planned: 'Planned', experimenting: 'Being tested', deliberately_deferred: 'Deliberately deferred', not_applicable: 'Not applicable',
    pilot: 'Reported pilot delivery', active: 'Reported in use', deprecating: 'Being phased out', retired: 'Reported retired',
    sourceRecords: 'Linked source record IDs', valueRecords: 'Linked value promise IDs',
  },
  nl: {
    title: 'Aanbod waarop dit model is gericht', hint: 'Bekijk opgeslagen aanbod voordat je het koppelt. Actuele verwijzingen bewijzen geen levering, financiering, winstgevendheid of toestemming om actief te zijn.',
    select: 'Aanbod om te beoordelen', choose: 'Kies opgeslagen aanbod', refresh: 'Opgeslagen aanbod vernieuwen (antwoorden behouden)', loading: 'Laden…',
    error: 'Opgeslagen aanbod kon niet veilig worden geladen. Koppelingen en antwoorden zijn behouden; probeer opnieuw voordat je een versie bevestigt.',
    empty: 'Er is nog geen opgeslagen aanbod beschikbaar. Sla eerst aanbod op en vernieuw daarna.', inspect: 'Opgeslagen informatie over dit aanbod beoordelen',
    acknowledge: 'Ik heb dit aanbod beoordeeld; koppel deze versie', acknowledged: 'Dit model verwijst naar de getoonde versie.',
    changed: 'Het opgeslagen aanbod is gewijzigd. Beoordeel het opnieuw voordat je de nieuwe versie gebruikt.', unavailable: 'Gekoppeld aanbod niet beschikbaar',
    remove: 'Deze koppeling uit het concept verwijderen', linked: 'Al gekoppeld aanbod', status: 'Toestand van het opgeslagen aanbod',
    current: 'Actuele vastgelegde bronnen — geen onafhankelijke validatie', needs_review: 'Herbeoordeling nodig',
    evidence_status: 'Toestand van de bronnen', value_status: 'Toestand van de gekoppelde belofte', unlinked: 'Geen dossiers gekoppeld', unknown: 'Niet vastgesteld',
    supports: 'Gerapporteerde steun', mixed: 'Gemengde waarnemingen', contradicts: 'Gerapporteerde tegenspraak',
    sourceReview: 'Bronnen vragen herbeoordeling', sourceUnavailable: 'Bron niet beschikbaar', sourceChanged: 'Bron gewijzigd sinds beoordeling', stale: 'Bron is verouderd', undated: 'Brondata vragen herbeoordeling', weak: 'Bron toont geen directe ondersteuning aan',
    current_state: 'Opgeslagen context van het aanbod', desired_state: 'Gewenste uitkomst', accountable_owner: 'Verantwoordelijke', key_assumption: 'Belangrijkste aanname',
    applicability: 'Hoe deze component is geregeld', active_internally: 'Intern geregeld', partner_provided: 'Geleverd door een partner', outsourced: 'Uitbesteed', automated: 'Geautomatiseerd', planned: 'Gepland', experimenting: 'Wordt getoetst', deliberately_deferred: 'Bewust uitgesteld', not_applicable: 'Niet van toepassing',
    pilot: 'Gerapporteerde proeflevering', active: 'Gerapporteerd in gebruik', deprecating: 'Wordt afgebouwd', retired: 'Gerapporteerd beëindigd',
    sourceRecords: 'Nummers van gekoppelde brondossiers', valueRecords: 'Nummers van gekoppelde waardebeloften',
  },
}
function factValue(key, value, copy) {
  if (['evidence_status', 'value_status'].includes(key)) return value === 'unavailable' ? copy.sourceUnavailable : value === 'changed' ? copy.sourceChanged : copy[value] || copy.sourceReview
  return ['finding', 'applicability', 'lifecycle_stage'].includes(key) ? copy[value] || copy.unknown : value
}
export default function BusinessModelOfferingLinks({ options: supplied, links, onChange, disabled, locale, labels }) {
  const copy = locale === 'nl' ? COPY.nl : COPY.en
  const [options, setOptions] = useState(() => isOfferingOptions(supplied) ? supplied : [])
  const [selection, setSelection] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(() => !isOfferingOptions(supplied))
  const request = useRef(null)
  useEffect(() => {
    request.current?.abort(); setLoading(false)
    if (isOfferingOptions(supplied)) { setOptions(supplied); setError(false) }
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
      const matches = Array.isArray(components) ? components.filter(item => item?.id === 'business_model') : []
      const inputs = matches.length === 1 && matches[0].inputs
      const registers = Array.isArray(inputs) ? inputs.filter(input => input?.key === 'business_model_register') : []
      const rows = registers.length === 1 ? registers[0].offering_options : null
      if (!response.success || !isOfferingOptions(rows)) setError(true)
      else setOptions(rows)
    } catch { if (!controller.signal.aborted && request.current === controller) setError(true) }
    finally { if (!controller.signal.aborted && request.current === controller) setLoading(false) }
  }
  const option = options.find(row => row.id === selection)
  const linked = option && links.find(row => row.id === option.id)
  const locked = disabled || loading || error
  return <section className="cp-discovery-links" data-testid="offering-links" aria-label={copy.title}>
    <h4>{copy.title}</h4><p>{copy.hint}</p>
    <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="offering-refresh" disabled={disabled || loading} onClick={refresh}>{loading ? copy.loading : copy.refresh}</button>
    {error && <p role="alert">{copy.error}</p>}
    {!options.length && !error && <p>{copy.empty}</p>}
    {!!options.length && <label className="cp-discovery-field cp-discovery-customer-select"><span>{copy.select}</span><select data-testid="business-model-offering-select" disabled={disabled || loading} value={selection} onChange={event => setSelection(event.target.value)}>
      <option value="">{copy.choose}</option>{options.map(row => <option key={row.id} value={row.id}>{row.title || row.id}</option>)}
    </select></label>}
    {option && <details key={`${option.id}-${option.basis}`} className="cp-discovery-customer-preview" data-testid={`offering-preview-${option.id}`}>
      <summary>{copy.inspect}</summary><p>{copy.status}: {copy[option.status] || copy.needs_review}.</p>
      <dl>{offeringPreviewFacts(option.preview).map(([key, value]) => <div key={key}><dt>{copy[key] || (locale === 'nl' ? labels[key] : null) || key.replaceAll('_', ' ')}</dt><dd>{factValue(key, value, copy)}</dd></div>)}</dl>
      {!!option.preview.evidence_links.length && <p>{copy.sourceRecords}: {option.preview.evidence_links.map(link => link.id).join(', ')}</p>}
      {!!option.preview.value_links.length && <p>{copy.valueRecords}: {option.preview.value_links.map(link => link.id).join(', ')}</p>}
      {linked?.basis === option.basis ? <p data-testid="business-model-offering-acknowledged">{copy.acknowledged}</p> : <>
        {linked && <p>{copy.changed}</p>}
        <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid={`offering-acknowledge-${option.id}`} disabled={locked || (!linked && links.length >= 50)} onClick={() => onChange(acknowledgeOffering(links, option))}>{copy.acknowledge}</button>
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
