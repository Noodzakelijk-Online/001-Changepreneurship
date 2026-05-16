/**
 * AdminAnalyticsPage — TASK-12 / S10-1
 * Route: /admin/analytics
 *
 * Platform analytics dashboard.
 * CEO §1.4: "100k WAU target, metrics."
 * S10-1: Uses apiService.request; shows validated_phase_count, external_ready_count,
 * re_entry_after_inactivity, and full activity metrics.
 */
import React, { useEffect, useState, useCallback } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowLeft,
  BarChart3,
  Users,
  TrendingUp,
  Loader2,
  RefreshCw,
  ShieldAlert,
  CheckCircle2,
  Zap,
  Activity,
  Target,
  Award,
} from 'lucide-react'
import apiService from '@/services/api.js'

const PHASE_LABELS = {
  self_discovery_assessment:   'Phase 1 — Self Discovery',
  idea_discovery:              'Phase 2 — Idea Discovery',
  market_research:             'Phase 3 — Market Research',
  business_pillars_planning:   'Phase 4 — Business Pillars',
  product_concept_testing:     'Phase 5 — Concept Testing',
  business_development:        'Phase 6 — Business Dev',
  business_prototype_testing:  'Phase 7 — Prototype Testing',
}
const PHASE_ORDER = Object.keys(PHASE_LABELS)

function StatCard({ icon: Icon, label, value, sub, color = 'text-white' }) {
  return (
    <div className="bg-white/[0.03] border border-white/[0.06] rounded-xl px-5 py-4">
      <div className="flex items-center gap-2 mb-2">
        <Icon className={`h-4 w-4 ${color}`} />
        <span className="text-xs font-semibold text-slate-500 uppercase tracking-wide">{label}</span>
      </div>
      <p className={`text-3xl font-bold ${color}`}>{value ?? '—'}</p>
      {sub && <p className="text-xs text-slate-500 mt-1">{sub}</p>}
    </div>
  )
}

function FunnelBar({ phase, count, maxCount }) {
  const pct = maxCount > 0 ? Math.round((count / maxCount) * 100) : 0
  return (
    <div className="flex items-center gap-3">
      <span className="text-xs text-slate-400 w-44 flex-shrink-0 text-right">{PHASE_LABELS[phase] || phase}</span>
      <div className="flex-1 bg-white/5 rounded-full h-1.5">
        <div className="h-1.5 rounded-full bg-indigo-500 transition-all" style={{ width: `${pct}%` }} />
      </div>
      <span className="text-xs text-white font-semibold w-10 text-right">{count}</span>
      <span className="text-xs text-slate-600 w-10">{pct}%</span>
    </div>
  )
}

function RateDisplay({ label, value, note }) {
  if (value == null) return (
    <div>
      <p className="text-xs text-slate-500">{label}</p>
      <p className="text-sm font-bold text-slate-600">—</p>
      {note && <p className="text-[10px] text-slate-700">{note}</p>}
    </div>
  )
  const pct = typeof value === 'number' ? (value > 1 ? value : Math.round(value * 100)) : value
  return (
    <div>
      <p className="text-xs text-slate-500">{label}</p>
      <p className="text-sm font-bold text-white">{pct}%</p>
      {note && <p className="text-[10px] text-slate-500">{note}</p>}
    </div>
  )
}

export default function AdminAnalyticsPage() {
  const [kpis, setKpis] = useState(null)
  const [userProgress, setUserProgress] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  const load = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const [kpiRes, progressRes] = await Promise.all([
        apiService.request('/v1/metrics/platform-kpis'),
        apiService.request('/v1/metrics/user-progress'),
      ])
      if (kpiRes.success) setKpis(kpiRes.data)
      if (progressRes.success) setUserProgress(progressRes.data)
      if (!kpiRes.success && !progressRes.success) {
        setError('Could not load analytics.')
      }
    } catch {
      setError('Could not load analytics.')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { load() }, [load])

  const maxFunnelCount = kpis?.phase_funnel
    ? Math.max(...Object.values(kpis.phase_funnel), 1)
    : 1

  const activity = userProgress?.activity || {}

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      {/* Header */}
      <div className="bg-[#0a0a0f] border-b border-indigo-500/20">
        <div className="max-w-5xl mx-auto px-4 sm:px-6 py-6 flex items-center gap-4">
          <Link to="/dashboard" className="text-slate-400 hover:text-white transition-colors">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div className="flex-1">
            <h1 className="text-xl font-bold text-white">Platform Analytics</h1>
            <p className="text-sm text-slate-400">Activity, funnel, and progress metrics</p>
          </div>
          <button onClick={load} disabled={loading} className="text-slate-500 hover:text-white transition-colors disabled:opacity-40">
            <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
        </div>
      </div>

      <div className="max-w-5xl mx-auto px-4 sm:px-6 py-8 space-y-8">

        {loading && (
          <div className="flex items-center justify-center py-20">
            <Loader2 className="h-6 w-6 animate-spin text-indigo-400 mr-3" />
            <span className="text-slate-400">Loading analytics…</span>
          </div>
        )}

        {!loading && error && (
          <div className="bg-red-500/10 border border-red-500/25 rounded-xl p-4 text-red-300 text-sm">{error}</div>
        )}

        {!loading && !error && (
          <>
            {/* Platform KPIs */}
            {kpis && (
              <section data-testid="admin-analytics-kpis">
                <h2 className="text-xs font-bold text-slate-500 uppercase tracking-wide mb-4">Platform KPIs</h2>
                <div className="grid grid-cols-2 md:grid-cols-3 gap-4 mb-4">
                  <StatCard icon={Users} label="Weekly Active Users" value={kpis.wau} sub="Last 7 days" color="text-indigo-400" />
                  <StatCard icon={ShieldAlert} label="Hard-Blocked Users" value={kpis.hard_blocked_users} sub="Phase 1 level ≥4" color="text-red-400" />
                  <StatCard icon={Activity} label="Computed" value={kpis.computed_at ? new Date(kpis.computed_at).toLocaleTimeString() : '—'} sub="Last updated" color="text-slate-400" />
                </div>
                {kpis.phase_funnel && (
                  <div className="bg-white/[0.02] border border-white/[0.06] rounded-xl px-5 py-4">
                    <div className="flex items-center gap-2 mb-4">
                      <BarChart3 className="h-4 w-4 text-indigo-400" />
                      <span className="text-xs font-bold text-white">Phase Completion Funnel</span>
                    </div>
                    <div className="space-y-2.5">
                      {PHASE_ORDER.map(phase => (
                        <FunnelBar key={phase} phase={phase} count={kpis.phase_funnel[phase] || 0} maxCount={maxFunnelCount} />
                      ))}
                    </div>
                  </div>
                )}
              </section>
            )}

            {/* Personal progress */}
            {userProgress && (
              <section data-testid="admin-analytics-progress">
                <h2 className="text-xs font-bold text-slate-500 uppercase tracking-wide mb-4">Your Progress</h2>
                <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-4">
                  <StatCard
                    icon={TrendingUp}
                    label="Readiness Score"
                    value={userProgress.current_readiness_score != null ? `${userProgress.current_readiness_score}/100` : '—'}
                    sub={userProgress.readiness_delta_vs_prev != null
                      ? `${userProgress.readiness_delta_vs_prev > 0 ? '+' : ''}${userProgress.readiness_delta_vs_prev} vs prev`
                      : 'No previous version'}
                    color={userProgress.current_readiness_score >= 70 ? 'text-emerald-400' : 'text-yellow-400'}
                  />
                  <StatCard
                    icon={Zap}
                    label="Actions (30d)"
                    value={userProgress.actions_proposed_30d ?? '—'}
                    sub={`${userProgress.actions_approved_30d ?? 0} approved`}
                    color="text-yellow-400"
                  />
                  {/* S10-1: Validated phases */}
                  <StatCard
                    icon={CheckCircle2}
                    label="Phases Validated"
                    value={userProgress.validated_phase_count ?? '—'}
                    sub="Gates completed"
                    color="text-emerald-400"
                  />
                  {/* S10-1: External-ready outputs */}
                  <StatCard
                    icon={Award}
                    label="External-Ready"
                    value={userProgress.external_ready_count ?? '—'}
                    sub="Approved deliverables"
                    color="text-cyan-400"
                  />
                </div>

                {/* Rate metrics */}
                <div className="bg-white/[0.02] border border-white/[0.06] rounded-xl px-5 py-4">
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wide mb-3">Activity Rates</p>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                    <RateDisplay
                      label="Action approval rate"
                      value={activity.action_approval_rate}
                      note="Proposed → Approved"
                    />
                    <RateDisplay
                      label="Execution rate"
                      value={activity.action_execution_rate}
                      note="Approved → Executed"
                    />
                    <RateDisplay
                      label="Outcome recorded"
                      value={activity.outcome_recorded_rate}
                      note="Executed → Outcome"
                    />
                    <RateDisplay
                      label="Evidence from outcome"
                      value={activity.evidence_from_outcome_rate}
                      note="Outcomes with evidence"
                    />
                  </div>
                  {/* S10-1: Re-entry flag */}
                  {userProgress.re_entry_after_inactivity && (
                    <div className="mt-3 flex items-center gap-2 text-xs text-cyan-300 bg-cyan-500/5 border border-cyan-500/15 rounded-lg px-3 py-2">
                      <Target className="h-3.5 w-3.5" />
                      Re-entry detected — welcome back after a period of inactivity.
                    </div>
                  )}
                </div>

                {/* Deliverable counts */}
                <div className="mt-4 bg-white/[0.02] border border-white/[0.06] rounded-xl px-5 py-4">
                  <p className="text-xs font-bold text-slate-500 uppercase tracking-wide mb-3">Venture Progress</p>
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 text-sm">
                    <div>
                      <p className="text-xs text-slate-500">Deliverables approved</p>
                      <p className="text-lg font-bold text-white">{activity.deliverable_approved_count ?? '—'}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Blockers resolved</p>
                      <p className="text-lg font-bold text-white">{activity.blocker_resolved_count ?? '—'}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Exports created</p>
                      <p className="text-lg font-bold text-white">{activity.export_created_count ?? '—'}</p>
                    </div>
                    <div>
                      <p className="text-xs text-slate-500">Time to 1st action</p>
                      <p className="text-lg font-bold text-white">
                        {activity.time_to_first_meaningful_action_ms != null
                          ? `${Math.round(activity.time_to_first_meaningful_action_ms / 60000)}m`
                          : '—'}
                      </p>
                    </div>
                  </div>
                </div>
              </section>
            )}

            {!kpis && !userProgress && (
              <div className="text-center py-10">
                <BarChart3 className="h-10 w-10 text-slate-700 mx-auto mb-3" />
                <p className="text-slate-400">No analytics data available yet.</p>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  )
}
