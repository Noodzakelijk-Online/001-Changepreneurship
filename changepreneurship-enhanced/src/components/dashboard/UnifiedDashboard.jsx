import React, { useCallback, useState, useEffect, useRef } from 'react'
import { Link } from 'react-router'
import { useAuth } from '../../contexts/AuthContext'
import { useVentureState } from '../../contexts/VentureStateContext' // Sprint P1
import { useI18n } from '../../contexts/I18nContext'
import useDashboardData from '../../hooks/useDashboardData'
import { getEvidenceReviewSummary } from './evidenceReviewSummary.js'
import { getDashboardProgressSummary } from './dashboardProgress.js'
import { dashboardNextActionLabel, dashboardWarningLabel } from './dashboardPresentation.js'
import { JourneyRoadmap } from '../assessment/JourneyRoadmap.jsx'
import { resolveActionPath } from '../../lib/assessmentPhases'
import { macroDimensionLabel } from '../../lib/macroDimensionLabels.js'
import { displayText } from '../../lib/experienceNavigation.js'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card'
import { Progress } from '../ui/progress'
import { Badge } from '../ui/badge'
import { Button } from '../ui/button'
import PlatformIntelligencePanel from './PlatformIntelligencePanel'
import PostJourneyPanel from './PostJourneyPanel'
import StaleDataBanner from './StaleDataBanner'
import PendingActionsWidget from './PendingActionsWidget'
import TodayTasksCard from './TodayTasksCard'
import { buildTodayTasks } from './todayTaskList'
import ContradictionBanner from './ContradictionBanner'
import ChangeImpactBanner from './ChangeImpactBanner' // TASK-04
import SessionChangesCard from './SessionChangesCard'
import ProgressMetricsWidget from './ProgressMetricsWidget.jsx' // TASK-12
import DashboardTelemetryStrip, { PhasePipelineStrip } from './DashboardTelemetryStrip.jsx'
import apiService from '../../services/api'
import { prefetchRoute } from '../../lib/routePrefetch.js'
import { 
  User, 
  Compass, Info, CheckSquare2, ClipboardList,
  TrendingUp, 
  Calendar, 
  Target, 
  Award, 
  BarChart3, 
  Clock, 
  CheckCircle,
  AlertCircle,
  Star,
  Download,
  RefreshCw,
  Brain,
  Lightbulb,
  ArrowRight,
  ChevronDown,
  ChevronUp,
  DollarSign,
  Edit3,
  Save,
  X,
  Zap,
  ShieldAlert,
  Lock,
  AlertTriangle,
  Layers,
  CheckCheck,
  FileText,
  BookOpen,
  Trophy,
  ListChecks,
} from 'lucide-react'

// ── Runway Widget ──────────────────────────────────────────────────────────────
function RunwayWidget() {
  const [runway, setRunway] = useState(() => {
    const cached = apiService.peekCache?.('/v1/user/runway')
    return cached?.success ? cached.data : null
  })
  const [loading, setLoading] = useState(() => !apiService.peekCache?.('/v1/user/runway')?.success)
  const [editing, setEditing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [runwayError, setRunwayError] = useState(null)
  const saveInFlight = useRef(false)
  const [form, setForm] = useState({ current_savings: '', monthly_expenses: '', has_income: false })

  useEffect(() => {
    apiService.request('/v1/user/runway').then(res => {
      if (res.success) setRunway(res.data)
    }).catch(() => setRunway(null)).finally(() => setLoading(false))
  }, [])

  const handleSave = async event => {
    event.preventDefault()
    if (saveInFlight.current) return
    const savings = Number(form.current_savings)
    const expenses = Number(form.monthly_expenses)
    if (form.current_savings === '' || !Number.isFinite(savings) || savings < 0 || !Number.isFinite(expenses) || expenses <= 0) {
      setRunwayError('Enter savings of zero or more and monthly expenses greater than zero.')
      return
    }
    saveInFlight.current = true
    setSaving(true)
    setRunwayError(null)
    try {
      const res = await apiService.request('/v1/user/runway', {
        method: 'PATCH',
        body: JSON.stringify({
          current_savings: savings,
          monthly_expenses: expenses,
          has_income: form.has_income,
        }),
      })
      if (res.success) {
        setRunway(prev => ({ ...prev, runway_months: res.data.runway_months, stale: false, financial_readiness_score: res.data.financial_readiness_score, financial_readiness_level: res.data.financial_readiness_level }))
        setEditing(false)
      } else setRunwayError(res.error || 'Your update could not be saved. Your entries are still here.')
    } catch {
      setRunwayError('Your update could not be saved. Check your connection and try again.')
    } finally { saveInFlight.current = false; setSaving(false) }
  }

  if (loading) return null

  const months = runway?.runway_months
  const stale = runway?.stale
  const color = months == null ? 'border-border' : months < 3 ? 'border-red-500/60' : months < 6 ? 'border-amber-500/60' : 'border-green-500/60'
  const textColor = months == null ? 'text-muted-foreground' : months < 3 ? 'text-red-700' : months < 6 ? 'text-amber-800' : 'text-green-700'

  return (
    <Card className={`bg-card   ${color} hover:opacity-90 transition-all`}>
      <CardContent className="pt-4 pb-4">
        <div className="flex items-center justify-between mb-1">
          <div className="flex items-center gap-2">
            <DollarSign className="h-4 w-4 text-primary" />
            <p className="text-sm text-muted-foreground">Financial Runway</p>
            {stale && <span className="text-xs px-1.5 py-0.5 bg-amber-500/20 text-amber-800 rounded-full">Stale</span>}
          </div>
          <button type="button" disabled={saving} aria-label={editing ? 'Cancel runway edit' : 'Edit runway'} onClick={() => setEditing(e => !e)} className="cp-icon-button">
            {editing ? <X className="h-4 w-4" /> : <Edit3 className="h-4 w-4" />}
          </button>
        </div>

        {!editing ? (
          <div>
            <p className={`text-3xl font-bold ${textColor}`}>
              {months != null ? `${months}m` : '—'}
            </p>
            <p className="text-xs text-muted-foreground mt-1">
              {months == null ? 'Update to track' : months < 3 ? 'Critical — address immediately' : months < 6 ? 'Low — conserve runway' : 'Healthy runway'}
            </p>
          </div>
        ) : (
          <form onSubmit={handleSave} className="space-y-2 mt-2">
            <label htmlFor="runway-savings" className="block text-sm">Savings (€)</label>
            <input
              id="runway-savings" min="0" step="any" required disabled={saving}
              type="number"
              placeholder="Savings (€)"
              value={form.current_savings}
              onChange={e => setForm(f => ({ ...f, current_savings: e.target.value }))}
              className="w-full bg-card border border-border rounded px-2 py-1 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:border-primary"
            />
            <label htmlFor="runway-expenses" className="block text-sm">Monthly expenses (€)</label>
            <input
              id="runway-expenses" min="0.01" step="any" required disabled={saving}
              type="number"
              placeholder="Monthly expenses (€)"
              value={form.monthly_expenses}
              onChange={e => setForm(f => ({ ...f, monthly_expenses: e.target.value }))}
              className="w-full bg-card border border-border rounded px-2 py-1 text-sm text-foreground placeholder-muted-foreground focus:outline-none focus:border-primary"
            />
            <label className="flex items-center gap-2 text-xs text-muted-foreground cursor-pointer">
              <input type="checkbox" disabled={saving} checked={form.has_income} onChange={e => setForm(f => ({ ...f, has_income: e.target.checked }))} className="accent-primary" />
              Has stable income
            </label>
            <button
              type="submit"
              disabled={saving || form.current_savings === '' || !form.monthly_expenses}
              className="w-full flex items-center justify-center gap-1.5 py-1.5 bg-primary hover:bg-primary disabled:opacity-50 text-foreground text-xs font-medium rounded transition-colors"
            >
              <Save className="h-3 w-3" />
              {saving ? 'Saving…' : 'Update Runway'}
            </button>
            {runwayError && <p role="alert" className="text-sm text-red-700">{runwayError}</p>}
          </form>
        )}
      </CardContent>
    </Card>
  )
}

// ── P9: Post-Journey Hero (shown when all 7 phases validated) ────────────────
const READINESS_STYLE = {
  READY:          { cls: 'border-emerald-500/25 bg-emerald-500/5 text-emerald-700',  dot: '●' },
  EXTERNAL_READY: { cls: 'border-emerald-500/25 bg-emerald-500/5 text-emerald-700',  dot: '●' },
  WATCH:          { cls: 'border-amber-500/25   bg-amber-500/5   text-amber-800',    dot: '◐' },
  NEEDS_REVIEW:   { cls: 'border-amber-500/25   bg-amber-500/5   text-amber-800',    dot: '◐' },
  INTERNAL_ONLY:  { cls: 'border-border/25   bg-muted/5   text-muted-foreground',    dot: '○' },
  BLOCKED:        { cls: 'border-red-500/25     bg-red-500/5     text-red-700',      dot: '✕' },
}
const READINESS_LABEL = {
  READY:          'Ready',
  EXTERNAL_READY: 'Export ready',
  WATCH:          'Watch',
  NEEDS_REVIEW:   'Needs review',
  INTERNAL_ONLY:  'Internal only',
  BLOCKED:        'Blocked',
}

function ReadinessBadge({ label, value }) {
  if (!value) return null
  const s = READINESS_STYLE[value] || READINESS_STYLE.WATCH
  return (
    <span className={`inline-flex items-center gap-1 text-xs px-1.5 py-0.5 rounded-full border ${s.cls}`}>
      <span>{s.dot}</span>
      <span className="text-muted-foreground">{label}:</span>
      <span className="font-semibold">{READINESS_LABEL[value] || value}</span>
    </span>
  )
}

function PostJourneyHeroPanel({ action }) {
  const riskBasis = action.risk_basis || []
  const evidenceBasis = action.evidence_basis || []
  const readiness = action.readiness || {}
  return (
    <div className="rounded-xl border border-primary/30 bg-primary/5 p-5 mb-2">
      <div className="flex items-center gap-2 mb-3">
        <Trophy className="h-4 w-4 text-primary" />
        <span className="text-xs font-bold uppercase tracking-wide text-primary">
          {action.graduation_label || 'Graduated'}
        </span>
        {action.mode_label && (
          <span className="ml-auto text-xs px-2 py-0.5 rounded-full bg-primary/20 text-primary border border-primary/25 font-bold">
            {action.mode_label}
          </span>
        )}
      </div>
      <div className="mb-2">
        <p className="text-xs uppercase tracking-wider text-primary mb-0.5">Do this now</p>
        <p className="text-sm font-semibold text-foreground leading-snug">{action.title}</p>
      </div>
      {(action.why_now || action.mode_reason) && (
        <p className="text-xs text-muted-foreground mb-3 leading-relaxed">
          {action.why_now || action.mode_reason}
        </p>
      )}
      {Object.keys(readiness).length > 0 && (
        <div className="mb-3 flex flex-wrap gap-1.5">
          <ReadinessBadge label="Ops" value={readiness.operations} />
          <ReadinessBadge label="Growth" value={readiness.growth} />
          <ReadinessBadge label="Funding" value={readiness.funding} />
          <ReadinessBadge label="Export" value={readiness.export} />
        </div>
      )}
      {(riskBasis.length > 0 || evidenceBasis.length > 0) && (
        <div className="mb-3 flex flex-wrap gap-1.5">
          {riskBasis.slice(0, 2).map((r, i) => (
            <span key={`r${i}`} className="text-xs px-1.5 py-0.5 rounded-full border border-amber-500/20 bg-amber-500/5 text-amber-800">
              ⚠ {String(r).slice(0, 55)}
            </span>
          ))}
          {evidenceBasis.slice(0, 1).map((e, i) => (
            <span key={`e${i}`} className="text-xs px-1.5 py-0.5 rounded-full border border-emerald-500/20 bg-emerald-500/5 text-emerald-700">
              ✓ {String(e).slice(0, 55)}
            </span>
          ))}
        </div>
      )}
      <div className="flex items-center gap-2 flex-wrap">
        <Link
          to="/post-journey"
          onMouseEnter={() => prefetchRoute('/post-journey')}
          onFocus={() => prefetchRoute('/post-journey')}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-medium bg-primary/20 border border-primary/30 text-primary hover:bg-primary/30 transition-colors"
        >
          Open Post-Journey Cockpit <ArrowRight className="h-3.5 w-3.5" />
        </Link>
        <Link
          to="/action-center"
          onMouseEnter={() => prefetchRoute('/action-center')}
          onFocus={() => prefetchRoute('/action-center')}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium bg-muted border border-border text-muted-foreground hover:bg-muted transition-colors"
        >
          Action Center
        </Link>
      </div>
    </div>
  )
}

// ── Sprint P1: Cockpit Hero (next required action) ───────────────────────────
function CockpitHeroPanel({ nextAction, ventureMode, blockers }) {
  const { locale } = useI18n()
  if (!nextAction && !blockers?.length) return null

  // P9: POST_JOURNEY users get a richer hero with operating mode context
  if (
    nextAction?.source === 'POST_JOURNEY_DECISION_ENGINE' ||
    nextAction?.journey_stage === 'POST_JOURNEY'
  ) {
    return <PostJourneyHeroPanel action={nextAction} />
  }

  const hasHardBlock = blockers?.some(b => b.type === 'HARD_BLOCK')
  const actionPath = resolveActionPath(nextAction, null)
  return (
    <div className={`rounded-xl border p-5 mb-2 ${
      hasHardBlock
        ? 'border-red-500/30 bg-red-500/5'
        : 'border-emerald-500/25 bg-emerald-500/5'
    }`}>
      <div className="flex items-center gap-2 mb-3">
        <Zap className={`h-4 w-4 ${hasHardBlock ? 'text-red-700' : 'text-emerald-700'}`} />
        <span className={`text-xs font-bold uppercase tracking-wide ${
          hasHardBlock ? 'text-red-700' : 'text-emerald-700'
        }`}>
          {hasHardBlock ? 'Blocked — Action Required' : 'Your Next Move'}
        </span>
        {ventureMode && (
          <span className="ml-auto text-xs px-2 py-0.5 rounded-full bg-muted text-muted-foreground border border-border uppercase font-bold">
            {ventureMode}
          </span>
        )}
      </div>
      {nextAction ? (
        <>
          <p className="text-sm font-semibold text-foreground mb-1">{dashboardNextActionLabel(nextAction, locale)}</p>
          {nextAction.type && (
            <p className="text-xs text-muted-foreground mb-3">
              <span className="text-foreground">Type: </span>{nextAction.type.replace(/_/g, ' ')}
            </p>
          )}
          {actionPath && (
            <Link
              to={actionPath}
              className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-medium transition-colors ${
                hasHardBlock
                  ? 'bg-red-500/20 border border-red-500/30 text-red-700 hover:bg-red-500/30'
                  : 'bg-emerald-500/20 border border-emerald-500/30 text-emerald-700 hover:bg-emerald-500/30'
              }`}
            >
              Start <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </>
      ) : hasHardBlock ? (
        <p className="text-sm text-red-700">{blockers[0]?.message}</p>
      ) : null}
    </div>
  )
}

// ── Cockpit Blockers Panel (max 3, show more toggle) ─────────────────────────
function BlockersCockpitPanel({ blockers }) {
  const [showAll, setShowAll] = useState(false)
  if (!blockers?.length) return null
  const visible = showAll ? blockers : blockers.slice(0, 3)
  return (
    <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4" data-testid="cockpit-blockers">
      <div className="flex items-center gap-2 mb-3">
        <ShieldAlert className="h-4 w-4 text-red-700" />
        <span className="text-xs font-bold text-red-700 uppercase tracking-wide">Active Blockers</span>
        <span className="ml-auto text-xs font-bold text-red-700 bg-red-500/10 border border-red-500/20 px-1.5 py-0.5 rounded-full">
          {blockers.length}
        </span>
      </div>
      <div className="space-y-2">
        {visible.map((b, i) => (
          <div key={i} className={`flex items-start gap-2.5 px-3 py-2 rounded-lg border text-xs ${
            b.type === 'HARD_BLOCK' ? 'bg-red-500/10 border-red-500/20' : 'bg-amber-500/5 border-amber-500/15'
          }`}>
            <AlertTriangle className={`h-3.5 w-3.5 mt-0.5 shrink-0 ${b.type === 'HARD_BLOCK' ? 'text-red-700' : 'text-amber-800'}`} />
            <p className="text-foreground leading-relaxed">{b.message}</p>
          </div>
        ))}
      </div>
      {blockers.length > 3 && (
        <button
          onClick={() => setShowAll(v => !v)}
          className="mt-2 text-xs text-red-700 hover:text-red-700 flex items-center gap-1 transition-colors"
        >
          {showAll ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          {showAll ? 'Show less' : `Show ${blockers.length - 3} more blockers`}
        </button>
      )}
    </div>
  )
}

// ── Sprint P1: Blockers Panel ─────────────────────────────────────────────────
function BlockersPanel({ blockers }) {
  if (!blockers?.length) return null
  return (
    <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 mb-2">
      <div className="flex items-center gap-2 mb-3">
        <ShieldAlert className="h-4 w-4 text-red-700" />
        <span className="text-xs font-bold text-red-700 uppercase tracking-wide">Active Blockers</span>
        <span className="ml-auto text-xs font-bold text-red-700 bg-red-500/10 border border-red-500/20 px-1.5 py-0.5 rounded-full">
          {blockers.length}
        </span>
      </div>
      <div className="space-y-2">
        {blockers.map((b, i) => (
          <div key={i} className={`flex items-start gap-3 p-3 rounded-lg border ${
            b.type === 'HARD_BLOCK'
              ? 'bg-red-500/10 border-red-500/20'
              : 'bg-amber-500/5 border-amber-500/15'
          }`}>
            <AlertTriangle className={`h-3.5 w-3.5 mt-0.5 shrink-0 ${
              b.type === 'HARD_BLOCK' ? 'text-red-700' : 'text-amber-800'
            }`} />
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-0.5">
                <span className={`text-xs font-bold px-1.5 py-0.5 rounded-full ${
                  b.type === 'HARD_BLOCK'
                    ? 'bg-red-500/20 text-red-700'
                    : 'bg-amber-500/20 text-amber-800'
                }`}>{b.type?.replace('_', ' ')}</span>
                {macroDimensionLabel(b.dimension) && (
                  <span className="text-[10px] text-slate-500">{macroDimensionLabel(b.dimension)}</span>
                )}
              </div>
              <p className="text-xs text-foreground leading-relaxed">{b.message}</p>
              {b.unlock_condition && (
                <p className="text-xs text-muted-foreground mt-1">
                  <span className="text-muted-foreground">Unlock: </span>{b.unlock_condition}
                </p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Sprint P1: Deliverable Health Row ────────────────────────────────────────
const DELIVERABLE_PHASES = [
  { key: 'phase_1', label: 'Ph1', name: 'Readiness Profile' },
  { key: 'phase_2', label: 'Ph2', name: 'Venture Record' },
  { key: 'phase_3', label: 'Ph3', name: 'Market Report' },
  { key: 'phase_4', label: 'Ph4', name: 'Pillars Blueprint' },
  { key: 'phase_5', label: 'Ph5', name: 'Concept Test' },
  { key: 'phase_6', label: 'Ph6', name: 'Venture Env.' },
  { key: 'phase_7', label: 'Ph7', name: 'Prototype Report' },
]
const STATUS_STYLE = {
  SPECULATIVE: { bg: 'bg-muted',            border: 'border-border',           text: 'text-muted-foreground' },
  DRAFT:       { bg: 'bg-amber-500/10',     border: 'border-amber-500/25',     text: 'text-amber-800' },
  CURRENT:     { bg: 'bg-sky-500/10',       border: 'border-sky-500/25',       text: 'text-sky-700' },
  NEEDS_REVIEW:{ bg: 'bg-yellow-500/10',    border: 'border-yellow-500/25',    text: 'text-amber-800' },
  OUTDATED:    { bg: 'bg-orange-500/10',    border: 'border-orange-500/25',    text: 'text-orange-700' },
  APPROVED:    { bg: 'bg-emerald-500/15',   border: 'border-emerald-500/30',   text: 'text-emerald-700' },
  EXTERNAL_READY:{ bg: 'bg-emerald-500/15', border: 'border-emerald-500/30',   text: 'text-emerald-700' },
  BLOCKED:     { bg: 'bg-red-500/10',       border: 'border-red-500/25',       text: 'text-red-700' },
  SUPERSEDED:  { bg: 'bg-primary/10',       border: 'border-primary/25',       text: 'text-primary' },
  ARCHIVED:    { bg: 'bg-muted/50',         border: 'border-border/60',        text: 'text-muted-foreground' },
}
const STATUS_LABEL = {
  SPECULATIVE: 'Speculative',
  DRAFT: 'Draft',
  CURRENT: 'Current',
  NEEDS_REVIEW: 'Needs review',
  OUTDATED: 'Outdated',
  APPROVED: 'Approved',
  EXTERNAL_READY: 'External-ready',
  BLOCKED: 'Blocked',
  SUPERSEDED: 'Superseded',
  ARCHIVED: 'Archived',
}
// ── TASK-03: Assumption stats mini-widget ─────────────────────────────────────
// TASK-14: Safety warnings card — always-visible HIGH-severity do-not-do-yet items
function SafetyWarningsCard({ warnings }) {
  const { locale } = useI18n()
  const text = (nl, en) => displayText(locale, nl, en)
  const high = (warnings || []).filter(w => w.severity === 'HIGH' || (w.code || '').startsWith('DO_NOT_') || w.code === 'GET_PROFESSIONAL_ADVICE_FIRST')
  if (!high.length) return null
  return (
    <section className="cp-safety-guidance" data-testid="safety-warnings-card" aria-labelledby="safety-guidance-title">
      <h2 id="safety-guidance-title"><ShieldAlert size={18} aria-hidden="true" />{text('Nog niet doen — bouw eerst je basis', 'Not yet — build your foundation first')}</h2>
      <p>{text('Deze stappen vragen eerst meer onderbouwing. Open een onderwerp voor de reden en wat er nodig is.', 'These activities need more support first. Open a topic to see why and what is needed.')}</p>
      <div className="cp-safety-topics">{high.map((w, i) => (
        <div key={w.code || i}>
          <details>
            <summary>{dashboardWarningLabel(w, locale)}</summary>
            <p>{w.reason}</p>
            {w.cleared_by && <p className="text-muted-foreground">{w.cleared_by}</p>}
          </details>
          {w.referral_url && (
            <Link to={w.referral_url} className="cp-text-action">
              {text('Vraag professionele hulp', 'Get professional help')} →
            </Link>
          )}
        </div>
      ))}</div>
    </section>
  )
}

function AssumptionStatsWidget() {
  const [stats, setStats] = useState(null)
  useEffect(() => {
    apiService.request('/v1/vos/assumptions').then(res => {
      const data = res.success ? res.data : null
      if (data?.count > 0) {
        setStats({
          total: data.count,
          tested: data.tested_count ?? 0,
          aiCount: data.ai_count ?? 0,
        })
      }
    }).catch(() => {})
  }, [])
  if (!stats || stats.total === 0) return null
  const pct = Math.round((stats.tested / stats.total) * 100)
  return (
    <Link to="/assumptions" className="block rounded-xl border border-primary/15 bg-primary/5 hover:bg-primary/10 transition-colors px-4 py-3 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-primary focus-visible:ring-offset-2 focus-visible:ring-offset-black">
      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-wrap items-center gap-2">
          <ListChecks className="h-4 w-4 text-primary" />
          <span className="text-xs font-semibold text-primary">Assumption Tracker</span>
          {stats.aiCount > 0 && (
            <span className="text-xs text-primary bg-primary/10 border border-primary/20 px-1.5 py-0.5 rounded-full">
              {stats.aiCount} AI-generated
            </span>
          )}
        </div>
        <div className="flex w-full items-center justify-between gap-3 sm:w-auto sm:justify-start">
          <span className="text-xs text-muted-foreground">{stats.tested}/{stats.total} tested</span>
          <div className="w-16 bg-card rounded-full h-1.5">
            <div
              className={`h-1.5 rounded-full ${pct >= 70 ? 'bg-success' : pct >= 40 ? 'bg-yellow-500' : 'bg-destructive'}`}
              style={{ width: `${pct}%` }}
            />
          </div>
          <ArrowRight className="h-3 w-3 text-muted-foreground" />
        </div>
      </div>
    </Link>
  )
}

function DeliverableHealthRow({ deliverables }) {
  const hasAny = Object.keys(deliverables || {}).length > 0
  if (!hasAny) return null
  return (
    <div className="rounded-xl border border-border bg-muted p-4 mb-2">
      <div className="flex items-center gap-2 mb-3">
        <Layers className="h-4 w-4 text-primary" />
        <span className="text-xs font-bold text-foreground uppercase tracking-wide">Deliverable Health</span>
        <Link to="/venture-profile" className="ml-auto text-xs text-primary hover:text-primary flex items-center gap-0.5">
          View all <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
      <div className="grid grid-cols-7 gap-1.5">
        {DELIVERABLE_PHASES.map(({ key, label, name }) => {
          const d = deliverables?.[key]
          const status = d?.effective_status || d?.status || 'SPECULATIVE'
          const style = STATUS_STYLE[status] || STATUS_STYLE.NEEDS_REVIEW
          return (
            <div key={key} title={`${name}: ${STATUS_LABEL[status] || STATUS_LABEL.NEEDS_REVIEW}`}
              className={`flex flex-col items-center p-2 rounded-lg border text-center ${style.bg} ${style.border}`}>
              {status === 'APPROVED' || status === 'EXTERNAL_READY'
                ? <CheckCheck className={`h-3 w-3 mb-1 ${style.text}`} />
                : status === 'OUTDATED' || status === 'BLOCKED'
                ? <AlertTriangle className={`h-3 w-3 mb-1 ${style.text}`} />
                : <FileText className={`h-3 w-3 mb-1 ${style.text}`} />}
              <span className={`text-[9px] font-bold ${style.text}`}>{label}</span>
              <span className={`text-[8px] mt-0.5 ${style.text} opacity-70`}>{STATUS_LABEL[status] || STATUS_LABEL.NEEDS_REVIEW}</span>
            </div>
          )
        })}
      </div>
    </div>
  )
}

// ── Area 2: Stale Evidence Panel ────────────────────────────────────────────
function StaleEvidencePanel({ staleEvidence }) {
  if (!staleEvidence?.length) return null
  return (
    <div className="rounded-xl border border-yellow-500/20 bg-yellow-500/5 p-4 mb-2">
      <div className="flex items-center gap-2 mb-3">
        <Clock className="h-4 w-4 text-amber-800" />
        <span className="text-xs font-bold text-amber-800 uppercase tracking-wide">Stale Evidence</span>
        <Link to="/evidence-ledger" className="ml-auto text-xs text-amber-800 hover:text-amber-800 flex items-center gap-0.5">
          Review <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
      <div className="space-y-1.5">
        {staleEvidence.slice(0, 3).map((item, i) => (
          <div key={i} className="flex items-start gap-2 text-xs">
            <AlertCircle className="h-3.5 w-3.5 text-amber-800 mt-0.5 shrink-0" />
            <span className="text-muted-foreground line-clamp-1">{item.description || item.evidence_type?.replace(/_/g, ' ')}</span>
          </div>
        ))}
      </div>
      {staleEvidence.length > 3 && (
        <p className="text-xs text-muted-foreground mt-2">+{staleEvidence.length - 3} more stale items</p>
      )}
    </div>
  )
}

// ── Sprint P1: Evidence Freshness & Weak Evidence Panel ──────────────────────
function EvidenceFreshnessPanel({ missingEvidence }) {
  if (!missingEvidence?.length) return null
  const critical = missingEvidence.filter(e => e.required === 'DIRECT' || e.required === 'BEHAVIORAL')
  if (!critical.length) return null
  return (
    <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4 mb-2">
      <div className="flex items-center gap-2 mb-3">
        <BookOpen className="h-4 w-4 text-amber-800" />
        <span className="text-xs font-bold text-amber-800 uppercase tracking-wide">Weak Evidence Detected</span>
        <Link to="/evidence-ledger" className="ml-auto text-xs text-amber-800 hover:text-amber-800 flex items-center gap-0.5">
          Ledger <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
      <div className="space-y-2">
        {critical.slice(0, 3).map((item, i) => (
          <div key={i} className="flex items-start gap-2 text-xs">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-800 mt-0.5 shrink-0" />
            <div>
              <span className="text-foreground">{item.message}</span>
              {item.current_best && (
                <span className="text-muted-foreground ml-1">(current: {item.current_best.replace(/_/g, ' ')})</span>
              )}
            </div>
          </div>
        ))}
      </div>
      {critical.length > 3 && (
        <p className="text-xs text-muted-foreground mt-2">+{critical.length - 3} more gaps</p>
      )}
    </div>
  )
}

function First15MinuteWedgeBanner({ onboardingState, onTogglePreview, togglingPreview }) {
  const { t, locale } = useI18n()
  if (!onboardingState?.completed) return null
  const steps = onboardingState.wedge_steps || {}
  const stage = onboardingState.wedge_stage || 'checkup_completed'
  if (stage === 'unlocked_tiers' && !onboardingState.founder_preview_override) return null

  const unlockedCount = onboardingState.unlocked_component_count ?? 5
  const totalCount = onboardingState.total_component_count ?? 44
  const tier = onboardingState.sector_triage?.resolved_tier
  const sectorLabel = onboardingState.sector_triage?.sector_label
  const track = onboardingState.entity_track === 'STICHTING' ? 'Stichting' : 'Commercial'
  const draftState = onboardingState.recommended_outreach_draft
    ? { wedgeDraft: onboardingState.recommended_outreach_draft }
    : undefined

  return (
    <section
      className="rounded-xl border border-primary/25 bg-primary/5 p-4 mb-3"
      data-testid="first-15-minute-wedge-banner"
      aria-labelledby="wedge-banner-title"
    >
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
        <div className="flex items-center gap-2 flex-wrap">
          <Zap className="h-4 w-4 text-primary" aria-hidden="true" />
          <span className="text-xs font-bold uppercase tracking-wide text-primary">
            {t('dashboard.wedge.badge')}
          </span>
          <span className="text-xs px-2 py-0.5 rounded-full border border-border bg-background text-foreground">
            {track}
          </span>
          {tier && sectorLabel && (
            <span className="text-xs px-2 py-0.5 rounded-full border border-border bg-background text-muted-foreground">
              Tier {tier} · {sectorLabel}
            </span>
          )}
        </div>
        {onTogglePreview && (
          <button
            type="button"
            disabled={togglingPreview}
            onClick={onTogglePreview}
            className="text-xs font-medium text-primary hover:underline disabled:opacity-50"
          >
            {onboardingState.founder_preview_override
              ? t('dashboard.wedge.previewDisable')
              : t('dashboard.wedge.previewEnable')}
          </button>
        )}
      </div>

      <h2 id="wedge-banner-title" className="text-sm font-semibold text-foreground">
        {t('dashboard.wedge.title')}
      </h2>
      <p className="text-xs text-muted-foreground mt-0.5 mb-3">
        {t('dashboard.wedge.subtitle', { unlocked: unlockedCount, total: totalCount })}
      </p>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-2.5">
        <div className="rounded-lg border border-emerald-500/25 bg-background p-3 flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-foreground">{t('dashboard.wedge.step1')}</p>
            <p className="text-[11px] text-emerald-700 mt-0.5">{t('dashboard.wedge.done')}</p>
          </div>
          <CheckCircle className="h-4 w-4 text-emerald-700 shrink-0" aria-hidden="true" />
        </div>

        <div className="rounded-lg border border-border bg-background p-3 flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-foreground">{t('dashboard.wedge.step2')}</p>
            <p className={`text-[11px] mt-0.5 ${steps.first_outreach_approved_and_sent ? 'text-emerald-700' : 'text-amber-800'}`}>
              {steps.first_outreach_approved_and_sent
                ? t('dashboard.wedge.done')
                : steps.first_outreach_prepared
                  ? t('dashboard.wedge.prepared')
                  : t('dashboard.wedge.next')}
            </p>
          </div>
          <Link
            to="/action-center?wedge=1"
            state={draftState}
            className="shrink-0 inline-flex items-center gap-1 rounded-lg border border-primary/30 bg-primary/10 px-2.5 py-1 text-xs font-medium text-primary hover:bg-primary/20"
          >
            {steps.first_outreach_prepared ? t('dashboard.wedge.reviewEmailCta') : t('dashboard.wedge.prepareEmailCta')}
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </Link>
        </div>

        <div className="rounded-lg border border-border bg-background p-3 flex items-center justify-between gap-2">
          <div className="min-w-0">
            <p className="text-xs font-semibold text-foreground">{t('dashboard.wedge.step3')}</p>
            <p className={`text-[11px] mt-0.5 ${steps.first_evidence_logged ? 'text-emerald-700' : 'text-muted-foreground'}`}>
              {steps.first_evidence_logged ? t('dashboard.wedge.done') : t('dashboard.wedge.locked')}
            </p>
          </div>
          <Link
            to="/evidence-ledger"
            className="shrink-0 inline-flex items-center gap-1 rounded-lg border border-border bg-muted px-2.5 py-1 text-xs font-medium text-foreground hover:bg-muted/80"
          >
            {t('dashboard.wedge.logEvidenceCta')}
            <ArrowRight className="h-3 w-3" aria-hidden="true" />
          </Link>
        </div>
      </div>

      {onboardingState.persona_triage && (
        <p className="text-[11px] text-muted-foreground mt-2.5">
          {locale === 'nl'
            ? onboardingState.persona_triage.pacing_rationale_nl
            : onboardingState.persona_triage.pacing_rationale_en}
        </p>
      )}
    </section>
  )
}

function dashboardFailureReason(failure) {
  if (failure.kind === 'network') return 'network unavailable'
  if (failure.kind === 'invalid_response') return 'invalid response'
  if (failure.status === 401) return 'session expired'
  if (failure.status === 403) return 'access denied'
  if (failure.status === 429) return 'temporarily rate limited'
  if (failure.status >= 500) return 'service unavailable'
  return 'request failed'
}

function DashboardDataFailureNotice({ error, failedSources, fullFailure = false, loading, onRetry }) {
  return (
    <div
      id="dashboard-data-integrity-notice"
      role="alert"
      aria-live={fullFailure ? 'assertive' : 'polite'}
      data-testid={fullFailure ? 'dashboard-load-failure' : 'dashboard-partial-data'}
      className={`rounded-xl border p-5 ${
        fullFailure
          ? 'border-red-500/35 bg-red-500/10'
          : 'border-amber-500/35 bg-amber-500/10'
      }`}
    >
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <AlertTriangle className={`h-5 w-5 shrink-0 ${fullFailure ? 'text-red-700' : 'text-amber-800'}`} />
            <h2 className={`font-semibold ${fullFailure ? 'text-red-700' : 'text-amber-800'}`}>
              {fullFailure ? 'Dashboard data is unavailable' : 'Some dashboard data is unavailable'}
            </h2>
          </div>
          <p className="mt-2 text-sm text-foreground">
            {fullFailure
              ? 'No empty results are shown because the dashboard could not verify its data. Export remains disabled.'
              : 'Available sections remain visible, but failed sources are not treated as empty. Export remains disabled until every source loads successfully.'}
          </p>
          {error && <p className="mt-1 text-xs text-muted-foreground">{error}</p>}
          <ul className="mt-3 flex flex-wrap gap-2" aria-label="Unavailable dashboard sources">
            {failedSources.map((failure) => (
              <li
                key={failure.key}
                className={`rounded-full border px-2.5 py-1 text-xs ${
                  fullFailure
                    ? 'border-red-500/30 bg-red-50 text-red-700'
                    : 'border-amber-500/30 bg-amber-50 text-amber-800'
                }`}
              >
                {failure.label}: {dashboardFailureReason(failure)}
              </li>
            ))}
          </ul>
        </div>
        <Button
          type="button"
          variant="outline"
          onClick={onRetry}
          disabled={loading}
          className="shrink-0 border-border text-foreground hover:bg-card hover:text-foreground"
        >
          <RefreshCw className={`mr-2 h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          {loading ? 'Retrying…' : 'Try again'}
        </Button>
      </div>
    </div>
  )
}

const UnifiedDashboard = () => {
  const { t, locale } = useI18n()
  const text = (nl, en) => displayText(locale, nl, en)
  const { user } = useAuth()
  const {
    metrics,
    profile,
    responses,
    insights,
    loading,
    error,
    failedSources,
    hasFailedSources,
    canExport,
    refresh,
    hasData,
  } = useDashboardData()
  // Sprint P1: single source of truth from VentureStateContext
  const { ventureState, isLoading: ventureLoading, gatesLoading, phaseGates, blockers, nextAction, missingEvidence, staleEvidence, deliverables, ventureMode, phaseSummary, refresh: refreshVentureState } = useVentureState()
  const [pendingActions, setPendingActions] = useState(null)
  const [runwaySummary, setRunwaySummary] = useState(() => {
    const cached = apiService.peekCache?.('/v1/user/runway')
    return cached?.success ? cached.data : null
  })
  const [enablementSummary, setEnablementSummary] = useState(() => {
    const cached = apiService.peekCache?.('/v1/ventures/enablement-health')
    return cached?.success ? (cached.data?.enablement_health ?? cached.data ?? null) : null
  })
  const [onboardingState, setOnboardingState] = useState(() => {
    const cached = apiService.peekCache?.('/v1/onboarding/state')
    return cached?.success ? cached.data : null
  })
  const [togglingPreview, setTogglingPreview] = useState(false)

  useEffect(() => {
    let active = true
    Promise.all([
      apiService.request('/v1/user/runway').catch(() => null),
      apiService.request('/v1/ventures/enablement-health').catch(() => null),
      apiService.request('/v1/onboarding/state').catch(() => null),
    ]).then(([runwayRes, healthRes, onboardingRes]) => {
      if (!active) return
      if (runwayRes?.success) setRunwaySummary(runwayRes.data)
      if (healthRes?.success) setEnablementSummary(healthRes.data?.enablement_health ?? healthRes.data ?? null)
      if (onboardingRes?.success) setOnboardingState(onboardingRes.data)
    })
    return () => { active = false }
  }, [])

  const handleToggleWedgePreview = useCallback(async () => {
    if (!onboardingState || togglingPreview) return
    setTogglingPreview(true)
    try {
      const res = await apiService.request('/v1/onboarding/wedge-preview', {
        method: 'POST',
        body: JSON.stringify({
          founder_preview_override: !onboardingState.founder_preview_override,
        }),
      })
      if (res?.success && res.data) {
        setOnboardingState(prev => ({ ...(prev || {}), ...res.data }))
      }
    } catch {
      // Ignore transient toggle errors; server state stays authoritative.
    } finally {
      setTogglingPreview(false)
    }
  }, [onboardingState, togglingPreview])

  const handlePendingActionsChange = useCallback((actions) => {
    setPendingActions(Array.isArray(actions) ? actions : [])
  }, [])

  // Phase definitions
  const phases = [
    { id: 'self_discovery', name: 'Self Discovery', emoji: '🧭', category: 'Foundation' },
    { id: 'idea_discovery', name: 'Idea Discovery', emoji: '💡', category: 'Foundation' },
    { id: 'market_research', name: 'Market Research', emoji: '🔍', category: 'Foundation' },
    { id: 'business_pillars', name: 'Business Pillars', emoji: '🏛️', category: 'Foundation' },
    { id: 'product_concept_testing', name: 'Product Testing', emoji: '🧪', category: 'Implementation' },
    { id: 'business_development', name: 'Business Development', emoji: '📈', category: 'Implementation' },
    { id: 'business_prototype_testing', name: 'Prototype Testing', emoji: '🚀', category: 'Implementation' }
  ]

  const refreshDashboard = () => {
    refresh()
    refreshVentureState()
    apiService.request('/v1/ventures/enablement-health').then(res => {
      if (res?.success) setEnablementSummary(res.data?.enablement_health ?? res.data ?? null)
    }).catch(() => {})
  }

  const exportData = () => {
    if (!canExport) return
    const exportObj = { user: { id: user?.id, username: user?.username, email: user?.email }, metrics, profile, responses: responses?.responses || [], insights, exported_at: new Date().toISOString() }
    const url = URL.createObjectURL(new Blob([JSON.stringify(exportObj, null, 2)], { type: 'application/json' }))
    const a = document.createElement('a')
    a.href = url
    a.download = 'dashboard-export-' + (user?.username || 'user') + '-' + new Date().toISOString().split('T')[0] + '.json'
    document.body.appendChild(a); a.click(); a.remove(); URL.revokeObjectURL(url)
  }

  // Calculate metrics from available data
  // T4/T8: Overall progress from canonical phaseSummary (backend single source of truth).
  // DRAFT_COMPLETE is NOT counted as completed — only VALIDATED_COMPLETE.
  const gatesLoaded = Object.keys(phaseGates).length > 0 && !gatesLoading
  const progressSummary = getDashboardProgressSummary(phaseSummary, gatesLoaded)
  const overallProgress = progressSummary?.percent ?? 0
  
  const evidenceReview = getEvidenceReviewSummary(missingEvidence, staleEvidence)
  const ventureStateLoaded = gatesLoaded && Array.isArray(ventureState?.missing_evidence) && Array.isArray(ventureState?.stale_evidence)
  
  // T4: completedPhasesCount uses canonical validated_complete_count (not ambiguous completed_phases)
  const completedPhasesCount = progressSummary?.validated ?? '—'
  const hasHardBlock = blockers?.some(blocker => blocker.type === 'HARD_BLOCK') || false
  const actionTitle = dashboardNextActionLabel(nextAction, locale)
  const nextStage = { id: nextAction?.phase_id || nextAction?.phase || nextAction?.phase_slug }
  const nextPath = resolveActionPath(nextAction, null)

  if (hasData) return <div className="cp-page cp-dashboard">
    <header className="cp-page-heading">
      <div><h1>{text('Jouw venture, stap voor stap.', 'Your venture, step by step.')}</h1><p>{text('Houd het overzicht. Werk aan wat nu belangrijk is.', 'Keep the bigger picture. Focus on what matters now.')}</p>{ventureState?.venture_name && <span className="text-sm text-muted-foreground">{ventureState.venture_name}</span>}</div>
      <div className="cp-page-actions">
        <button type="button" className="cp-action cp-action-secondary" onClick={refreshDashboard} disabled={loading || ventureLoading}><RefreshCw size={16} className={loading ? 'animate-spin' : ''} />{text('Vernieuwen', 'Refresh')}</button>
        <button type="button" className="cp-action cp-action-secondary" onClick={exportData} disabled={!canExport} aria-describedby={hasFailedSources ? 'dashboard-data-integrity-notice' : undefined} title={!canExport ? text('Export is beschikbaar zodra alle gegevens zijn geladen.', 'Export is unavailable until all dashboard data loads successfully.') : undefined}><Download size={16} />Export</button>
      </div>
    </header>
    <DashboardTelemetryStrip
      progressSummary={progressSummary}
      evidenceReview={evidenceReview}
      ventureStateLoaded={ventureStateLoaded}
      blockers={blockers}
      runwayData={runwaySummary}
      enablementHealth={enablementSummary}
      locale={locale}
    />
    {hasFailedSources && <div className="mb-6"><DashboardDataFailureNotice error={error} failedSources={failedSources} fullFailure={!hasData} loading={loading} onRetry={refreshDashboard} /></div>}
    <div className="cp-dashboard-alerts">
      <First15MinuteWedgeBanner
        onboardingState={onboardingState}
        onTogglePreview={handleToggleWedgePreview}
        togglingPreview={togglingPreview}
      />
      <SafetyWarningsCard warnings={ventureState?.not_ready_for} />
      {blockers.length > 0 && <BlockersCockpitPanel blockers={blockers} />}
      <ContradictionBanner /><ChangeImpactBanner /><StaleDataBanner />
    </div>
    {hasData && <>
      <div className="cp-dashboard-next">
        <section className="cp-next-step" aria-labelledby="dashboard-next-title">
          <p className="cp-next-label">{hasHardBlock ? text('Dit vraagt eerst aandacht', 'This needs attention first') : text('Je volgende stap', 'Your next step')}</p>
          <h2 id="dashboard-next-title">{gatesLoaded ? actionTitle : text('We controleren je voortgang', 'We are checking your progress')}</h2>
          <p>{!gatesLoaded ? text('Zodra je gegevens bevestigd zijn, zie je hier je volgende stap.', 'Your next step appears once your venture state is verified.')
            : nextStage?.id === 'self_discovery' && !hasHardBlock ? text('Begin bij je ervaring, ambities en beschikbare ruimte.', 'Begin with your experience, ambitions and room to begin.')
            : text('Verbind wat je weet met wat je nog moet onderzoeken. Jij maakt de keuze.', 'Connect what you know with what still needs investigating. The decision stays yours.')}</p>
          {gatesLoaded && <Link className="cp-action cp-action-on-navy" to={nextPath || '/assessment'}>{nextPath && !nextPath.startsWith('/assessment') ? text('Ga naar de volgende stap', 'Go to the next step') : text('Verder met mijn route', 'Continue my journey')}<ArrowRight size={19} aria-hidden="true" /></Link>}
          {!gatesLoaded && !ventureLoading && <button className="cp-action cp-action-on-navy" onClick={refreshVentureState} type="button">{text('Opnieuw proberen', 'Try again')}<RefreshCw size={16} /></button>}
          <small>{text('Jij bepaalt het tempo.', 'You set the pace.')}</small>
        </section>
        <section className="cp-principles">
          <h2>{text('Een stevige basis', 'A strong foundation')}</h2>
          <p><Compass size={24} aria-hidden="true" />{text('Een heldere richting', 'A clear direction')}</p>
          <p><FileText size={24} aria-hidden="true" />{text('Keuzes met onderbouwing', 'Evidence behind your decisions')}</p>
          <p><BarChart3 size={24} aria-hidden="true" />{text('Een concrete volgende stap', 'A concrete next step')}</p>
        </section>
      </div>
      <div className="cp-dashboard-grid">
        <section className="cp-dashboard-progress" aria-labelledby="dashboard-progress-title">
          <div className="cp-section-heading"><h2 id="dashboard-progress-title">{text('Je onderbouwde voortgang', 'Your validated progress')}</h2><span data-testid="validated-phase-count">{completedPhasesCount}/7 {text('stappen', 'phases')}</span></div>
          {progressSummary ? <>
            <progress value={progressSummary.validated} max={progressSummary.total} aria-label={text('Onderbouwd afgeronde stappen', 'Validated complete phases')} />
            <p>{text('Concepten zijn nog niet onderbouwd afgerond. Dit is geen voorspelling van zakelijk succes.', 'Drafts are not validated completions. This is not a prediction of business success.')}</p>
            <dl className="cp-dashboard-stage-counts"><div><dt>{text('Concept klaar', 'Draft ready')}</dt><dd>{progressSummary.draft}</dd></div><div><dt>{text('Opnieuw beoordelen', 'Needs review')}</dt><dd>{progressSummary.stale}</dd></div></dl>
          </> : <p role="status">{text('Je onderbouwde voortgang is nog niet beschikbaar. Onbekend betekent niet nul.', 'Your validated progress is not available yet. Unknown does not mean zero.')}</p>}
          <PhasePipelineStrip phaseGates={phaseGates} locale={locale} />
          <details className="cp-dashboard-route-details"><summary>{text('Bekijk de zeven stappen', 'See the seven stages')}</summary><JourneyRoadmap gates={phaseGates} compact /></details>
          <Link className="cp-text-action" to="/assessment">{text('Open mijn route', 'Open my journey')}<ArrowRight size={17} aria-hidden="true" /></Link>
        </section>
        <section className="cp-dashboard-evidence" aria-labelledby="dashboard-evidence-title">
          <div className="cp-section-heading"><h2 id="dashboard-evidence-title">{t('dashboard.evidenceReview.title')}</h2><span data-testid="evidence-review-count">{ventureStateLoaded ? evidenceReview.total : '—'}</span></div>
          <p>{ventureStateLoaded ? t('dashboard.evidenceReview.breakdown', evidenceReview) : t('dashboard.evidenceReview.loading')}</p>
          <Link className="cp-text-action" to="/evidence-ledger">{t('dashboard.evidenceReview.open')}<ArrowRight size={17} aria-hidden="true" /></Link>
          <nav className="cp-dashboard-work-links" aria-label={text('Verder werken aan je venture', 'Continue working on your venture')}>
            <Link to="/action-center"><ClipboardList size={20} aria-hidden="true" /><span>{text('Acties en beoordelingen', 'Actions and reviews')}</span><ArrowRight size={17} aria-hidden="true" /></Link>
            <Link to="/venture-profile"><FileText size={20} aria-hidden="true" /><span>{text('Je ventureprofiel en documenten', 'Your venture profile and documents')}</span><ArrowRight size={17} aria-hidden="true" /></Link>
          </nav>
        </section>
      </div>
      </>}
    </div>

  if (!loading && !hasData && hasFailedSources) {
    return (
      <div className="min-h-screen bg-background px-4 py-12 text-foreground">
        <div className="mx-auto max-w-2xl">
          <DashboardDataFailureNotice
            error={error}
            failedSources={failedSources}
            fullFailure
            loading={loading}
            onRetry={refreshDashboard}
          />
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Header */}
      <div className="cp-telemetry-card border-x-0 border-t-0 rounded-none">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex min-w-0 items-center space-x-3 sm:space-x-4">
              <div className="shrink-0 bg-primary p-3 rounded-lg shadow-lg">
                <BarChart3 className="h-6 w-6 text-primary-foreground" />
              </div>
              <div className="min-w-0">
                <h1 className="break-words text-xl font-bold text-foreground sm:text-2xl">
                  {ventureState?.venture_name || 'My Venture Dashboard'}
                </h1>
                <div className="flex items-center gap-2 mt-0.5 flex-wrap">
                  {ventureState?.current_phase && (
                    <span className="text-xs text-muted-foreground">Phase: <span className="text-foreground font-medium">{String(ventureState.current_phase).replace(/_/g, ' ')}</span></span>
                  )}
                  {ventureState?.gate_status && (
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-primary/15 border border-primary/25 text-primary uppercase tracking-wide">
                      {ventureState.gate_status}
                    </span>
                  )}
                  {ventureState?.user_type && ventureState.user_type !== 'STANDARD' && (
                    <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-primary/15 border border-primary/25 text-primary uppercase tracking-wide">
                      {ventureState.user_type.replace(/_/g, ' ')}
                    </span>
                  )}
                </div>
              </div>
            </div>
            <div className="grid w-full grid-cols-2 gap-2 sm:flex sm:w-auto sm:items-center sm:gap-3">
              <Button
                variant="outline"
                onClick={refreshDashboard}
                disabled={loading}
                className="w-full border-border text-foreground hover:bg-muted sm:w-auto"
              >
                <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </Button>
              <Button
                variant="outline"
                onClick={exportData}
                disabled={!canExport}
                aria-describedby={hasFailedSources ? 'dashboard-data-integrity-notice' : undefined}
                title={!canExport ? 'Export is unavailable until all dashboard data loads successfully.' : undefined}
                className="w-full border-border text-foreground hover:bg-muted sm:w-auto"
              >
                <Download className="h-4 w-4 mr-2" />
                Export
              </Button>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-4">

        {hasFailedSources && (
          <DashboardDataFailureNotice
            error={error}
            failedSources={failedSources}
            loading={loading}
            onRetry={refreshDashboard}
          />
        )}

        {/* SAFETY: always-visible HIGH severity warnings */}
        <First15MinuteWedgeBanner
          onboardingState={onboardingState}
          onTogglePreview={handleToggleWedgePreview}
          togglingPreview={togglingPreview}
        />
        <SafetyWarningsCard warnings={ventureState?.not_ready_for} />

        {/* A presentation-only task summary from the existing venture and action state. */}
        {Object.keys(phaseGates).length > 0 && pendingActions !== null && (
          <TodayTasksCard
            tasks={buildTodayTasks({
              nextAction: ventureState?.journey_stage === 'POST_JOURNEY' ? null : nextAction,
              blockers: Array.isArray(blockers) ? blockers : [],
              pendingActions,
            })}
          />
        )}

        {/* Keep the detailed blocker list available; the focus card is only a summary. */}
        {Array.isArray(blockers) && blockers.length > 0 && (
          <BlockersCockpitPanel blockers={blockers} />
        )}

        {/* Preserve the richer readiness view for founders who completed the core journey. */}
        {(ventureState?.journey_stage === 'POST_JOURNEY' || nextAction?.journey_stage === 'POST_JOURNEY') && (
          <CockpitHeroPanel nextAction={nextAction} ventureMode={ventureMode} blockers={blockers} />
        )}

        {/* ZONE 4 — Quick Actions: always visible */}
        <div className="grid grid-cols-3 gap-3" data-testid="quick-actions">
          <Link
            to="/evidence-ledger"
            onMouseEnter={() => prefetchRoute('/evidence-ledger')}
            onFocus={() => prefetchRoute('/evidence-ledger')}
            className="flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-emerald-500/10 border border-emerald-500/25 text-emerald-300 hover:bg-emerald-500/20 transition-colors text-sm font-medium"
          >
            <CheckCircle className="h-4 w-4" /> Add Evidence
          </Link>
          <Link
            to="/assessment"
            onMouseEnter={() => prefetchRoute('/assessment')}
            onFocus={() => prefetchRoute('/assessment')}
            className="flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-cyan-500/10 border border-cyan-500/25 text-cyan-300 hover:bg-cyan-500/20 transition-colors text-sm font-medium"
          >
            <Target className="h-4 w-4" /> Assessment
          </Link>
          <Link
            to="/strategy-engine"
            onMouseEnter={() => prefetchRoute('/strategy-engine')}
            onFocus={() => prefetchRoute('/strategy-engine')}
            className="flex items-center justify-center gap-2 px-4 py-3 rounded-xl bg-indigo-500/10 border border-indigo-500/25 text-indigo-300 hover:bg-indigo-500/20 transition-colors text-sm font-medium"
          >
            <BarChart3 className="h-4 w-4" /> Strategy
          </Link>
        </div>

        {/* Contradictions + change impact */}
        <ContradictionBanner />
        <ChangeImpactBanner />
        <SessionChangesCard />

        {/* Stale-data / re-entry banner */}
        <StaleDataBanner />

        {/* Post-journey panel — only when journey_stage === POST_JOURNEY */}
        {(ventureState?.journey_stage === 'POST_JOURNEY' || nextAction?.journey_stage === 'POST_JOURNEY') && (
          <PostJourneyPanel />
        )}

        {/* Pending Actions widget */}
        <PendingActionsWidget onPendingActionsChange={handlePendingActionsChange} />

        {/* ZONE 5 — Secondary info: collapsible */}
        <details className="group cp-telemetry-card rounded-xl overflow-hidden">
          <summary className="flex items-center justify-between px-5 py-3 cursor-pointer list-none hover:bg-muted/30 transition-colors">
            <div className="flex items-center gap-2">
              <ChevronDown className="h-4 w-4 text-muted-foreground group-open:rotate-180 transition-transform" />
              <span className="text-sm font-medium text-foreground">Progress details &amp; metrics</span>
            </div>
            <div className="flex items-center gap-3 text-xs text-muted-foreground">
              <span data-testid="validated-phase-count">
                {completedPhasesCount}/7 phases
              </span>
              <span>{Math.round(overallProgress)}% overall</span>
            </div>
          </summary>

          <div className="px-5 pb-6 pt-4 space-y-4 border-t border-border">
            {/* Compact Metrics Row */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <div className="cp-telemetry-subcard rounded-xl p-4">
                <p className="text-xs text-muted-foreground mb-1">Progress</p>
                <p className="text-2xl font-bold text-foreground">{Math.round(overallProgress)}%</p>
                <Progress value={overallProgress} className="mt-2 h-1" />
              </div>
              <div className="cp-telemetry-subcard rounded-xl p-4">
                <p className="text-xs text-muted-foreground mb-1">Phases</p>
                <p className="text-2xl font-bold text-foreground">{completedPhasesCount}/7</p>
                <p className="text-[11px] text-muted-foreground mt-1">validated complete</p>
              </div>
              <div className="cp-telemetry-subcard rounded-xl p-4">
                <p className="text-xs text-muted-foreground mb-1">{t('dashboard.evidenceReview.title')}</p>
                <p className="text-2xl font-bold text-foreground" data-testid="evidence-review-count">
                  {ventureStateLoaded ? evidenceReview.total : '—'}
                </p>
                <p className="text-[11px] text-muted-foreground mt-1">
                  {ventureStateLoaded
                    ? t('dashboard.evidenceReview.breakdown', evidenceReview)
                    : t('dashboard.evidenceReview.loading')}
                </p>
                <Link to="/evidence-ledger" className="mt-2 inline-flex items-center gap-1 text-[11px] text-primary hover:underline">
                  {t('dashboard.evidenceReview.open')} <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              <RunwayWidget />
            </div>

            {/* Progress Metrics */}
            <ProgressMetricsWidget />

            {/* Deliverable Health */}
            <DeliverableHealthRow deliverables={deliverables} />

            {/* Assumption stats */}
            <AssumptionStatsWidget />

            {/* Weak Evidence / Stale Evidence */}
            <EvidenceFreshnessPanel missingEvidence={missingEvidence} />
            <StaleEvidencePanel staleEvidence={staleEvidence} />

            {/* Phase Progress */}
            <div className="cp-telemetry-subcard rounded-xl p-4">
              <p className="text-xs font-bold text-muted-foreground uppercase tracking-wide mb-3 flex items-center gap-2">
                <BarChart3 className="h-3.5 w-3.5 text-primary" /> Phase Progress
              </p>
              <div className="space-y-2">
                {phases.map((phase) => {
                  const gate = phaseGates[phase.id]
                  const phaseProgress = gate ? (gate.progress_percentage ?? 0) : 0
                  const isCompleted = gate ? gate.status === 'VALIDATED_COMPLETE' : false
                  const isDraft = gate ? gate.status === 'DRAFT_COMPLETE' : false
                  const isLocked = gate ? gate.locked : false
                  return (
                    <div key={phase.id} className="space-y-1">
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-1.5">
                          <span className="text-base">{phase.emoji}</span>
                          <span className={`text-xs ${isCompleted ? 'text-emerald-700' : isDraft ? 'text-amber-800' : isLocked ? 'text-muted-foreground' : 'text-foreground'}`}>
                            {phase.name}
                          </span>
                          {isCompleted && <CheckCircle className="h-3 w-3 text-emerald-700" />}
                          {isDraft && !isCompleted && <span className="text-[9px] font-bold px-1 py-0.5 rounded bg-amber-500/15 text-amber-800">DRAFT</span>}
                          {isLocked && !isCompleted && !isDraft && <Lock className="h-3 w-3 text-muted-foreground" />}
                        </div>
                        <span className="text-xs text-muted-foreground">{Math.round(phaseProgress)}%</span>
                      </div>
                      <Progress value={phaseProgress} className="h-1" />
                    </div>
                  )
                })}
              </div>
            </div>
          </div>
        </details>
      </div>
  </div>
  )
}

export default UnifiedDashboard
