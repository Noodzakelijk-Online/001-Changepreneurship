import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../contexts/AuthContext'
import { useVentureState } from '../../contexts/VentureStateContext' // Sprint P1
import useDashboardData from '../../hooks/useDashboardData'
import { phaseIdToSlug, resolveActionPath } from '../../lib/assessmentPhases'
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from '../ui/card'
import { Progress } from '../ui/progress'
import { Badge } from '../ui/badge'
import { Button } from '../ui/button'
import PlatformIntelligencePanel from './PlatformIntelligencePanel'
import PostJourneyPanel from './PostJourneyPanel'
import StaleDataBanner from './StaleDataBanner'
import PendingActionsWidget from './PendingActionsWidget'
import ContradictionBanner from './ContradictionBanner'
import VentureGuidancePanel from '../VentureGuidancePanel'
import apiService from '../../services/api'
import { 
  User, 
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
} from 'lucide-react'

// ── Runway Widget ──────────────────────────────────────────────────────────────
function RunwayWidget() {
  const [runway, setRunway] = useState(null)
  const [loading, setLoading] = useState(true)
  const [editing, setEditing] = useState(false)
  const [saving, setSaving] = useState(false)
  const [form, setForm] = useState({ current_savings: '', monthly_expenses: '', has_income: false })

  useEffect(() => {
    apiService.get('/v1/user/runway').then(res => {
      setRunway(res.data)
    }).catch(() => setRunway(null)).finally(() => setLoading(false))
  }, [])

  const handleSave = async () => {
    setSaving(true)
    try {
      const res = await apiService.patch('/v1/user/runway', {
        current_savings: parseFloat(form.current_savings) || 0,
        monthly_expenses: parseFloat(form.monthly_expenses) || 0,
        has_income: form.has_income,
      })
      setRunway(prev => ({ ...prev, runway_months: res.data.runway_months, stale: false, financial_readiness_score: res.data.financial_readiness_score, financial_readiness_level: res.data.financial_readiness_level }))
      setEditing(false)
    } catch (e) {
      // silently fail
    } finally { setSaving(false) }
  }

  if (loading) return null

  const months = runway?.runway_months
  const stale = runway?.stale
  const color = months == null ? 'border-gray-700' : months < 3 ? 'border-red-500/60' : months < 6 ? 'border-amber-500/60' : 'border-green-500/60'
  const textColor = months == null ? 'text-gray-400' : months < 3 ? 'text-red-400' : months < 6 ? 'text-amber-400' : 'text-green-400'

  return (
    <Card className={`bg-gradient-to-br from-gray-900 to-black ${color} hover:opacity-90 transition-all`}>
      <CardContent className="pt-4 pb-4">
        <div className="flex items-center justify-between mb-1">
          <div className="flex items-center gap-2">
            <DollarSign className="h-4 w-4 text-cyan-400" />
            <p className="text-sm text-gray-400">Financial Runway</p>
            {stale && <span className="text-[10px] px-1.5 py-0.5 bg-amber-500/20 text-amber-400 rounded-full">Stale</span>}
          </div>
          <button onClick={() => setEditing(e => !e)} className="text-gray-500 hover:text-gray-300 transition-colors">
            {editing ? <X className="h-4 w-4" /> : <Edit3 className="h-4 w-4" />}
          </button>
        </div>

        {!editing ? (
          <div>
            <p className={`text-3xl font-bold ${textColor}`}>
              {months != null ? `${months}m` : '—'}
            </p>
            <p className="text-xs text-gray-500 mt-1">
              {months == null ? 'Update to track' : months < 3 ? 'Critical — address immediately' : months < 6 ? 'Low — conserve runway' : 'Healthy runway'}
            </p>
          </div>
        ) : (
          <div className="space-y-2 mt-2">
            <input
              type="number"
              placeholder="Savings (€)"
              value={form.current_savings}
              onChange={e => setForm(f => ({ ...f, current_savings: e.target.value }))}
              className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-cyan-500"
            />
            <input
              type="number"
              placeholder="Monthly expenses (€)"
              value={form.monthly_expenses}
              onChange={e => setForm(f => ({ ...f, monthly_expenses: e.target.value }))}
              className="w-full bg-gray-800 border border-gray-700 rounded px-2 py-1 text-sm text-white placeholder-gray-500 focus:outline-none focus:border-cyan-500"
            />
            <label className="flex items-center gap-2 text-xs text-gray-400 cursor-pointer">
              <input type="checkbox" checked={form.has_income} onChange={e => setForm(f => ({ ...f, has_income: e.target.checked }))} className="accent-cyan-500" />
              Has stable income
            </label>
            <button
              onClick={handleSave}
              disabled={saving || !form.monthly_expenses}
              className="w-full flex items-center justify-center gap-1.5 py-1.5 bg-cyan-600 hover:bg-cyan-700 disabled:opacity-50 text-white text-xs font-medium rounded transition-colors"
            >
              <Save className="h-3 w-3" />
              {saving ? 'Saving…' : 'Update Runway'}
            </button>
          </div>
        )}
      </CardContent>
    </Card>
  )
}

// ── P9: Post-Journey Hero (shown when all 7 phases validated) ────────────────
function PostJourneyHeroPanel({ action }) {
  const riskBasis = action.risk_basis || []
  const evidenceBasis = action.evidence_basis || []
  return (
    <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/5 p-5 mb-2">
      <div className="flex items-center gap-2 mb-3">
        <Trophy className="h-4 w-4 text-indigo-400" />
        <span className="text-xs font-bold uppercase tracking-wide text-indigo-400">
          {action.graduation_label || 'Graduated'}
        </span>
        {action.mode_label && (
          <span className="ml-auto text-[10px] px-2 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/25 font-bold">
            {action.mode_label}
          </span>
        )}
      </div>
      <p className="text-sm font-semibold text-white mb-1">{action.title}</p>
      {action.why_now ? (
        <p className="text-xs text-slate-400 mb-3 leading-relaxed">
          <span className="text-slate-300 font-medium">Why now: </span>{action.why_now}
        </p>
      ) : action.mode_reason ? (
        <p className="text-xs text-slate-400 mb-3 leading-relaxed">{action.mode_reason}</p>
      ) : null}
      {(riskBasis.length > 0 || evidenceBasis.length > 0) && (
        <div className="mb-3 flex flex-wrap gap-1.5">
          {riskBasis.slice(0, 2).map((r, i) => (
            <span key={`r${i}`} className="text-[10px] px-1.5 py-0.5 rounded-full border border-amber-500/20 bg-amber-500/5 text-amber-400">
              ⚠ {String(r).slice(0, 60)}
            </span>
          ))}
          {evidenceBasis.slice(0, 1).map((e, i) => (
            <span key={`e${i}`} className="text-[10px] px-1.5 py-0.5 rounded-full border border-emerald-500/20 bg-emerald-500/5 text-emerald-400">
              ✓ {String(e).slice(0, 60)}
            </span>
          ))}
        </div>
      )}
      <div className="flex items-center gap-2 flex-wrap">
        <Link
          to="/post-journey"
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-medium bg-indigo-500/20 border border-indigo-500/30 text-indigo-300 hover:bg-indigo-500/30 transition-colors"
        >
          Open Post-Journey Cockpit <ArrowRight className="h-3.5 w-3.5" />
        </Link>
        <Link
          to="/action-center"
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-medium bg-white/5 border border-white/10 text-slate-400 hover:bg-white/8 transition-colors"
        >
          Action Center
        </Link>
      </div>
    </div>
  )
}

// ── Sprint P1: Cockpit Hero (next required action) ───────────────────────────
function CockpitHeroPanel({ nextAction, ventureMode, blockers }) {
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
        <Zap className={`h-4 w-4 ${hasHardBlock ? 'text-red-400' : 'text-emerald-400'}`} />
        <span className={`text-xs font-bold uppercase tracking-wide ${
          hasHardBlock ? 'text-red-400' : 'text-emerald-400'
        }`}>
          {hasHardBlock ? 'Blocked — Action Required' : 'Your Next Move'}
        </span>
        {ventureMode && (
          <span className="ml-auto text-[10px] px-2 py-0.5 rounded-full bg-white/10 text-slate-400 border border-white/10 uppercase font-bold">
            {ventureMode}
          </span>
        )}
      </div>
      {nextAction ? (
        <>
          <p className="text-sm font-semibold text-white mb-1">{nextAction.message}</p>
          {nextAction.type && (
            <p className="text-xs text-slate-400 mb-3">
              <span className="text-slate-300">Type: </span>{nextAction.type.replace(/_/g, ' ')}
            </p>
          )}
          {actionPath && (
            <Link
              to={actionPath}
              className={`inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-medium transition-colors ${
                hasHardBlock
                  ? 'bg-red-500/20 border border-red-500/30 text-red-300 hover:bg-red-500/30'
                  : 'bg-emerald-500/20 border border-emerald-500/30 text-emerald-300 hover:bg-emerald-500/30'
              }`}
            >
              Start <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          )}
        </>
      ) : hasHardBlock ? (
        <p className="text-sm text-red-300">{blockers[0]?.message}</p>
      ) : null}
    </div>
  )
}

// ── Sprint P1: Blockers Panel ─────────────────────────────────────────────────
function BlockersPanel({ blockers }) {
  if (!blockers?.length) return null
  return (
    <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 mb-2">
      <div className="flex items-center gap-2 mb-3">
        <ShieldAlert className="h-4 w-4 text-red-400" />
        <span className="text-xs font-bold text-red-400 uppercase tracking-wide">Active Blockers</span>
        <span className="ml-auto text-[10px] font-bold text-red-400 bg-red-500/10 border border-red-500/20 px-1.5 py-0.5 rounded-full">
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
              b.type === 'HARD_BLOCK' ? 'text-red-400' : 'text-amber-400'
            }`} />
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-0.5">
                <span className={`text-[10px] font-bold px-1.5 py-0.5 rounded-full ${
                  b.type === 'HARD_BLOCK'
                    ? 'bg-red-500/20 text-red-300'
                    : 'bg-amber-500/20 text-amber-300'
                }`}>{b.type?.replace('_', ' ')}</span>
                {b.dimension && (
                  <span className="text-[10px] text-slate-500">{b.dimension.replace(/_/g, ' ')}</span>
                )}
              </div>
              <p className="text-xs text-slate-300 leading-relaxed">{b.message}</p>
              {b.unlock_condition && (
                <p className="text-[11px] text-slate-500 mt-1">
                  <span className="text-slate-400">Unlock: </span>{b.unlock_condition}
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
  APPROVED:    { bg: 'bg-emerald-500/15', border: 'border-emerald-500/30', text: 'text-emerald-300' },
  DRAFT:       { bg: 'bg-amber-500/10',   border: 'border-amber-500/25',   text: 'text-amber-300' },
  STALE:       { bg: 'bg-orange-500/10',  border: 'border-orange-500/25',  text: 'text-orange-300' },
  INVALIDATED: { bg: 'bg-red-500/10',     border: 'border-red-500/25',     text: 'text-red-300' },
  MISSING:     { bg: 'bg-white/5',        border: 'border-white/8',        text: 'text-slate-600' },
}
function DeliverableHealthRow({ deliverables }) {
  const hasAny = Object.keys(deliverables || {}).length > 0
  if (!hasAny) return null
  return (
    <div className="rounded-xl border border-white/8 bg-white/[0.02] p-4 mb-2">
      <div className="flex items-center gap-2 mb-3">
        <Layers className="h-4 w-4 text-indigo-400" />
        <span className="text-xs font-bold text-slate-300 uppercase tracking-wide">Deliverable Health</span>
        <Link to="/venture-profile" className="ml-auto text-[11px] text-indigo-400 hover:text-indigo-300 flex items-center gap-0.5">
          View all <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
      <div className="grid grid-cols-7 gap-1.5">
        {DELIVERABLE_PHASES.map(({ key, label, name }) => {
          const d = deliverables?.[key]
          const status = d?.status || 'MISSING'
          const style = STATUS_STYLE[status] || STATUS_STYLE.MISSING
          return (
            <div key={key} title={`${name}: ${status}`}
              className={`flex flex-col items-center p-2 rounded-lg border text-center ${style.bg} ${style.border}`}>
              {status === 'APPROVED'
                ? <CheckCheck className={`h-3 w-3 mb-1 ${style.text}`} />
                : status === 'STALE' || status === 'INVALIDATED'
                ? <AlertTriangle className={`h-3 w-3 mb-1 ${style.text}`} />
                : <FileText className={`h-3 w-3 mb-1 ${style.text}`} />}
              <span className={`text-[9px] font-bold ${style.text}`}>{label}</span>
              <span className={`text-[8px] mt-0.5 ${style.text} opacity-70`}>{status}</span>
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
        <Clock className="h-4 w-4 text-yellow-400" />
        <span className="text-xs font-bold text-yellow-400 uppercase tracking-wide">Stale Evidence</span>
        <Link to="/evidence-ledger" className="ml-auto text-[11px] text-yellow-400 hover:text-yellow-300 flex items-center gap-0.5">
          Review <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
      <div className="space-y-1.5">
        {staleEvidence.slice(0, 3).map((item, i) => (
          <div key={i} className="flex items-start gap-2 text-xs">
            <AlertCircle className="h-3.5 w-3.5 text-yellow-400 mt-0.5 shrink-0" />
            <span className="text-slate-400 line-clamp-1">{item.description || item.evidence_type?.replace(/_/g, ' ')}</span>
          </div>
        ))}
      </div>
      {staleEvidence.length > 3 && (
        <p className="text-[11px] text-slate-500 mt-2">+{staleEvidence.length - 3} more stale items</p>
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
        <BookOpen className="h-4 w-4 text-amber-400" />
        <span className="text-xs font-bold text-amber-400 uppercase tracking-wide">Weak Evidence Detected</span>
        <Link to="/evidence-ledger" className="ml-auto text-[11px] text-amber-400 hover:text-amber-300 flex items-center gap-0.5">
          Ledger <ArrowRight className="h-3 w-3" />
        </Link>
      </div>
      <div className="space-y-2">
        {critical.slice(0, 3).map((item, i) => (
          <div key={i} className="flex items-start gap-2 text-xs">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-400 mt-0.5 shrink-0" />
            <div>
              <span className="text-slate-300">{item.message}</span>
              {item.current_best && (
                <span className="text-slate-500 ml-1">(current: {item.current_best.replace(/_/g, ' ')})</span>
              )}
            </div>
          </div>
        ))}
      </div>
      {critical.length > 3 && (
        <p className="text-[11px] text-slate-500 mt-2">+{critical.length - 3} more gaps</p>
      )}
    </div>
  )
}

const UnifiedDashboard = () => {
  const { user, isAuthenticated } = useAuth()
  const { metrics, profile, responses, insights, loading, error, refresh, hasData } = useDashboardData()
  // Sprint P1: single source of truth from VentureStateContext
  const { ventureState, phaseGates, blockers, nextAction, missingEvidence, staleEvidence, evidenceSummary, deliverables, ventureMode, phaseSummary, draftCompletePhases } = useVentureState()
  const [showAllResponses, setShowAllResponses] = useState(false)
  const [pendingActionsCount, setPendingActionsCount] = useState(0)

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

  const exportData = () => {
    const exportObj = {
      user: { id: user?.id, username: user?.username, email: user?.email },
      metrics,
      profile,
      responses: responses?.responses || [],
      insights,
      exported_at: new Date().toISOString()
    }
    const blob = new Blob([JSON.stringify(exportObj, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `dashboard-export-${user?.username || 'user'}-${new Date().toISOString().split('T')[0]}.json`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  // Calculate metrics from available data
  // Get total responses first
  const totalResponses = responses?.total_responses || 0
  // T4/T8: Overall progress from canonical phaseSummary (backend single source of truth).
  // DRAFT_COMPLETE is NOT counted as completed — only VALIDATED_COMPLETE.
  const _gateCount = Object.keys(phaseGates).length || 7
  const _validatedCount = phaseSummary?.validated_complete_count ?? 0
  const overallProgress = metrics?.overall_progress ?? (_gateCount > 0 ? Math.round((_validatedCount / _gateCount) * 100) : 0)
  
  // Estimate time: ~2 minutes per response
  const estimatedTime = totalResponses * 2
  const totalTime = metrics?.total_time_spent || estimatedTime
  
  const aiScore = insights?.overall_score || profile?.success_probability || 0
  
  // T4: completedPhasesCount uses canonical validated_complete_count (not ambiguous completed_phases)
  const completedPhasesCount = phaseSummary?.validated_complete_count ?? metrics?.completed_phases ?? 0

  // Debug logging
  console.log('[UnifiedDashboard] Data:', {
    overallProgress,
    completedPhasesCount,
    aiScore,
    totalResponses,
    insightsAvailable: !!insights,
    insightsScore: insights?.overall_score,
    keyInsightsCount: insights?.ai_insights?.key_insights?.length,
    responsesById: Object.keys(responses?.by_phase || {})
  })

  // T1: getNextSteps uses VentureStateContext ONLY.
  // NO pp.is_completed from analytics, NO responses.by_phase heuristic.
  // Priority: 1) backend nextAction  2) DRAFT_COMPLETE → validate evidence
  //           3) IN_PROGRESS → continue  4) NOT_STARTED (unlocked) → start
  const getNextSteps = () => {
    const gatesLoaded = Object.keys(phaseGates).length > 0
    // If ventureState not yet loaded, return empty (parent renders loading state)
    if (!gatesLoaded) return []

    const steps = []
    const seen = new Set()
    const addStep = (step) => {
      const key = `${step.link || ''}|${step.type || ''}|${step.phase_id || ''}|${step.phase || ''}`
      if (seen.has(key)) return
      seen.add(key)
      steps.push(step)
    }

    // 1. Backend nextAction (highest priority — derived from canonical venture state)
    if (nextAction) {
      addStep({
        type: nextAction.type || 'action',
        icon: '⚡',
        text: nextAction.message || 'Take recommended action',
        link: resolveActionPath(nextAction, '/assessment'),
        phase_id: nextAction.phase_id,
        phase: nextAction.phase,
        priority: 0,
      })
    }

    // 2. First DRAFT_COMPLETE phase → needs validation evidence (form done, evidence missing)
    for (const phase of phases) {
      const gate = phaseGates[phase.id]
      if (!gate) continue
      if (gate.status === 'DRAFT_COMPLETE') {
        addStep({
          type: 'VALIDATE_PHASE',
          icon: '🔍',
          text: `Validate ${phase.name} — add evidence to complete`,
          link: '/evidence-ledger',
          phase_id: phase.id,
          priority: 1,
        })
        break
      }
    }

    // 3. First IN_PROGRESS phase → continue
    for (const phase of phases) {
      const gate = phaseGates[phase.id]
      if (!gate) continue
      if (gate.status === 'IN_PROGRESS') {
        const slug = phaseIdToSlug(phase.id) || phase.id
        addStep({
          type: 'CONTINUE_PHASE',
          icon: '▶️',
          text: `Continue ${phase.name} (${Math.round(gate.progress_percentage || 0)}% done)`,
          link: `/assessment/${slug}`,
          phase_id: phase.id,
          priority: 2,
        })
        break
      }
    }

    // 4. First unlocked NOT_STARTED → start
    for (const phase of phases) {
      const gate = phaseGates[phase.id]
      if (!gate) continue
      if (gate.status === 'NOT_STARTED' && !gate.locked) {
        const slug = phaseIdToSlug(phase.id) || phase.id
        addStep({
          type: 'START_PHASE',
          icon: '🚀',
          text: `Start ${phase.name}`,
          link: `/assessment/${slug}`,
          phase_id: phase.id,
          priority: 3,
        })
        break
      }
    }

    steps.sort((a, b) => (a.priority || 0) - (b.priority || 0))
    return steps.slice(0, 3)
  }

  const nextSteps = getNextSteps()

  // Top AI insights (max 3)
  const topInsights = insights?.ai_insights?.key_insights?.slice(0, 3) || []

  // Recent responses (max 5)
  const recentResponses = responses?.responses?.slice(0, showAllResponses ? undefined : 5) || []

  if (!isAuthenticated) {
    return (
      <div className="min-h-screen bg-gray-900 flex items-center justify-center">
        <Card className="w-full max-w-md bg-gray-800 border-gray-700">
          <CardHeader className="text-center">
            <CardTitle className="text-white">Sign In Required</CardTitle>
            <CardDescription className="text-gray-400">
              Please sign in to view your dashboard.
            </CardDescription>
          </CardHeader>
        </Card>
      </div>
    )
  }

  if (loading && !hasData) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <div className="flex items-center space-x-2 text-white">
          <RefreshCw className="h-6 w-6 animate-spin" />
          <span>Loading your dashboard...</span>
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-black text-white">
      {/* Header */}
      <div className="bg-black/80 border-b border-cyan-500/20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-4">
              <div className="bg-gradient-to-r from-cyan-500 to-purple-500 p-3 rounded-lg shadow-lg shadow-cyan-500/50">
                <BarChart3 className="h-6 w-6 text-white" />
              </div>
              <div>
                <h1 className="text-2xl font-bold bg-gradient-to-r from-cyan-400 to-purple-400 bg-clip-text text-transparent">My Entrepreneurial Dashboard</h1>
                <p className="text-gray-400">Complete overview of your journey</p>
              </div>
            </div>
            <div className="flex items-center space-x-3">
              <Button 
                variant="outline" 
                onClick={refresh} 
                disabled={loading}
                className="border-gray-700 text-gray-300 hover:bg-gray-800 hover:text-white"
              >
                <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </Button>
              <Button 
                variant="outline" 
                onClick={exportData}
                className="border-gray-700 text-gray-300 hover:bg-gray-800 hover:text-white"
              >
                <Download className="h-4 w-4 mr-2" />
                Export
              </Button>
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">

        {/* Sprint P1: Cockpit Hero */}
        <CockpitHeroPanel nextAction={nextAction} ventureMode={ventureMode} blockers={blockers} />

        {/* Sprint P1: Active Blockers */}
        <BlockersPanel blockers={blockers} />

        {/* P4-2: VentureGuidancePanel — deterministic next responsible action */}
        <VentureGuidancePanel />

        {/* Post-journey panel — only visible when all 7 phases complete */}
        <PostJourneyPanel />

        {/* Stale-data / re-entry banner — only visible when user has been away 7+ days */}
        <StaleDataBanner />

        {/* Pending Actions — centrepiece of the ecosystem loop. Must be seen first. */}
        <PendingActionsWidget onCountChange={setPendingActionsCount} />

        {/* Contradiction detection — cross-phase logical conflict detection */}
        <ContradictionBanner />

        {/* Sprint P1: Deliverable Health Row */}
        <DeliverableHealthRow deliverables={deliverables} />

        {/* Sprint P1: Weak Evidence Alert */}
        <EvidenceFreshnessPanel missingEvidence={missingEvidence} />

        {/* Area 2: Stale Evidence Alert */}
        <StaleEvidencePanel staleEvidence={staleEvidence} />

        {/* Compact Metrics Row */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-5 gap-4">
          <Card className="bg-gradient-to-br from-gray-900 to-black border-gray-800 hover:border-cyan-500/50 transition-colors">
            <CardContent className="pt-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-gray-400">Progress</p>
                  <p className="text-3xl font-bold text-white">{Math.round(overallProgress)}%</p>
                </div>
                <TrendingUp className="h-8 w-8 text-orange-600" />
              </div>
              <Progress value={overallProgress} className="mt-3 h-1.5" />
            </CardContent>
          </Card>

          <Card className="bg-gradient-to-br from-gray-900 to-black border-gray-800 hover:border-green-500/50 transition-colors">
            <CardContent className="pt-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-gray-400">Phases</p>
                  <p className="text-3xl font-bold text-white">{completedPhasesCount}/7</p>
                </div>
                <CheckCircle className="h-8 w-8 text-green-500" />
              </div>
              <p className="text-xs text-gray-400 mt-3">phases completed</p>
            </CardContent>
          </Card>

          <Card className="bg-gradient-to-br from-gray-900 to-black border-gray-800 hover:border-blue-500/50 transition-colors">
            <CardContent className="pt-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-gray-400">Time</p>
                  <p className="text-3xl font-bold text-white">{totalTime > 0 ? totalTime : totalResponses * 2}m</p>
                </div>
                <Clock className="h-8 w-8 text-blue-500" />
              </div>
              <p className="text-xs text-gray-400 mt-3">minutes invested</p>
            </CardContent>
          </Card>

          <Card className="bg-gradient-to-br from-gray-900 to-black border-gray-800 hover:border-purple-500/50 transition-colors">
            <CardContent className="pt-6">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-sm text-gray-400">AI Score</p>
                  <p className="text-3xl font-bold text-white">{Math.round(aiScore)}%</p>
                </div>
                <Brain className="h-8 w-8 text-purple-500" />
              </div>
              <p className="text-xs text-gray-400 mt-3">success probability</p>
            </CardContent>
          </Card>

          {/* Financial Runway Widget */}
          <RunwayWidget />
        </div>

        {/* Next Steps Section */}
        {nextSteps.length > 0 && (
          <Card className="bg-gradient-to-r from-cyan-900/20 to-purple-900/20 border-cyan-500/50">
            <CardHeader>
              <CardTitle className="text-white flex items-center">
                <Target className="h-5 w-5 mr-2 text-cyan-400" />
                Next Steps for You
              </CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                {nextSteps.map((step, idx) => (
                  <div key={idx} className="flex items-center justify-between p-3 bg-black/30 rounded-lg border border-gray-800">
                    <div className="flex items-center space-x-3">
                      <span className="text-2xl">{step.icon}</span>
                      <span className="text-white">{step.text}</span>
                    </div>
                    {step.link && (
                      <Link to={step.link}>
                        <Button size="sm" className="bg-gradient-to-r from-cyan-500 to-purple-500 hover:from-cyan-400 hover:to-purple-400 text-white border-0">
                          Go <ArrowRight className="h-4 w-4 ml-1" />
                        </Button>
                      </Link>
                    )}
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>
        )}

        {/* Platform Intelligence — routing engine + blockers + benchmark */}
        <Card className="bg-gradient-to-br from-gray-900 to-black border-gray-800">
          <CardHeader className="pb-3">
            <CardTitle className="text-white flex items-center text-base">
              <span className="text-lg mr-2">⚡</span>
              Platform Intelligence
            </CardTitle>
            <CardDescription className="text-gray-400 text-xs">
              Routing-aware recommendations based on your actual situation, not just the next step in line
            </CardDescription>
          </CardHeader>
          <CardContent>
            <PlatformIntelligencePanel />
          </CardContent>
        </Card>

        {/* Two Column Layout: Progress + AI Insights */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          
          {/* Left: Phase Progress */}
          <Card className="bg-gradient-to-br from-gray-900 to-black border-gray-800">
            <CardHeader>
              <CardTitle className="text-white flex items-center">
                <BarChart3 className="h-5 w-5 mr-2 text-orange-600" />
                Phase Progress
              </CardTitle>
              <CardDescription className="text-gray-400">
                Track your journey through all 7 assessment phases
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-3">
              {phases.map((phase) => {
                // T1: phaseGates from VentureStateContext is the only source of truth
                const gate = phaseGates[phase.id]
                const phaseProgress = gate ? (gate.progress_percentage ?? 0) : 0
                const isCompleted = gate ? gate.status === 'VALIDATED_COMPLETE' : false
                const isDraft = gate ? gate.status === 'DRAFT_COMPLETE' : false
                const isLocked = gate ? gate.locked : false

                return (
                  <div key={phase.id} className="space-y-2">
                    <div className="flex items-center justify-between">
                      <div className="flex items-center space-x-2">
                        <span className="text-xl">{phase.emoji}</span>
                        <span className={`text-sm ${isCompleted ? 'text-green-400' : isDraft ? 'text-amber-400' : isLocked ? 'text-slate-500' : 'text-white'}`}>
                          {phase.name}
                        </span>
                        {isCompleted && <CheckCircle className="h-4 w-4 text-green-600" />}
                        {isDraft && !isCompleted && <span className="text-[9px] font-bold px-1.5 py-0.5 rounded-full bg-amber-500/15 text-amber-400 border border-amber-500/20">DRAFT</span>}
                        {isLocked && !isCompleted && !isDraft && <Lock className="h-3.5 w-3.5 text-slate-500" />}
                      </div>
                      <span className="text-sm text-gray-400">{Math.round(phaseProgress)}%</span>
                    </div>
                    <Progress value={phaseProgress} className="h-1.5" />
                  </div>
                )
              })}
            </CardContent>
          </Card>

          {/* Right: AI Insights */}
          <Card className="bg-gradient-to-br from-gray-900 to-black border-gray-800" id="ai-insights">
            <CardHeader>
              <CardTitle className="text-white flex items-center">
                <Brain className="h-5 w-5 mr-2 text-purple-600" />
                AI Insights
              </CardTitle>
              <CardDescription className="text-gray-400">
                AI-powered analysis of your business readiness
              </CardDescription>
            </CardHeader>
            <CardContent className="space-y-4">
              {topInsights.length > 0 ? (
                <>
                  {topInsights.map((insight, idx) => (
                    <div key={idx} className="flex items-start space-x-3 p-3 bg-gray-900/50 rounded-lg">
                      <div className="mt-1">
                        {insight.type === 'strength' && <CheckCircle className="h-5 w-5 text-green-500" />}
                        {insight.type === 'warning' && <AlertCircle className="h-5 w-5 text-yellow-500" />}
                        {insight.type === 'recommendation' && <Lightbulb className="h-5 w-5 text-blue-500" />}
                      </div>
                      <div className="flex-1">
                        <h4 className="font-semibold text-white text-sm">{insight.title || insight.category}</h4>
                        <p className="text-gray-400 text-sm mt-1">{insight.description || insight.insight}</p>
                      </div>
                    </div>
                  ))}
                  <Link to="/ai-insights">
                    <Button variant="outline" className="w-full border-purple-600 text-purple-400 hover:bg-purple-900/30">
                      View Full AI Analysis <ArrowRight className="h-4 w-4 ml-2" />
                    </Button>
                  </Link>
                </>
              ) : (
                <div className="text-center py-8">
                  <Brain className="h-12 w-12 text-gray-600 mx-auto mb-3" />
                  <p className="text-gray-400">Complete more assessments to unlock AI insights</p>
                </div>
              )}
            </CardContent>
          </Card>
        </div>

      </div>
    </div>
  )
}

export default UnifiedDashboard
