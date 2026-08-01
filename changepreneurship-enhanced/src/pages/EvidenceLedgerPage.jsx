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
  AlertTriangle, Info, ChevronDown, ChevronUp, Shield,
  TrendingUp, Users, FileText, Zap, Search,
} from 'lucide-react'
import apiService from '../services/api'

// ---------------------------------------------------------------------------
// Constants
// ---------------------------------------------------------------------------
const STRENGTH_META = {
  BELIEF:       { label: 'Belief',        color: 'bg-red-500/70',     text: 'text-red-400',    ring: 'border-red-500/30',    weight: 0 },
  OPINION:      { label: 'Opinion',       color: 'bg-orange-500/70',  text: 'text-orange-400', ring: 'border-orange-500/30', weight: 1 },
  DESK_RESEARCH:{ label: 'Desk Research', color: 'bg-yellow-500/70',  text: 'text-yellow-400', ring: 'border-yellow-500/30', weight: 2 },
  AI_RESEARCH:  { label: 'AI Research',   color: 'bg-slate-500/70',   text: 'text-slate-400',  ring: 'border-slate-500/30',  weight: 3 },
  INDIRECT:     { label: 'Indirect',      color: 'bg-cyan-500/70',    text: 'text-cyan-400',   ring: 'border-cyan-500/30',   weight: 4 },
  DIRECT:       { label: 'Direct',        color: 'bg-blue-500/70',    text: 'text-blue-400',   ring: 'border-blue-500/30',   weight: 5 },
  BEHAVIORAL:   { label: 'Behavioral',    color: 'bg-emerald-500/70', text: 'text-emerald-400',ring: 'border-emerald-500/30',weight: 6 },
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
  BELIEF: 'text-red-400', OPINION: 'text-orange-400', DESK_RESEARCH: 'text-yellow-400',
  AI_RESEARCH: 'text-slate-400', INDIRECT: 'text-cyan-400', DIRECT: 'text-blue-400',
  BEHAVIORAL: 'text-emerald-400',
}

// ---------------------------------------------------------------------------
// Helper
// ---------------------------------------------------------------------------
function StrengthBadge({ strength }) {
  const meta = STRENGTH_META[strength] || STRENGTH_META.BELIEF
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded text-[10px] font-bold uppercase tracking-wide border ${meta.ring} ${meta.text} bg-black/30`}>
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
              <span className={`text-[11px] font-medium ${count > 0 ? meta.text : 'text-slate-700'}`}>
                {meta.label}
              </span>
            </div>
            <div className="flex-1 h-2.5 bg-slate-800 rounded-full overflow-hidden">
              {count > 0 && (
                <div
                  className={`h-full rounded-full transition-all duration-500 ${meta.color}`}
                  style={{ width: `${Math.max(pct, 2)}%` }}
                />
              )}
            </div>
            <span className={`w-6 text-right text-xs tabular-nums ${count > 0 ? 'text-slate-300' : 'text-slate-700'}`}>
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
    BELIEF:        { color: 'text-red-400',    msg: 'Personal belief — weakest form. Seek confirmation.' },
    OPINION:       { color: 'text-orange-400', msg: 'Someone else agrees. Consider a formal survey.' },
    DESK_RESEARCH: { color: 'text-yellow-400', msg: 'Secondary research. Good start, validate directly.' },
    AI_RESEARCH:   { color: 'text-slate-400',  msg: 'AI-generated. Does NOT unlock Phase 4 gates.' },
    INDIRECT:      { color: 'text-cyan-400',   msg: 'Indirect signal. Consider direct customer contact.' },
    DIRECT:        { color: 'text-blue-400',   msg: 'Direct evidence — unlocks Phase 4 (Business Pillars).' },
    BEHAVIORAL:    { color: 'text-emerald-400',msg: 'Behavioral signal — strongest form. Carries maximum weight.' },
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
          <label htmlFor="evidence-type" className="block text-xs font-medium text-slate-400 mb-1">Evidence Type *</label>
          <select
            id="evidence-type"
            value={form.evidence_type}
            onChange={e => setForm(f => ({ ...f, evidence_type: e.target.value }))}
            className="w-full rounded-lg bg-slate-900 border border-white/10 text-slate-200 text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-cyan-500"
          >
            {EVIDENCE_TYPES.map(t => (
              <option key={t} value={t}>{TYPE_LABELS[t] || t}</option>
            ))}
          </select>
        </div>
        <div>
          <label htmlFor="evidence-strength" className="block text-xs font-medium text-slate-400 mb-1">Evidence Strength *</label>
          <select
            id="evidence-strength"
            value={form.strength}
            onChange={e => setForm(f => ({ ...f, strength: e.target.value }))}
            className="w-full rounded-lg bg-slate-900 border border-white/10 text-slate-200 text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-cyan-500"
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
        <label htmlFor="evidence-description" className="block text-xs font-medium text-slate-400 mb-1">Description * <span className="text-slate-600">(what did you learn?)</span></label>
        <textarea
          id="evidence-description"
          value={form.description}
          onChange={e => setForm(f => ({ ...f, description: e.target.value }))}
          required
          rows={3}
          placeholder="e.g. 30-min call with Maria, confirmed pain point. She currently uses spreadsheets and pays $200/mo for a competitor."
          className="w-full rounded-lg bg-slate-900 border border-white/10 text-slate-200 text-sm px-3 py-2 resize-none focus:outline-none focus:ring-1 focus:ring-cyan-500 placeholder:text-slate-700"
        />
      </div>

      {/* Optional fields */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
        <div>
          <label htmlFor="evidence-phase" className="block text-xs font-medium text-slate-400 mb-1">Phase <span className="text-slate-600">(1–7)</span></label>
          <input
            id="evidence-phase"
            type="number" min={1} max={7}
            value={form.phase}
            onChange={e => setForm(f => ({ ...f, phase: e.target.value }))}
            className="w-full rounded-lg bg-slate-900 border border-white/10 text-slate-200 text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-cyan-500"
            placeholder="3"
          />
        </div>
        <div>
          <label htmlFor="evidence-collected-at" className="block text-xs font-medium text-slate-400 mb-1">Date collected</label>
          <input
            id="evidence-collected-at"
            type="date"
            value={form.collected_at}
            onChange={e => setForm(f => ({ ...f, collected_at: e.target.value }))}
            className="w-full rounded-lg bg-slate-900 border border-white/10 text-slate-200 text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-cyan-500"
          />
        </div>
        <div>
          <label htmlFor="evidence-source-url" className="block text-xs font-medium text-slate-400 mb-1">Source URL</label>
          <input
            id="evidence-source-url"
            type="url"
            value={form.source_url}
            onChange={e => setForm(f => ({ ...f, source_url: e.target.value }))}
            className="w-full rounded-lg bg-slate-900 border border-white/10 text-slate-200 text-sm px-3 py-2 focus:outline-none focus:ring-1 focus:ring-cyan-500"
            placeholder="https://..."
          />
        </div>
      </div>

      {error && (
        <p role="alert" className="text-xs text-red-400 flex items-center gap-1.5">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
          {error}
        </p>
      )}

      {feedback && (
        <div className="p-3 rounded-lg bg-emerald-500/8 border border-emerald-500/20 space-y-1">
          <p className="text-xs font-semibold text-emerald-400 flex items-center gap-1.5">
            <CheckCircle2 className="h-3.5 w-3.5" /> Evidence saved
          </p>
          <p className="text-xs text-slate-400">{feedback.strength_feedback}</p>
          {feedback.changes_decision?.would_change && (
            <p className="text-xs text-cyan-400 font-medium mt-1">
              ✦ {feedback.changes_decision.reason}
            </p>
          )}
        </div>
      )}

      <button
        type="submit"
        disabled={saving || !form.description.trim()}
        className="flex items-center gap-2 px-4 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 disabled:opacity-50 disabled:cursor-not-allowed text-white text-sm font-semibold transition-colors"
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
        <CheckCircle2 className="h-5 w-5 text-emerald-400 shrink-0 mt-0.5" />
        <div>
          <p className="text-sm font-semibold text-emerald-400">Evidence base looks good</p>
          <p className="text-xs text-slate-400 mt-0.5">No critical gaps detected. Continue building stronger evidence.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="space-y-3">
      {/* Recommendation */}
      <div className="flex items-start gap-3 p-3 rounded-lg bg-yellow-500/8 border border-yellow-500/20">
        <AlertTriangle className="h-4 w-4 text-yellow-400 shrink-0 mt-0.5" />
        <p className="text-xs text-yellow-200">{gaps.recommendation}</p>
      </div>

      {/* Per-phase gaps */}
      {(gaps.per_phase || []).map(gap => (
        <div key={gap.phase} className={`p-3 rounded-lg border ${
          gap.block_level === 'HARD_BLOCK'
            ? 'bg-red-500/5 border-red-500/20'
            : 'bg-orange-500/5 border-orange-500/20'
        }`}>
          <div className="flex items-center justify-between mb-1.5">
            <span className="text-xs font-semibold text-slate-200">Phase {gap.phase}: {gap.phase_label}</span>
            <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded uppercase ${
              gap.block_level === 'HARD_BLOCK' ? 'bg-red-500/20 text-red-400' : 'bg-orange-500/20 text-orange-400'
            }`}>
              {gap.block_level === 'HARD_BLOCK' ? 'Hard Block' : 'Warning'}
            </span>
          </div>
          <p className="text-xs text-slate-400">
            {gap.direct_gap > 0
              ? `Need ${gap.direct_gap} more direct evidence — ${gap.what_counts}`
              : `Need ${gap.any_gap} more evidence — ${gap.what_counts}`}
          </p>
          <p className="text-xs text-slate-500 mt-1">
            Current: {gap.current_evidence_count} items, {gap.current_direct_count} direct
          </p>
          {gap.examples?.length > 0 && (
            <ul className="mt-2 space-y-0.5">
              {gap.examples.map((ex, i) => (
                <li key={i} className="text-xs text-slate-500 flex items-start gap-1.5">
                  <span className="text-slate-700 mt-0.5">→</span>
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
function EvidenceRow({ entry, onValidated }) {
  const [showValidate, setShowValidate] = useState(false)
  const [validatedBy, setValidatedBy] = useState('')
  const [saving, setSaving] = useState(false)
  const [validationError, setValidationError] = useState(null)

  async function handleValidate(e) {
    e.preventDefault()
    if (!validatedBy.trim()) return
    setValidationError(null)
    setSaving(true)
    try {
      const r = await apiService.post(`/v1/evidence/${entry.id}/validate`, { validated_by: validatedBy.trim() })
      if (!r.success) throw new Error(r.error || 'Evidence validation failed')
      setShowValidate(false)
      onValidated?.()
    } catch (error) {
      setValidationError(error.message || 'Evidence validation failed')
    } finally {
      setSaving(false)
    }
  }

  const dateStr = entry.collected_at || entry.created_at?.slice(0, 10) || ''
  const isStale = entry.is_stale

  return (
    <div className={`p-3 rounded-lg border transition-colors ${
      isStale ? 'border-yellow-500/20 bg-yellow-500/5' : 'border-white/8 bg-white/[0.02]'
    }`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex flex-wrap items-center gap-2 mb-1">
            <StrengthBadge strength={entry.strength} />
            <span className="text-[10px] text-slate-500 font-medium uppercase tracking-wide">
              {TYPE_LABELS[entry.evidence_type] || entry.evidence_type}
            </span>
            {entry.phase && (
              <span className="text-[10px] text-slate-600">Phase {entry.phase}</span>
            )}
            {entry.externally_validated && (
              <span className="text-[10px] text-emerald-400 flex items-center gap-0.5">
                <Shield className="h-3 w-3" /> Validated
              </span>
            )}
            {isStale && (
              <span className="text-[10px] text-yellow-500">⚠ Stale</span>
            )}
          </div>
          <p className="text-xs text-slate-300 leading-relaxed">{entry.description}</p>
          {entry.source_url && (
            <a
              href={entry.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-[10px] text-cyan-600 hover:text-cyan-400 mt-0.5 inline-block truncate max-w-[300px]"
            >
              {entry.source_url}
            </a>
          )}
        </div>
        <div className="shrink-0 text-right">
          <p className="text-[10px] text-slate-600">{dateStr}</p>
          {!entry.externally_validated && (
            <button
              onClick={() => setShowValidate(v => !v)}
              className="mt-1 text-[10px] text-cyan-600 hover:text-cyan-400 flex items-center gap-0.5"
            >
              <Shield className="h-3 w-3" />
              {showValidate ? 'Cancel' : 'Validate'}
            </button>
          )}
        </div>
      </div>

      {showValidate && (
        <form onSubmit={handleValidate} className="mt-2 space-y-2">
          <div className="flex gap-2">
            <input
              type="text"
              value={validatedBy}
              onChange={e => setValidatedBy(e.target.value)}
              maxLength={200}
              required
              aria-label="Who validated this evidence"
              placeholder="Validated by (e.g. Mentor: Jane Smith)"
              className="flex-1 rounded bg-slate-900 border border-white/10 text-slate-200 text-xs px-2 py-1.5 focus:outline-none focus:ring-1 focus:ring-cyan-500"
            />
            <button
              type="submit"
              disabled={saving || !validatedBy.trim()}
              className="px-3 py-1.5 rounded bg-emerald-700 hover:bg-emerald-600 text-white text-xs font-semibold disabled:opacity-50"
            >
              {saving ? '…' : 'Save'}
            </button>
          </div>
          {validationError && (
            <p role="alert" className="text-xs text-red-400">
              {validationError}. Check the name and try again.
            </p>
          )}
        </form>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main page
// ---------------------------------------------------------------------------
export default function EvidenceLedgerPage() {
  const [searchParams] = useSearchParams()
  const [entries, setEntries] = useState([])
  const [gaps, setGaps] = useState(null)
  const [dist, setDist] = useState(null)
  const [summary, setSummary] = useState(null)
  const [total, setTotal] = useState(0)
  const [loading, setLoading] = useState(true)
  const [showForm, setShowForm] = useState(false)
  const [filterStrength, setFilterStrength] = useState('')
  const [filterPhase, setFilterPhase] = useState(searchParams.get('phase') || '')
  const [filterType, setFilterType] = useState('')
  const [search, setSearch] = useState('')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(1)
  const [pageInfo, setPageInfo] = useState({ pages: 0, has_next: false, has_previous: false })
  const [listError, setListError] = useState(null)
  const loadSequence = useRef(0)

  const load = useCallback(async () => {
    const sequence = ++loadSequence.current
    setLoading(true)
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

      const evResp = await apiService.get(`/v1/evidence${qs ? '?' + qs : ''}`)
      if (sequence !== loadSequence.current) return
      if (!evResp.success) {
        setListError(evResp.error || 'Evidence could not be loaded')
      } else {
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
    <div className="min-h-screen bg-gray-950 text-white">
      {/* Header */}
      <div className="border-b border-white/8 bg-black/40 px-6 py-5">
        <div className="max-w-5xl mx-auto flex items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-9 h-9 rounded-xl bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center">
              <FlaskConical className="h-5 w-5 text-cyan-400" />
            </div>
            <div>
              <h1 className="text-lg font-bold text-white">Evidence Ledger</h1>
              <p className="text-xs text-slate-500">Track and validate your market evidence</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={load}
              disabled={loading}
              aria-label="Refresh evidence ledger"
              className="p-2 rounded-lg hover:bg-white/5 text-slate-500 hover:text-slate-300 transition-colors"
              title="Refresh"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            <button
              onClick={() => setShowForm(v => !v)}
              className="flex items-center gap-2 px-3 py-2 rounded-lg bg-cyan-600 hover:bg-cyan-500 text-white text-sm font-semibold transition-colors"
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
            <p className="text-sm font-semibold text-red-300">
              {hasSnapshot ? 'Evidence could not be refreshed' : 'Evidence could not be loaded'}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              {listError}. {hasSnapshot
                ? 'The existing ledger snapshot and guidance may be out of date.'
                : 'Ledger totals, entries, and guidance are unavailable.'}
            </p>
            <button onClick={load} className="mt-3 text-xs font-semibold text-cyan-400 hover:text-cyan-300">
              Try again
            </button>
          </div>
        )}

        {/* Stats row */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
          {[
            { label: 'Ledger total', value: summary?.total ?? '—', icon: FileText, color: 'text-slate-300' },
            { label: 'Direct/Behavioral', value: summary?.direct_count ?? '—', icon: Users, color: 'text-blue-400' },
            { label: 'Stale items', value: summary?.stale_count ?? '—', icon: AlertTriangle, color: 'text-yellow-400' },
            { label: 'Validated', value: summary?.validated_count ?? '—', icon: Shield, color: 'text-emerald-400' },
          ].map(({ label, value, icon: Icon, color }) => (
            <div key={label} className="rounded-xl border border-white/8 bg-white/[0.02] p-4 flex items-center gap-3">
              <Icon className={`h-5 w-5 shrink-0 ${color}`} />
              <div>
                <p className="text-lg font-bold text-white">{value}</p>
                <p className="text-xs text-slate-500">{label}</p>
              </div>
            </div>
          ))}
        </div>

        {/* Phase 4 gate banner */}
        {!hasDirectEvidence && ledgerTotal > 0 && (
          <div className="flex items-start gap-3 p-4 rounded-xl bg-red-500/8 border border-red-500/20">
            <AlertTriangle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-red-400">Phase 4 is blocked</p>
              <p className="text-xs text-slate-400 mt-0.5">
                You need at least 1 DIRECT or BEHAVIORAL evidence to unlock Business Pillars.
                AI research does not count. Add a customer interview, survey, or payment record.
              </p>
            </div>
          </div>
        )}

        {/* Add form */}
        {showForm && (
          <div className="rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-5">
            <h3 className="text-sm font-semibold text-cyan-400 mb-4 flex items-center gap-2">
              <Plus className="h-4 w-4" /> Add New Evidence
            </h3>
            <AddEvidenceForm onAdded={() => { setShowForm(false); load() }} />
          </div>
        )}

        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          {/* Left: Strength distribution + Gaps */}
          <div className="space-y-5">
            {/* Strength distribution */}
            <div className="rounded-xl border border-white/8 bg-white/[0.02] p-5">
              <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-4">
                Evidence Quality
              </p>
              {dist ? (
                <StrengthBar distribution={dist.by_strength} total={ledgerTotal ?? 0} />
              ) : (
                <p className="text-xs text-slate-600">Evidence data unavailable</p>
              )}
            </div>

            {/* Gap panel */}
            <div className="rounded-xl border border-white/8 bg-white/[0.02] p-5">
              <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-4">
                What's Missing
              </p>
              {gaps
                ? <GapPanel gaps={gaps} />
                : <p className="text-xs text-slate-600">Guidance unavailable</p>}
            </div>
          </div>

          {/* Right: Evidence list */}
          <div className="lg:col-span-2 space-y-4">
            {/* Filters */}
            <div className="flex items-center gap-2 flex-wrap">
              <Filter className="h-3.5 w-3.5 text-slate-600" />
              <label className="sr-only" htmlFor="evidence-search">Search evidence</label>
              <div className="relative">
                <Search className="absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-600" />
                <input
                  id="evidence-search"
                  value={search}
                  onChange={e => { setSearch(e.target.value); setPage(1) }}
                  placeholder="Search evidence"
                  className="w-40 rounded bg-slate-900 border border-white/10 py-1.5 pl-7 pr-2 text-xs text-slate-300 placeholder:text-slate-600 focus:outline-none"
                />
              </div>
              <select
                value={filterStrength}
                aria-label="Filter evidence by strength"
                onChange={e => { setFilterStrength(e.target.value); setPage(1) }}
                className="rounded bg-slate-900 border border-white/10 text-slate-300 text-xs px-2 py-1.5 focus:outline-none"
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
                className="rounded bg-slate-900 border border-white/10 text-slate-300 text-xs px-2 py-1.5 focus:outline-none"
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
                className="rounded bg-slate-900 border border-white/10 text-slate-300 text-xs px-2 py-1.5 focus:outline-none"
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
                className="rounded bg-slate-900 border border-white/10 text-slate-300 text-xs px-2 py-1.5 focus:outline-none"
              >
                <option value="newest">Newest first</option>
                <option value="oldest">Oldest first</option>
                <option value="type">Type</option>
                <option value="phase">Phase</option>
              </select>
              {(search || filterStrength || filterPhase || filterType || sort !== 'newest') && (
                <button
                  onClick={() => { setSearch(''); setFilterStrength(''); setFilterPhase(''); setFilterType(''); setSort('newest'); setPage(1) }}
                  className="text-xs text-slate-500 hover:text-slate-300"
                >
                  Clear
                </button>
              )}
              <span className="ml-auto text-xs text-slate-600">
                {hasSnapshot ? `${entries.length} of ${total} results` : 'Results unavailable'}
              </span>
            </div>

            {loading ? (
              <div className="flex items-center justify-center py-12">
                <RefreshCw className="h-5 w-5 text-slate-600 animate-spin" />
              </div>
            ) : !listError && entries.length === 0 ? (
              <div className="rounded-xl border border-white/8 bg-white/[0.02] p-8 text-center">
                <FlaskConical className="h-8 w-8 text-slate-700 mx-auto mb-3" />
                <p className="text-sm text-slate-500">
                  {hasActiveFilters ? 'No evidence matches these filters' : 'No evidence items yet'}
                </p>
                <p className="text-xs text-slate-600 mt-1">
                  {hasActiveFilters
                    ? 'Adjust or clear the filters to see other evidence.'
                    : 'Add your first customer interview or market signal above.'}
                </p>
              </div>
            ) : entries.length > 0 ? (
              <div className="space-y-2">
                {entries.map(entry => (
                  <EvidenceRow key={entry.id} entry={entry} onValidated={load} />
                ))}
              </div>
            ) : null}
            {pageInfo.pages > 1 && (
              <div className="flex items-center justify-between pt-2 text-xs text-slate-500">
                <button
                  onClick={() => setPage(current => Math.max(current - 1, 1))}
                  disabled={!pageInfo.has_previous}
                  className="rounded border border-white/10 px-2.5 py-1.5 hover:text-slate-300 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Previous
                </button>
                <span>Page {page} of {pageInfo.pages}</span>
                <button
                  onClick={() => setPage(current => current + 1)}
                  disabled={!pageInfo.has_next}
                  className="rounded border border-white/10 px-2.5 py-1.5 hover:text-slate-300 disabled:cursor-not-allowed disabled:opacity-40"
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
