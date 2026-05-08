/**
 * MindMappingPage — Venture Dependency Graph
 *
 * Reads from canonical GET /api/v1/mind-map.
 * Shows nodes (venture entities), edges (relationships), gaps, and recommended action.
 * No local state decisions — all statuses come from backend VentureState + EvidenceLedger.
 */
import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../services/api'
import {
  Compass, ArrowRight, Loader2, Lock, AlertTriangle, RefreshCw,
  CheckCircle2, Circle, Target, Users, Lightbulb, Zap, TrendingUp,
  Brain, GitBranch, Info,
} from 'lucide-react'

// ── Node type → icon + color ──────────────────────────────────────────────────
const NODE_TYPE_CONFIG = {
  FOUNDER_PROFILE:   { icon: Brain,     color: 'indigo'  },
  VENTURE_CONCEPT:   { icon: Lightbulb, color: 'yellow'  },
  PROBLEM:           { icon: Target,    color: 'red'     },
  TARGET_CUSTOMER:   { icon: Users,     color: 'blue'    },
  VALUE_PROPOSITION: { icon: Zap,       color: 'purple'  },
  MARKET_VERDICT:    { icon: TrendingUp,color: 'emerald' },
  BUSINESS_PILLAR:   { icon: GitBranch, color: 'cyan'    },
  EVIDENCE:          { icon: CheckCircle2, color: 'emerald' },
  COMPETITOR:        { icon: Target,    color: 'orange'  },
  ASSUMPTION:        { icon: Info,      color: 'yellow'  },
  BLOCKER:           { icon: Lock,      color: 'red'     },
}

const COLOR_CLASSES = {
  indigo:  { border: 'border-indigo-500/20',  bg: 'bg-indigo-500/8',  icon: 'text-indigo-400',  dot: 'bg-indigo-500'  },
  yellow:  { border: 'border-yellow-500/20',  bg: 'bg-yellow-500/8',  icon: 'text-yellow-400',  dot: 'bg-yellow-500'  },
  red:     { border: 'border-red-500/20',     bg: 'bg-red-500/5',     icon: 'text-red-400',     dot: 'bg-red-500'     },
  blue:    { border: 'border-blue-500/20',    bg: 'bg-blue-500/5',    icon: 'text-blue-400',    dot: 'bg-blue-500'    },
  purple:  { border: 'border-purple-500/20',  bg: 'bg-purple-500/5',  icon: 'text-purple-400',  dot: 'bg-purple-500'  },
  emerald: { border: 'border-emerald-500/20', bg: 'bg-emerald-500/5', icon: 'text-emerald-400', dot: 'bg-emerald-500' },
  cyan:    { border: 'border-cyan-500/20',    bg: 'bg-cyan-500/5',    icon: 'text-cyan-400',    dot: 'bg-cyan-500'    },
  orange:  { border: 'border-orange-500/20',  bg: 'bg-orange-500/5',  icon: 'text-orange-400',  dot: 'bg-orange-500'  },
}

const STATUS_BADGE = {
  VALIDATED: 'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
  APPROVED:  'text-emerald-400 bg-emerald-500/10 border-emerald-500/20',
  DRAFT:     'text-yellow-400 bg-yellow-500/10 border-yellow-500/20',
  ASSUMED:   'text-amber-400 bg-amber-500/10 border-amber-500/20',
  BLOCKED:   'text-red-400 bg-red-500/10 border-red-500/20',
  STALE:     'text-orange-400 bg-orange-500/10 border-orange-500/20',
  MISSING:   'text-slate-500 bg-white/5 border-white/10',
}

// Core nodes shown prominently; evidence/competitors/assumptions shown compactly
const CORE_TYPES = new Set([
  'FOUNDER_PROFILE', 'VENTURE_CONCEPT', 'PROBLEM',
  'TARGET_CUSTOMER', 'VALUE_PROPOSITION', 'MARKET_VERDICT', 'BUSINESS_PILLAR',
])

function NodeCard({ node }) {
  const typeCfg = NODE_TYPE_CONFIG[node.type] || { icon: Circle, color: 'indigo' }
  const c = COLOR_CLASSES[typeCfg.color] || COLOR_CLASSES.indigo
  const Icon = typeCfg.icon
  const badgeClass = STATUS_BADGE[node.status] || STATUS_BADGE.MISSING

  return (
    <div className={`rounded-xl border ${c.border} ${c.bg} p-4`}>
      <div className="flex items-start gap-3">
        <div className={`p-1.5 rounded-lg shrink-0 ${c.icon}`}>
          <Icon className="h-3.5 w-3.5" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <p className="text-xs font-bold text-slate-400 uppercase tracking-wider">{node.label}</p>
            <span className={`text-[10px] font-semibold px-1.5 py-0.5 rounded border ${badgeClass}`}>
              {node.status}
            </span>
          </div>
          {node.value ? (
            <p className="text-xs text-white leading-relaxed line-clamp-3">{node.value}</p>
          ) : (
            <p className="text-[11px] text-slate-600 italic leading-relaxed">
              {node.missing?.[0] || 'Not yet defined.'}
            </p>
          )}
          {node.cta && (
            <Link to={node.cta.path}
              className="mt-2 inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-white transition-colors">
              {node.cta.label} <ArrowRight className="h-3 w-3" />
            </Link>
          )}
        </div>
      </div>
    </div>
  )
}

function CompactNode({ node }) {
  const typeCfg = NODE_TYPE_CONFIG[node.type] || { icon: Circle, color: 'indigo' }
  const c = COLOR_CLASSES[typeCfg.color] || COLOR_CLASSES.indigo
  const Icon = typeCfg.icon
  const badgeClass = STATUS_BADGE[node.status] || STATUS_BADGE.MISSING

  return (
    <div className="flex items-center gap-2 py-2 px-3 rounded-lg border border-white/[0.05] bg-white/[0.01]">
      <Icon className={`h-3.5 w-3.5 shrink-0 ${c.icon}`} />
      <p className="text-xs text-slate-300 flex-1 min-w-0 truncate">
        {node.value ? node.value.slice(0, 80) : node.label}
      </p>
      <span className={`text-[9px] font-semibold px-1.5 py-0.5 rounded border shrink-0 ${badgeClass}`}>
        {node.status}
      </span>
    </div>
  )
}

export default function MindMappingPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState(null)

  const fetchMindMap = useCallback(async (force = false) => {
    if (force) setRefreshing(true)
    else setLoading(true)
    setError(null)
    try {
      const endpoint = force ? '/v1/mind-map/refresh' : '/v1/mind-map'
      const res = await apiService.request(endpoint, { method: force ? 'POST' : 'GET' })
      if (res.success) {
        setData(res.data)
      } else {
        setError(res.error || 'Failed to load Mind Map.')
      }
    } catch {
      setError('Unable to reach the server. Please try again.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [])

  useEffect(() => { fetchMindMap() }, [fetchMindMap])

  if (loading) {
    return (
      <div className="min-h-screen bg-[#0a0a0f] text-white flex items-center justify-center">
        <Loader2 className="h-6 w-6 text-slate-500 animate-spin" />
      </div>
    )
  }

  const nodes = data?.nodes || []
  const summary = data?.summary || {}
  const recommendedAction = data?.recommended_action
  const coreNodes = nodes.filter(n => CORE_TYPES.has(n.type))
  const evidenceNodes = nodes.filter(n => n.type === 'EVIDENCE')
  const competitorNodes = nodes.filter(n => n.type === 'COMPETITOR')
  const assumptionNodes = nodes.filter(n => n.type === 'ASSUMPTION')
  const blockerNodes = nodes.filter(n => n.type === 'BLOCKER')

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-3xl mx-auto px-4 py-10">

        {/* Header */}
        <div className="flex items-center justify-between mb-6">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-indigo-500/10 border border-indigo-500/20 p-2.5">
              <Compass className="h-5 w-5 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">Venture Map</h1>
              <p className="text-sm text-slate-500">Your venture dependency graph — what exists, what is missing, what is stale</p>
            </div>
          </div>
          <button
            onClick={() => fetchMindMap(true)}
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

        {/* Summary bar */}
        {data && (
          <div className="flex flex-wrap items-center gap-4 mb-6 p-4 rounded-xl border border-white/[0.05] bg-white/[0.02]">
            <div className="flex items-center gap-1.5">
              <span className="h-2 w-2 rounded-full bg-emerald-500" />
              <span className="text-xs text-slate-400">{summary.validated_nodes} validated</span>
            </div>
            {summary.blocked_nodes > 0 && (
              <div className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-red-500" />
                <span className="text-xs text-slate-400">{summary.blocked_nodes} blocked</span>
              </div>
            )}
            {summary.stale_nodes > 0 && (
              <div className="flex items-center gap-1.5">
                <span className="h-2 w-2 rounded-full bg-orange-500" />
                <span className="text-xs text-slate-400">{summary.stale_nodes} stale</span>
              </div>
            )}
            <span className="text-xs text-slate-600 ml-auto">{summary.total_nodes} total nodes</span>
          </div>
        )}

        {/* Critical gap */}
        {summary.critical_gap && (
          <div className="mb-6 p-4 rounded-xl border border-amber-500/20 bg-amber-500/5 flex items-start gap-3">
            <AlertTriangle className="h-4 w-4 text-amber-400 shrink-0 mt-0.5" />
            <p className="text-xs text-amber-300 leading-relaxed">{summary.critical_gap}</p>
          </div>
        )}

        {/* Active blockers */}
        {blockerNodes.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">Active Blockers</p>
            <div className="space-y-2">
              {blockerNodes.map(n => (
                <div key={n.id} className="flex items-start gap-2 p-3 rounded-lg border border-red-500/20 bg-red-500/5">
                  <Lock className="h-3.5 w-3.5 text-red-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="text-xs font-semibold text-red-300">{n.label}</p>
                    {n.value && <p className="text-[11px] text-slate-500 mt-0.5">{n.value}</p>}
                    {n.missing?.[0] && (
                      <p className="text-[11px] text-slate-500 mt-0.5">Unlock: {n.missing[0]}</p>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Core nodes */}
        {coreNodes.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-3">Venture Nodes</p>
            <div className="grid sm:grid-cols-2 gap-3">
              {coreNodes.map(node => <NodeCard key={node.id} node={node} />)}
            </div>
          </div>
        )}

        {/* Evidence */}
        {evidenceNodes.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
              Evidence ({evidenceNodes.length})
            </p>
            <div className="space-y-1">
              {evidenceNodes.map(n => <CompactNode key={n.id} node={n} />)}
            </div>
          </div>
        )}

        {/* Competitors */}
        {competitorNodes.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
              Competitors ({competitorNodes.length})
            </p>
            <div className="space-y-1">
              {competitorNodes.map(n => <CompactNode key={n.id} node={n} />)}
            </div>
          </div>
        )}

        {/* Assumptions */}
        {assumptionNodes.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
              Assumptions ({assumptionNodes.length})
            </p>
            <div className="space-y-1">
              {assumptionNodes.map(n => <CompactNode key={n.id} node={n} />)}
            </div>
          </div>
        )}

        {/* Recommended action */}
        {recommendedAction && (
          <Link
            to={recommendedAction.path || '/assessment'}
            className="flex items-center justify-between p-4 rounded-xl border border-white/[0.06] bg-white/[0.02] hover:bg-white/[0.04] transition-colors group"
          >
            <div>
              <p className="text-sm font-semibold text-white mb-0.5">Next step</p>
              <p className="text-xs text-slate-500 leading-relaxed">{recommendedAction.reason}</p>
            </div>
            <ArrowRight className="h-4 w-4 text-slate-500 group-hover:text-white shrink-0 ml-4 transition-colors" />
          </Link>
        )}

        {/* Empty state */}
        {nodes.length === 0 && !error && !loading && (
          <div className="text-center py-16">
            <Compass className="h-10 w-10 text-slate-700 mx-auto mb-4" />
            <p className="text-slate-500 text-sm">No venture data yet.</p>
            <Link to="/assessment/self-discovery-assessment"
              className="mt-4 inline-flex items-center gap-1.5 text-sm text-indigo-400 hover:text-indigo-300">
              Start Phase 1 <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        )}

      </div>
    </div>
  )
}


