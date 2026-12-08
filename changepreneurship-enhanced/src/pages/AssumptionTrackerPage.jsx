/**
 * AssumptionTrackerPage — TASK-03
 * Route: /assumptions
 *
 * Lists all venture assumptions grouped by confidence tier.
 * CEO §2.5: "Every assumption must be tracked and labelled."
 * Starter assumptions remain hypotheses until evidence supports a stronger tier.
 */
import React, { useCallback, useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'
import {
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Copy,
  Link2,
  Loader2,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  XCircle,
} from 'lucide-react'
import { Button } from '@/components/ui/button.jsx'
import apiService from '@/services/api.js'

// ── Confidence tier definitions ───────────────────────────────────────────────
const TIERS = [
  { key: 'VERIFIED_FACT',       label: 'Verified Fact',        color: 'text-emerald-700', bg: 'bg-emerald-500/10 border-emerald-500/20', rank: 8 },
  { key: 'BEHAVIORAL_EVIDENCE', label: 'Behavioral Evidence',  color: 'text-primary',    bg: 'bg-primary/10 border-primary/20',    rank: 7 },
  { key: 'STRONG_VALIDATION',   label: 'Strong Validation',    color: 'text-primary',    bg: 'bg-primary/10 border-primary/20',    rank: 6 },
  { key: 'PARTIAL_VALIDATION',  label: 'Partial Validation',   color: 'text-sky-400',     bg: 'bg-sky-500/10 border-sky-500/20',     rank: 5 },
  { key: 'PROFESSIONAL_OPINION',label: 'Professional Opinion', color: 'text-sky-400',     bg: 'bg-sky-500/10 border-sky-500/20',     rank: 4 },
  { key: 'WEAK_SIGNAL',         label: 'Weak Signal',          color: 'text-amber-800',  bg: 'bg-yellow-500/10 border-yellow-500/20', rank: 3 },
  { key: 'DESK_RESEARCH',       label: 'Desk Research',        color: 'text-amber-800',  bg: 'bg-yellow-500/10 border-yellow-500/20', rank: 2 },
  { key: 'AI_RESEARCH',         label: 'AI Research',          color: 'text-primary',  bg: 'bg-primary/10 border-primary/20', rank: 1 },
  { key: 'USER_BELIEF',         label: 'User Belief',          color: 'text-red-700',     bg: 'bg-red-500/10 border-red-500/20',     rank: 0 },
  { key: 'HYPOTHESIS',          label: 'Hypothesis',           color: 'text-muted-foreground',    bg: 'bg-muted/10 border-border/20',   rank: 0 },
]

const STATUS_META = {
  UNTESTED:    { label: 'Untested',    color: 'text-muted-foreground bg-muted/10 border-border/20' },
  TESTED:      { label: 'Tested',      color: 'text-amber-800 bg-yellow-500/10 border-yellow-500/20' },
  VALIDATED:   { label: 'Validated',   color: 'text-emerald-700 bg-emerald-500/10 border-emerald-500/20' },
  INVALIDATED: { label: 'Invalidated', color: 'text-red-700 bg-red-500/10 border-red-500/20' },
}

const FOUNDER_ASSUMPTION_TYPES = new Set(['HYPOTHESIS', 'USER_BELIEF'])

const tierOf = (type) => TIERS.find(t => t.key === type) || TIERS.find(t => t.key === 'HYPOTHESIS')

// Tier rank order (strongest first for display)
const TIER_RANK_ORDER = [...TIERS].sort((a, b) => b.rank - a.rank)

function AssumptionCard({ assumption, onStatusChange, onDelete }) {
  const tier = tierOf(assumption.assumption_type)
  const status = STATUS_META[assumption.status] || STATUS_META.UNTESTED
  const evidenceCount = Array.isArray(assumption.evidence_ids) ? assumption.evidence_ids.length : 0
  const hasLinkedEvidence = evidenceCount > 0

  return (
    <div className="bg-card border border-border rounded-xl px-4 py-3 flex items-start gap-3">
      <div className="flex-1 min-w-0">
        <p className="text-sm text-foreground leading-relaxed">{assumption.assumption_text}</p>
        <div className="flex items-center gap-2 flex-wrap mt-2">
          <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${tier.bg} ${tier.color}`}>
            {tier.label}
          </span>
          <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${status.color}`}>
            {status.label}
          </span>
          {assumption.phase && (
            <span className="text-xs text-muted-foreground">Phase {assumption.phase}</span>
          )}
          {hasLinkedEvidence && (
            <Link
              to="/evidence-ledger"
              className="text-xs text-primary hover:text-primary flex items-center gap-0.5"
            >
              {evidenceCount} evidence item{evidenceCount === 1 ? '' : 's'} <ArrowRight aria-hidden="true" className="h-2.5 w-2.5" />
            </Link>
          )}
        </div>
      </div>

      <div className="flex items-center gap-1 flex-shrink-0 mt-0.5">
        {assumption.status === 'UNTESTED' && (
          <button
            type="button"
            onClick={() => onStatusChange(assumption.id, 'TESTED')}
            title="Mark tested"
            aria-label="Mark assumption as tested"
            className="p-1 text-muted-foreground hover:text-amber-800 transition-colors"
          >
            <CheckCircle2 aria-hidden="true" className="h-3.5 w-3.5" />
          </button>
        )}
        {assumption.status === 'TESTED' && (
          <>
            {hasLinkedEvidence && (
              <button
                type="button"
                onClick={() => onStatusChange(assumption.id, 'VALIDATED')}
                title="Mark validated"
                aria-label="Mark assumption as validated"
                className="p-1 text-muted-foreground hover:text-emerald-700 transition-colors"
              >
                <CheckCircle2 aria-hidden="true" className="h-3.5 w-3.5" />
              </button>
            )}
            <button
              type="button"
              onClick={() => onStatusChange(assumption.id, 'INVALIDATED')}
              title="Mark invalidated"
              aria-label="Mark assumption as invalidated"
              className="p-1 text-muted-foreground hover:text-red-700 transition-colors"
            >
              <XCircle aria-hidden="true" className="h-3.5 w-3.5" />
            </button>
          </>
        )}
        <button
          type="button"
          onClick={() => onDelete(assumption.id)}
          title="Delete assumption"
          aria-label="Delete assumption"
          className="p-1 text-muted-foreground hover:text-red-700 transition-colors"
        >
          <Trash2 aria-hidden="true" className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  )
}

function ValidationSurveyPanel({ assumptions }) {
  const [surveys, setSurveys] = useState([])
  const [loadingSurveys, setLoadingSurveys] = useState(true)
  const [panelError, setPanelError] = useState('')
  const [creating, setCreating] = useState(false)
  const [showCreate, setShowCreate] = useState(false)
  const [title, setTitle] = useState('')
  const [problemPrompt, setProblemPrompt] = useState('')
  const [targetSegment, setTargetSegment] = useState('')
  const [selectedAssumptionId, setSelectedAssumptionId] = useState('')
  const [copiedSlug, setCopiedSlug] = useState('')
  const [togglingId, setTogglingId] = useState(null)

  const fetchSurveys = useCallback(async () => {
    setLoadingSurveys(true)
    try {
      const res = await apiService.get('/v1/validation-surveys')
      if (res.success) {
        setSurveys(res.data?.surveys || [])
        setPanelError('')
      } else {
        setPanelError(res.error || 'Could not load validation survey links.')
      }
    } catch (err) {
      setPanelError(err?.message || 'Could not load validation survey links.')
    } finally {
      setLoadingSurveys(false)
    }
  }, [])

  useEffect(() => {
    fetchSurveys()
  }, [fetchSurveys])

  async function handleCreateSurvey(e) {
    e.preventDefault()
    if (title.trim().length < 3 || problemPrompt.trim().length < 10) {
      setPanelError('Enter a survey title (3+ chars) and problem prompt (10+ chars).')
      return
    }
    setCreating(true)
    setPanelError('')
    try {
      const payload = {
        title: title.trim(),
        problem_prompt: problemPrompt.trim(),
        target_segment: targetSegment.trim() || undefined,
      }
      if (selectedAssumptionId) {
        payload.assumption_id = Number(selectedAssumptionId)
      }
      const res = await apiService.post('/v1/validation-surveys', payload)
      if (res.success && res.data?.survey) {
        setSurveys(prev => [{ ...res.data.survey, recent_responses: [] }, ...prev])
        setTitle('')
        setProblemPrompt('')
        setTargetSegment('')
        setSelectedAssumptionId('')
        setShowCreate(false)
      } else {
        setPanelError(res.error || 'Could not create validation survey link.')
      }
    } catch (err) {
      setPanelError(err?.message || 'Could not create validation survey link.')
    } finally {
      setCreating(false)
    }
  }

  async function handleToggleSurvey(survey) {
    const surveyId = survey.id
    setTogglingId(surveyId)
    setPanelError('')
    try {
      const res = await apiService.patch(`/v1/validation-surveys/${surveyId}`, {
        is_active: !survey.is_active,
      })
      if (res.success && res.data?.survey) {
        setSurveys(prev => prev.map(item => (
          item.id === surveyId ? { ...item, ...res.data.survey } : item
        )))
      } else {
        setPanelError(res.error || 'Could not update survey status.')
      }
    } catch (err) {
      setPanelError(err?.message || 'Could not update survey status.')
    } finally {
      setTogglingId(null)
    }
  }

  function handleCopyLink(slug) {
    const url = `${window.location.origin}/v/${slug}`
    setCopiedSlug(slug)
    if (navigator.clipboard?.writeText) {
      navigator.clipboard.writeText(url).catch(() => setCopiedSlug(''))
    }
    setTimeout(() => setCopiedSlug(curr => (curr === slug ? '' : curr)), 2500)
  }

  return (
    <section className="bg-card border border-border rounded-xl p-5 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold text-foreground flex items-center gap-2">
            <Link2 aria-hidden="true" className="h-4 w-4 text-primary" />
            Customer Validation Micro-Surveys
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Share zero-PII discovery links (/v/slug). Anonymous responses flow straight into your Evidence Ledger.
          </p>
        </div>
        <Button
          type="button"
          size="sm"
          variant={showCreate ? 'outline' : 'default'}
          onClick={() => setShowCreate(v => !v)}
          className="h-8 text-xs gap-1.5"
        >
          <Plus aria-hidden="true" className="h-3.5 w-3.5" />
          {showCreate ? 'Cancel' : 'New Survey Link'}
        </Button>
      </div>

      {panelError && (
        <p role="alert" className="text-xs text-red-700 bg-red-500/10 border border-red-500/20 rounded-lg px-3 py-2">
          {panelError}
        </p>
      )}

      {showCreate && (
        <form onSubmit={handleCreateSurvey} className="space-y-3 rounded-xl border border-border bg-muted/40 p-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label htmlFor="vs-title" className="block text-xs font-medium text-muted-foreground mb-1">
                Survey Title
              </label>
              <input
                id="vs-title"
                type="text"
                value={title}
                onChange={e => setTitle(e.target.value)}
                placeholder="e.g. Monthly bookkeeping friction check"
                className="w-full bg-card border border-border rounded-lg px-3 py-1.5 text-sm text-foreground"
                required
              />
            </div>
            <div>
              <label htmlFor="vs-segment" className="block text-xs font-medium text-muted-foreground mb-1">
                Target Segment (optional)
              </label>
              <input
                id="vs-segment"
                type="text"
                value={targetSegment}
                onChange={e => setTargetSegment(e.target.value)}
                placeholder="e.g. Solo agency owners in NL"
                className="w-full bg-card border border-border rounded-lg px-3 py-1.5 text-sm text-foreground"
              />
            </div>
          </div>

          <div>
            <label htmlFor="vs-prompt" className="block text-xs font-medium text-muted-foreground mb-1">
              Problem Question
            </label>
            <textarea
              id="vs-prompt"
              rows={2}
              value={problemPrompt}
              onChange={e => setProblemPrompt(e.target.value)}
              placeholder="What makes reconciling client invoices painful or slow for you today?"
              className="w-full bg-card border border-border rounded-lg px-3 py-1.5 text-sm text-foreground"
              required
            />
          </div>

          <div className="flex flex-wrap items-end justify-between gap-3">
            <div className="flex-1 min-w-[200px]">
              <label htmlFor="vs-assumption" className="block text-xs font-medium text-muted-foreground mb-1">
                Linked Assumption (optional)
              </label>
              <select
                id="vs-assumption"
                value={selectedAssumptionId}
                onChange={e => setSelectedAssumptionId(e.target.value)}
                className="w-full bg-card border border-border rounded-lg px-2.5 py-1.5 text-xs text-foreground"
              >
                <option value="">Not linked to a specific assumption</option>
                {assumptions.map(a => (
                  <option key={a.id} value={a.id}>
                    {a.assumption_text.slice(0, 90)}
                  </option>
                ))}
              </select>
            </div>
            <Button type="submit" size="sm" disabled={creating} className="h-8 text-xs">
              {creating ? <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin mr-1.5" /> : null}
              Create Public Link
            </Button>
          </div>
        </form>
      )}

      {loadingSurveys ? (
        <div className="text-xs text-muted-foreground flex items-center gap-2 py-2">
          <Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" />
          Loading survey links…
        </div>
      ) : surveys.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          No micro-surveys created yet. Create a link above to collect structured pain evidence from real customers.
        </p>
      ) : (
        <div className="space-y-3">
          {surveys.map(survey => {
            const shareUrl = `${window.location.origin}/v/${survey.slug}`
            return (
              <div key={survey.id} className="rounded-xl border border-border bg-muted/30 p-3.5 space-y-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <span className="text-sm font-medium text-foreground">{survey.title}</span>
                      <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${
                        survey.is_active
                          ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700'
                          : 'bg-muted border-border text-muted-foreground'
                      }`}>
                        {survey.is_active ? 'Active' : 'Paused'}
                      </span>
                    </div>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      {survey.response_count || 0} response{survey.response_count === 1 ? '' : 's'}
                      {survey.target_segment ? ` · ${survey.target_segment}` : ''}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <button
                      type="button"
                      onClick={() => handleCopyLink(survey.slug)}
                      className="inline-flex items-center gap-1 rounded-lg border border-border bg-card px-2.5 py-1 text-xs text-foreground hover:bg-muted"
                    >
                      {copiedSlug === survey.slug
                        ? <><Check aria-hidden="true" className="h-3 w-3 text-emerald-700" /> Copied</>
                        : <><Copy aria-hidden="true" className="h-3 w-3" /> Copy /v/{survey.slug}</>}
                    </button>
                    <button
                      type="button"
                      disabled={togglingId === survey.id}
                      onClick={() => handleToggleSurvey(survey)}
                      className="rounded-lg border border-border bg-card px-2.5 py-1 text-xs text-muted-foreground hover:text-foreground disabled:opacity-40"
                    >
                      {survey.is_active ? 'Pause' : 'Resume'}
                    </button>
                  </div>
                </div>
                <div className="text-[11px] font-mono text-muted-foreground truncate">
                  {shareUrl}
                </div>
                {Array.isArray(survey.recent_responses) && survey.recent_responses.length > 0 && (
                  <div className="pt-1 space-y-1 border-t border-border/60">
                    {survey.recent_responses.slice(0, 3).map(resp => (
                      <div key={resp.id} className="text-xs text-muted-foreground">
                        <span className="font-semibold text-foreground">Pain {resp.pain_severity}/5</span>
                        {' · '}{resp.problem_frequency}
                        {resp.open_feedback ? ` — “${resp.open_feedback}”` : ''}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </section>
  )
}

export default function AssumptionTrackerPage() {
  const initialCache = (apiService.peekCache?.('/v1/vos/assumptions?page=1&per_page=20&sort=newest') || apiService.peekCache?.('/v1/vos/assumptions'))
  const initialData = initialCache?.success ? initialCache.data : null

  const [assumptions, setAssumptions] = useState(() => Array.isArray(initialData?.assumptions) ? initialData.assumptions : [])
  const [loading, setLoading] = useState(() => !initialData)
  const [error, setError] = useState(null)
  const [actionError, setActionError] = useState(null)
  const [showAdd, setShowAdd] = useState(false)
  const [newText, setNewText] = useState('')
  const [newType, setNewType] = useState('HYPOTHESIS')
  const [adding, setAdding] = useState(false)
  const [expandedGroups, setExpandedGroups] = useState(() => {
    if (Array.isArray(initialData?.assumptions)) {
      const groups = {}
      initialData.assumptions.forEach(a => { groups[a.assumption_type] = true })
      return groups
    }
    return {}
  })
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [typeFilter, setTypeFilter] = useState('')
  const [sort, setSort] = useState('newest')
  const [page, setPage] = useState(1)
  const [pageInfo, setPageInfo] = useState(() => ({
    pages: initialData?.pages ?? 0,
    has_next: Boolean(initialData?.has_next),
    has_previous: Boolean(initialData?.has_previous),
    total: initialData?.count ?? 0,
    tested_count: initialData?.tested_count ?? 0,
  }))
  const loadSequence = useRef(0)
  const hasLoadedRef = useRef(Boolean(initialData))

  const load = useCallback(async () => {
    const sequence = ++loadSequence.current
    if (!hasLoadedRef.current) setLoading(true)
    setError(null)
    try {
      const params = new URLSearchParams({ page: String(page), per_page: '20', sort })
      if (search) params.set('search', search)
      if (statusFilter) params.set('status', statusFilter)
      if (typeFilter) params.set('type', typeFilter)
      const res = await apiService.request(`/v1/vos/assumptions?${params}`)
      if (sequence !== loadSequence.current) return
      if (res.success && Array.isArray(res.data?.assumptions)) {
        hasLoadedRef.current = true
        setAssumptions(res.data.assumptions)
        if (res.data?.page && res.data.page !== page) setPage(res.data.page)
        setPageInfo({
          pages: res.data?.pages ?? 0,
          has_next: Boolean(res.data?.has_next),
          has_previous: Boolean(res.data?.has_previous),
          total: res.data?.count ?? 0,
          tested_count: res.data?.tested_count ?? 0,
        })
        const groups = {}
        res.data.assumptions.forEach(a => { groups[a.assumption_type] = true })
        setExpandedGroups(groups)
      } else if (!res.success) {
        setError(res.error || 'Could not load assumptions.')
      }
    } catch {
      if (sequence !== loadSequence.current) return
      setError('Could not load assumptions.')
    } finally {
      if (sequence === loadSequence.current) setLoading(false)
    }
  }, [page, search, sort, statusFilter, typeFilter])

  useEffect(() => { load() }, [load])

  const handleStatusChange = async (id, status) => {
    setActionError(null)
    try {
      const res = await apiService.request(`/v1/vos/assumptions/${id}`, {
        method: 'PATCH',
        body: JSON.stringify({ status }),
      })
      if (!res.success) {
        setActionError(res.error || 'Unable to update the assumption. Check your connection and try again.')
        return
      }
      load()
    } catch {
      setActionError('Unable to update the assumption. Check your connection and try again.')
    }
  }

  const handleDelete = async (id) => {
    if (!window.confirm('Delete this assumption permanently? This action cannot be undone.')) return
    setActionError(null)
    try {
      const res = await apiService.request(`/v1/vos/assumptions/${id}`, { method: 'DELETE' })
      if (!res.success) {
        setActionError(res.error || 'Unable to delete the assumption. Check your connection and try again.')
        return
      }
      load()
    } catch {
      setActionError('Unable to delete the assumption. Check your connection and try again.')
    }
  }

  const handleAdd = async (e) => {
    e.preventDefault()
    if (!newText.trim()) return
    setAdding(true); setActionError(null)
    try {
      const res = await apiService.request('/v1/vos/assumptions', {
        method: 'POST',
        body: JSON.stringify({
          assumption_text: newText.trim(),
          assumption_type: newType,
        }),
      })
      if (res.success && res.data?.assumption) {
        setNewText(''); setShowAdd(false)
        setExpandedGroups(prev => ({ ...prev, [newType]: true }))
        if (page === 1) load()
        else setPage(1)
      } else {
        setActionError(res.error || 'Unable to save the assumption. Check your connection and try again.')
      }
    } catch {
      setActionError('Unable to save the assumption. Check your connection and try again.')
    } finally {
      setAdding(false)
    }
  }

  // Group by tier
  const grouped = {}
  assumptions.forEach(a => {
    const type = a.assumption_type || 'HYPOTHESIS'
    if (!grouped[type]) grouped[type] = []
    grouped[type].push(a)
  })

  const testedCount = pageInfo.tested_count
  const totalCount = pageInfo.total
  const pctTested = totalCount > 0 ? Math.round((testedCount / totalCount) * 100) : 0

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Header */}
      <div className="bg-background border-b border-primary/20">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 flex items-center gap-4">
          <Link to="/dashboard" aria-label="Back to dashboard" className="text-muted-foreground hover:text-foreground transition-colors">
            <ArrowLeft aria-hidden="true" className="h-5 w-5" />
          </Link>
          <div className="flex-1">
            <p className="text-[11px] font-mono uppercase tracking-wider text-primary">ASSUMPTION MATRIX</p>
            <h1 className="text-xl font-bold text-foreground">Assumption Tracker</h1>
            <p className="text-sm text-muted-foreground">
              Track and test the beliefs your venture is built on
            </p>
          </div>
          <button
            type="button"
            onClick={load}
            disabled={loading}
            aria-label="Refresh assumptions"
            className="text-muted-foreground hover:text-foreground transition-colors disabled:cursor-wait disabled:opacity-60"
          >
            <RefreshCw aria-hidden="true" className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          <Button
            size="sm"
            onClick={() => { setShowAdd(v => !v); setActionError(null) }}
            className="bg-primary/15 border border-primary/25 text-primary hover:bg-primary/25 text-xs"
          >
            <Plus aria-hidden="true" className="h-3.5 w-3.5 mr-1" /> Add assumption
          </Button>
        </div>
      </div>

      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 space-y-6">

        <div className="flex flex-wrap items-center gap-2">
          <div className="relative">
            <Search aria-hidden="true" className="absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
            <input
              value={search}
              onChange={e => { setSearch(e.target.value); setPage(1) }}
              aria-label="Search assumptions"
              placeholder="Search assumptions"
              className="w-44 rounded-lg border border-border bg-background py-1.5 pl-7 pr-2 text-xs text-foreground placeholder-muted-foreground focus:outline-none focus:border-primary"
            />
          </div>
          <select
            value={statusFilter}
            onChange={e => { setStatusFilter(e.target.value); setPage(1) }}
            aria-label="Filter assumptions by status"
            className="rounded-lg border border-border bg-background px-2 py-1.5 text-xs text-foreground focus:outline-none focus:border-primary"
          >
            <option value="">All statuses</option>
            {Object.entries(STATUS_META).map(([status, meta]) => <option key={status} value={status}>{meta.label}</option>)}
          </select>
          <select
            value={typeFilter}
            onChange={e => { setTypeFilter(e.target.value); setPage(1) }}
            aria-label="Filter assumptions by confidence tier"
            className="rounded-lg border border-border bg-background px-2 py-1.5 text-xs text-foreground focus:outline-none focus:border-primary"
          >
            <option value="">All confidence tiers</option>
            {TIERS.map(tier => <option key={tier.key} value={tier.key}>{tier.label}</option>)}
          </select>
          <select
            value={sort}
            onChange={e => { setSort(e.target.value); setPage(1) }}
            aria-label="Sort assumptions"
            className="rounded-lg border border-border bg-background px-2 py-1.5 text-xs text-foreground focus:outline-none focus:border-primary"
          >
            <option value="newest">Newest first</option>
            <option value="oldest">Oldest first</option>
            <option value="type">Confidence tier</option>
            <option value="status">Status</option>
          </select>
        </div>

        {actionError && (
          <div role="alert" className="bg-red-500/10 border border-red-500/25 rounded-xl p-4 text-red-700 text-sm">
            {actionError}
          </div>
        )}

        {/* Progress summary */}
        {totalCount > 0 && (
          <div className="bg-card border border-border rounded-xl px-5 py-4">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm text-foreground">
                <span className="font-semibold text-foreground">{testedCount}</span> of {totalCount} assumptions tested
              </span>
              <span className={`text-sm font-bold ${pctTested >= 70 ? 'text-emerald-700' : pctTested >= 40 ? 'text-amber-800' : 'text-red-700'}`}>
                {pctTested}%
              </span>
            </div>
            <div
              role="progressbar"
              aria-label="Assumptions tested"
              aria-valuemin="0"
              aria-valuemax="100"
              aria-valuenow={pctTested}
              className="w-full bg-card rounded-full h-2"
            >
              <div
                className={`h-2 rounded-full transition-all ${pctTested >= 70 ? 'bg-success' : pctTested >= 40 ? 'bg-yellow-500' : 'bg-destructive'}`}
                style={{ width: `${pctTested}%` }}
              />
            </div>
            <p className="text-xs text-muted-foreground mt-2">
              Template and system-generated starter items remain hypotheses until supported by evidence.
            </p>
          </div>
        )}

        {/* Add assumption form */}
        {showAdd && (
          <form onSubmit={handleAdd} className="bg-card border border-primary/20 rounded-xl px-5 py-4 space-y-3">
            <label htmlFor="new-assumption-text" className="text-sm font-semibold text-foreground">Add an assumption</label>
            <textarea
              id="new-assumption-text"
              value={newText}
              onChange={e => setNewText(e.target.value)}
              placeholder="e.g. Users are willing to pay €20/month for this feature..."
              rows={2}
              required
              disabled={adding}
              className="w-full bg-background border border-border rounded-lg px-3 py-2 text-sm text-foreground placeholder-muted-foreground resize-none focus:outline-none focus:border-primary"
              maxLength={500}
            />
            <div className="flex items-center gap-3">
              <select
                value={newType}
                onChange={e => setNewType(e.target.value)}
                aria-label="Assumption type"
                disabled={adding}
                className="bg-background border border-border rounded-lg px-3 py-1.5 text-xs text-foreground focus:outline-none focus:border-primary"
              >
                {TIERS.filter(t => FOUNDER_ASSUMPTION_TYPES.has(t.key)).map(t => (
                  <option key={t.key} value={t.key}>{t.label}</option>
                ))}
              </select>
              <Button type="submit" disabled={adding || !newText.trim()} size="sm"
                aria-busy={adding}
                className="bg-primary hover:bg-primary text-foreground text-xs">
                {adding
                  ? <><Loader2 aria-hidden="true" className="h-3.5 w-3.5 animate-spin" /> Saving…</>
                  : 'Save assumption'}
              </Button>
              <button type="button" onClick={() => { setShowAdd(false); setActionError(null) }} className="text-xs text-muted-foreground hover:text-foreground">
                Cancel
              </button>
            </div>
          </form>
        )}

        {/* Loading */}
        {loading && (
          <div role="status" className="flex items-center justify-center py-16">
            <Loader2 aria-hidden="true" className="h-6 w-6 animate-spin text-primary mr-3" />
            <span className="text-muted-foreground">Loading assumptions…</span>
          </div>
        )}

        {/* Error */}
        {!loading && error && (
          <div role="alert" className="bg-red-500/10 border border-red-500/25 rounded-xl p-4 text-red-700 text-sm">{error}</div>
        )}

        {/* Empty state */}
        {!loading && !error && totalCount === 0 && (
          <div className="bg-card border border-border rounded-xl p-8 text-center">
            <CheckCircle2 aria-hidden="true" className="h-10 w-10 text-muted-foreground mx-auto mb-4" />
            <p className="text-foreground font-semibold mb-2">No assumptions tracked yet</p>
            <p className="text-muted-foreground text-sm mb-5">
              Add a hypothesis or belief. Phase 2 may also create template hypotheses from your answers.
            </p>
            <Button onClick={() => setShowAdd(true)} size="sm"
              className="bg-primary/15 border border-primary/25 text-primary hover:bg-primary/25">
              <Plus aria-hidden="true" className="h-3.5 w-3.5 mr-1" /> Add first assumption
            </Button>
          </div>
        )}

        {/* Grouped list — strongest tier first */}
        {!loading && !error && totalCount > 0 && TIER_RANK_ORDER.map(tier => {
          const items = grouped[tier.key] || []
          if (!items.length) return null
          const isOpen = expandedGroups[tier.key] !== false // default open
          return (
            <section key={tier.key}>
              <button
                type="button"
                onClick={() => setExpandedGroups(prev => ({ ...prev, [tier.key]: !isOpen }))}
                aria-expanded={isOpen}
                aria-controls={`assumption-group-${tier.key}`}
                className="w-full flex items-center justify-between mb-2 group"
              >
                <div className="flex items-center gap-2">
                  <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${tier.bg} ${tier.color}`}>
                    {tier.label}
                  </span>
                  <span className="text-xs text-muted-foreground">{items.length}</span>
                </div>
                {isOpen
                  ? <ChevronDown aria-hidden="true" className="h-3.5 w-3.5 text-muted-foreground group-hover:text-muted-foreground" />
                  : <ChevronRight aria-hidden="true" className="h-3.5 w-3.5 text-muted-foreground group-hover:text-muted-foreground" />}
              </button>
              {isOpen && (
                <div id={`assumption-group-${tier.key}`} className="space-y-2">
                  {items.map(a => (
                    <AssumptionCard
                      key={a.id}
                      assumption={a}
                      onStatusChange={handleStatusChange}
                      onDelete={handleDelete}
                    />
                  ))}
                </div>
              )}
            </section>
          )
        })}

        {!loading && pageInfo.pages > 1 && (
          <div className="flex items-center justify-between text-xs text-muted-foreground">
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

        <ValidationSurveyPanel assumptions={assumptions} />

        {/* Link to evidence ledger */}
        {totalCount > 0 && (
          <div className="bg-card border border-border rounded-xl px-5 py-3 flex items-center justify-between">
            <p className="text-xs text-muted-foreground">
              Add evidence from real-world testing to upgrade assumption tiers
            </p>
            <Link to="/evidence-ledger" className="text-xs text-primary hover:text-primary flex items-center gap-1">
              Evidence Ledger <ArrowRight aria-hidden="true" className="h-3 w-3" />
            </Link>
          </div>
        )}
      </div>
    </div>
  )
}
