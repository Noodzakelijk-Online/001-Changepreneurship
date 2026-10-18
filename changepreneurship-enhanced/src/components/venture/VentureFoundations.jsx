import { useEffect, useRef, useState } from 'react'
import { ArrowRight, ChevronDown, Loader2 } from 'lucide-react'
import apiService from '../../services/api'
import FoundationEvidencePicker from './FoundationEvidencePicker'
import { dirtyFoundationCount, editFoundationDraft, emptyFoundationClaim, failFoundationDraft, isFoundationDraftDirty, isFoundationDraftStale, replaceFoundationDraft, retainFoundationDraft } from '../../lib/foundationDrafts'

const statusLabel = { missing: 'Not yet recorded', documented: 'Documented by you', needs_review: 'Needs review' }
const reasonLabel = {
  no_report: 'Record the current answer and what supports it.',
  facts_changed: 'Connected component facts changed after this report was recorded.',
  review_due: 'The review date has arrived. Check whether the evidence still applies.',
  uncertain: 'Your evidence remains uncertain.',
  contradicting: 'Your evidence contradicts the current answer.',
  invalid_report: 'The saved report is incomplete or invalid and needs a new review.',
}
const fieldClass = 'mt-2 block w-full min-w-0 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground'

function FactValue({ value }) {
  if (value === null || value === undefined || value === '') return <span className="text-muted-foreground">Not recorded</span>
  if (Array.isArray(value)) return value.length ? <ul className="space-y-1">{value.map((item, index) => <li key={index}><FactValue value={item} /></li>)}</ul> : <span className="text-muted-foreground">Not recorded</span>
  if (typeof value === 'object') return <dl className="space-y-2">{Object.entries(value).map(([key, item]) => <div key={key}><dt className="text-muted-foreground">{key.replace(/_/g, ' ')}</dt><dd><FactValue value={item} /></dd></div>)}</dl>
  return String(value)
}

export default function VentureFoundations({ refreshKey, onDirtyChange, onBusyChange }) {
  const [data, setData] = useState(null)
  const [open, setOpen] = useState(false)
  const [selectedId, setSelectedId] = useState(null)
  const [drafts, setDrafts] = useState({})
  const [error, setError] = useState(null)
  const [saving, setSaving] = useState(false)
  const [reloading, setReloading] = useState(false)
  const [loadingEvidence, setLoadingEvidence] = useState(false)
  const [evidenceError, setEvidenceError] = useState(null)
  const requestRevision = useRef(0)
  const foundationRequest = useRef(null)
  const live = useRef(true)
  const draft = drafts[selectedId]
  const editor = draft?.editor || null
  const claim = draft?.claim || emptyFoundationClaim()
  const dirtyCount = dirtyFoundationCount(drafts)
  const busy = saving || reloading || loadingEvidence
  const current = data?.criteria.find(item => item.id === selectedId)
  const stale = isFoundationDraftStale(draft, current)
  const shownError = error || draft?.error
  const notice = draft?.notice || ''

  useEffect(() => {
    live.current = true
    return () => { live.current = false; requestRevision.current += 1 }
  }, [])
  useEffect(() => { onDirtyChange?.(dirtyCount > 0) }, [dirtyCount, onDirtyChange])
  useEffect(() => { onBusyChange?.(busy) }, [busy, onBusyChange])
  useEffect(() => () => { onDirtyChange?.(false); onBusyChange?.(false) }, [onDirtyChange, onBusyChange])

  useEffect(() => {
    const controller = new AbortController()
    foundationRequest.current = controller
    const revision = ++requestRevision.current
    apiService.get('/v1/venture-builder/foundations', { signal: controller.signal }).then(response => {
      if (!live.current || controller.signal.aborted || revision !== requestRevision.current) return
      if (response.success && Array.isArray(response.data?.criteria)) { setData(response.data); setError(null) }
      else setError(response.error || 'Could not load the venture foundations.')
    })
    return () => controller.abort()
  }, [refreshKey])

  const select = item => {
    if (!item || busy) return
    // Once opened, the captured facts/version and all edits stay with this
    // criterion. Returning to it never accepts newer source facts implicitly.
    setDrafts(previous => retainFoundationDraft(previous, item))
    setSelectedId(item.id)
  }
  const expand = () => {
    if (busy) return
    if (!editor && data) select(data.criteria.find(item => item.id === data.next_action?.criterion_id) || data.criteria[0])
    setOpen(previous => !previous)
  }
  const reload = async () => {
    if (busy) return
    const criterionId = selectedId
    const revision = ++requestRevision.current
    setReloading(true); setError(null)
    try {
      const response = await apiService.get('/v1/venture-builder/foundations')
      if (!live.current || revision !== requestRevision.current) return
      if (response.success && Array.isArray(response.data?.criteria)) {
        setData(response.data)
        if (criterionId) {
          const refreshed = response.data.criteria.find(item => item.id === criterionId)
          if (refreshed) setDrafts(previous => replaceFoundationDraft(previous, refreshed, 'Saved review loaded. This criterion’s previous draft was replaced; other drafts are unchanged.'))
          else setDrafts(previous => ({ ...previous, [criterionId]: failFoundationDraft(previous[criterionId], 'This foundation is no longer in the current review. Your draft is still here.', { mustReload: true }) }))
        }
      } else {
        const message = response.error || 'Could not reload. Your foundation draft is still here.'
        if (criterionId) setDrafts(previous => ({ ...previous, [criterionId]: failFoundationDraft(previous[criterionId], message) }))
        else setError(message)
      }
    } finally { if (live.current) setReloading(false) }
  }
  const save = async event => {
    event.preventDefault()
    if (!editor || busy || stale) return
    const criterionId = selectedId
    const revision = ++requestRevision.current
    setSaving(true); setError(null)
    setDrafts(previous => ({ ...previous, [criterionId]: { ...previous[criterionId], error: null, notice: '' } }))
    try {
      const response = await apiService.put(`/v1/venture-builder/foundations/${criterionId}`, {
        base_version: editor.base_version, basis: editor.basis, claim,
      })
      if (!live.current) return
      if (revision !== requestRevision.current) {
        const message = response.success
          ? 'Your report was saved, but another assessment has been requested. Reload this review before making further changes.'
          : 'This save was not confirmed. Reload the latest review before retrying.'
        setDrafts(previous => ({ ...previous, [criterionId]: failFoundationDraft(previous[criterionId], null, { mustReload: true, notice: message }) }))
      } else if (response.success && Array.isArray(response.data?.criteria)) {
        setData(response.data)
        const saved = response.data.criteria.find(item => item.id === criterionId)
        if (saved) setDrafts(previous => replaceFoundationDraft(previous, saved, 'Your report was saved. It remains your assessment, not a verified fact.'))
        else setDrafts(previous => ({ ...previous, [criterionId]: failFoundationDraft(previous[criterionId], 'The save response did not include this review. Reload before making further changes.', { mustReload: true }) }))
      } else setDrafts(previous => ({ ...previous, [criterionId]: failFoundationDraft(previous[criterionId], response.error || 'Could not save. Your draft is still here.', { mustReload: response.status === 409 }) }))
    } finally { if (live.current) setSaving(false) }
  }
  const update = (key, value) => {
    if (!selectedId || saving || reloading) return
    setDrafts(previous => ({ ...previous, [selectedId]: editFoundationDraft(previous[selectedId], key, value) }))
  }
  const loadMoreEvidence = async () => {
    if (busy || !data?.next_evidence_cursor) return
    const revision = requestRevision.current
    const signal = foundationRequest.current?.signal
    setLoadingEvidence(true); setEvidenceError(null)
    try {
      const response = await apiService.get(`/v1/venture-builder/foundations?evidence_after=${data.next_evidence_cursor}`, { signal })
      if (!live.current || signal?.aborted || revision !== requestRevision.current) return
      if (response.success && Array.isArray(response.data?.evidence_options)) {
        setData(previous => ({ ...previous,
          evidence_options: [...new Map([...(previous.evidence_options || []), ...response.data.evidence_options].map(source => [source.id, source])).values()],
          next_evidence_cursor: response.data.next_evidence_cursor,
        }))
      } else setEvidenceError(response.error || 'Could not load more sources. Try again.')
    } finally { if (live.current) setLoadingEvidence(false) }
  }
  const reviews = data?.criteria.filter(item => item.status === 'needs_review').length || 0

  return <section className="mb-6 min-w-0 rounded-xl border border-border bg-muted p-5 sm:p-6" data-testid="venture-foundations">
    <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
      <div><h2 className="text-lg font-semibold">Your venture foundations</h2>
        <p className="mt-1 text-sm text-foreground">{data ? `${data.documented_count} of ${data.total} documented · ${reviews} needs review` : 'Loading the current foundation review…'}</p>
        {data && <p className="mt-1 text-xs text-muted-foreground">{data.evidence_linked_count ?? 0} with current linked sources</p>}
        {data && <p className="mt-2 text-sm text-primary">Next: {data.next_action.title}</p>}
      </div>
      <button type="button" disabled={!data || busy} onClick={expand} aria-expanded={open} aria-controls="foundation-editor" className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-border px-3 py-2 text-sm disabled:opacity-50">{open ? 'Close foundation review' : 'Review foundations'}<ChevronDown className="h-4 w-4" /></button>
    </div>
    {data && <p className="mt-3 max-w-4xl text-xs leading-relaxed text-muted-foreground">{data.disclaimer}</p>}
    <p id="foundation-draft-status" className="mt-2 text-xs text-muted-foreground">{dirtyCount > 0 ? `${dirtyCount} foundation ${dirtyCount === 1 ? 'draft has' : 'drafts have'} unsaved changes. Switching reviews keeps them on this page; save before leaving.` : 'No unsaved foundation changes.'}</p>
    {shownError && <div className="mt-4 text-sm text-amber-800"><p role="alert">{shownError}</p><button type="button" disabled={busy} onClick={reload} className="mt-2 underline">Reload latest review</button><p className="mt-1 text-xs">Reloading replaces only this criterion’s draft with the latest saved report and connected facts.</p></div>}
    {open && editor && <div id="foundation-editor" className="mt-5 min-w-0 border-t border-border pt-5">
      <label className="block max-w-xl text-sm">Foundation to review
        <select disabled={busy} aria-describedby="foundation-draft-status" className={fieldClass} value={editor.id} onChange={event => select(data.criteria.find(item => item.id === event.target.value))}>
          {data.criteria.map(item => <option key={item.id} value={item.id}>{item.title} — {statusLabel[item.status]}{isFoundationDraftDirty(drafts[item.id]) ? ' — Unsaved draft' : ''}</option>)}
        </select>
      </label>
      <h3 className="mt-5 text-base font-semibold">{editor.question}</h3>
      <p className="mt-2 text-xs text-muted-foreground">{statusLabel[editor.status]}</p>
      {editor.reasons.filter(reason => !reason.startsWith('evidence_')).map(reason => <p key={reason} className="mt-1 text-xs text-amber-800">{reasonLabel[reason]}</p>)}
      {stale && <p className="mt-3 text-sm text-amber-800">Newer facts are available. Reload and review them before saving this report.</p>}
      <details className="mt-4 text-sm text-foreground">
        <summary className="cursor-pointer">Connected component facts</summary>
        <div className="mt-3 space-y-5 break-words">{editor.component_facts.map(component => <section key={component.id}>
          <h4 className="font-semibold">{component.title}</h4>
          <dl className="mt-2 grid gap-3 text-xs sm:grid-cols-2">{Object.entries(component.facts).map(([key, value]) => <div key={key} className="min-w-0"><dt className="mb-1 text-muted-foreground">{key.replace(/_/g, ' ')}</dt><dd><FactValue value={value} /></dd></div>)}</dl>
        </section>)}</div>
      </details>
      <form onSubmit={save} className="mt-5 max-w-3xl space-y-4">
        <fieldset disabled={saving || reloading} className="min-w-0 space-y-4">
          <label className="block text-sm">Your current answer<textarea required maxLength={4000} rows={3} className={fieldClass} value={claim.statement} onChange={event => update('statement', event.target.value)} /></label>
          <label className="block text-sm">Supporting observations<textarea required maxLength={4000} rows={3} className={fieldClass} value={claim.evidence_summary} onChange={event => update('evidence_summary', event.target.value)} /></label>
          <label className="block text-sm">Source or record reference<input required maxLength={2000} className={fieldClass} value={claim.source_reference} onChange={event => update('source_reference', event.target.value)} /></label>
          <FoundationEvidencePicker editor={editor} options={data.evidence_options || []} links={claim.evidence_links}
            onChange={links => update('evidence_links', links)} onMore={loadMoreEvidence}
            hasMore={!!data.next_evidence_cursor} loading={loadingEvidence} error={evidenceError} />
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <label className="block min-w-0 text-sm">Observed on<input required type="date" className={fieldClass} value={claim.observed_on} onChange={event => update('observed_on', event.target.value)} /></label>
            <label className="block min-w-0 text-sm">Review again on<input required type="date" className={fieldClass} value={claim.review_on} onChange={event => update('review_on', event.target.value)} /></label>
          </div>
          <label className="block text-sm">What does the evidence say?<select className={fieldClass} value={claim.assessment} onChange={event => update('assessment', event.target.value)}><option value="uncertain">It is still uncertain</option><option value="supporting">It supports my current answer</option><option value="contradicting">It contradicts my current answer</option></select></label>
          <button disabled={busy || stale} className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold disabled:opacity-50">{saving ? <Loader2 className="h-4 w-4 animate-spin" /> : <ArrowRight className="h-4 w-4" />}Save foundation review</button>
        </fieldset>
        {stale && !shownError && <button type="button" disabled={busy} onClick={reload} className="text-sm underline">Reload latest review</button>}
        <p role="status" className="text-sm text-emerald-700">{notice}</p>
      </form>
    </div>}
  </section>
}
