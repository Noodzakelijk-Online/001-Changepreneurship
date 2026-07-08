/**
 * PlatformIntelligencePanel — Sprint eco-system-wiring
 *
 * Wires the backend's routing engine, blockers, and benchmark service
 * into a live dashboard panel.
 *
 * CEO doc §3.4: "The next step is determined by the user's actual situation,
 * risk level, evidence level, and readiness — not just the next question in line."
 *
 * APIs used:
 *   GET /api/v1/progress/next-action  → {next_action: {phase_id, action, reason, priority}}
 *   GET /api/v1/progress/blockers     → {blockers: [...], count: N}
 *   GET /api/v1/benchmark/insight?metric_type=PHASE_COMPLETION&phase_id=...
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../../services/api'
import { phaseIdToAssessmentPath, resolveActionPath } from '../../lib/assessmentPhases'
import {
  Zap, ArrowRight, ShieldAlert, BarChart2, Loader2,
  AlertTriangle, CheckCircle2, Users, TrendingUp, Lock,
  RefreshCw,
} from 'lucide-react'

// ── Phase → frontend path ─────────────────────────────────────────────────────
const PHASE_PATHS = {
  self_discovery:           phaseIdToAssessmentPath('self_discovery'),
  idea_discovery:           phaseIdToAssessmentPath('idea_discovery'),
  market_research:          phaseIdToAssessmentPath('market_research'),
  business_pillars:         phaseIdToAssessmentPath('business_pillars'),
  product_concept_testing:  phaseIdToAssessmentPath('product_concept_testing'),
  business_development:     phaseIdToAssessmentPath('business_development'),
  business_prototype_testing: phaseIdToAssessmentPath('business_prototype_testing'),
}

const PRIORITY_STYLE = {
  CRITICAL: { border: 'border-red-500/30',    bg: 'bg-red-500/5',    icon: 'text-red-400',    badge: 'bg-red-500/10 border-red-500/20 text-red-400'    },
  HIGH:     { border: 'border-indigo-500/25', bg: 'bg-indigo-500/5', icon: 'text-indigo-400', badge: 'bg-indigo-500/10 border-indigo-500/20 text-indigo-400' },
  MEDIUM:   { border: 'border-yellow-500/25', bg: 'bg-yellow-500/5', icon: 'text-yellow-400', badge: 'bg-yellow-500/10 border-yellow-500/20 text-yellow-400' },
  NORMAL:   { border: 'border-cyan-500/20',   bg: 'bg-cyan-500/5',   icon: 'text-cyan-400',   badge: 'bg-cyan-500/10 border-cyan-500/20 text-cyan-400'   },
  INFO:     { border: 'border-emerald-500/20', bg: 'bg-emerald-500/5', icon: 'text-emerald-400', badge: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400' },
}

const BLOCKER_LEVEL_STYLE = {
  5: 'border-red-500/40    bg-red-500/5    text-red-400',
  4: 'border-red-400/30    bg-red-400/5    text-red-300',
  3: 'border-orange-500/30 bg-orange-500/5 text-orange-300',
  2: 'border-yellow-500/30 bg-yellow-500/5 text-yellow-300',
  1: 'border-yellow-400/20 bg-yellow-400/5 text-yellow-400',
}

export default function PlatformIntelligencePanel() {
  const [nextAction, setNextAction]   = useState(null)
  const [blockers, setBlockers]       = useState([])
  const [benchmark, setBenchmark]     = useState(null)
  const [loading, setLoading]         = useState(true)

  useEffect(() => {
    async function load() {
      setLoading(true)
      const [naRes, blRes] = await Promise.allSettled([
        apiService.request('/v1/progress/next-action'),
        apiService.request('/v1/progress/blockers'),
      ])

      let nextAct = null
      let blkrs   = []

      if (naRes.status === 'fulfilled' && naRes.value.success) {
        nextAct = naRes.value.data?.next_action || null
        setNextAction(nextAct)
      }
      if (blRes.status === 'fulfilled' && blRes.value.success) {
        blkrs = blRes.value.data?.blockers || []
        setBlockers(blkrs)
      }

      // Benchmark — use current phase from next action
      if (nextAct?.phase_id) {
        const bmRes = await apiService.request(
          `/v1/benchmark/insight?metric_type=PHASE_COMPLETION&phase_id=${nextAct.phase_id}`
        ).catch(() => null)
        if (bmRes?.success && bmRes.data?.message) {
          setBenchmark(bmRes.data.message)
        }
      }

      setLoading(false)
    }
    load()
  }, [])

  if (loading) {
    return (
      <div className="flex items-center gap-2 py-4 text-slate-700 text-sm">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span>Loading platform intelligence...</span>
      </div>
    )
  }

  if (!nextAction && blockers.length === 0) return null

  const pri     = PRIORITY_STYLE[nextAction?.priority] || PRIORITY_STYLE.NORMAL
  const path    = resolveActionPath(nextAction, null)
  const isAllDone = nextAction?.priority === 'INFO' && !nextAction?.phase_id

  return (
    <div className="space-y-3">

      {/* ── Platform recommended action ─────────────────────────────── */}
      {nextAction && (
        <div className={`rounded-xl border p-4 ${pri.border} ${pri.bg}`}>
          <div className="flex items-start gap-3">
            <div className={`mt-0.5 shrink-0 ${pri.icon}`}>
              {nextAction.priority === 'CRITICAL'
                ? <ShieldAlert className="h-5 w-5" />
                : isAllDone
                ? <CheckCircle2 className="h-5 w-5" />
                : <Zap className="h-5 w-5" />}
            </div>
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 mb-1 flex-wrap">
                <span className="text-sm font-semibold text-white">Platform Recommendation</span>
                <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${pri.badge}`}>
                  {nextAction.priority}
                </span>
              </div>
              <p className="text-sm text-slate-300 leading-relaxed mb-1">{nextAction.action}</p>
              {nextAction.reason && (
                <p className="text-xs text-slate-500 leading-relaxed">{nextAction.reason}</p>
              )}
            </div>
            {path && (
              <Link
                to={path}
                className={`shrink-0 flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium border transition-colors ${pri.border} ${pri.icon} hover:bg-white/5`}
              >
                Go <ArrowRight className="h-3 w-3" />
              </Link>
            )}
          </div>
        </div>
      )}

      {/* ── Active blockers ─────────────────────────────────────────── */}
      {blockers.length > 0 && (
        <div className="space-y-2">
          {blockers.slice(0, 2).map((b, i) => {
            const lvl = b.level || 1
            const styleCls = BLOCKER_LEVEL_STYLE[lvl] || BLOCKER_LEVEL_STYLE[1]
            return (
              <div key={i} className={`rounded-xl border p-3 flex items-start gap-3 ${styleCls}`}>
                <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-semibold mb-0.5">{b.type?.replace(/_/g, ' ')}</p>
                  <p className="text-xs opacity-80 leading-relaxed">{b.reason}</p>
                  {b.unlock_condition && (
                    <p className="text-[11px] opacity-60 mt-1">
                      To unlock: {b.unlock_condition}
                    </p>
                  )}
                </div>
                {b.phase_id && PHASE_PATHS[b.phase_id] && (
                  <Link to={PHASE_PATHS[b.phase_id]}
                    className="shrink-0 text-[11px] underline underline-offset-2 opacity-70 hover:opacity-100">
                    Resolve
                  </Link>
                )}
              </div>
            )
          })}
          {blockers.length > 2 && (
            <p className="text-[11px] text-slate-600 pl-1">
              +{blockers.length - 2} more blockers — view in <Link to="/venture-profile" className="underline">Venture Profile</Link>
            </p>
          )}
        </div>
      )}

      {/* ── Benchmark insight ────────────────────────────────────────── */}
      {benchmark && (
        <div className="flex items-start gap-2.5 rounded-xl border border-white/8 bg-white/[0.02] p-3">
          <Users className="h-4 w-4 text-slate-500 mt-0.5 shrink-0" />
          <p className="text-xs text-slate-500 leading-relaxed">{benchmark}</p>
        </div>
      )}

    </div>
  )
}
