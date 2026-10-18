import { Link } from 'react-router'

const evidenceStatusLabel = {
  unlinked: 'No source records linked. Your written report is retained, but its sources have not been checked.',
  current: 'The linked sources are current. Their relevance and sufficiency still need your review.',
  changed: 'A linked source changed after your assessment. Read it again before accepting its current version.',
  stale: 'A linked source has expired. Gather or review current observations before relying on this assessment.',
  undated: 'A linked source lacks a valid observation or expiry date. Clarify when the observation applies.',
  weak: 'A linked source is a belief, opinion or unrecognized evidence category. Gather observations to support this assessment.',
  unavailable: 'A linked source is no longer available in this venture. Remove or replace the reference after reviewing your answer.',
}

export default function FoundationEvidencePicker({ editor, options, links, onChange, onMore, hasMore, loading, error }) {
  const sources = [...new Map([...(editor.linked_evidence || []), ...options].map(source => [source.id, source])).values()]
  const availableIds = new Set(sources.map(source => source.id))
  const remove = id => onChange(links.filter(link => link.id !== id))
  const include = source => onChange([...links, { id: source.id, basis: source.basis }])
  return <section className="min-w-0 border-y border-border py-4" aria-label="Evidence records for this assessment">
    <h4 className="text-sm font-semibold">Linked sources</h4>
    <p className="mt-2 text-xs leading-relaxed text-foreground">{evidenceStatusLabel[editor.evidence_status] || evidenceStatusLabel.unlinked}</p>
    <details className="mt-3 text-sm">
      <summary className="cursor-pointer">Choose source records</summary>
      <p className="mt-2 text-xs text-muted-foreground">Select up to 20 records that apply to this answer. Selecting a source does not verify the claim.</p>
      <div className="mt-3 max-h-72 space-y-3 overflow-y-auto pr-2">
        {sources.map(source => {
          const selected = links.find(link => link.id === source.id)
          return <div key={source.id} className="min-w-0">
            <label className="flex items-start gap-3 text-sm">
              <input type="checkbox" checked={!!selected} disabled={loading || (!selected && links.length >= 20)}
                className="mt-1 shrink-0" onChange={event => event.target.checked ? include(source) : remove(source.id)} />
              <span className="min-w-0 break-words">{source.description}
                <span className="mt-1 block text-xs text-muted-foreground">{source.strength.toLowerCase().replace(/_/g, ' ')} · observed {source.collected_at || 'date unknown'} · {source.condition}</span>
              </span>
            </label>
            {selected && selected.basis !== source.basis && <button type="button" disabled={loading} className="ml-6 mt-2 text-xs text-amber-800 underline"
              onClick={() => onChange(links.map(link => link.id === source.id ? { id: source.id, basis: source.basis } : link))}>I reviewed this changed source; use its current version</button>}
          </div>
        })}
        {links.filter(link => !availableIds.has(link.id)).map(link => <div key={link.id} className="text-xs text-amber-800">
          Unavailable source reference {link.id}. <button type="button" onClick={() => remove(link.id)} className="underline">Remove unavailable reference</button>
        </div>)}
      </div>
      {!sources.length && <p className="mt-3 text-xs text-muted-foreground">No source records are available for this venture.</p>}
      {hasMore && <button type="button" onClick={onMore} disabled={loading} className="mt-3 text-sm underline disabled:opacity-50">{loading ? 'Loading more source records…' : 'Load more source records'}</button>}
      {error && <p role="alert" className="mt-2 text-xs text-amber-800">{error}</p>}
      <p className="mt-3 text-xs text-muted-foreground">{links.length} selected. <Link to="/evidence-ledger" className="underline">Open evidence register</Link> to record another observation. Save this draft before leaving.</p>
    </details>
  </section>
}
