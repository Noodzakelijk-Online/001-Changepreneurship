import { useEffect, useRef, useState } from 'react'
import { ChevronDown, Loader2 } from 'lucide-react'
import apiService from '../../services/api'

const draftFrom = component => ({
  base_version: component.state.version,
  applicability: component.state.applicability || 'unknown',
  accountable_owner: component.state.accountable_owner || '',
  current_state: component.state.current_state || '',
})
const fieldClass = 'mt-2 block w-full min-w-0 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground'

export default function VentureComponentCoverage({ component, choices, open, onOpenChange, disabled, onSaved, onDirtyChange, onBusyChange }) {
  const [draft, setDraft] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const live = useRef(true)
  const baseline = useRef(null)
  const dirty = Boolean(open && draft && baseline.current && ['applicability', 'accountable_owner', 'current_state'].some(key => draft[key] !== baseline.current[key]))
  useEffect(() => { live.current = true; return () => { live.current = false } }, [])
  // Report committed React state, never native input capture. A parent update
  // during capture can restore the old controlled value before onChange runs.
  useEffect(() => { onDirtyChange?.(dirty) }, [dirty, onDirtyChange])
  useEffect(() => { onBusyChange?.(busy) }, [busy, onBusyChange])
  useEffect(() => () => { onDirtyChange?.(false); onBusyChange?.(false) }, [onDirtyChange, onBusyChange])

  const begin = () => {
    // Capture the saved version, not a moving version from background updates.
    const current = draftFrom(component)
    baseline.current = current
    setDraft(current); setError(''); setNotice(''); onOpenChange(true)
  }
  const update = (key, value) => setDraft(current => ({ ...current, [key]: value }))
  const save = async event => {
    event.preventDefault()
    if (busy || !draft) return
    if (draft.applicability === 'not_applicable' && !draft.current_state.trim()) {
      setError('Explain why this component is not applicable.'); return
    }
    setBusy(true); setError(''); setNotice('')
    const response = await apiService.put(`/v1/venture-builder/components/${component.id}/coverage`, draft)
    if (!live.current) return
    if (response.success) {
      onSaved(response.data.component, draft.base_version)
      onOpenChange(false)
      setNotice('Component arrangement saved. This does not establish readiness or verified evidence.')
    } else setError(response.error || 'Could not save. Your draft is still here.')
    setBusy(false)
  }
  const reload = async () => {
    if (busy) return
    setBusy(true)
    const response = await apiService.get('/v1/venture-builder/components')
    if (!live.current) return
    const current = response.success && response.data.components?.find(item => item.id === component.id)
    if (current) {
      const savedDraft = draftFrom(current)
      baseline.current = savedDraft
      setDraft(savedDraft); onSaved(current, null); setError('')
      setNotice('Latest saved version loaded. Your previous management draft was replaced.')
    } else setError(response.error || 'Could not reload. Your draft is still here.')
    setBusy(false)
  }
  const label = choices.find(choice => choice.value === component.state?.applicability)?.label || 'Not yet decided'

  return <section className="mt-6 min-w-0 border-y border-border py-5" data-testid="component-coverage">
    <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
      <div className="min-w-0"><h3 className="text-sm font-semibold">Component arrangement</h3><p className="mt-1 break-words text-sm text-foreground">{label} · {component.state?.accountable_owner || 'Owner not recorded'}</p></div>
      {!open && <button type="button" disabled={disabled || !choices.length} aria-expanded={false} aria-controls="component-coverage-editor" onClick={begin} className="inline-flex shrink-0 items-center justify-center gap-2 rounded-lg border border-border px-3 py-2 text-sm disabled:opacity-50">Manage component<ChevronDown className="h-4 w-4" /></button>}
    </div>
    {open && draft && <form id="component-coverage-editor" onSubmit={save} className="mt-4 min-w-0 space-y-4">
      <p className="text-xs leading-relaxed text-muted-foreground">Record how this work is covered and who remains accountable. This is separate from your analysis, evidence and operational readiness. Analysis editing is paused until you save or cancel.</p>
      <fieldset disabled={busy} className="min-w-0 space-y-4">
        <label className="block text-sm">How is this component covered?<select className={fieldClass} value={draft.applicability} onChange={event => update('applicability', event.target.value)}>{choices.map(choice => <option key={choice.value} value={choice.value}>{choice.label}</option>)}</select></label>
        <label className="block text-sm">Accountable owner<input maxLength={160} className={fieldClass} value={draft.accountable_owner} onChange={event => update('accountable_owner', event.target.value)} /></label>
        <label className="block text-sm">Current situation or reason<textarea required={draft.applicability === 'not_applicable'} maxLength={4000} rows={4} className={fieldClass} value={draft.current_state} onChange={event => update('current_state', event.target.value)} /></label>
        {draft.applicability === 'not_applicable' && <p className="text-xs text-amber-800">Explain why this area does not apply to your venture. Exclusion is a decision, not proof that the venture is ready.</p>}
        <div className="flex flex-wrap gap-3"><button type="submit" disabled={busy} className="inline-flex items-center gap-2 rounded-lg bg-primary px-4 py-2.5 text-sm font-semibold disabled:opacity-50">{busy && <Loader2 className="h-4 w-4 animate-spin" />}Save component arrangement</button><button type="button" onClick={() => { onOpenChange(false); setError(''); setNotice('') }} className="rounded-lg border border-border px-4 py-2.5 text-sm">Cancel</button></div>
      </fieldset>
      {error && <div className="text-sm text-amber-800"><p role="alert">{error}</p><p className="mt-1 text-xs">Your unsaved management answers are still here.</p><button type="button" disabled={busy} onClick={reload} className="mt-3 text-left underline disabled:opacity-50">Reload saved version (replaces this draft)</button></div>}
    </form>}
    <p role="status" className="mt-2 text-xs text-emerald-700">{notice}</p>
  </section>
}
