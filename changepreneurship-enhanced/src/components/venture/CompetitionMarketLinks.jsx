import { useEffect, useRef, useState } from 'react'
import apiService from '../../services/api'
import { acknowledgeMarket, isMarketOptions, marketPreviewFacts, MARKET_ESTIMATE_FIELDS } from '../../lib/competitionMarketSources'

const COPY = {
  en: { title: 'Markets used for this comparison', hint: 'Inspect the saved market and its assumptions before linking a version. Current references do not independently establish competitor facts, market share or competitive advantage.', select: 'Market to review', choose: 'Choose a saved market', refresh: 'Refresh saved markets (keep my answers)', loading: 'Loading…', error: 'Saved markets could not be loaded safely. Your links and answers are unchanged; retry before acknowledging a version.', empty: 'No saved markets are available. Save a market first, then refresh.', inspect: 'Review this market’s saved information', acknowledge: 'I reviewed this market; link this version', acknowledged: 'This comparison references the displayed version.', changed: 'The saved market changed. Review it before using its new version.', unavailable: 'Linked market unavailable', remove: 'Remove this link from the draft', linked: 'Markets already linked', status: 'Saved market condition',
    current: 'Current recorded sources — not independent validation', needs_review: 'Review needed', evidence_status: 'Source condition', customer_status: 'Linked stakeholder condition', unlinked: 'No linked records', unknown: 'Not established', supports: 'Reported support', mixed: 'Mixed observations', contradicts: 'Reported contradiction', sourceReview: 'Sources require review', sourceUnavailable: 'Source unavailable', sourceChanged: 'Source changed since review', stale: 'Source is out of date', undated: 'Source dates need review', weak: 'Source does not establish direct support',
    current_state: 'Saved market context', desired_state: 'Intended outcome', accountable_owner: 'Responsible person', key_assumption: 'Key assumption', applicability: 'How this component is handled', active_internally: 'Handled internally', partner_provided: 'Provided by a partner', outsourced: 'Outsourced', automated: 'Automated', planned: 'Planned', experimenting: 'Being tested', deliberately_deferred: 'Deliberately deferred', not_applicable: 'Not applicable', sourceRecords: 'Linked source record IDs', customerRecords: 'Linked stakeholder record IDs',
    estimate: 'Saved market estimates — not actual sales or demand', noEstimate: 'No structured estimate supplied', unit: 'Shared unit', currency: 'Currency', people: 'People', organisations: 'Organisations', transactions: 'Transactions', geography: 'Shared geographic area', period: 'Shared period', population: 'Shared population', source: 'Estimate source', method: 'Estimate method', assumptions: 'Estimate assumptions', tam: 'Total potential market', sam: 'Market that can be served', som: 'Market realistically within reach', },
  nl: { title: 'Markten voor deze vergelijking', hint: 'Bekijk de opgeslagen markt en aannames voordat je een versie koppelt. Actuele verwijzingen bewijzen niet onafhankelijk de concurrentiefeiten, het marktaandeel of een concurrentievoordeel.', select: 'Markt om te beoordelen', choose: 'Kies een opgeslagen markt', refresh: 'Opgeslagen markten vernieuwen (antwoorden behouden)', loading: 'Laden…', error: 'Opgeslagen markten konden niet veilig worden geladen. Koppelingen en antwoorden zijn behouden; probeer opnieuw voordat je een versie bevestigt.', empty: 'Er zijn nog geen opgeslagen markten. Sla eerst een markt op en vernieuw daarna.', inspect: 'Opgeslagen informatie over deze markt beoordelen', acknowledge: 'Ik heb deze markt beoordeeld; koppel deze versie', acknowledged: 'Deze vergelijking verwijst naar de getoonde versie.', changed: 'De opgeslagen markt is gewijzigd. Beoordeel die voordat je de nieuwe versie gebruikt.', unavailable: 'Gekoppelde markt niet beschikbaar', remove: 'Deze koppeling uit het concept verwijderen', linked: 'Al gekoppelde markten', status: 'Toestand van de opgeslagen markt',
    current: 'Actuele vastgelegde bronnen — geen onafhankelijke validatie', needs_review: 'Herbeoordeling nodig', evidence_status: 'Toestand van de bronnen', customer_status: 'Toestand van de gekoppelde doelgroep', unlinked: 'Geen dossiers gekoppeld', unknown: 'Niet vastgesteld', supports: 'Gerapporteerde steun', mixed: 'Gemengde waarnemingen', contradicts: 'Gerapporteerde tegenspraak', sourceReview: 'Bronnen vragen herbeoordeling', sourceUnavailable: 'Bron niet beschikbaar', sourceChanged: 'Bron gewijzigd sinds beoordeling', stale: 'Bron is verouderd', undated: 'Brondata vragen herbeoordeling', weak: 'Bron toont geen directe ondersteuning aan',
    current_state: 'Opgeslagen marktcontext', desired_state: 'Gewenste uitkomst', accountable_owner: 'Verantwoordelijke', key_assumption: 'Belangrijkste aanname', applicability: 'Hoe deze component is geregeld', active_internally: 'Intern geregeld', partner_provided: 'Geleverd door een partner', outsourced: 'Uitbesteed', automated: 'Geautomatiseerd', planned: 'Gepland', experimenting: 'Wordt getoetst', deliberately_deferred: 'Bewust uitgesteld', not_applicable: 'Niet van toepassing', sourceRecords: 'Nummers van gekoppelde brondossiers', customerRecords: 'Nummers van gekoppelde doelgroepdossiers',
    estimate: 'Opgeslagen marktschattingen — geen daadwerkelijke verkoop of vraag', noEstimate: 'Geen gestructureerde schatting opgegeven', unit: 'Gedeelde eenheid', currency: 'Valuta', people: 'Personen', organisations: 'Organisaties', transactions: 'Transacties', geography: 'Gedeeld geografisch gebied', period: 'Gedeelde periode', population: 'Gedeelde populatie', source: 'Bron van de schatting', method: 'Schattingsmethode', assumptions: 'Aannames bij de schatting', tam: 'Totale potentiële markt', sam: 'Markt die bediend kan worden', som: 'Markt die realistisch binnen bereik ligt', },
}
function factValue(key, value, copy) {
  if (['evidence_status', 'customer_status'].includes(key)) return value === 'unavailable' ? copy.sourceUnavailable : value === 'changed' ? copy.sourceChanged : copy[value] || copy.sourceReview
  return ['finding', 'applicability'].includes(key) ? copy[value] || copy.unknown : value
}
export default function CompetitionMarketLinks({ options: supplied, links, onChange, disabled, locale, labels, context = 'competition' }) {
  const environment = context === 'environment'
  const copy = { ...COPY[locale === 'nl' ? 'nl' : 'en'], ...(environment ? locale === 'nl' ? { title: 'Markten waarop deze ontwikkelingen betrekking hebben', hint: 'Beoordeel de opgeslagen markt en aannames voordat je een versie koppelt. De koppeling bewijst geen actuele externe gebeurtenis, wetgeving of voorspelling.', acknowledged: 'Dit omgevingsdossier verwijst naar de getoonde versie.' } : { title: 'Markets affected by these developments', hint: 'Review the saved market and its assumptions before linking a version. The reference does not establish a current external event, law or forecast.', acknowledged: 'This environment account references the displayed version.' } : {}) }
  const [options, setOptions] = useState(() => isMarketOptions(supplied) ? supplied : [])
  const [selection, setSelection] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(() => !isMarketOptions(supplied))
  const request = useRef(null)
  useEffect(() => {
    request.current?.abort(); setLoading(false)
    if (isMarketOptions(supplied)) { setOptions(supplied); setError(false) }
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
      const matches = Array.isArray(components) ? components.filter(item => item?.id === (environment ? 'external_environment' : 'competition_ecosystem')) : []
      const inputs = matches.length === 1 && matches[0].inputs
      const registers = Array.isArray(inputs) ? inputs.filter(input => input?.key === (environment ? 'environment_register' : 'competition_register')) : []
      const rows = registers.length === 1 ? registers[0].market_options : null
      if (!response.success || !isMarketOptions(rows)) setError(true)
      else setOptions(rows)
    } catch { if (!controller.signal.aborted && request.current === controller) setError(true) }
    finally { if (!controller.signal.aborted && request.current === controller) setLoading(false) }
  }
  const option = options.find(row => row.id === selection)
  const linked = option && links.find(row => row.id === option.id)
  const locked = disabled || loading || error
  return <section className="cp-discovery-links" data-testid="market-links" aria-label={copy.title}>
    <h4>{copy.title}</h4><p>{copy.hint}</p>
    <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid="market-refresh" disabled={disabled || loading} onClick={refresh}>{loading ? copy.loading : copy.refresh}</button>
    {error && <p role="alert">{copy.error}</p>}{!options.length && !error && <p>{copy.empty}</p>}
    {!!options.length && <label className="cp-discovery-field cp-discovery-customer-select"><span>{copy.select}</span><select data-testid={environment ? 'environment-market-select' : 'competition-market-select'} disabled={disabled || loading} value={selection} onChange={event => setSelection(event.target.value)}><option value="">{copy.choose}</option>{options.map(row => <option key={row.id} value={row.id}>{row.title || row.id}</option>)}</select></label>}
    {option && <details key={`${option.id}-${option.basis}`} className="cp-discovery-customer-preview" data-testid={`market-preview-${option.id}`}>
      <summary>{copy.inspect}</summary><p>{copy.status}: {copy[option.status]}.</p>
      <dl>{marketPreviewFacts(option.preview).map(([key, value]) => <div key={key}><dt>{copy[key] || (locale === 'nl' ? labels[key] : null) || key.replaceAll('_', ' ')}</dt><dd>{factValue(key, value, copy)}</dd></div>)}</dl>
      <h5>{copy.estimate}</h5>{Object.keys(option.preview.market_estimate).length ? <dl>{MARKET_ESTIMATE_FIELDS.filter(key => option.preview.market_estimate[key] !== '').map(key => <div key={key}><dt>{copy[key]}</dt><dd>{key === 'unit' ? copy[option.preview.market_estimate[key]] : option.preview.market_estimate[key]}</dd></div>)}</dl> : <p>{copy.noEstimate}</p>}
      {!!option.preview.evidence_links.length && <p>{copy.sourceRecords}: {option.preview.evidence_links.map(link => link.id).join(', ')}</p>}
      {!!option.preview.customer_links.length && <p>{copy.customerRecords}: {option.preview.customer_links.map(link => link.id).join(', ')}</p>}
      {linked?.basis === option.basis ? <p data-testid={environment ? 'environment-market-acknowledged' : 'competition-market-acknowledged'}>{copy.acknowledged}</p> : <>{linked && <p>{copy.changed}</p>}<button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid={`market-acknowledge-${option.id}`} disabled={locked || (!linked && links.length >= 50)} onClick={() => onChange(acknowledgeMarket(links, option))}>{copy.acknowledge}</button></>}
    </details>}
    {!!links.length && <div className="cp-discovery-linked-customers"><h5>{copy.linked}</h5><ul>{links.map(link => {
      const current = options.find(row => row.id === link.id)
      return <li key={link.id}><span>{current?.title || `${copy.unavailable}: ${link.id}`}</span>{current && <span> — {link.basis === current.basis ? copy[current.status] : copy.changed}</span>}<button type="button" className="cp-builder-text-button" disabled={disabled || loading} onClick={() => onChange(links.filter(row => row.id !== link.id))}>{copy.remove}</button></li>
    })}</ul></div>}
  </section>
}
