import { useEffect, useRef, useState } from 'react'
import apiService from '../../services/api'
import { acknowledgeCustomer, customerPreviewFacts, isCustomerOptions } from '../../lib/valueCustomerSources'

const COPY = {
  en: {
    title: 'Who this promise is for', hint: 'Review a saved customer, user or beneficiary group, then explicitly link its current version. These are reported facts, not independently validated demand.',
    select: 'Stakeholder group to review', choose: 'Choose a saved group', refresh: 'Refresh saved groups (keep my answers)', loading: 'Loading…',
    error: 'Saved groups could not be loaded safely. Your links and answers are unchanged; retry before acknowledging a version.',
    empty: 'No saved groups are available. Save a customer, user or beneficiary group first, then refresh.',
    inspect: 'Review this group’s saved information', acknowledge: 'I reviewed this group; link this version',
    acknowledged: 'This promise references the displayed version.', changed: 'The saved group changed. Review it again before using its new version.',
    unavailable: 'Linked group unavailable', remove: 'Remove this link from the draft', linked: 'Groups already linked',
    status: 'Saved group condition', current: 'Current recorded sources — not proof of fit', needs_input: 'More information needed', needs_review: 'Review needed',
    evidence_status: 'Source condition', problem_status: 'Linked problem condition', unlinked: 'No linked sources', unknown: 'Not established',
    supports: 'Reported support', mixed: 'Mixed observations', contradicts: 'Reported contradiction',
    sourceReview: 'Sources require review',
    current_state: 'Saved customer context', desired_state: 'Intended customer outcome', accountable_owner: 'Responsible person', key_assumption: 'Key customer assumption',
    applicability: 'How this component is handled', active_internally: 'Handled internally', partner_provided: 'Provided by a partner', outsourced: 'Outsourced', automated: 'Automated', planned: 'Planned', experimenting: 'Being tested', deliberately_deferred: 'Deliberately deferred', not_applicable: 'Not applicable',
    commercial: 'Customer-funded sales', noncommercial: 'Grants, donations or public funding', mixedFunding: 'Sales and non-commercial funding',
    sourceRecords: 'Linked source record IDs', problemRecords: 'Linked problem case IDs',
  },
  nl: {
    title: 'Voor wie deze belofte bedoeld is', hint: 'Beoordeel een opgeslagen klant-, gebruikers- of begunstigdengroep en koppel daarna expliciet de actuele versie. Dit zijn gerapporteerde gegevens, geen onafhankelijk bewezen vraag.',
    select: 'Doelgroep om te beoordelen', choose: 'Kies een opgeslagen groep', refresh: 'Opgeslagen groepen vernieuwen (antwoorden behouden)', loading: 'Laden…',
    error: 'Opgeslagen groepen konden niet veilig worden geladen. Koppelingen en antwoorden zijn behouden; probeer opnieuw voordat je een versie bevestigt.',
    empty: 'Er zijn nog geen opgeslagen groepen beschikbaar. Sla eerst een klant-, gebruikers- of begunstigdengroep op en vernieuw daarna.',
    inspect: 'Opgeslagen informatie over deze groep beoordelen', acknowledge: 'Ik heb deze groep beoordeeld; koppel deze versie',
    acknowledged: 'Deze belofte verwijst naar de getoonde versie.', changed: 'De opgeslagen groep is gewijzigd. Beoordeel die opnieuw voordat je de nieuwe versie gebruikt.',
    unavailable: 'Gekoppelde groep niet beschikbaar', remove: 'Deze koppeling uit het concept verwijderen', linked: 'Al gekoppelde groepen',
    status: 'Toestand van de opgeslagen groep', current: 'Actuele vastgelegde bronnen — geen bewijs van aansluiting', needs_input: 'Meer informatie nodig', needs_review: 'Herbeoordeling nodig',
    evidence_status: 'Toestand van de bronnen', problem_status: 'Toestand van het gekoppelde probleem', unlinked: 'Geen bronnen gekoppeld', unknown: 'Niet vastgesteld',
    supports: 'Gerapporteerde steun', mixed: 'Gemengde waarnemingen', contradicts: 'Gerapporteerde tegenspraak',
    sourceReview: 'Bronnen vragen herbeoordeling',
    current_state: 'Opgeslagen klantcontext', desired_state: 'Gewenste uitkomst voor de doelgroep', accountable_owner: 'Verantwoordelijke', key_assumption: 'Belangrijkste klantaanname',
    applicability: 'Hoe deze component is geregeld', active_internally: 'Intern geregeld', partner_provided: 'Geleverd door een partner', outsourced: 'Uitbesteed', automated: 'Geautomatiseerd', planned: 'Gepland', experimenting: 'Wordt getoetst', deliberately_deferred: 'Bewust uitgesteld', not_applicable: 'Niet van toepassing',
    commercial: 'Door klanten betaalde verkoop', noncommercial: 'Subsidies, donaties of publieke financiering', mixedFunding: 'Verkoop en niet-commerciële financiering',
    sourceRecords: 'Nummers van gekoppelde brondossiers', problemRecords: 'Nummers van gekoppelde probleemdossiers',
  },
}

export default function ValueCustomerLinks({ options: supplied, links, onChange, disabled, locale, labels, context = 'value' }) {
  const market = context === 'market'
  const copy = { ...(locale === 'nl' ? COPY.nl : COPY.en), ...(market ? locale === 'nl' ? { title: 'Doelgroepen binnen deze markt', acknowledged: 'Dit marktdossier verwijst naar de getoonde versie.' } : { title: 'Stakeholder groups within this market', acknowledged: 'This market record references the displayed version.' } : {}) }
  const [options, setOptions] = useState(() => isCustomerOptions(supplied) ? supplied : [])
  const [selection, setSelection] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(() => !isCustomerOptions(supplied))
  const request = useRef(null)
  useEffect(() => {
    request.current?.abort()
    setLoading(false)
    if (isCustomerOptions(supplied)) { setOptions(supplied); setError(false) }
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
      const matches = Array.isArray(components) ? components.filter(item => item?.id === (market ? 'market_demand' : 'value_proposition')) : []
      const inputs = matches.length === 1 && matches[0].inputs
      const registers = Array.isArray(inputs) ? inputs.filter(input => input?.key === (market ? 'market_register' : 'value_register')) : []
      const rows = registers.length === 1 ? registers[0].customer_options : null
      if (!response.success || !isCustomerOptions(rows)) setError(true)
      else setOptions(rows)
    } catch { if (!controller.signal.aborted && request.current === controller) setError(true) }
    finally { if (!controller.signal.aborted && request.current === controller) setLoading(false) }
  }
  const option = options.find(row => row.id === selection)
  const linked = option && links.find(row => row.id === option.id)
  const locked = disabled || loading || error
  return <section className="cp-discovery-links" data-testid="customer-links" aria-label={copy.title}>
    <h4>{copy.title}</h4><p>{copy.hint}</p>
    <button type="button" className="cp-builder-button cp-builder-button-secondary" disabled={disabled || loading} onClick={refresh} data-testid="customer-refresh">{loading ? copy.loading : copy.refresh}</button>
    {error && <p role="alert">{copy.error}</p>}
    {!options.length && !error && <p>{copy.empty}</p>}
    {!!options.length && <label className="cp-discovery-field cp-discovery-customer-select"><span>{copy.select}</span><select data-testid={market ? 'market-customer-select' : 'value-customer-select'} disabled={disabled || loading} value={selection} onChange={event => setSelection(event.target.value)}>
      <option value="">{copy.choose}</option>{options.map(row => <option key={row.id} value={row.id} data-testid={`customer-option-${row.id}`}>{row.title || row.id}</option>)}
    </select></label>}
    {option && <details key={`${option.id}-${option.basis}`} className="cp-discovery-customer-preview" data-testid={`customer-preview-${option.id}`}>
      <summary>{copy.inspect}</summary><p>{copy.status}: {copy[option.status] || copy.needs_review}.</p>
      <dl>{customerPreviewFacts(option.preview).map(([key, value]) => <div key={key}><dt>{copy[key] || (locale === 'nl' ? labels[key] : null) || key.replaceAll('_', ' ')}</dt><dd>{['evidence_status', 'problem_status'].includes(key) ? copy[value] || copy.sourceReview : key === 'funding_model' && value === 'mixed' ? copy.mixedFunding : ['finding', 'applicability', 'funding_model'].includes(key) ? copy[value] || copy.unknown : value}</dd></div>)}</dl>
      {!!option.preview.evidence_links.length && <p>{copy.sourceRecords}: {option.preview.evidence_links.map(link => link.id).join(', ')}</p>}
      {!!option.preview.problem_links.length && <p>{copy.problemRecords}: {option.preview.problem_links.map(link => link.id).join(', ')}</p>}
      {linked?.basis === option.basis ? <p data-testid={market ? 'market-customer-acknowledged' : 'value-customer-acknowledged'}>{copy.acknowledged}</p> : <>
        {linked && <p>{copy.changed}</p>}
        <button type="button" className="cp-builder-button cp-builder-button-secondary" data-testid={`customer-acknowledge-${option.id}`} disabled={locked || (!linked && links.length >= 50)} onClick={() => onChange(acknowledgeCustomer(links, option))}>{copy.acknowledge}</button>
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
