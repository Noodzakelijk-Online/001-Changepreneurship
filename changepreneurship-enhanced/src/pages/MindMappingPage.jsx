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

const FLOW_COLUMNS = [
  {
    id: 'founder',
    title: 'Founder base',
    subtitle: 'Who is building',
    nodeIds: ['founder_profile'],
  },
  {
    id: 'thesis',
    title: 'Venture thesis',
    subtitle: 'What exists and why',
    nodeIds: ['venture_concept', 'problem'],
  },
  {
    id: 'market',
    title: 'Market proof',
    subtitle: 'Who cares and what is validated',
    nodeIds: ['target_customer', 'value_proposition', 'market_verdict'],
  },
  {
    id: 'system',
    title: 'Operating system',
    subtitle: 'How the venture can run',
    types: ['BUSINESS_PILLAR'],
  },
]

function FlowBlock({ node, selected, onSelect, incomingCount, outgoingCount }) {
  const typeCfg = NODE_TYPE_CONFIG[node.type] || { icon: Circle, color: 'indigo' }
  const c = COLOR_CLASSES[typeCfg.color] || COLOR_CLASSES.indigo
  const Icon = typeCfg.icon
  const badgeClass = STATUS_BADGE[node.status] || STATUS_BADGE.MISSING
  const isBlocked = node.status === 'BLOCKED'
  const isMissing = node.status === 'MISSING' || !node.value

  return (
    <button
      onClick={() => onSelect(node)}
      className={`relative w-full text-left rounded-xl border p-3 transition-all ${
        selected
          ? 'ring-2 ring-cyan-400/50 border-cyan-400/30 bg-cyan-500/10'
          : `${c.border} ${c.bg} hover:bg-white/[0.045]`
      }`}
    >
      <div className="flex items-start gap-2.5">
        <div className={`mt-0.5 rounded-lg p-2 ${c.icon} bg-black/20 border border-white/8`}>
          <Icon className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-1.5 mb-1 flex-wrap">
            <p className="text-[11px] font-bold text-slate-300 uppercase tracking-wider">{node.label}</p>
            <span className={`text-[9px] font-semibold px-1.5 py-0.5 rounded border ${badgeClass}`}>
              {node.status}
            </span>
          </div>
          <p className={`text-xs leading-relaxed ${isMissing ? 'text-slate-500 italic' : 'text-white'}`}>
            {node.value || node.missing?.[0] || 'Not defined yet.'}
          </p>
          {(incomingCount > 0 || outgoingCount > 0) && (
            <div className="mt-2 flex items-center gap-2 text-[10px] text-slate-600">
              {incomingCount > 0 && <span>{incomingCount} in</span>}
              {outgoingCount > 0 && <span>{outgoingCount} out</span>}
            </div>
          )}
        </div>
      </div>
      {isBlocked && (
        <div className="absolute -top-2 -right-2 rounded-full bg-red-500/15 border border-red-500/30 p-1">
          <Lock className="h-3 w-3 text-red-300" />
        </div>
      )}
    </button>
  )
}

function FlowArrow({ vertical = false }) {
  return vertical ? (
    <div className="flex justify-center py-1">
      <div className="h-6 w-px bg-gradient-to-b from-cyan-500/60 to-indigo-500/20 relative">
        <div className="absolute -bottom-1 left-1/2 -translate-x-1/2 h-2 w-2 rotate-45 border-b border-r border-cyan-400/60" />
      </div>
    </div>
  ) : (
    <div className="hidden lg:flex items-center justify-center px-1">
      <div className="w-8 h-px bg-gradient-to-r from-cyan-500/60 to-indigo-500/20 relative">
        <div className="absolute -right-1 -top-[3px] h-2 w-2 rotate-45 border-t border-r border-cyan-400/60" />
      </div>
    </div>
  )
}

function VentureFlowchart({ nodes, edges, selectedNode, onSelectNode }) {
  const nodeMap = Object.fromEntries(nodes.map(n => [n.id, n]))
  const usedIds = new Set()
  const columns = FLOW_COLUMNS.map(column => {
    const columnNodes = nodes.filter(node => {
      const byId = column.nodeIds?.includes(node.id)
      const byType = column.types?.includes(node.type)
      if (byId || byType) {
        usedIds.add(node.id)
        return true
      }
      return false
    })
    return { ...column, nodes: columnNodes }
  })

  const remainingCore = nodes.filter(n => CORE_TYPES.has(n.type) && !usedIds.has(n.id))
  if (remainingCore.length > 0) {
    columns.push({
      id: 'other',
      title: 'Other venture nodes',
      subtitle: 'Additional mapped facts',
      nodes: remainingCore,
    })
  }

  const visibleNodeIds = new Set(columns.flatMap(c => c.nodes.map(n => n.id)))
  const coreEdges = edges.filter(e => visibleNodeIds.has(e.from) && visibleNodeIds.has(e.to))
  const evidenceEdges = edges.filter(e => e.type === 'VALIDATED_BY')
  const incomingByNode = coreEdges.reduce((acc, edge) => {
    acc[edge.to] = (acc[edge.to] || 0) + 1
    return acc
  }, {})
  const outgoingByNode = coreEdges.reduce((acc, edge) => {
    acc[edge.from] = (acc[edge.from] || 0) + 1
    return acc
  }, {})

  return (
    <div className="mb-8">
      <div className="mb-4 flex items-end justify-between gap-3">
        <div>
          <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide">Venture Flowchart</p>
          <p className="text-sm text-slate-500 mt-1">
            A 2D dependency flow: founder → thesis → market proof → operating system.
          </p>
        </div>
        <div className="hidden sm:flex items-center gap-2 text-[10px] text-slate-600">
          <span className="h-2 w-2 rounded-full bg-emerald-500" /> validated
          <span className="h-2 w-2 rounded-full bg-yellow-500" /> draft
          <span className="h-2 w-2 rounded-full bg-red-500" /> blocked
        </div>
      </div>

      <div
        data-testid="venture-flowchart-canvas"
        className="rounded-2xl border border-cyan-500/10 bg-cyan-500/[0.025] p-4 2xl:p-5"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 2xl:grid-cols-4 gap-4">
          {columns.slice(0, 4).map((column, index) => (
            <div key={column.id} className="relative min-w-0 rounded-xl border border-white/[0.06] bg-black/20 p-3">
              {index < 3 && (
                <div className="hidden 2xl:block absolute top-1/2 -right-3 z-10 h-px w-6 bg-gradient-to-r from-cyan-400/70 to-indigo-400/20">
                  <div className="absolute -right-0.5 -top-[3px] h-2 w-2 rotate-45 border-t border-r border-cyan-400/60" />
                </div>
              )}
              <div className="mb-3 flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-bold text-white">{column.title}</p>
                  <p className="text-[11px] text-slate-600">{column.subtitle}</p>
                </div>
                <span className="rounded-full border border-cyan-500/15 bg-cyan-500/5 px-2 py-0.5 text-[10px] text-cyan-300/70">
                  {index + 1}
                </span>
              </div>
              <div className="space-y-2">
                {column.nodes.length > 0 ? column.nodes.slice(0, 5).map(node => (
                  <FlowBlock
                    key={node.id}
                    node={node}
                    selected={selectedNode?.id === node.id}
                    onSelect={onSelectNode}
                    incomingCount={incomingByNode[node.id] || 0}
                    outgoingCount={outgoingByNode[node.id] || 0}
                  />
                )) : (
                  <div className="rounded-xl border border-dashed border-white/10 bg-white/[0.015] p-4 text-xs text-slate-600">
                    Not mapped yet.
                  </div>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {coreEdges.length > 0 && (
        <div className="mt-3 rounded-xl border border-white/[0.06] bg-white/[0.015] p-3">
          <p className="text-[10px] font-bold text-slate-600 uppercase tracking-wider mb-2">Dependency lanes</p>
          <div className="grid md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-2">
            {coreEdges.slice(0, 8).map(edge => {
              const rel = EDGE_LABELS[edge.type] || { label: edge.type, color: 'text-slate-400' }
              const from = nodeMap[edge.from]
              const to = nodeMap[edge.to]
              return (
                <button
                  key={edge.id}
                  onClick={() => to && onSelectNode(to)}
                  className="flex items-center gap-2 rounded-lg border border-white/[0.05] bg-black/20 px-3 py-2 text-left hover:bg-white/[0.04]"
                >
                  <span className="text-[11px] text-slate-400 truncate">{from?.label || edge.from}</span>
                  <span className={`text-[10px] font-semibold shrink-0 ${rel.color}`}>{rel.label}</span>
                  <ArrowRight className="h-3 w-3 text-slate-700 shrink-0" />
                  <span className="text-[11px] text-slate-300 truncate">{to?.label || edge.to}</span>
                </button>
              )
            })}
          </div>
        </div>
      )}

      {evidenceEdges.length > 0 && (
        <div className="mt-3 rounded-xl border border-emerald-500/10 bg-emerald-500/[0.025] p-3">
          <p className="text-[10px] font-bold text-emerald-300/80 uppercase tracking-wider mb-2">Evidence connections</p>
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-5 gap-2">
            {evidenceEdges.slice(0, 10).map(edge => {
              const evidence = nodeMap[edge.from] || nodeMap[edge.to]
              const target = nodeMap[edge.to]
              return (
                <button
                  key={edge.id}
                  onClick={() => target && onSelectNode(target)}
                  className="min-w-0 rounded-lg border border-emerald-500/10 bg-black/20 px-3 py-2 text-left hover:bg-emerald-500/5"
                >
                  <p className="text-[10px] text-emerald-300 uppercase tracking-wider">Validated by evidence</p>
                  <p className="text-xs text-slate-300 truncate mt-0.5">{target?.label || edge.to}</p>
                  {evidence?.value && <p className="text-[11px] text-slate-600 truncate mt-1">{evidence.value}</p>}
                </button>
              )
            })}
          </div>
        </div>
      )}
    </div>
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

      <div data-testid="mind-map-page-shell" className="w-full max-w-[1800px] mx-auto px-4 sm:px-6 xl:px-8 py-8">

        {/* Header */}
        <div className="flex items-center justify-between gap-4 mb-6">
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
        <div className="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_360px] 2xl:grid-cols-[minmax(0,1fr)_420px] gap-5 mb-6">
          <div className="min-w-0">
            <VentureGuidancePanel compact />
          </div>
          {/* Summary bar */}
          {data && (
            <div className="rounded-xl border border-white/[0.05] bg-white/[0.02] p-4">
              <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-600 mb-3">Map health</p>
              <div className="grid grid-cols-2 gap-3">
                <div className="flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-emerald-500" />
                  <span className="text-xs text-slate-400">{summary.validated_nodes} validated</span>
                </div>
                <div className="text-xs text-slate-600 text-right">{summary.total_nodes} total nodes</div>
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
              </div>
            </div>
          )}
        </div>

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

        {/* 2D Venture flowchart */}
        {coreNodes.length > 0 && (
          <VentureFlowchart
            nodes={nodes}
            edges={edges}
            selectedNode={selectedNode}
            onSelectNode={handleSelectNode}
          />
        )}

        {/* Evidence */}
        {evidenceNodes.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
              Evidence ({evidenceNodes.length})
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-2">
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

        {/* Competitors */}
        {competitorNodes.length > 0 && (
          <div className="mb-6">
            <p className="text-xs font-semibold text-slate-500 uppercase tracking-wide mb-2">
              Competitors ({competitorNodes.length})
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-2">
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
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-4 gap-2">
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


