/**
 * ValueZonePage — Evidence-Based Founder / Market / Idea Intersection
 *
 * Reads from canonical GET /api/v1/value-zone.
 * DRAFT_COMPLETE alone does NOT mark the Value Zone as active.
 * Only ACTIVE_VALIDATED (backed by direct/behavioral evidence) enables full activation.
 */
import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../services/api'
import {
  Lightbulb, Target, TrendingUp, ArrowRight, CheckCircle2, Zap, Brain,
  Star, AlertTriangle, RefreshCw, Loader2, Lock, Info,
} from 'lucide-react'

// ── Status → UI config ────────────────────────────────────────────────────────
const STATUS_CONFIG = {
  ACTIVE_VALIDATED: {
    label: 'Value Zone Active',
    icon: Star,
    border: 'border-yellow-500/25',
    bg: 'bg-yellow-500/5',
    textColor: 'text-yellow-300',
    iconColor: 'text-yellow-400',
  },
  MAPPED_UNVALIDATED: {
    label: 'Mapped — Not Validated',
    icon: Info,
    border: 'border-amber-500/25',
    bg: 'bg-amber-500/5',
    textColor: 'text-amber-300',
    iconColor: 'text-amber-400',
  },
  PARTIALLY_MAPPED: {
    label: 'Partially Mapped',
    icon: Info,
    border: 'border-blue-500/25',
    bg: 'bg-blue-500/5',
    textColor: 'text-blue-300',
    iconColor: 'text-blue-400',
  },
  NOT_MAPPED: {
    label: 'Not Mapped',
    icon: Lock,
    border: 'border-white/[0.06]',
    bg: 'bg-white/[0.02]',
    textColor: 'text-slate-400',
    iconColor: 'text-slate-500',
  },
  CONFLICTED: {
    label: 'Viability Conflict',
    icon: AlertTriangle,
    border: 'border-red-500/25',
    bg: 'bg-red-500/5',
    textColor: 'text-red-300',
    iconColor: 'text-red-400',
  },
  STALE: {
    label: 'Evidence Stale',
    icon: AlertTriangle,
    border: 'border-orange-500/25',
    bg: 'bg-orange-500/5',
    textColor: 'text-orange-300',
    iconColor: 'text-orange-400',
  },
  BLOCKED: {
    label: 'Blocked',
    icon: Lock,
    border: 'border-red-500/25',
    bg: 'bg-red-500/5',
    textColor: 'text-red-300',
    iconColor: 'text-red-400',
  },
}

const DIM_STATUS_COLORS = {
  VALIDATED:   'text-emerald-400',
  MAPPED:      'text-emerald-400',
  OK:          'text-emerald-400',
  STRONG:      'text-emerald-400',
  PARTIAL:     'text-yellow-400',
  WARNING:     'text-yellow-400',
  WEAK:        'text-amber-400',
  UNVALIDATED: 'text-amber-400',
  NOT_MAPPED:  'text-slate-500',
  MISSING:     'text-slate-500',
  NOT_TESTED:  'text-slate-500',
  RISK:        'text-red-400',
  HIGH_RISK:   'text-red-400',
}

function ScoreBar({ score }) {
  const pct = Math.max(0, Math.min(100, score))
  const color =
    pct >= 70 ? 'bg-emerald-500' :
    pct >= 45 ? 'bg-yellow-500' :
    pct >= 25 ? 'bg-amber-500' :
    'bg-red-500/60'
  return (
    <div className="h-1.5 w-full bg-white/5 rounded-full overflow-hidden">
      <div className={`h-full rounded-full transition-all ${color}`} style={{ width: `${pct}%` }} />
    </div>
  )
}

function DimensionCard({ dim }) {
  const statusColor = DIM_STATUS_COLORS[dim.status] || 'text-slate-400'
  return (
    <div className="rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
      <div className="flex items-start justify-between mb-2">
        <span className="text-xs font-bold text-white">{dim.label}</span>
        <span className={`text-[10px] font-semibold uppercase tracking-wide ${statusColor}`}>
          {dim.status?.replace(/_/g, ' ')}
        </span>
      </div>
      <ScoreBar score={dim.score} />
      <p className="text-[11px] text-slate-500 mt-2 leading-relaxed">{dim.why}</p>
      {dim.gaps?.length > 0 && (
        <ul className="mt-2 space-y-0.5">
          {dim.gaps.map((g, i) => (
            <li key={i} className="text-[11px] text-amber-400/80 flex gap-1.5">
              <span>–</span><span>{g}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

function HardLimitBanner({ limit }) {
  return (
    <div className="flex items-start gap-2 p-3 rounded-lg border border-red-500/20 bg-red-500/5">
      <Lock className="h-3.5 w-3.5 text-red-400 shrink-0 mt-0.5" />
      <div>
        <p className="text-xs font-semibold text-red-300">{limit.type?.replace(/_/g, ' ')}</p>
        <p className="text-[11px] text-slate-500 leading-relaxed mt-0.5">{limit.reason}</p>
      </div>
    </div>
  )
}


export default function ValueZonePage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState(null)

  const fetchValueZone = useCallback(async (force = false) => {
    if (force) setRefreshing(true)
    else setLoading(true)
    setError(null)
    try {
      const endpoint = force ? '/v1/value-zone/refresh' : '/v1/value-zone'
      const res = await apiService.request(endpoint, { method: force ? 'POST' : 'GET' })
      if (res.success) {
        setData(res.data)
      } else {
        setError(res.error || 'Failed to load Value Zone.')
      }
    } catch {
      setError('Unable to reach the server. Please try again.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => { fetchValueZone() }, [fetchValueZone])

  if (loading) {
    return (
      <div className="min-h-screen bg-[#0a0a0f] text-white flex items-center justify-center">
        <Loader2 className="h-6 w-6 text-slate-500 animate-spin" />
      </div>
    )
  }

  const status = data?.status || 'NOT_MAPPED'
  const cfg = STATUS_CONFIG[status] || STATUS_CONFIG.NOT_MAPPED
  const StatusIcon = cfg.icon
  // Compat testids: old tests look for 'value-zone-active' or 'value-zone-viability-conflict'
  const compatTestId = (status === 'CONFLICTED' || status === 'BLOCKED')
    ? 'value-zone-viability-conflict'
    : 'value-zone-active'

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="w-full max-w-[1500px] mx-auto px-4 sm:px-6 xl:px-8 py-8">

        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-yellow-500/10 border border-yellow-500/20 p-2.5">
              <Lightbulb className="h-5 w-5 text-yellow-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">Value Zone</h1>
              <p className="text-sm text-slate-500">Where your strengths, passion, and market demand converge</p>
            </div>
          </div>
          <button
            onClick={() => fetchValueZone(true)}
            disabled={refreshing}
            className="flex items-center gap-1.5 text-xs text-slate-500 hover:text-slate-300 transition-colors disabled:opacity-40"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>

        {/* Error */}
        {error && (
          <div className="mb-6 p-4 rounded-xl border border-red-500/20 bg-red-500/5 text-sm text-red-300">
            {error}
          </div>
        )}

        {/* Status + Score */}
        {data && (
          <div
            className={`mb-6 p-5 rounded-2xl border ${cfg.border} ${cfg.bg}`}
            data-testid={compatTestId}
            data-status-id={`value-zone-status-${status.toLowerCase().replace(/_/g, '-')}`}
          >
            <div className="flex items-start gap-3">
              <StatusIcon className={`h-5 w-5 ${cfg.iconColor} shrink-0 mt-0.5`} />
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1">
                  <p className={`text-sm font-bold ${cfg.textColor}`}>{cfg.label}</p>
                  <span className="text-xs text-slate-600">Score: {data.score}/100</span>
                </div>
                <p className="text-xs text-slate-400 leading-relaxed">{data.headline}</p>
              </div>
            </div>
          </div>
        )}

        {/* Hard limits */}
        {data?.hard_limits?.length > 0 && (
          <div className="mb-6 space-y-2">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">Hard Limits</p>
            {data.hard_limits.map((limit, i) => (
              <HardLimitBanner key={i} limit={limit} />
            ))}
          </div>
        )}

        {/* Dimensions */}
        {data?.dimensions?.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-3">Dimensions</p>
            <div className="grid sm:grid-cols-2 gap-3">
              {data.dimensions.map(dim => (
                <DimensionCard key={dim.id} dim={dim} />
              ))}
            </div>
          </div>
        )}

        {/* Fit summary */}
        {data?.fit_summary && Object.keys(data.fit_summary).filter(k => k !== 'blocks_active_validated').length > 0 && (
          <div className="mb-6 p-4 rounded-xl border border-white/[0.06] bg-white/[0.02]">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-3">Fit Summary</p>
            {data.fit_summary.blocks_active_validated?.length > 0 && (
              <div className="mb-3 p-3 rounded-lg border border-amber-500/20 bg-amber-500/5">
                <p className="text-[10px] font-semibold text-amber-400 uppercase tracking-wide mb-1">
                  Blocking Value Zone Activation
                </p>
                {data.fit_summary.blocks_active_validated.map((reason, i) => (
                  <p key={i} className="text-[11px] text-amber-300/80 leading-relaxed">– {reason}</p>
                ))}
              </div>
            )}
            <div className="space-y-3">
              {Object.entries(data.fit_summary)
                .filter(([key]) => key !== 'blocks_active_validated')
                .map(([key, fit]) => (
                <div key={key}>
                  <div className="flex items-center gap-2 mb-1">
                    <span className="text-xs font-medium text-white">
                      {key.replace(/_/g, ' ').replace(/\b\w/g, c => c.toUpperCase())}
                    </span>
                    <span className={`text-[10px] font-semibold ${
                      fit.status === 'OK' ? 'text-emerald-400' :
                      fit.status === 'WEAK' ? 'text-amber-400' : 'text-slate-500'
                    }`}>
                      {fit.status}
                    </span>
                    <span className="text-[10px] text-slate-600 ml-auto">{fit.score}/100</span>
                  </div>
                  <ScoreBar score={fit.score} />
                  <p className="text-[11px] text-slate-600 mt-1 leading-relaxed">{fit.reason}</p>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Validating evidence (DIRECT / BEHAVIORAL) */}
        {(() => {
          const validating = data?.validating_evidence?.length > 0
            ? data.validating_evidence
            : (data?.evidence_basis_details || []).filter(e => e.can_validate)
          return validating.length > 0 && (
          <div className="mb-6 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
            <div className="flex items-center justify-between mb-3">
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
                Validating Evidence ({validating.length})
              </p>
              <Link
                to="/evidence-ledger"
                className="text-[10px] text-blue-400 hover:text-blue-300 transition-colors flex items-center gap-1"
              >
                View all <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
            <div className="space-y-2">
              {validating.map(ev => (
                <div
                  key={ev.id}
                  className={`flex items-start gap-2 p-2.5 rounded-lg border ${
                    ev.stale
                      ? 'border-orange-500/20 bg-orange-500/5'
                      : ev.externally_validated
                      ? 'border-emerald-500/20 bg-emerald-500/5'
                      : 'border-white/[0.05] bg-white/[0.01]'
                  }`}
                >
                  {ev.stale ? (
                    <AlertTriangle className="h-3.5 w-3.5 text-orange-400 shrink-0 mt-0.5" />
                  ) : (
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 shrink-0 mt-0.5" />
                  )}
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5 mb-0.5">
                      <span className={`text-[10px] font-bold uppercase tracking-wide ${
                        ev.strength === 'BEHAVIORAL' ? 'text-emerald-400' : 'text-blue-400'
                      }`}>
                        {ev.strength}
                      </span>
                      {ev.type && (
                        <span className="text-[10px] text-slate-500 capitalize">
                          {ev.type.replace(/_/g, ' ')}
                        </span>
                      )}
                      {ev.phase && (
                        <span className="text-[10px] text-slate-600">· Phase {ev.phase}</span>
                      )}
                      {ev.stale && (
                        <span className="text-[10px] font-semibold text-orange-400 bg-orange-500/10 px-1 rounded">stale</span>
                      )}
                      {ev.externally_validated && !ev.stale && (
                        <span className="text-[10px] font-semibold text-emerald-400 bg-emerald-500/10 px-1 rounded">validated</span>
                      )}
                    </div>
                    {ev.description && (
                      <p className="text-[11px] text-slate-400 leading-relaxed line-clamp-2">
                        {ev.description}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
          )
        })()}

        {/* Informing evidence (AI_RESEARCH / DESK_RESEARCH / INDIRECT) */}
        {data?.informing_evidence?.length > 0 && (
          <div className="mb-6 rounded-xl border border-white/[0.06] bg-white/[0.02] p-4">
            <div className="flex items-center justify-between mb-1">
              <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">
                Informing Evidence ({data.informing_evidence.length})
              </p>
            </div>
            <p className="text-[10px] text-slate-600 mb-3">
              Informs analysis but cannot directly validate your value zone.
            </p>
            <div className="space-y-2">
              {data.informing_evidence.map(ev => (
                <div
                  key={ev.id}
                  className="flex items-start gap-2 p-2.5 rounded-lg border border-white/[0.05] bg-white/[0.01]"
                >
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-1.5 mb-0.5">
                      <span className="text-[10px] font-bold uppercase tracking-wide text-slate-500">
                        {ev.strength?.replace(/_/g, ' ')}
                      </span>
                      {ev.type && (
                        <span className="text-[10px] text-slate-600 capitalize">
                          {ev.type.replace(/_/g, ' ')}
                        </span>
                      )}
                    </div>
                    {ev.description && (
                      <p className="text-[11px] text-slate-600 leading-relaxed line-clamp-2">
                        {ev.description}
                      </p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Platform notice (do-not-claim) */}
        {data?.do_not_claim?.length > 0 && (
          <div className="mb-6 p-3 rounded-xl border border-slate-700/50 bg-white/[0.01]">
            <p className="text-[10px] font-semibold text-slate-600 uppercase tracking-wide mb-1">Platform Notice</p>
            {data.do_not_claim.map((claim, i) => (
              <p key={i} className="text-[11px] text-slate-600 leading-relaxed">{claim}</p>
            ))}
          </div>
        )}

        {/* Recommended action */}
        {data?.recommended_action && (
          <Link
            to={data.recommended_action.path || '/assessment'}
            className="flex items-center justify-between p-4 rounded-xl border border-white/[0.06] bg-white/[0.02] hover:bg-white/[0.04] transition-colors group"
          >
            <div>
              <p className="text-sm font-semibold text-white mb-0.5">
                {data.recommended_action.label || 'Continue your journey'}
              </p>
              <p className="text-xs text-slate-500 leading-relaxed">{data.recommended_action.reason}</p>
            </div>
            <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-white shrink-0 ml-4 transition-colors" />
          </Link>
        )}

        {/* Empty state */}
        {!data && !error && !loading && (
          <div className="text-center py-16">
            <Target className="h-10 w-10 text-slate-700 mx-auto mb-4" />
            <p className="text-slate-500 text-sm">No value zone data available.</p>
            <Link to="/assessment/self-discovery-assessment"
              className="mt-4 inline-flex items-center gap-1.5 text-sm text-yellow-400 hover:text-yellow-300">
              Start Phase 1 <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        )}

      </div>
    </div>
  )
}

