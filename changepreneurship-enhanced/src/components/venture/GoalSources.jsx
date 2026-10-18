import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import apiService from '../../services/api'
import { isEvidencePage } from '../../lib/sourceRecords'

const buttonStyle = 'rounded-lg border border-border px-3 py-2 text-sm text-primary disabled:opacity-50'

export function GoalSources({ links, onChange, disabled, label = 'Goal source records', locale = 'en' }) {
  const dutch = locale === 'nl'
  const [sources, setSources] = useState([])
  const [cursor, setCursor] = useState(null)
  const [loaded, setLoaded] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const request = useRef(null)
  useEffect(() => () => request.current?.abort(), [])
  const load = async (reset = false) => {
    if (loading || disabled) return
    const controller = new AbortController()
    request.current?.abort()
    request.current = controller
    setLoading(true); setError('')
    try {
      const response = await apiService.get(`/v1/venture-builder/foundations${!reset && cursor ? `?evidence_after=${cursor}` : ''}`, { signal: controller.signal })
      if (controller.signal.aborted || request.current !== controller) return
      const rows = response.data?.evidence_options
      if (!response.success || !isEvidencePage(response.data, reset ? null : cursor)) {
        setError(dutch ? 'Brondossiers konden niet veilig worden geladen. Je keuzes zijn behouden.' : 'Source records could not be loaded. Your selections are unchanged.'); return
      }
      setSources(current => [...new Map([...(reset ? [] : current), ...rows].map(source => [source.id, source])).values()])
      setCursor(response.data.next_evidence_cursor ?? null); setLoaded(true)
    } catch {
      if (!controller.signal.aborted && request.current === controller) setError(dutch ? 'Brondossiers konden niet worden geladen. Probeer opnieuw.' : 'Source records could not be loaded. Try again.')
    } finally {
      if (!controller.signal.aborted && request.current === controller) setLoading(false)
    }
  }
  return <section className="space-y-3 border-t border-border pt-4" aria-label={label}>
    <p className="text-sm font-semibold">{dutch ? 'Bronnen voor de waarneming' : 'Observation sources'}</p>
    <p className="text-xs leading-relaxed text-muted-foreground">{dutch ? 'Koppel dossiers die deze waarneming ondersteunen. Het brein controleert of bronnen zijn gewijzigd of verlopen, niet of ze de uitkomst bewijzen.' : 'Link records that support this observation. The Brain checks whether sources changed or expired, not whether they prove the result.'}</p>
    {(!loaded || cursor) && <button type="button" className={buttonStyle} disabled={loading || disabled} onClick={() => load()}>{dutch ? loading ? 'Brondossiers laden…' : loaded ? 'Meer brondossiers laden' : 'Brondossiers laden' : loading ? 'Loading source records…' : loaded ? 'Load more source records' : 'Load source records'}</button>}
    {loaded && <button type="button" className={buttonStyle} disabled={loading || disabled} onClick={() => load(true)}>{dutch ? 'Brondossiers vernieuwen' : 'Refresh source records'}</button>}
    {error && <p role="alert" className="text-sm text-amber-800">{error}</p>}
    <div className="max-h-60 space-y-3 overflow-y-auto">
      {sources.map(source => {
        const selected = links.find(link => link.id === source.id)
        return <div key={source.id}>
          <label className="flex items-start gap-2 text-xs text-foreground">
            <input type="checkbox" checked={!!selected} disabled={disabled || loading || !!error || (!selected && links.length >= 20)}
              onChange={event => onChange(event.target.checked ? [...links, { id: source.id, basis: source.basis }] : links.filter(link => link.id !== source.id))} />
            <span className="min-w-0 break-words">{source.description}<span className="block text-muted-foreground">{source.collected_at || (dutch ? 'Datum onbekend' : 'Date unknown')} · {dutch ? ({ current: 'Actueel', stale: 'Verouderd', undated: 'Datum vraagt controle', weak: 'Beperkte onderbouwing' })[source.condition] : source.condition}</span></span>
          </label>
          {selected && selected.basis !== source.basis && <button type="button" disabled={disabled || loading || !!error} className="mt-2 text-xs text-amber-800 underline"
            onClick={() => onChange(links.map(link => link.id === source.id ? { id: source.id, basis: source.basis } : link))}>{dutch ? 'Ik heb de gewijzigde bron beoordeeld; gebruik deze versie' : 'I reviewed the changed source; use this version'}</button>}
        </div>
      })}
      {links.filter(link => !sources.some(source => source.id === link.id)).map(link => <p key={link.id} className="text-xs text-foreground">
        {dutch ? `Geselecteerde bron #${link.id}; laad de pagina om die te bekijken.` : `Selected source #${link.id}; load its page to inspect it.`} <button type="button" disabled={disabled} className="underline" onClick={() => onChange(links.filter(item => item.id !== link.id))}>{dutch ? 'Bron verwijderen' : 'Remove source'} #{link.id}</button>
      </p>)}
    </div>
    {loaded && !sources.length && <p className="text-xs text-muted-foreground">{dutch ? 'Er zijn geen brondossiers beschikbaar voor deze onderneming.' : 'No source records are available for this venture.'}</p>}
    <p className="text-xs text-muted-foreground">{links.length} {dutch ? 'van 20 bronnen geselecteerd. Sla op voordat je dit opent:' : 'of 20 sources selected. Save before opening the'} <Link to="/evidence-ledger" className="underline">{dutch ? 'bronnenregister' : 'evidence register'}</Link>.</p>
  </section>
}
