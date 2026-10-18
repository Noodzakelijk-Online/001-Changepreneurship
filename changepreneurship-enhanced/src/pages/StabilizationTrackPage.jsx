/**
 * StabilizationTrackPage — TASK-09 / S8-1
 * Route: /prepare
 *
 * Shown to users whose Phase 1 result is HARD_BLOCK or HARD_STOP.
 * S8-1: Full route — diagnosis, allowed/blocked actions, runway calculator,
 * low-cost validation route, review checklist, progress tracking.
 */
import React, { useEffect, useState, useCallback } from 'react'
import { Link } from 'react-router'
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Lock,
  Loader2,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Target,
  TrendingUp,
  Zap,
} from 'lucide-react'
import { Button } from '@/components/ui/button.jsx'
import apiService from '@/services/api.js'

const TYPE_STYLES = {
  INCOME_RESTORATION:       { label: 'Income restoration',       badge: 'bg-amber-500/15 text-amber-400 border-amber-500/20',    icon: '💰' },
  DEBT_OVERVIEW:            { label: 'Debt overview',            badge: 'bg-red-500/15 text-red-400 border-red-500/20',        icon: '🧾' },
  RUNWAY_PLANNING:          { label: 'Runway planning',          badge: 'bg-cyan-500/15 text-cyan-400 border-cyan-500/20',     icon: '🛫' },
  TIME_RESTORATION:         { label: 'Time and capacity',        badge: 'bg-purple-500/15 text-purple-400 border-purple-500/20', icon: '⏰' },
  BURNOUT_RECOVERY:         { label: 'Sustainable pace',         badge: 'bg-pink-500/15 text-pink-400 border-pink-500/20',     icon: '🌿' },
  IDEA_CLARIFICATION:       { label: 'Idea clarification',       badge: 'bg-indigo-500/15 text-indigo-300 border-indigo-500/20', icon: '🧭' },
  MARKET_VALIDATION:        { label: 'Market validation',        badge: 'bg-teal-500/15 text-teal-300 border-teal-500/20',    icon: '🔎' },
  MENTOR_ADVISOR:           { label: 'Mentor or advisor support', badge: 'bg-sky-500/15 text-sky-300 border-sky-500/20',        icon: '🤝' },
  FOUNDER_IDEA_FIT_REWORK:  { label: 'Founder–venture fit',      badge: 'bg-violet-500/15 text-violet-300 border-violet-500/20', icon: '🧩' },
  ACCOUNTABILITY_RESET:     { label: 'Accountability reset',     badge: 'bg-orange-500/15 text-orange-300 border-orange-500/20', icon: '🎯' },
}

function TaskCard({ task }) {
  const [open, setOpen] = useState(false)
  return (
    <div className="bg-white/[0.02] border border-white/[0.06] rounded-xl overflow-hidden">
      <button
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center justify-between px-5 py-4 text-left hover:bg-white/[0.04] transition-colors"
      >
        <div className="flex items-center gap-3">
          <CheckCircle2 className="h-4.5 w-4.5 text-slate-600 flex-shrink-0" />
          <span className="text-sm text-white font-medium">{task.title}</span>
        </div>
        <div className="flex items-center gap-3 flex-shrink-0 ml-4">
          <span className="text-xs text-slate-500 flex items-center gap-1">
            <Clock className="h-3.5 w-3.5" />~{task.estimated_weeks}w
          </span>
          {open ? <ChevronDown className="h-4 w-4 text-slate-400" /> : <ChevronRight className="h-4 w-4 text-slate-400" />}
        </div>
      </button>
      {open && (
        <div className="px-5 pb-5 border-t border-white/[0.05] space-y-4 pt-4">
          <p className="text-sm text-slate-300 leading-relaxed">{task.why_it_matters}</p>
          <div>
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">Steps</p>
            <ol className="space-y-2">
              {(task.concrete_steps || []).map((step, i) => (
                <li key={i} className="flex gap-2.5 text-sm text-slate-300">
                  <span className="flex-shrink-0 text-cyan-400 font-semibold">{i + 1}.</span>
                  <span>{step}</span>
                </li>
              ))}
            </ol>
          </div>
          <div className="flex items-start gap-2 bg-cyan-500/5 border border-cyan-500/15 rounded-lg px-4 py-3">
            <Target className="h-4 w-4 text-cyan-400 flex-shrink-0 mt-0.5" />
            <p className="text-sm text-cyan-300"><span className="font-semibold">Unlock condition: </span>{task.unlock_condition}</p>
          </div>
        </div>
      )}
    </div>
  )
}

function RunwayCalculator({ onSave }) {
  const [months, setMonths] = useState('')
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(null)

  const submit = async () => {
    const n = parseFloat(months)
    if (isNaN(n) || n < 0) return
    setSaving(true)
    try {
      const res = await apiService.request('/v1/phase1/runway-update', {
        method: 'POST',
        body: JSON.stringify({ runway_months: n }),
      })
      if (res.success) {
        setSaved(res.data)
        if (onSave) onSave(res.data)
      }
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-5" data-testid="runway-calculator">
      <div className="flex items-center gap-2 mb-3">
        <TrendingUp className="h-4 w-4 text-cyan-400" />
        <p className="text-xs font-bold text-cyan-400 uppercase tracking-wider">Runway Calculator</p>
      </div>
      <p className="text-xs text-slate-400 mb-4 leading-relaxed">
        Enter how many months of expenses you currently have covered. This updates your financial
        profile and may resolve stabilization blockers.
      </p>
      {saved ? (
        <div className="space-y-2">
          <div className="flex items-center gap-2 text-sm text-emerald-300">
            <CheckCircle2 className="h-4 w-4 text-emerald-400" />
            {saved.message}
          </div>
          {saved.blocker_resolved && (
            <p className="text-xs text-emerald-400/80">
              Re-run Phase 1 Assessment to confirm blocker resolution.
            </p>
          )}
        </div>
      ) : (
        <div className="flex items-end gap-3">
          <div className="flex-1">
            <label className="text-xs text-slate-500 block mb-1">Months of runway</label>
            <input
              type="number"
              min="0"
              step="0.5"
              value={months}
              onChange={e => setMonths(e.target.value)}
              placeholder="e.g. 4"
              className="w-full bg-white/[0.04] border border-white/[0.08] rounded-lg px-3 py-2 text-sm text-white placeholder-slate-600 focus:outline-none focus:border-cyan-500/40"
            />
          </div>
          <button
            onClick={submit}
            disabled={saving || !months}
            className="px-4 py-2 bg-cyan-500/20 border border-cyan-500/30 text-cyan-300 text-sm font-medium rounded-lg hover:bg-cyan-500/30 transition-colors disabled:opacity-40"
          >
            {saving ? <Loader2 className="h-4 w-4 animate-spin" /> : 'Save'}
          </button>
        </div>
      )}
    </div>
  )
}

export default function StabilizationTrackPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await apiService.request('/v1/phase1/stabilization-plan')
      if (res.success) {
        setData(res.data)
      } else if (res.status === 404) {
        setData(null)
      } else {
        setError(res.error || 'Could not load your stabilization plan.')
      }
    } catch {
      setError('Network error. Please try again.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const plan = data?.stabilization_plan
  const diagnosis = data?.diagnosis
  const allowedActions = data?.allowed_actions || []
  const blockedActions = data?.blocked_actions || []
  const lowCostSteps = data?.low_cost_validation_steps || []
  const reviewChecklist = data?.review_checklist || []

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      {/* Header */}
      <div className="bg-[#0a0a0f] border-b border-amber-500/20">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 flex items-center gap-4">
          <Link to="/dashboard" className="text-slate-400 hover:text-white transition-colors">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div className="flex items-center gap-3">
            <div className="bg-amber-500/10 border border-amber-500/20 p-2.5 rounded-lg">
              <ShieldAlert className="h-5 w-5 text-amber-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">Preparation Track</h1>
              <p className="text-sm text-slate-400">Build a stable foundation before building a venture</p>
            </div>
          </div>
          <button onClick={load} disabled={loading} className="ml-auto text-slate-500 hover:text-slate-300 transition-colors disabled:opacity-40">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 space-y-6">
        {loading && (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-6 w-6 animate-spin text-amber-400 mr-3" />
            <span className="text-slate-400">Building your plan…</span>
          </div>
        )}

        {!loading && error && (
          <div className="bg-red-500/10 border border-red-500/25 rounded-xl p-5 flex items-start gap-3">
            <ShieldAlert className="h-5 w-5 text-red-400 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-red-300 font-medium">{error}</p>
              <button onClick={load} className="mt-2 text-red-400 hover:text-red-300 text-sm flex items-center gap-1">
                <RefreshCw className="h-3.5 w-3.5" /> Retry
              </button>
            </div>
          </div>
        )}

        {!loading && !error && !data?.stabilization_needed && (
          <div className="bg-white/[0.02] border border-white/[0.06] rounded-xl p-8 text-center">
            <CheckCircle2 className="h-10 w-10 text-cyan-400 mx-auto mb-4" />
            <p className="text-white font-semibold text-lg mb-2">No blockers found</p>
            <p className="text-slate-400 text-sm mb-5">
              Your Phase 1 assessment didn't identify any stabilization requirements.
            </p>
            <Link to="/assessment/self-discovery-assessment">
              <Button className="bg-cyan-500 hover:bg-cyan-600 text-white">Go to Phase 1 Assessment</Button>
            </Link>
          </div>
        )}

        {!loading && !error && data?.stabilization_needed && (
          <>
            {/* Intro */}
            {plan?.intro_message && (
              <div className="bg-amber-500/5 border border-amber-500/15 rounded-xl px-5 py-4">
                <p className="text-amber-200 text-sm leading-relaxed">{plan.intro_message}</p>
              </div>
            )}

            {/* S8-1: Diagnosis panel */}
            {diagnosis && (
              <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-5" data-testid="stabilization-diagnosis">
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">Diagnosis</p>
                <div className="flex flex-wrap gap-3 mb-3">
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs text-slate-500">Runway</span>
                    <span className={`text-xs font-bold ${
                      diagnosis.runway_status === 'CRITICAL' ? 'text-red-400' :
                      diagnosis.runway_status === 'LOW' ? 'text-orange-400' :
                      diagnosis.runway_status === 'MODERATE' ? 'text-yellow-400' :
                      'text-emerald-400'
                    }`}>{diagnosis.runway_months_estimated}mo — {diagnosis.runway_status}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs text-slate-500">Blockers</span>
                    <span className="text-xs font-bold text-amber-400">{diagnosis.active_blocker_count}</span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    <span className="text-xs text-slate-500">Route</span>
                    <span className="text-xs text-slate-400">{diagnosis.route}</span>
                  </div>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">{diagnosis.summary}</p>
              </div>
            )}

            {/* S8-1: Plan type badges */}
            {plan?.plan_types?.length > 0 && (
              <div className="flex flex-wrap gap-2">
                {plan.plan_types.map(type => {
                  const style = TYPE_STYLES[type] || TYPE_STYLES.RUNWAY_PLANNING
                  return (
                    <span key={type} className={`text-xs font-semibold px-3 py-1 rounded-full border ${style.badge}`}>
                      {style.icon} {style.label}
                    </span>
                  )
                })}
                <span className="text-xs text-slate-500 flex items-center gap-1 ml-auto">
                  <Clock className="h-3.5 w-3.5" />Estimated {plan.estimated_weeks} weeks
                </span>
              </div>
            )}

            {/* S8-1: Allowed safe activities */}
            {allowedActions.length > 0 && (
              <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-5" data-testid="allowed-actions">
                <div className="flex items-center gap-2 mb-3">
                  <ShieldCheck className="h-4 w-4 text-emerald-400" />
                  <p className="text-xs font-bold text-emerald-400 uppercase tracking-wider">Allowed Safe Activities</p>
                </div>
                <div className="space-y-2">
                  {allowedActions.map(act => (
                    <div key={act.id} className="flex items-start gap-2">
                      <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 mt-0.5 shrink-0" />
                      <div>
                        <span className="text-xs font-medium text-white">{act.label}</span>
                        <span className="text-xs text-slate-500 ml-1.5">— {act.description}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* S8-1: Blocked high-risk actions */}
            {blockedActions.length > 0 && (
              <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-5" data-testid="blocked-actions">
                <div className="flex items-center gap-2 mb-3">
                  <Lock className="h-4 w-4 text-red-400" />
                  <p className="text-xs font-bold text-red-400 uppercase tracking-wider">Blocked Until Runway ≥ 3 Months</p>
                </div>
                <div className="space-y-2">
                  {blockedActions.map(act => (
                    <div key={act.id} className="flex items-start gap-2">
                      <Lock className="h-3.5 w-3.5 text-red-400/60 mt-0.5 shrink-0" />
                      <div>
                        <span className="text-xs font-medium text-red-300">{act.label}</span>
                        <span className="text-xs text-slate-600 ml-1.5">— {act.reason}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* S8-1: Runway calculator */}
            <RunwayCalculator onSave={reload => { if (reload?.blocker_resolved) load() }} />

            {/* S8-1: Low-cost validation route */}
            {lowCostSteps.length > 0 && (
              <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-5" data-testid="low-cost-validation">
                <div className="flex items-center gap-2 mb-3">
                  <Zap className="h-4 w-4 text-indigo-400" />
                  <p className="text-xs font-bold text-indigo-400 uppercase tracking-wider">Low-Cost Validation Route</p>
                </div>
                <p className="text-xs text-slate-400 mb-3">These validation steps require zero capital and can be done during stabilization.</p>
                <div className="space-y-3">
                  {lowCostSteps.map(step => (
                    <div key={step.order} className="flex items-start gap-3">
                      <span className="flex-shrink-0 w-5 h-5 rounded-full bg-indigo-500/20 text-indigo-400 text-[10px] font-bold flex items-center justify-center">
                        {step.order}
                      </span>
                      <div>
                        <p className="text-xs font-medium text-white">{step.title}</p>
                        <p className="text-xs text-slate-500 leading-relaxed">{step.what}</p>
                        <span className="text-[10px] text-emerald-400 bg-emerald-500/10 px-1.5 rounded mt-0.5 inline-block">{step.cost}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Stabilization tasks */}
            {plan?.tasks?.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-3">
                  {plan.total_tasks} stabilization task{plan.total_tasks !== 1 ? 's' : ''} to complete
                </p>
                <div className="space-y-3">
                  {plan.tasks.map(task => <TaskCard key={task.id} task={task} />)}
                </div>
              </div>
            )}

            {/* S8-1: Review checklist */}
            {reviewChecklist.length > 0 && (
              <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-5" data-testid="review-checklist">
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">
                  Before Re-running Phase 1 — Review Checklist
                </p>
                <div className="space-y-2">
                  {reviewChecklist.map(item => (
                    <div key={item.id} className="flex items-start gap-2">
                      <CheckCircle2 className="h-3.5 w-3.5 text-slate-600 mt-0.5 shrink-0" />
                      <span className="text-xs text-slate-400">{item.item}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Unlock / re-run */}
            <div className="bg-white/[0.02] border border-white/[0.05] rounded-xl px-5 py-4">
              <p className="text-sm text-slate-400 mb-3">{plan?.unlock_summary}</p>
              <Link to="/assessment/self-discovery-assessment">
                <Button variant="outline" className="border-cyan-500/25 text-cyan-400 hover:bg-cyan-500/10 text-sm">
                  Re-run Phase 1 Assessment
                </Button>
              </Link>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
