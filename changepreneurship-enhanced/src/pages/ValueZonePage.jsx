/**
 * ValueZonePage — Founder's Value Zone
 * Shows the intersection of founder strengths, market opportunity, and venture concept.
 * Pulls from venture profile + assessment progress.
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../services/api'
import { useVentureState } from '../contexts/VentureStateContext'
import { Lightbulb, Target, TrendingUp, ArrowRight, CheckCircle2, Zap, Brain, Star, AlertTriangle } from 'lucide-react'

const ZONE_DIMENSIONS = [
  {
    id: 'skills',
    label: 'Founder Strengths',
    icon: Brain,
    color: 'indigo',
    description: 'What you are uniquely good at — skills, experience, and capabilities that others would struggle to replicate.',
    phaseKey: 'self_discovery',
    phaseLabel: 'Phase 1 — Self Discovery',
    phasePath: '/assessment/self-discovery-assessment',
  },
  {
    id: 'passion',
    label: 'Problem Passion',
    icon: Zap,
    color: 'yellow',
    description: 'The problem space you care about enough to persist through difficulty, rejection, and uncertainty.',
    phaseKey: 'idea_discovery',
    phaseLabel: 'Phase 2 — Idea Discovery',
    phasePath: '/assessment/idea-discovery',
  },
  {
    id: 'market',
    label: 'Market Demand',
    icon: TrendingUp,
    color: 'emerald',
    description: 'Evidence that real people have this problem, are actively looking for a solution, and will pay for it.',
    phaseKey: 'market_research',
    phaseLabel: 'Phase 3 — Market Research',
    phasePath: '/assessment/market-research',
  },
]

const COLOR = {
  indigo:  { border: 'border-indigo-500/20', bg: 'bg-indigo-500/8',  icon: 'text-indigo-400 bg-indigo-500/10',  badge: 'bg-indigo-500/10 border-indigo-500/20 text-indigo-300' },
  yellow:  { border: 'border-yellow-500/20', bg: 'bg-yellow-500/8',  icon: 'text-yellow-400 bg-yellow-500/10',  badge: 'bg-yellow-500/10 border-yellow-500/20 text-yellow-300' },
  emerald: { border: 'border-emerald-500/20',bg: 'bg-emerald-500/8', icon: 'text-emerald-400 bg-emerald-500/10',badge: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300' },
}

function DimensionCard({ dim, completed, progress, venture }) {
  const c = COLOR[dim.color]
  const Icon = dim.icon

  return (
    <div className={`rounded-2xl border ${c.border} ${c.bg} p-5`}>
      <div className="flex items-start justify-between mb-4">
        <div className={`p-2.5 rounded-xl ${c.icon}`}>
          <Icon className="h-5 w-5" />
        </div>
        {completed ? (
          <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${c.badge}`}>
            <CheckCircle2 className="inline h-3 w-3 mr-1 -mt-px" />Complete
          </span>
        ) : (
          <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full border border-white/10 bg-white/5 text-slate-500">
            {progress > 0 ? `${progress}%` : 'Not started'}
          </span>
        )}
      </div>
      <h3 className="text-sm font-bold text-white mb-1">{dim.label}</h3>
      <p className="text-xs text-slate-500 leading-relaxed mb-4">{dim.description}</p>
      {!completed && (
        <Link to={dim.phasePath}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-400 hover:text-white transition-colors">
          {progress > 0 ? 'Continue' : 'Start'} {dim.phaseLabel} <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      )}
    </div>
  )
}

export default function ValueZonePage() {
  const { phaseGates } = useVentureState()
  const [venture, setVenture] = useState(null)
  const [phase7Report, setPhase7Report] = useState(null)
  const [loadingVenture, setLoadingVenture] = useState(true)

  useEffect(() => {
    Promise.allSettled([
      apiService.request('/v1/ventures/active'),
      apiService.request('/v1/phase7/report'),
    ]).then(([ventureRes, reportRes]) => {
      if (ventureRes.status === 'fulfilled' && ventureRes.value.success) {
        setVenture(ventureRes.value.data?.venture || ventureRes.value.data || null)
      }
      if (reportRes.status === 'fulfilled' && reportRes.value.success) {
        setPhase7Report(reportRes.value.data?.report || null)
      }
    }).catch(() => {}).finally(() => setLoadingVenture(false))
  }, [])

  // Derive phase completion from VentureState phaseGates (canonical source)
  const gateCompleted = (phaseKey) => {
    const g = phaseGates[phaseKey]
    return g && (g.status === 'VALIDATED_COMPLETE' || g.compat_status === 'COMPLETED' || g.status === 'DRAFT_COMPLETE')
  }
  const gateProgress = (phaseKey) => {
    const g = phaseGates[phaseKey]
    return g ? Math.round(g.progress_percentage || 0) : 0
  }

  const allThreeDone = ['self_discovery', 'idea_discovery', 'market_research'].every(gateCompleted)
  const completedCount = ['self_discovery', 'idea_discovery', 'market_research'].filter(gateCompleted).length
  const phase7Data = phase7Report?.result_data || {}
  const viabilityDecision = phase7Report?.decision || phase7Data?.decision || null
  const scaleScore = phase7Report?.scale_score ?? phase7Data?.scale_score ?? null
  const viabilityBlockers = phase7Data?.prototype_summary?.blockers || phase7Data?.what_broke || []
  const hasViabilityConflict = ['STOP', 'PIVOT', 'PAUSE'].includes(viabilityDecision)

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-3xl mx-auto px-4 py-10">

        {/* Header */}
        <div className="flex items-center gap-3 mb-2">
          <div className="rounded-xl bg-yellow-500/10 border border-yellow-500/20 p-2.5">
            <Lightbulb className="h-5 w-5 text-yellow-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Value Zone</h1>
            <p className="text-sm text-slate-500">Where your strengths, passion, and market demand converge</p>
          </div>
        </div>

        {/* Venture name */}
        {!loadingVenture && venture?.name && (
          <p className="text-xs text-slate-600 mb-8 ml-14">Venture: <span className="text-slate-400">{venture.name}</span></p>
        )}

        {/* Progress summary */}
        <div className="flex items-center gap-3 mb-8 p-4 rounded-xl border border-white/[0.05] bg-white/[0.02]">
          <div className="flex gap-1">
            {[0,1,2].map(i => (
              <div key={i} className={`h-2 w-10 rounded-full ${i < completedCount ? 'bg-yellow-500' : 'bg-slate-800'}`} />
            ))}
          </div>
          <span className="text-xs text-slate-500">{completedCount}/3 dimensions mapped</span>
          {allThreeDone && !hasViabilityConflict && (
            <span className="ml-auto text-xs font-semibold text-yellow-400 flex items-center gap-1">
              <Star className="h-3.5 w-3.5" /> Value Zone active
            </span>
          )}
          {allThreeDone && hasViabilityConflict && (
            <span className="ml-auto text-xs font-semibold text-red-400 flex items-center gap-1">
              <AlertTriangle className="h-3.5 w-3.5" /> Viability conflict
            </span>
          )}
        </div>

        {/* Zone unlocked — synthesis */}
        {allThreeDone && hasViabilityConflict && (
          <div className="mb-8 p-5 rounded-2xl border border-red-500/25 bg-red-500/5" data-testid="value-zone-viability-conflict">
            <div className="flex items-start gap-3">
              <AlertTriangle className="h-5 w-5 text-red-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-bold text-red-300 mb-1">Value Zone mapped, but this venture is not viable yet</p>
                <p className="text-xs text-slate-400 leading-relaxed">
                  Phases 1-3 mapped your founder strengths, problem passion, and market demand. Phase 7 then tested the
                  venture against real traction, conversion, delivery, financial, and execution evidence and returned
                  <span className="text-red-300 font-semibold"> {viabilityDecision?.replace(/_/g, ' ')}</span>
                  {scaleScore != null ? <span> with scale score <span className="text-white font-semibold">{scaleScore}/100</span>.</span> : '.'}
                </p>
                {viabilityBlockers.length > 0 && (
                  <ul className="mt-3 space-y-1">
                    {viabilityBlockers.slice(0, 3).map((blocker, i) => (
                      <li key={i} className="text-xs text-red-200/80 flex gap-2">
                        <span className="text-red-400">-</span>
                        <span>{blocker}</span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        )}

        {allThreeDone && !hasViabilityConflict && (
          <div className="mb-8 p-5 rounded-2xl border border-yellow-500/25 bg-yellow-500/5" data-testid="value-zone-active">
            <div className="flex items-start gap-3">
              <Target className="h-5 w-5 text-yellow-400 shrink-0 mt-0.5" />
              <div>
                <p className="text-sm font-bold text-yellow-300 mb-1">Your Value Zone is active</p>
                <p className="text-xs text-slate-400 leading-relaxed">
                  You have mapped all three dimensions. Your unique founder strengths, the problem you're passionate about,
                  and confirmed market demand are aligned. This is your competitive foundation.
                </p>
                {venture?.name && (
                  <p className="text-xs text-yellow-400 mt-2 font-medium">"{venture.name}" sits inside your Value Zone.</p>
                )}
              </div>
            </div>
          </div>
        )}

        {/* 3 dimension cards */}
        <div className="grid gap-4 mb-8">
          {ZONE_DIMENSIONS.map(dim => (
            <DimensionCard
              key={dim.id}
              dim={dim}
              completed={gateCompleted(dim.phaseKey)}
              progress={gateProgress(dim.phaseKey)}
              venture={venture}
            />
          ))}
        </div>

        {/* Links to related pages */}
        <div className="grid sm:grid-cols-2 gap-3">
          <Link to="/venture-profile"
            className="flex items-center gap-3 p-4 rounded-xl border border-white/[0.06] bg-white/[0.02] hover:border-white/10 hover:bg-white/[0.04] transition-all group">
            <Target className="h-4 w-4 text-slate-600 group-hover:text-slate-400" />
            <div>
              <p className="text-sm font-medium text-white">Venture Profile</p>
              <p className="text-xs text-slate-600">Full cross-phase synthesis</p>
            </div>
            <ArrowRight className="h-3.5 w-3.5 text-slate-700 ml-auto group-hover:text-slate-400" />
          </Link>
          <Link to="/strategy-engine"
            className="flex items-center gap-3 p-4 rounded-xl border border-white/[0.06] bg-white/[0.02] hover:border-white/10 hover:bg-white/[0.04] transition-all group">
            <TrendingUp className="h-4 w-4 text-slate-600 group-hover:text-slate-400" />
            <div>
              <p className="text-sm font-medium text-white">Strategy Engine</p>
              <p className="text-xs text-slate-600">Market validity report</p>
            </div>
            <ArrowRight className="h-3.5 w-3.5 text-slate-700 ml-auto group-hover:text-slate-400" />
          </Link>
        </div>
      </div>
    </div>
  )
}

