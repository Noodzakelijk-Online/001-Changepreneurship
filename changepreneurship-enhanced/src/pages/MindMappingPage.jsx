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
import VentureGuidancePanel from '../components/VentureGuidancePanel'
import {
  Compass, ArrowRight, Loader2, Lock, AlertTriangle, RefreshCw,
  CheckCircle2, Circle, Target, Users, Lightbulb, Zap, TrendingUp,
  Brain, GitBranch, Info, X, ChevronRight,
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

function NodeCard({ node, selected, onSelect }) {
  const typeCfg = NODE_TYPE_CONFIG[node.type] || { icon: Circle, color: 'indigo' }
  const c = COLOR_CLASSES[typeCfg.color] || COLOR_CLASSES.indigo
  const Icon = typeCfg.icon
  const badgeClass = STATUS_BADGE[node.status] || STATUS_BADGE.MISSING

  return (
    <button
      onClick={() => onSelect(node)}
      className={`text-left w-full rounded-xl border ${c.border} ${c.bg} p-4 transition-all ${
        selected ? 'ring-2 ring-indigo-500/50' : 'hover:brightness-110'
      }`}
    >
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
        </div>
        <ChevronRight className="h-3.5 w-3.5 text-slate-600 shrink-0 mt-0.5" />
      </div>
    </button>
  )
}

function CompactNode({ node, selected, onSelect }) {
  const typeCfg = NODE_TYPE_CONFIG[node.type] || { icon: Circle, color: 'indigo' }
  const c = COLOR_CLASSES[typeCfg.color] || COLOR_CLASSES.indigo
  const Icon = typeCfg.icon
  const badgeClass = STATUS_BADGE[node.status] || STATUS_BADGE.MISSING

  return (
    <button
      onClick={() => onSelect(node)}
      className={`w-full text-left flex items-center gap-2 py-2 px-3 rounded-lg border transition-all ${
        selected
          ? 'border-indigo-500/30 bg-indigo-500/8'
          : 'border-white/[0.05] bg-white/[0.01] hover:bg-white/[0.03]'
      }`}
    >
      <Icon className={`h-3.5 w-3.5 shrink-0 ${c.icon}`} />
      <p className="text-xs text-slate-300 flex-1 min-w-0 truncate">
        {node.value ? node.value.slice(0, 80) : node.label}
      </p>
      <span className={`text-[9px] font-semibold px-1.5 py-0.5 rounded border shrink-0 ${badgeClass}`}>
        {node.status}
      </span>
    </button>
  )
}

// Edge relation labels
const EDGE_LABELS = {
  DEPENDS_ON:   { label: 'Depends on',   color: 'text-slate-400' },
  VALIDATED_BY: { label: 'Validated by', color: 'text-emerald-400' },
  GENERATED:    { label: 'Generates',    color: 'text-blue-400' },
  UNLOCKS:      { label: 'Unlocks',      color: 'text-cyan-400' },
  BLOCKS:       { label: 'Blocks',       color: 'text-red-400' },
  AFFECTS:      { label: 'Affects',      color: 'text-amber-400' },
}

function NodeInspector({ node, edges, nodes, onClose }) {
  const typeCfg = NODE_TYPE_CONFIG[node.type] || { icon: Circle, color: 'indigo' }
  const c = COLOR_CLASSES[typeCfg.color] || COLOR_CLASSES.indigo
  const Icon = typeCfg.icon
  const badgeClass = STATUS_BADGE[node.status] || STATUS_BADGE.MISSING

  // Build relation list: edges where this node is 'from' (outgoing) or 'to' (incoming)
  const outgoing = edges.filter(e => e.from === node.id)
  const incoming = edges.filter(e => e.to === node.id)

  // Downstream nodes affected by this node
  const downstreamIds = new Set(outgoing.map(e => e.to))
  const nodeMap = Object.fromEntries(nodes.map(n => [n.id, n]))

  return (
    <div className="fixed inset-y-0 right-0 w-80 max-w-full bg-[#0d0d14] border-l border-white/[0.08] z-50 flex flex-col shadow-2xl">
      {/* Header */}
      <div className={`flex items-start gap-3 p-4 border-b border-white/[0.06] ${c.bg}`}>
        <div className={`p-1.5 rounded-lg shrink-0 ${c.icon}`}>
          <Icon className="h-4 w-4" />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-bold text-white">{node.label}</p>
          <span className={`text-[10px] font-semibold px-1.5 py-0.5 rounded border ${badgeClass}`}>
            {node.status}
          </span>
        </div>
        <button
          onClick={onClose}
          className="text-slate-600 hover:text-slate-400 shrink-0"
          aria-label="Close inspector"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Source */}
        {node.source && (
          <div>
            <p className="text-[10px] font-bold text-slate-600 uppercase tracking-wider mb-1">Source</p>
            <p className="text-xs text-slate-400">
              {node.source.kind}
              {node.source.field ? ` · ${node.source.field}` : ''}
              {node.source.id ? ` #${node.source.id}` : ''}
            </p>
          </div>
        )}

        {/* Confidence */}
        {node.confidence != null && (
          <div>
            <p className="text-[10px] font-bold text-slate-600 uppercase tracking-wider mb-1">Confidence</p>
            <div className="flex items-center gap-2">
              <div className="flex-1 h-1.5 bg-white/5 rounded-full overflow-hidden">
                <div
                  className={`h-full rounded-full ${
                    node.confidence >= 70 ? 'bg-emerald-500' :
                    node.confidence >= 40 ? 'bg-yellow-500' : 'bg-red-500/60'
                  }`}
                  style={{ width: `${node.confidence}%` }}
                />
              </div>
              <span className="text-xs text-slate-500 tabular-nums w-8">{node.confidence}%</span>
            </div>
          </div>
        )}

        {/* Value */}
        {node.value && (
          <div>
            <p className="text-[10px] font-bold text-slate-600 uppercase tracking-wider mb-1">Detail</p>
            <p className="text-xs text-slate-300 leading-relaxed">{node.value}</p>
          </div>
        )}

        {/* Evidence backing */}
        {node.evidence_ids?.length > 0 && (
          <div>
            <p className="text-[10px] font-bold text-slate-600 uppercase tracking-wider mb-1">
              Evidence Backing ({node.evidence_ids.length})
            </p>
            <div className="space-y-1">
              {node.evidence_ids.map(eid => {
                const evNode = nodeMap[`evidence_${eid}`]
                return (
                  <p key={eid} className="text-[11px] text-slate-400 flex items-start gap-1">
                    <CheckCircle2 className="h-3 w-3 text-emerald-500 shrink-0 mt-0.5" />
                    {evNode?.value ? evNode.value.slice(0, 100) : `Evidence #${eid}`}
                  </p>
                )
              })}
            </div>
          </div>
        )}

        {/* Missing items */}
        {node.missing?.length > 0 && (
          <div>
            <p className="text-[10px] font-bold text-slate-600 uppercase tracking-wider mb-1">Missing</p>
            <ul className="space-y-1">
              {node.missing.map((m, i) => (
                <li key={i} className="text-[11px] text-amber-400 flex items-start gap-1.5">
                  <AlertTriangle className="h-3 w-3 shrink-0 mt-0.5" />
                  {m}
                </li>
              ))}
            </ul>
          </div>
        )}

        {/* Relations */}
        {(outgoing.length > 0 || incoming.length > 0) && (
          <div>
            <p className="text-[10px] font-bold text-slate-600 uppercase tracking-wider mb-2">Relations</p>
            <div className="space-y-1.5">
              {outgoing.map(e => {
                const rel = EDGE_LABELS[e.type] || { label: e.type, color: 'text-slate-400' }
                const target = nodeMap[e.to]
                return (
                  <div key={e.id} className="flex items-center gap-1.5 text-[11px]">
                    <span className="text-slate-600">→</span>
                    <span className={rel.color}>{rel.label}</span>
                    <span className="text-slate-400 truncate">{target?.label || e.to}</span>
                    {e.strength && (
                      <span className="text-slate-600 text-[9px]">({e.strength})</span>
                    )}
                  </div>
                )
              })}
              {incoming.map(e => {
                const rel = EDGE_LABELS[e.type] || { label: e.type, color: 'text-slate-400' }
                const src = nodeMap[e.from]
                return (
                  <div key={e.id} className="flex items-center gap-1.5 text-[11px]">
                    <span className="text-slate-600">←</span>
                    <span className="text-slate-500">{rel.label}</span>
                    <span className="text-slate-400 truncate">{src?.label || e.from}</span>
                  </div>
                )
              })}
            </div>
          </div>
        )}

        {/* Downstream affected */}
        {downstreamIds.size > 0 && (
          <div>
            <p className="text-[10px] font-bold text-slate-600 uppercase tracking-wider mb-1">
              Affects downstream
            </p>
            <div className="space-y-1">
              {[...downstreamIds].map(did => {
                const dn = nodeMap[did]
                if (!dn) return null
                return (
                  <p key={did} className="text-[11px] text-slate-500 flex items-center gap-1">
                    <ArrowRight className="h-3 w-3 shrink-0" />
                    {dn.label}
                    <span className={`text-[9px] px-1 rounded ${STATUS_BADGE[dn.status] || STATUS_BADGE.MISSING}`}>
                      {dn.status}
                    </span>
                  </p>
                )
              })}
            </div>
          </div>
        )}

        {/* CTA */}
        {node.cta && (
          <Link
            to={node.cta.path}
            className="flex items-center justify-between p-3 rounded-lg border border-indigo-500/20 bg-indigo-500/8 hover:bg-indigo-500/12 transition-colors"
          >
            <span className="text-xs font-semibold text-indigo-300">{node.cta.label}</span>
            <ArrowRight className="h-3.5 w-3.5 text-indigo-400 shrink-0" />
          </Link>
        )}
      </div>
    </div>
  )
}

export default function MindMappingPage() {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [error, setError] = useState(null)
  const [selectedNode, setSelectedNode] = useState(null)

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
  const edges = data?.edges || []
  const summary = data?.summary || {}
  const recommendedAction = data?.recommended_action
  const recentChanges = data?.recent_changes || []
  const coreNodes = nodes.filter(n => CORE_TYPES.has(n.type))
  const evidenceNodes = nodes.filter(n => n.type === 'EVIDENCE')
  const competitorNodes = nodes.filter(n => n.type === 'COMPETITOR')
  const assumptionNodes = nodes.filter(n => n.type === 'ASSUMPTION')
  const blockerNodes = nodes.filter(n => n.type === 'BLOCKER')

  function handleSelectNode(node) {
    setSelectedNode(prev => (prev?.id === node.id ? null : node))
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      {/* Node inspector overlay */}
      {selectedNode && (
        <NodeInspector
          node={selectedNode}
          edges={edges}
          nodes={nodes}
          onClose={() => setSelectedNode(null)}
        />
      )}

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

        {/* P4-2: Guidance panel — compact, same source as dashboard */}
        <div className="mb-6">
          <VentureGuidancePanel compact />
        </div>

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

        {/* Recent changes / impact warnings */}
        {recentChanges.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">Recent Changes</p>
            <div className="space-y-2">
              {recentChanges.map((change, i) => (
                <div key={i} className={`flex items-start gap-2 p-3 rounded-lg border ${
                  change.severity === 'WARNING'
                    ? 'border-orange-500/20 bg-orange-500/5'
                    : 'border-amber-500/20 bg-amber-500/5'
                }`}>
                  <AlertTriangle className={`h-3.5 w-3.5 shrink-0 mt-0.5 ${
                    change.severity === 'WARNING' ? 'text-orange-400' : 'text-amber-400'
                  }`} />
                  <div>
                    <p className="text-xs font-semibold text-slate-200">{change.message}</p>
                    {change.detail && (
                      <p className="text-[11px] text-slate-500 mt-0.5">{change.detail}</p>
                    )}
                  </div>
                </div>
              ))}
            </div>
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
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-3">
              Venture Nodes
              <span className="ml-2 font-normal text-slate-700">click to inspect</span>
            </p>
            <div className="grid sm:grid-cols-2 gap-3">
              {coreNodes.map(node => (
                <NodeCard
                  key={node.id}
                  node={node}
                  selected={selectedNode?.id === node.id}
                  onSelect={handleSelectNode}
                />
              ))}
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
              {evidenceNodes.map(n => (
                <CompactNode
                  key={n.id}
                  node={n}
                  selected={selectedNode?.id === n.id}
                  onSelect={handleSelectNode}
                />
              ))}
            </div>
          </div>
        )}

        {/* Edge relations */}
        {edges.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
              Relations ({edges.length})
            </p>
            <div className="rounded-xl border border-white/[0.05] bg-white/[0.01] p-3 space-y-1.5">
              {edges.slice(0, 20).map(edge => {
                const rel = EDGE_LABELS[edge.type] || { label: edge.type, color: 'text-slate-400' }
                return (
                  <div key={edge.id} className="flex items-center gap-2 text-[11px]">
                    <span className="text-slate-600 w-28 truncate">{edge.from.replace(/_\d+$/, '')}</span>
                    <span className={`font-medium ${rel.color}`}>{rel.label}</span>
                    <span className="text-slate-500 flex-1 truncate">{edge.to.replace(/_\d+$/, '')}</span>
                    {edge.strength && (
                      <span className="text-slate-700 text-[9px]">{edge.strength}</span>
                    )}
                  </div>
                )
              })}
              {edges.length > 20 && (
                <p className="text-[10px] text-slate-700 mt-1">+{edges.length - 20} more relations</p>
              )}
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
              {competitorNodes.map(n => (
                <CompactNode
                  key={n.id}
                  node={n}
                  selected={selectedNode?.id === n.id}
                  onSelect={handleSelectNode}
                />
              ))}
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
              {assumptionNodes.map(n => (
                <CompactNode
                  key={n.id}
                  node={n}
                  selected={selectedNode?.id === n.id}
                  onSelect={handleSelectNode}
                />
              ))}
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


