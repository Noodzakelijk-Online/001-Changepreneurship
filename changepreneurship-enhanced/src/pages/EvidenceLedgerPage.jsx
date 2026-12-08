/**
 * EvidenceLedgerPage — Sprint E3
 * Route: /evidence-ledger
 *
 * Shows all evidence items from the ledger with:
 *   - Strength distribution bar chart
 *   - Filterable/sortable evidence list with strength badges
 *   - "What's missing" gap panel
 *   - Add evidence form with real-time strength feedback
 */
import React, { useState, useEffect, useCallback, useRef } from 'react'
import { Link, useSearchParams } from 'react-router'
import {
  FlaskConical, Plus, Filter, RefreshCw, CheckCircle2,
  AlertTriangle, Info, ChevronDown, ChevronUp,
  TrendingUp, Users, FileText, Zap, Search,
} from 'lucide-react'
import apiService from '../services/api'

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------
const STRENGTH_META = {
  BELIEF:       { label: 'Belief',        color: 'bg-red-500/70',     text: 'text-red-700',    ring: 'border-red-500/30',    weight: 0 },
  OPINION:      { label: 'Opinion',       color: 'bg-primary/70',  text: 'text-primary', ring: 'border-primary/30', weight: 1 },
  DESK_RESEARCH:{ label: 'Desk Research', color: 'bg-yellow-500/70',  text: 'text-amber-800', ring: 'border-yellow-500/30', weight: 2 },
  AI_RESEARCH:  { label: 'AI Research',   color: 'bg-muted/70',   text: 'text-muted-foreground',  ring: 'border-border/30',  weight: 3 },
  INDIRECT:     { label: 'Indirect',      color: 'bg-primary/70',    text: 'text-primary',   ring: 'border-primary/30',   weight: 4 },
  DIRECT:       { label: 'Direct',        color: 'bg-primary/70',    text: 'text-primary',   ring: 'border-primary/30',   weight: 5 },
  BEHAVIORAL:   { label: 'Behavioral',    color: 'bg-emerald-500/70', text: 'text-emerald-700',ring: 'border-emerald-500/30',weight: 6 },
}
const STRENGTH_ORDER = ['BELIEF','OPINION','DESK_RESEARCH','AI_RESEARCH','INDIRECT','DIRECT','BEHAVIORAL']

const EVIDENCE_TYPES = [
  'customer_interview','market_signal','competitor_proof','survey',
  'prototype_test','revenue_signal','mentor_feedback','document_upload',
  'external_integration','letter_of_intent','pilot_result','repeat_purchase','referral',
]

const TYPE_LABELS = {
  customer_interview: 'Customer Interview',
  market_signal: 'Market Signal',
  competitor_proof: 'Competitor Proof',
  survey: 'Survey',
  prototype_test: 'Prototype Test',
  revenue_signal: 'Revenue Signal',
  mentor_feedback: 'Mentor Feedback',
  document_upload: 'Document Upload',
  external_integration: 'External Integration',
  letter_of_intent: 'Letter of Intent',
  pilot_result: 'Pilot Result',
  repeat_purchase: 'Repeat Purchase',
  referral: 'Referral',
}

const STRENGTH_FEEDBACK_COLOR = {
  BELIEF: 'text-red-700', OPINION: 'text-primary', DESK_RESEARCH: 'text-amber-800',
  AI_RESEARCH: 'text-muted-foreground', INDIRECT: 'text-primary', DIRECT: 'text-primary',
  BEHAVIORAL: 'text-emerald-700',
}

// ---------------------------------------------------------------------------
// Helper
// ---------------------------------------------------------------------------
function StrengthBadge({ strength }) {
  const meta = STRENGTH_META[strength] || STRENGTH_META.BELIEF
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-xs font-bold uppercase tracking-wide border ${meta.ring} ${meta.text} bg-background`}>
      {meta.label}
    </span>
  )
}

function StrengthBar({ distribution, total }) {
  return (
    <div className="space-y-2">
      {STRENGTH_ORDER.map(key => {
        const meta = STRENGTH_META[key]
        const count = distribution?.[key] ?? 0
        const pct = total > 0 ? Math.round((count / total) * 100) : 0
        return (
          <div key={key} className="flex items-center gap-3">
            <div className="w-28 shrink-0">
              <span className={`text-xs font-medium ${count > 0 ? meta.text : 'text-muted-foreground'}`}>
                {meta.label}
              </span>
            </div>
            <div className="flex-1 h-2.5 bg-card rounded-full overflow-hidden">
              {count > 0 && (
                <div
                  className={`h-full rounded-full transition-all duration-500 ${meta.color}`}
                  style={{ width: `${Math.max(pct, 2)}%` }}
                />
              )}
            </div>
            <span className={`w-6 text-right text-xs tabular-nums ${count > 0 ? 'text-foreground' : 'text-muted-foreground'}`}>
              {count}
            </span>
          </div>
        )
      })}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Add Evidence Form
// ---------------------------------------------------------------------------
function AddEvidenceForm({ onAdded }) {
  const [form, setForm] = useState({
    evidence_type: 'customer_interview',
    strength: 'DIRECT',
    description: '',
    source_url: '',
    phase: '',
    collected_at: '',
  })
  const [feedback, setFeedback] = useState(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState(null)

  const STRENGTH_HINT = {
    BELIEF:        { color: 'text-red-700',    msg: 'Personal belief — weakest form. Seek confirmation.' },
    OPINION:       { color: 'text-primary', msg: 'Someone else agrees. Consider a formal survey.' },
    DESK_RESEARCH: { color: 'text-amber-800', msg: 'Secondary research. Good start, validate directly.' },
    AI_RESEARCH:   { color: 'text-muted-foreground',  msg: 'AI-generated. Does NOT unlock Phase 4 gates.' },
    INDIRECT:      { color: 'text-primary',   msg: 'Indirect signal. Consider direct customer contact.' },
    DIRECT:        { color: 'text-primary',   msg: 'Direct evidence — unlocks Phase 4 (Business Pillars).' },
    BEHAVIORAL:    { color: 'text-emerald-700',msg: 'Behavioral signal — strongest form. Carries maximum weight.' },
  }

  const hint = STRENGTH_HINT[form.strength]

  async function handleSubmit(e) {
    e.preventDefault()
    setError(null)
    setSaving(true)
    try {
      const payload = {
        evidence_type: form.evidence_type,
        strength: form.strength,
        description: form.description.trim(),
        source_url: form.source_url.trim() || undefined,
        phase: form.phase ? parseInt(form.phase) : undefined,
        collected_at: form.collected_at || undefined,
      }
      const resp = await apiService.post('/v1/evidence', payload)
      if (!resp.success) throw new Error(resp.error || 'Save failed')
      setFeedback(resp.data)
      setForm({ evidence_type: 'customer_interview', strength: 'DIRECT', description: '', source_url: '', phase: '', collected_at: '' })
      // Notify VentureStateContext to refresh gates (Area 2 bridge)
      window.dispatchEvent(new CustomEvent('cp:evidence-added'))
      onAdded?.()
    } catch (err) {
      setError(err?.response?.data?.error || err.message || 'Failed to save evidence')
    } finally {
      setSaving(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      {/* Type + Strength */}
      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
        <div>
          <label htmlFor="evidence-type" className="block text-xs font-medium text-muted-foreground mb-1">Evidence Type *</label>
          <select
            id="evidence-type"
            value={form.evidence_type}
            onChange={e => setForm(f => ({ ...f, evidence_type: e.target.value }))}
            className="w-full rounded-lg bg-card border border-border text-foreground text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-primary"
          >
            {EVIDENCE_TYPES.map(t => (
              <option key={t} value={t}>{TYPE_LABELS[t] || t}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="evidence-strength" className="block text-xs font-medium text-muted-foreground mb-1">Evidence Strength *</label>
          <select
            id="evidence-strength"
            value={form.strength}
            onChange={e => setForm(f => ({ ...f, strength: e.target.value }))}
            className="w-full rounded-lg bg-card border border-border text-foreground text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-primary"
          >
            {STRENGTH_ORDER.map(s => (
              <option key={s} value={s}>{STRENGTH_META[s]?.label || s}</option>
            ))}
          </select>
        </div>
      </div>

      {/* Real-time strength hint */}
      {hint && (
        <p className={`text-xs ${hint.color} flex items-start gap-1.5`}>
          <Info className="h-3.5 w-3.5 shrink-0 mt-0.5" />
          {hint.msg}
        </p>
      )}

      {/* Description */}
      <div>
        <label htmlFor="evidence-description" className="block text-xs font-medium text-muted-foreground mb-1">Description * <span className="text-muted-foreground">(what did you learn?)</span></label>
        <textarea
          id="evidence-description"
          value={form.description}
          onChange={e => setForm(f => ({ ...f, description: e.target.value }))}
          required
          rows={3}
          placeholder="e.g. 30-min call with Maria, confirmed pain point. She currently uses spreadsheets and pays $200/mo for a competitor."
          className="w-full rounded-lg bg-card border border-border text-foreground text-sm px-3 py-2 resize-none focus:outline-none focus:ring-1 focus:ring-primary placeholder:text-muted-foreground"
        />
      </div>

      {/* Optional fields */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div>
          <label htmlFor="evidence-phase" className="block text-xs font-medium text-muted-foreground mb-1">Phase <span className="text-muted-foreground">(1–7)</span></label>
          <input
            id="evidence-phase"
            type="number" min={1} max={7}
            value={form.phase}
            onChange={e => setForm(f => ({ ...f, phase: e.target.value }))}
            className="w-full rounded-lg bg-card border border-border text-foreground text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-primary"
            placeholder="3"
          />
        </div>
        <div>
          <label htmlFor="evidence-collected-at" className="block text-xs font-medium text-muted-foreground mb-1">Date collected</label>
          <input
            id="evidence-collected-at"
            type="date"
            value={form.collected_at}
            onChange={e => setForm(f => ({ ...f, collected_at: e.target.value }))}
            className="w-full rounded-lg bg-card border border-border text-foreground text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-primary"
          />
        </div>
        <div>
          <label htmlFor="evidence-source-url" className="block text-xs font-medium text-muted-foreground mb-1">Source URL</label>
          <input
            id="evidence-source-url"
            type="url"
            value={form.source_url}
            onChange={e => setForm(f => ({ ...f, source_url: e.target.value }))}
            className="w-full rounded-lg bg-card border border-border text-foreground text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-primary"
            placeholder="https://..."
          />
        </div>
      </div>

      {error && (
        <p role="alert" className="text-xs text-red-700 flex items-center gap-1.5">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          {error}
        </p>
      )}

      {feedback && (
        <div className="p-3 rounded-lg bg-emerald-500/8 border border-emerald-500/20 space-y-1">
          <p className="text-xs font-semibold text-emerald-700 flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5" /> Evidence saved
          </p>
          <p className="text-xs text-muted-foreground">{feedback.strength_feedback}</p>
          {feedback.changes_decision?.would_change && (
            <p className="text-xs text-primary font-medium mt-1">
              ✦ {feedback.changes_decision.reason}
            </p>
          )}
        </div>
      )}

      <button
        type="submit"
        disabled={saving || !form.description.trim()}
        className="flex items-center gap-2 px-4 py-2 rounded-lg bg-primary hover:bg-primary disabled:opacity-50 disabled:cursor-not-allowed text-foreground text-sm font-semibold transition-colors"
      >
        {saving ? <RefreshCw className="h-4 w-4 animate-spin" /> : <Plus className="h-4 w-4" />}
        {saving ? 'Saving…' : 'Add Evidence'}
      </button>
    </form>
  )
}

// ---------------------------------------------------------------------------
// Gap Panel
// ---------------------------------------------------------------------------
function GapPanel({ gaps }) {
  if (!gaps) return null
  if (!gaps.has_gaps) {
    return (
      <div className="flex items-start gap-3 p-4 rounded-xl bg-emerald-500/8 border border-emerald-500/20">
        <CheckCircle2 className="h-5 w-5 text-emerald-700 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-semibold text-emerald-700">Evidence base looks good</p>
          <p className="text-xs text-muted-foreground mt-0.5">No critical gaps detected. Continue building stronger evidence.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {/* Recommendation */}
      <div className="flex items-start gap-3 p-3 rounded-lg bg-yellow-500/8 border border-yellow-500/20">
        <AlertTriangle className="h-4 w-4 text-amber-800 shrink-0 mt-0.5" />
        <p className="text-xs text-amber-800">{gaps.recommendation}</p>
      </div>

      {/* Per-phase gaps */}
      {(gaps.per_phase || []).map(gap => (
        <div key={gap.phase} className={`p-3 rounded-lg border ${
          gap.block_level === 'HARD_BLOCK'
            ? 'bg-red-500/5 border-red-500/20'
            : 'bg-primary/5 border-primary/20'
        }`}>
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-xs font-semibold text-foreground">Phase {gap.phase}: {gap.phase_label}</span>
            <span className={`text-xs font-bold px-1.5 py-0.5 rounded uppercase ${
              gap.block_level === 'HARD_BLOCK' ? 'bg-red-500/20 text-red-700' : 'bg-primary/20 text-primary'
            }`}>
              {gap.block_level === 'HARD_BLOCK' ? 'Hard Block' : 'Warning'}
            </span>
          </div>
          <p className="text-xs text-muted-foreground">
            {gap.direct_gap > 0
              ? `Need ${gap.direct_gap} more direct evidence — ${gap.what_counts}`
              : `Need ${gap.any_gap} more evidence — ${gap.what_counts}`}
          </p>
          <p className="text-xs text-muted-foreground mt-1">
            Current: {gap.current_evidence_count} items, {gap.current_direct_count} direct
          </p>
          {gap.examples?.length > 0 && (
            <ul className="mt-2 space-y-0.5">
              {gap.examples.map((ex, i) => (
                <li key={i} className="text-xs text-muted-foreground flex items-start gap-1.5">
                  <span className="text-muted-foreground mt-0.5">→</span>
                  {ex}
                </li>
              ))}
            </ul>
          )}
        </div>
      ))}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Evidence Entry Row
// ---------------------------------------------------------------------------
function EvidenceRow({ entry }) {
  const dateStr = entry.collected_at || entry.created_at?.slice(0, 10) || ''
  const isStale = entry.is_stale

  return (
    <div className={`p-3 rounded-lg border transition-colors ${
      isStale ? 'border-yellow-500/20 bg-yellow-500/5' : 'border-border bg-muted'
    }`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <StrengthBadge strength={entry.strength} />
            <span className="text-xs text-muted-foreground font-medium uppercase tracking-wide">
              {TYPE_LABELS[entry.evidence_type] || entry.evidence_type}
            </span>
            {entry.phase && (
              <span className="text-xs text-muted-foreground">Phase {entry.phase}</span>
            )}
            {isStale && (
              <span className="text-xs text-amber-800">⚠ Stale</span>
            )}
          </div>
          <p className="text-xs text-foreground leading-relaxed">{entry.description}</p>
          {entry.source_url && (
            <a
              href={entry.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-xs text-primary hover:text-primary mt-0.5 inline-block truncate max-w-[300px]"
            >
              {entry.source_url}
            </a>
          )}
        </div>
        <div className="shrink-0 text-right">
          <p className="text-xs text-muted-foreground">{dateStr}</p>
        </div>
      </div>
    </div>
  )
}

function InterviewNotesExtractor({ onSaved }) {
  const [rawNotes, setRawNotes] = useState('')
  const [phase, setPhase] = useState(3)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [previewItems, setPreviewItems] = useState([])

  async function runExtract(persistFlag) {
    if (rawNotes.trim().length < 20) {
      setError('Paste at least 20 characters of raw customer interview notes.')
      return
    }
    setLoading(true)
    setError('')
    try {
      const res = await apiService.post('/v1/evidence/extract-notes', {
        raw_notes: rawNotes.trim(),
        phase: Number(phase),
        persist: persistFlag,
      })
      if (!res.success) {
        setError(res.error || 'Could not extract evidence signals.')
        return
      }
      const items = res.data?.items || []
      setPreviewItems(items)
      if (persistFlag) {
        window.dispatchEvent(new CustomEvent('cp:evidence-added'))
        onSaved?.()
      }
    } catch (err) {
      setError(err?.message || 'Network error while extracting notes.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="rounded-xl border border-primary/20 bg-primary/5 p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-semibold text-primary flex items-center gap-2">
            <FileText className="h-4 w-4" /> Paste Interview Notes (0 credits)
          </h3>
          <p className="text-xs text-muted-foreground mt-0.5">
            Paste raw interview notes or call snippets — extract up to 5 structured evidence entries automatically without spending credits.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label htmlFor="extract-phase" className="text-xs text-muted-foreground">Phase</label>
          <select
            id="extract-phase"
            value={phase}
            onChange={e => setPhase(Number(e.target.value))}
            className="bg-card border border-border rounded-lg px-2 py-1 text-xs text-foreground"
          >
            {[1, 2, 3, 4, 5, 6, 7].map(p => (
              <option key={p} value={p}>Phase {p}</option>
            ))}
          </select>
        </div>
      </div>

      <textarea
        rows={5}
        value={rawNotes}
        onChange={e => setRawNotes(e.target.value)}
        placeholder={'- Customer spends 4 hours/week copying invoices in Excel\n- Paid €250/month for an external agency workaround\n- Willing to test a pilot next week'}
        className="w-full bg-card border border-border rounded-lg px-3 py-2 text-sm text-foreground placeholder:text-muted-foreground"
      />

      {error && (
        <p role="alert" className="text-xs text-red-700 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
          {error}
        </p>
      )}

      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          disabled={loading}
          onClick={() => runExtract(false)}
          className="px-3 py-1.5 rounded-lg border border-border bg-card text-xs font-medium text-foreground hover:bg-muted disabled:opacity-40"
        >
          {loading ? 'Extracting…' : 'Extract Signals (0 credits)'}
        </button>
        <button
          type="button"
          disabled={loading || rawNotes.trim().length < 20}
          onClick={() => runExtract(true)}
          className="px-3 py-1.5 rounded-lg bg-primary text-xs font-semibold text-foreground hover:opacity-90 disabled:opacity-40"
        >
          Save Top Signals to Ledger (0 credits)
        </button>
      </div>

      {previewItems.length > 0 && (
        <div className="space-y-2 pt-2 border-t border-border/60">
          <p className="text-xs font-semibold text-foreground">
            Extracted preview ({previewItems.length} signal{previewItems.length === 1 ? '' : 's'} — top 5 saved on confirm):
          </p>
          {previewItems.map((item, idx) => (
            <div key={idx} className="rounded-lg border border-border bg-card p-3 text-xs space-y-1">
              <div className="flex items-center gap-2">
                <span className="font-semibold text-primary uppercase">{item.strength}</span>
                <span className="text-muted-foreground">· {item.evidence_type}</span>
                <span className="text-muted-foreground">· {item.pain_or_signal}</span>
              </div>
              <p className="text-foreground">{item.description}</p>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------
export default function EvidenceLedgerPage() {
  const [searchParams] = useSearchParams()
  const initialCache = (!searchParams.get('phase')
    ? (apiService.peekCache?.('/v1/evidence?sort=newest&page=1&per_page=25') || apiService.peekCache?.('/v1/evidence'))
    : null)
  const initialData = initialCache?.success ? initialCache.data : null

  const [entries, setEntries] = useState(() => initialData?.entries || [])
  const [gaps, setGaps] = useState(() => initialData?.gaps || null)
  const [dist, setDist] = useState(() => initialData?.summary?.strength_distribution || initialData?.strength_distribution || null)
  const [summary, setSummary] = useState(() => initialData?.summary || null)
  const [total, setTotal] = useState(() => initialData?.total ?? 0)
  const [loading, setLoading] = useState(() => !initialData)
  const [showForm, setShowForm] = useState(false)
  const [showNotesExtractor, setShowNotesExtractor] = useState(false)
  const [filterStrength, setFilterStrength] = useState('')
  const [filterPhase, setFilterPhase] = useState(searchParams.get('phase') || '')
  const [filterType, setFilterType] = useState('')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(1)
  const [pageInfo, setPageInfo] = useState(() => ({
    pages: initialData?.pages ?? 0,
    has_next: Boolean(initialData?.has_next),
    has_previous: Boolean(initialData?.has_previous),
  }))
  const [listError, setListError] = useState(null)
  const loadSequence = useRef(0)
  const hasLoadedRef = useRef(Boolean(initialData))

  const load = useCallback(async ({ forceRefresh = false } = {}) => {
    const sequence = ++loadSequence.current
    if (!hasLoadedRef.current) {
      setLoading(true)
    }
    setListError(null)
    try {
      const params = new URLSearchParams()
      if (filterStrength) params.set('strength', filterStrength)
      if (filterPhase) params.set('phase', filterPhase)
      if (filterType) params.set('type', filterType)
      if (search) params.set('search', search)
      params.set('sort', sort)
      params.set('page', page)
      params.set('per_page', 25)
      const qs = params.toString()

      const evResp = await apiService.get(
        `/v1/evidence${qs ? '?' + qs : ''}`,
        forceRefresh ? { skipCache: true } : {},
      )
      if (sequence !== loadSequence.current) return
      if (!evResp.success) {
        setListError(evResp.error || 'Evidence could not be loaded')
      } else {
        hasLoadedRef.current = true
        setEntries(evResp.data?.entries || [])
        setTotal(evResp.data?.total ?? 0)
        setSummary(evResp.data?.summary || null)
        setDist(evResp.data?.summary?.strength_distribution || evResp.data?.strength_distribution)
        setGaps(evResp.data?.gaps || null)
        setPageInfo({
          pages: evResp.data?.pages ?? 0,
          has_next: Boolean(evResp.data?.has_next),
          has_previous: Boolean(evResp.data?.has_previous),
        })
        // The API clamps pages when evidence disappears between requests. Keep
        // the pager aligned with that canonical page instead of showing an
        // impossible page number (for example, Page 3 of 2).
        const canonicalPage = evResp.data?.page
        if (Number.isInteger(canonicalPage) && canonicalPage !== page) {
          setPage(canonicalPage)
        }
      }
    } catch (error) {
      if (sequence !== loadSequence.current) return
      const message = error.message || 'Evidence could not be loaded'
      setListError(message)
    } finally {
      if (sequence === loadSequence.current) setLoading(false)
    }
  }, [filterStrength, filterPhase, filterType, search, sort, page])

  useEffect(() => { load() }, [load])

  const hasSnapshot = summary !== null
  const hasDirectEvidence = summary ? summary.direct_count > 0 : false
  const ledgerTotal = summary?.total ?? null
  const hasActiveFilters = Boolean(search || filterStrength || filterPhase || filterType)

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Header */}
      <div className="border-b border-border bg-background px-6 py-5">
        <div className="max-w-5xl mx-auto flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-primary/10 border border-primary/20 flex items-center justify-center">
              <FlaskConical className="h-5 w-5 text-primary" />
            </div>
            <div>
              <p className="text-[11px] font-mono uppercase tracking-wider text-primary">EVIDENCE LEDGER</p>
              <h1 className="text-lg font-bold text-foreground">Evidence Ledger</h1>
              <p className="text-xs text-muted-foreground">Separate observed market signals from assumptions</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => load({ forceRefresh: true })}
              disabled={loading}
              aria-label="Refresh evidence ledger"
              className="p-2 rounded-lg hover:bg-muted text-muted-foreground hover:text-foreground transition-colors"
              title="Refresh"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={() => setShowNotesExtractor(v => !v)}
              className="flex items-center gap-1.5 px-3 py-2 rounded-lg border border-primary/30 bg-primary/10 hover:bg-primary/15 text-primary text-xs font-semibold transition-colors"
            >
              <FileText className="h-3.5 w-3.5" />
              Paste Notes (0 credits)
            </button>
            <button
              onClick={() => setShowForm(v => !v)}
              className="flex items-center gap-2 px-3 py-2 rounded-lg bg-primary hover:bg-primary text-foreground text-sm font-semibold transition-colors"
            >
              <Plus className="h-4 w-4" />
              Add Evidence
            </button>
          </div>
        </div>
      </div>

      <div className="max-w-5xl mx-auto px-6 py-6 space-y-6">

        {listError && (
          <div role="alert" className="rounded-xl border border-red-500/20 bg-red-500/5 p-4">
            <p className="text-sm font-semibold text-red-700">
              {hasSnapshot ? 'Evidence could not be refreshed' : 'Evidence could not be loaded'}
            </p>
            <p className="mt-1 text-xs text-muted-foreground">
              {listError}. {hasSnapshot
                ? 'The existing ledger snapshot and guidance may be out of date.'
                : 'Ledger totals, entries, and guidance are unavailable.'}
            </p>
            <button onClick={() => load({ forceRefresh: true })} className="mt-3 text-xs font-semibold text-primary hover:text-primary">
              Try again
            </button>
          </div>
        )}

        {/* Stats row */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            { label: 'Ledger total', value: summary?.total ?? '—', icon: FileText, color: 'text-foreground' },
            { label: 'Direct/Behavioral', value: summary?.direct_count ?? '—', icon: Users, color: 'text-primary' },
            { label: 'Fresh items', value: summary?.fresh_count ?? '—', icon: CheckCircle2, color: 'text-emerald-700' },
            { label: 'Stale items', value: summary?.stale_count ?? '—', icon: AlertTriangle, color: 'text-amber-800' },
          ].map(({ label, value, icon: Icon, color }) => (
            <div key={label} className="rounded-xl border border-border bg-muted p-4 flex items-center gap-3">
              <Icon className={`h-5 w-5 shrink-0 ${color}`} />
              <div>
                <p className="text-lg font-bold text-foreground">{value}</p>
                <p className="text-xs text-muted-foreground">{label}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Phase 4 gate banner */}
        {!hasDirectEvidence && ledgerTotal > 0 && (
          <div className="flex items-start gap-3 p-4 rounded-xl bg-red-500/8 border border-red-500/20">
            <AlertTriangle className="h-5 w-5 text-red-700 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-red-700">Phase 4 is blocked</p>
              <p className="text-xs text-muted-foreground mt-0.5">
                You need at least 1 DIRECT or BEHAVIORAL evidence to unlock Business Pillars.
                AI research does not count. Add a customer interview, survey, or payment record.
              </p>
            </div>
          </div>
        )}

        {showNotesExtractor && (
          <InterviewNotesExtractor onSaved={() => { setShowNotesExtractor(false); load({ forceRefresh: true }) }} />
        )}

        {/* Add form */}
        {showForm && (
          <div className="rounded-xl border border-primary/20 bg-primary/5 p-5">
            <h3 className="text-sm font-semibold text-primary mb-4 flex items-center gap-2">
              <Plus className="h-4 w-4" /> Add New Evidence
            </h3>
            <AddEvidenceForm onAdded={() => { setShowForm(false); load() }} />
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left: Strength distribution + Gaps */}
          <div className="space-y-5">
            {/* Strength distribution */}
            <div className="rounded-xl border border-border bg-muted p-5">
              <p className="text-xs font-bold text-muted-foreground uppercase tracking-wider mb-4">
                Evidence Quality
              </p>
              {dist ? (
                <StrengthBar distribution={dist.by_strength} total={ledgerTotal ?? 0} />
              ) : (
                <p className="text-xs text-muted-foreground">Evidence data unavailable</p>
              )}
            </div>

            {/* Gap panel */}
            <div className="rounded-xl border border-border bg-muted p-5">
              <p className="text-xs font-bold text-muted-foreground uppercase tracking-wider mb-4">
                What's Missing
              </p>
              {gaps
                ? <GapPanel gaps={gaps} />
                : <p className="text-xs text-muted-foreground">Guidance unavailable</p>}
            </div>
          </div>

          {/* Right: Evidence list */}
          <div className="lg:col-span-2 space-y-4">
            {/* Filters */}
            <div className="flex items-center gap-2 flex-wrap">
              <Filter className="h-3.5 w-3.5 text-muted-foreground" />
              <label className="sr-only" htmlFor="evidence-search">Search evidence</label>
              <div className="relative">
                <Search className="absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
                <input
                  id="evidence-search"
                  value={search}
                  onChange={e => { setSearch(e.target.value); setPage(1) }}
                  placeholder="Search evidence"
                  className="w-40 rounded bg-card border border-border py-1.5 pl-7 pr-2 text-xs text-foreground placeholder:text-muted-foreground focus:outline-none"
                />
              </div>
              <select
                value={filterStrength}
                aria-label="Filter evidence by strength"
                onChange={e => { setFilterStrength(e.target.value); setPage(1) }}
                className="rounded bg-card border border-border text-foreground text-xs px-2 py-1.5 focus:outline-none"
              >
                <option value="">All strengths</option>
                {STRENGTH_ORDER.map(s => (
                  <option key={s} value={s}>{STRENGTH_META[s]?.label || s}</option>
                ))}
              </select>
              <select
                value={filterPhase}
                aria-label="Filter evidence by phase"
                onChange={e => { setFilterPhase(e.target.value); setPage(1) }}
                className="rounded bg-card border border-border text-foreground text-xs px-2 py-1.5 focus:outline-none"
              >
                <option value="">All phases</option>
                {[1,2,3,4,5,6,7].map(p => (
                  <option key={p} value={p}>Phase {p}</option>
                ))}
              </select>
              <select
                value={filterType}
                aria-label="Filter evidence by type"
                onChange={e => { setFilterType(e.target.value); setPage(1) }}
                className="rounded bg-card border border-border text-foreground text-xs px-2 py-1.5 focus:outline-none"
              >
                <option value="">All types</option>
                {EVIDENCE_TYPES.map(type => (
                  <option key={type} value={type}>{TYPE_LABELS[type]}</option>
                ))}
              </select>
              <select
                value={sort}
                aria-label="Sort evidence"
                onChange={e => { setSort(e.target.value); setPage(1) }}
                className="rounded bg-card border border-border text-foreground text-xs px-2 py-1.5 focus:outline-none"
              >
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
                <option value="type">Type</option>
                <option value="phase">Phase</option>
              </select>
              {(search || filterStrength || filterPhase || filterType || sort !== 'newest') && (
                <button
                  onClick={() => { setSearch(''); setFilterStrength(''); setFilterPhase(''); setFilterType(''); setSort('newest'); setPage(1) }}
                  className="text-xs text-muted-foreground hover:text-foreground"
                >
                  Clear
                </button>
              )}
              <span className="ml-auto text-xs text-muted-foreground">
                {hasSnapshot ? `${entries.length} of ${total} results` : 'Results unavailable'}
              </span>
            </div>

            {loading ? (
              <div className="flex items-center justify-center py-12">
                <RefreshCw className="h-5 w-5 text-muted-foreground animate-spin" />
              </div>
            ) : !listError && entries.length === 0 ? (
              <div className="rounded-xl border border-border bg-muted p-8 text-center">
                <FlaskConical className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
                <p className="text-sm text-muted-foreground">
                  {hasActiveFilters ? 'No evidence matches these filters' : 'No evidence items yet'}
                </p>
                <p className="text-xs text-muted-foreground mt-1">
                  {hasActiveFilters
                    ? 'Adjust or clear the filters to see other evidence.'
                    : 'Add your first customer interview or market signal above.'}
                </p>
              </div>
            ) : entries.length > 0 ? (
              <div className="space-y-2">
                {entries.map(entry => (
                  <EvidenceRow key={entry.id} entry={entry} />
                ))}
              </div>
            ) : null}
            {pageInfo.pages > 1 && (
              <div className="flex items-center justify-between pt-2 text-xs text-muted-foreground">
                <button
                  onClick={() => setPage(current => Math.max(current - 1, 1))}
                  disabled={!pageInfo.has_previous}
                  className="rounded border border-border px-2.5 py-1.5 hover:text-foreground disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Previous
                </button>
                <span>Page {page} of {pageInfo.pages}</span>
                <button
                  onClick={() => setPage(current => current + 1)}
                  disabled={!pageInfo.has_next}
                  className="rounded border border-border px-2.5 py-1.5 hover:text-foreground disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
