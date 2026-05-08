/**
 * MindMappingPage — Idea Exploration Hub
 * Visualises the venture concept map: problem, solution, users, differentiators.
 * Pulls from Idea Discovery + Business Pillars assessment data.
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../services/api'
import { useVentureState } from '../contexts/VentureStateContext'
import { Compass, ArrowRight, Loader2, CheckCircle2, Lock, Lightbulb, Users, Zap, Target, TrendingUp, Brain } from 'lucide-react'

const NODE_TYPES = [
  { id: 'problem',        label: 'Core Problem',       icon: Target,    color: 'red',     desc: 'The specific painful problem your venture solves.' },
  { id: 'solution',       label: 'Solution Concept',   icon: Lightbulb, color: 'yellow',  desc: 'Your proposed solution — what you are actually building.' },
  { id: 'customer',       label: 'Target Customer',    icon: Users,     color: 'blue',    desc: 'Who experiences this problem most acutely and will pay to solve it.' },
  { id: 'differentiator', label: 'Unfair Advantage',   icon: Zap,       color: 'purple',  desc: 'Why you can win — what competitors cannot easily replicate.' },
  { id: 'outcome',        label: 'Desired Outcome',    icon: TrendingUp,color: 'emerald', desc: "The measurable change in the customer's life after using your product." },
  { id: 'founder_fit',    label: 'Founder–Problem Fit',icon: Brain,     color: 'indigo',  desc: 'Why YOU are the right person to solve this problem right now.' },
]

const COLOR = {
  red:     { border: 'border-red-500/20',    bg: 'bg-red-500/5',     icon: 'text-red-400 bg-red-500/10',      dot: 'bg-red-500'     },
  yellow:  { border: 'border-yellow-500/20', bg: 'bg-yellow-500/5',  icon: 'text-yellow-400 bg-yellow-500/10',dot: 'bg-yellow-500'  },
  blue:    { border: 'border-blue-500/20',   bg: 'bg-blue-500/5',    icon: 'text-blue-400 bg-blue-500/10',    dot: 'bg-blue-500'    },
  purple:  { border: 'border-purple-500/20', bg: 'bg-purple-500/5',  icon: 'text-purple-400 bg-purple-500/10',dot: 'bg-purple-500'  },
  emerald: { border: 'border-emerald-500/20',bg: 'bg-emerald-500/5', icon: 'text-emerald-400 bg-emerald-500/10',dot: 'bg-emerald-500'},
  indigo:  { border: 'border-indigo-500/20', bg: 'bg-indigo-500/5',  icon: 'text-indigo-400 bg-indigo-500/10',dot: 'bg-indigo-500'  },
}

function IdeaNode({ node, value, locked }) {
  const c = COLOR[node.color]
  const Icon = node.icon

  return (
    <div className={`rounded-2xl border ${c.border} ${c.bg} p-4 relative`}>
      {locked && (
        <div className="absolute inset-0 rounded-2xl bg-[#0a0a0f]/70 flex items-center justify-center backdrop-blur-[1px]">
          <div className="flex items-center gap-1.5 text-xs text-slate-600">
            <Lock className="h-3.5 w-3.5" />
            <span>Complete Phase 2 to unlock</span>
          </div>
        </div>
      )}
      <div className="flex items-start gap-3">
        <div className={`p-2 rounded-lg shrink-0 ${c.icon}`}>
          <Icon className="h-4 w-4" />
        </div>
        <div className="min-w-0">
          <p className="text-xs font-bold text-slate-400 uppercase tracking-wider mb-1">{node.label}</p>
          {value ? (
            <p className="text-sm text-white leading-relaxed">{value}</p>
          ) : (
            <p className="text-xs text-slate-600 italic leading-relaxed">{node.desc}</p>
          )}
        </div>
      </div>
    </div>
  )
}

export default function MindMappingPage() {
  const { phaseGates } = useVentureState()
  const [venture, setVenture] = useState(null)
  const [loadingVenture, setLoadingVenture] = useState(true)

  useEffect(() => {
    apiService.request('/v1/ventures/active').then(res => {
      if (res.success) setVenture(res.data?.venture || res.data || null)
    }).catch(() => {}).finally(() => setLoadingVenture(false))
  }, [])

  const gDone = (key) => {
    const g = phaseGates?.[key]
    return g && (g.status === 'VALIDATED_COMPLETE' || g.compat_status === 'COMPLETED' || g.status === 'DRAFT_COMPLETE')
  }
  const p2Done = gDone('idea_discovery')
  const p1Done = gDone('self_discovery')

  // Extract concept data from venture profile if available
  const concept = venture?.concept || venture?.idea_concept || null
  const ventureDesc = venture?.description || venture?.concept_description || null

  // Build node values from available data
  const nodeValues = {
    problem:        ventureDesc || concept || null,
    solution:       venture?.solution || venture?.product_concept || null,
    customer:       venture?.target_market || venture?.primary_customer || null,
    differentiator: venture?.unique_value || venture?.competitive_advantage || null,
    outcome:        venture?.success_metric || null,
    founder_fit:    p1Done ? 'Mapped in Self Discovery — view your Founder Readiness Profile.' : null,
  }

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-3xl mx-auto px-4 py-10">

        {/* Header */}
        <div className="flex items-center gap-3 mb-2">
          <div className="rounded-xl bg-indigo-500/10 border border-indigo-500/20 p-2.5">
            <Compass className="h-5 w-5 text-indigo-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Idea Map</h1>
            <p className="text-sm text-slate-500">Your venture concept broken into its core building blocks</p>
          </div>
        </div>

        {/* Venture name */}
        {!loadingVenture && venture?.name && (
          <p className="text-xs text-slate-600 mb-8 ml-14">
            Venture: <span className="text-slate-400">{venture.name}</span>
          </p>
        )}

        {/* Gate: need Phase 2 */}
        {!p2Done && (
          <div className="mb-6 p-4 rounded-xl border border-yellow-500/20 bg-yellow-500/5 flex items-start gap-3">
            <Lock className="h-4 w-4 text-yellow-400 shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold text-yellow-300 mb-0.5">Complete Phase 2 to fill your Idea Map</p>
              <p className="text-xs text-slate-500 leading-relaxed mb-3">
                The Idea Discovery assessment defines your problem, solution, target customer, and differentiator. 
                These form the nodes of your map.
              </p>
              <Link to="/assessment/idea-discovery"
                className="inline-flex items-center gap-1.5 text-xs font-medium text-yellow-300 hover:text-yellow-200 transition-colors">
                Go to Phase 2 — Idea Discovery <ArrowRight className="h-3.5 w-3.5" />
              </Link>
            </div>
          </div>
        )}

        {/* Concept map nodes */}
        <div className="grid sm:grid-cols-2 gap-3 mb-8">
          {NODE_TYPES.map(node => (
            <IdeaNode
              key={node.id}
              node={node}
              value={nodeValues[node.id]}
              locked={!p2Done && node.id !== 'founder_fit'}
            />
          ))}
        </div>

        {/* Market validation link */}
        {p2Done && (
          <div className={`p-4 rounded-xl border mb-4 ${gDone('market_research') ? 'border-emerald-500/20 bg-emerald-500/5' : 'border-white/[0.06] bg-white/[0.02]'}`}>
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-semibold text-white mb-0.5">
                  {gDone('market_research') ? '✓ Market validation complete' : 'Next: validate this idea with the market'}
                </p>
                <p className="text-xs text-slate-500">Phase 3 — Market Research confirms whether the market cares.</p>
              </div>
              {!gDone('market_research') && (
                <Link to="/assessment/market-research"
                  className="shrink-0 ml-4 inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-white">
                  Start <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              )}
            </div>
          </div>
        )}

        {/* Related pages */}
        <div className="grid sm:grid-cols-2 gap-3">
          <Link to="/assessment"
            className="flex items-center gap-3 p-4 rounded-xl border border-white/[0.06] bg-white/[0.02] hover:border-white/10 hover:bg-white/[0.04] transition-all group">
            <Lightbulb className="h-4 w-4 text-slate-600 group-hover:text-slate-400" />
            <div>
              <p className="text-sm font-medium text-white">All Phases</p>
              <p className="text-xs text-slate-600">Return to assessment overview</p>
            </div>
            <ArrowRight className="h-3.5 w-3.5 text-slate-700 ml-auto group-hover:text-slate-400" />
          </Link>
          <Link to="/value-zone"
            className="flex items-center gap-3 p-4 rounded-xl border border-white/[0.06] bg-white/[0.02] hover:border-white/10 hover:bg-white/[0.04] transition-all group">
            <Zap className="h-4 w-4 text-slate-600 group-hover:text-slate-400" />
            <div>
              <p className="text-sm font-medium text-white">Value Zone</p>
              <p className="text-xs text-slate-600">Strengths × passion × market</p>
            </div>
            <ArrowRight className="h-3.5 w-3.5 text-slate-700 ml-auto group-hover:text-slate-400" />
          </Link>
        </div>
      </div>
    </div>
  )
}

