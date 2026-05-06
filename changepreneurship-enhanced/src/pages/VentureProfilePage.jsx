/**
 * VentureProfilePage — Cross-phase synthesis hub
 * Shows the Founder Operating Matrix + all 7 phase deliverables.
 *
 * API: GET /api/v1/ventures/profile
 *      GET /api/v1/ventures/active
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../services/api'
import {
  Loader2, RefreshCw, ArrowLeft, Brain, Lightbulb, Search,
  Building2, TestTube, Briefcase, Rocket,
  CheckCircle2, Lock, ChevronRight, Target, TrendingUp,
  AlertTriangle, Zap, Tag, BarChart3, ShieldAlert,
} from 'lucide-react'

const STATUS_COLORS = {
  'Strong':     'bg-emerald-500/10 border-emerald-500/20 text-emerald-400',
  'Adequate':   'bg-sky-500/10 border-sky-500/20 text-sky-400',
  'Watch':      'bg-yellow-500/10 border-yellow-500/20 text-yellow-400',
  'Soft Block': 'bg-orange-500/10 border-orange-500/20 text-orange-400',
  'Hard Block': 'bg-red-500/10 border-red-500/20 text-red-400',
  'Hard Stop':  'bg-red-700/15 border-red-700/30 text-red-300',
  'Unknown':    'bg-white/5 border-white/10 text-slate-500',
}

const PHASE_CONFIG = [
  { num: 1, key: 'phase1', icon: Brain,     color: 'indigo',  label: 'Self Discovery',       deliverable: 'Founder Readiness Profile',    path: '/assessment/entrepreneur-discovery' },
  { num: 2, key: 'phase2', icon: Lightbulb, color: 'yellow',  label: 'Idea Discovery',        deliverable: 'Clarified Venture Concept',    path: '/assessment/idea-discovery' },
  { num: 3, key: 'phase3', icon: Search,    color: 'blue',    label: 'Market Research',       deliverable: 'Market Validity Report',       path: '/assessment/market-research' },
  { num: 4, key: 'phase4', icon: Building2, color: 'purple',  label: 'Business Pillars',      deliverable: 'Business Pillars Blueprint',   path: '/assessment/business-pillars-planning' },
  { num: 5, key: 'phase5', icon: TestTube,  color: 'pink',    label: 'Concept Testing',       deliverable: 'Concept Test Result',          path: '/assessment/product-concept-testing' },
  { num: 6, key: 'phase6', icon: Briefcase, color: 'emerald', label: 'Business Development',  deliverable: 'Venture Environment',          path: '/assessment/business-development' },
  { num: 7, key: 'phase7', icon: Rocket,    color: 'cyan',    label: 'Prototype Testing',     deliverable: 'Prototype Test Report',        path: '/assessment/business-prototype-testing' },
]

const ICON_COLOR = {
  indigo:  'text-indigo-400 bg-indigo-500/10',
  yellow:  'text-yellow-400 bg-yellow-500/10',
  blue:    'text-blue-400   bg-blue-500/10',
  purple:  'text-purple-400 bg-purple-500/10',
  pink:    'text-pink-400   bg-pink-500/10',
  emerald: 'text-emerald-400 bg-emerald-500/10',
  cyan:    'text-cyan-400   bg-cyan-500/10',
}

function StatusBadge({ label }) {
  const cls = STATUS_COLORS[label] || STATUS_COLORS.Unknown
  return (
    <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${cls}`}>
      {label || 'Unknown'}
    </span>
  )
}

function PhaseDeliverableCard({ phase, data }) {
  const IconComp = phase.icon
  const iconCls = ICON_COLOR[phase.color] || ICON_COLOR.cyan
  const hasData = data && Object.keys(data).length > 0

  return (
    <div className={`rounded-xl border p-4 ${hasData ? 'border-white/8 bg-white/[0.03]' : 'border-white/5 bg-transparent opacity-50'}`}>
      <div className="flex items-start gap-3">
        <div className={`rounded-lg p-2 shrink-0 ${iconCls}`}>
          <IconComp className="h-4 w-4" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xs font-semibold text-slate-400">Phase {phase.num}</span>
            <span className="text-sm font-medium text-white">{phase.deliverable}</span>
            {hasData
              ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-500 ml-auto shrink-0" />
              : <Lock className="h-3.5 w-3.5 text-slate-700 ml-auto shrink-0" />}
          </div>
          {hasData ? (
            <PhaseDataPreview phase={phase} data={data} />
          ) : (
            <div className="flex items-center gap-2">
              <p className="text-xs text-slate-600">Not completed yet.</p>
              <Link to={phase.path} className="text-xs text-indigo-400 hover:text-indigo-300 underline underline-offset-2">
                Start <ChevronRight className="h-3 w-3 inline" />
              </Link>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

function PhaseDataPreview({ phase, data }) {
  switch (phase.num) {
    case 1: return (
      <div className="space-y-1.5 mt-1">
        {data.recommended_route && (
          <div className="flex items-center gap-2">
            <span className="text-[11px] text-slate-500">Route:</span>
            <span className={`text-[11px] font-bold px-1.5 py-0.5 rounded-full border ${
              data.recommended_route === 'CONTINUE' ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400'
              : data.recommended_route === 'PAUSE' ? 'bg-yellow-500/10 border-yellow-500/20 text-yellow-400'
              : 'bg-red-500/10 border-red-500/20 text-red-400'
            }`}>{data.recommended_route}</span>
          </div>
        )}
        {data.founder_type && <p className="text-xs text-slate-400">Founder Type: <span className="text-white">{data.founder_type}</span></p>}
        {data.overall_readiness_level != null && <p className="text-xs text-slate-400">Readiness Level: <span className="text-white">{data.overall_readiness_level}/5</span></p>}
      </div>
    )
    case 2: return (
      <div className="space-y-1 mt-1">
        {data.problem_statement && <p className="text-xs text-slate-300 leading-relaxed line-clamp-2">{data.problem_statement}</p>}
        {data.venture_type && <p className="text-xs text-slate-500">Type: {data.venture_type}</p>}
      </div>
    )
    case 3: return (
      <div className="space-y-1 mt-1">
        {data.validity_score != null && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500">Validity Score:</span>
            <span className={`text-sm font-bold ${data.validity_score >= 60 ? 'text-emerald-400' : data.validity_score >= 40 ? 'text-yellow-400' : 'text-red-400'}`}>
              {data.validity_score}/100
            </span>
          </div>
        )}
        {data.recommendation && <p className="text-xs text-slate-400 line-clamp-2">{data.recommendation}</p>}
      </div>
    )
    case 4: return (
      <div className="space-y-1 mt-1">
        {data.coherence_score != null && <p className="text-xs text-slate-400">Coherence Score: <span className="text-white">{data.coherence_score}/100</span></p>}
        {data.ready_for_concept_testing != null && (
          <p className="text-xs text-slate-400">Ready to test: <span className={data.ready_for_concept_testing ? 'text-emerald-400' : 'text-yellow-400'}>{data.ready_for_concept_testing ? 'Yes' : 'Not yet'}</span></p>
        )}
      </div>
    )
    case 5: return (
      <div className="space-y-1 mt-1">
        {data.adoption_signal && <p className="text-xs text-slate-400">Adoption Signal: <span className="text-white font-medium">{data.adoption_signal}</span></p>}
        {data.decision && <p className="text-xs text-slate-400">Decision: <span className="text-white">{data.decision}</span></p>}
      </div>
    )
    case 6: return (
      <div className="space-y-1 mt-1">
        {data.readiness_score != null && <p className="text-xs text-slate-400">Readiness: <span className="text-white">{data.readiness_score}/100</span></p>}
        {data.decision && <p className="text-xs text-slate-400">Decision: <span className="text-white">{data.decision}</span></p>}
      </div>
    )
    case 7: return (
      <div className="space-y-1 mt-1">
        {data.scale_score != null && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500">Scale Score:</span>
            <span className={`text-sm font-bold ${data.scale_score >= 60 ? 'text-emerald-400' : data.scale_score >= 40 ? 'text-yellow-400' : 'text-red-400'}`}>
              {data.scale_score}/100
            </span>
          </div>
        )}
        {data.decision && <p className="text-xs text-slate-400">{data.decision?.replace(/_/g, ' ')}</p>}
      </div>
    )
    default: return <p className="text-xs text-slate-500 mt-1">Completed</p>
  }
}

export default function VentureProfilePage() {
  const [profile, setProfile]   = useState(null)
  const [venture, setVenture]   = useState(null)
  const [loading, setLoading]   = useState(true)
  const [err, setErr]           = useState('')
  const [refreshing, setRefreshing] = useState(false)

  async function load(refresh = false) {
    if (refresh) setRefreshing(true)
    else setLoading(true)

    const [profileRes, ventureRes] = await Promise.allSettled([
      apiService.request('/v1/ventures/profile'),
      apiService.request('/v1/ventures/active'),
    ])

    if (profileRes.status === 'fulfilled' && profileRes.value.success) {
      setProfile(profileRes.value.data)
    } else {
      setErr('Could not load venture profile. Complete Phase 1 to generate your profile.')
    }
    if (ventureRes.status === 'fulfilled' && ventureRes.value.success) {
      setVenture(ventureRes.value.data?.venture || null)
    }

    setLoading(false)
    setRefreshing(false)
  }

  useEffect(() => { load() }, [])

  if (loading) {
    return (
      <div className="min-h-screen bg-[#0a0a0f] flex items-center justify-center">
        <Loader2 className="h-6 w-6 text-slate-600 animate-spin" />
      </div>
    )
  }

  const matrix    = profile?.founder_matrix || {}
  const phases    = profile?.phases || {}
  const patternTags   = matrix.pattern_tags || []
  const operatingRec  = matrix.operating_recommendation || ''
  const route         = matrix.recommended_route || ''
  const dimensions    = matrix.dimensions || {}

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-4xl mx-auto px-4 py-10">

        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-cyan-500/10 border border-cyan-500/20 p-2.5">
              <Target className="h-5 w-5 text-cyan-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">Venture Profile</h1>
              <p className="text-sm text-slate-500">Cross-phase synthesis of your entire journey</p>
            </div>
          </div>
          <button
            onClick={() => load(true)}
            disabled={refreshing}
            className="p-2 rounded-lg hover:bg-white/5 text-slate-500 hover:text-white transition-colors"
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {err && (
          <div className="mb-6 p-4 rounded-xl bg-white/[0.03] border border-white/8 text-sm text-slate-400">
            {err}
            <div className="mt-3">
              <Link to="/assessment/entrepreneur-discovery" className="text-indigo-400 hover:text-indigo-300 underline underline-offset-2 text-sm">
                Start Phase 1 →
              </Link>
            </div>
          </div>
        )}

        {/* Active Venture */}
        {venture && (
          <div className="mb-6 rounded-xl border border-white/8 bg-white/[0.03] p-4">
            <p className="text-[10px] font-bold text-slate-600 uppercase tracking-widest mb-1">Active Venture</p>
            <p className="text-sm font-medium text-white">{venture.idea_clarified || venture.idea_raw || 'Unnamed venture'}</p>
            {venture.venture_type && <p className="text-xs text-slate-500 mt-0.5">{venture.venture_type} · {venture.status}</p>}
          </div>
        )}

        {/* Operating recommendation */}
        {operatingRec && (
          <div className="mb-6 rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-4">
            <div className="flex items-start gap-2">
              <Zap className="h-4 w-4 text-indigo-400 mt-0.5 shrink-0" />
              <div>
                <p className="text-xs font-semibold text-indigo-300 mb-1">Operating Recommendation</p>
                <p className="text-sm text-slate-300 leading-relaxed">{operatingRec}</p>
                {route && (
                  <span className={`mt-2 inline-block text-[11px] font-bold px-2 py-0.5 rounded-full border ${
                    route === 'CONTINUE' ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400'
                    : route === 'PAUSE'  ? 'bg-yellow-500/10  border-yellow-500/20  text-yellow-400'
                    : 'bg-red-500/10 border-red-500/20 text-red-400'
                  }`}>{route}</span>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Founder Operating Matrix */}
        {Object.keys(dimensions).length > 0 && (
          <div className="mb-8">
            <h2 className="text-sm font-semibold text-slate-400 mb-3 flex items-center gap-1.5">
              <BarChart3 className="h-4 w-4" />
              Founder Operating Matrix
            </h2>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
              {Object.entries(dimensions).map(([key, dim]) => (
                <div key={key} className="flex items-center justify-between px-3 py-2 rounded-lg bg-white/[0.03] border border-white/5">
                  <span className="text-xs text-slate-400 capitalize">{key.replace(/_/g, ' ')}</span>
                  <StatusBadge label={dim?.status_label || dim?.level} />
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Pattern tags */}
        {patternTags.length > 0 && (
          <div className="mb-8 flex flex-wrap gap-2">
            {patternTags.map((tag, i) => {
              const isWarn = /risk|constraint|watch|gap|needed|block/i.test(tag)
              return (
                <span key={i} className={`text-xs px-2.5 py-1 rounded-full border font-medium flex items-center gap-1 ${
                  isWarn ? 'bg-orange-500/10 text-orange-300 border-orange-500/20'
                         : 'bg-emerald-500/10 text-emerald-300 border-emerald-500/20'
                }`}>
                  <Tag className="h-2.5 w-2.5" />
                  {tag}
                </span>
              )
            })}
          </div>
        )}

        {/* Phase deliverables */}
        <div>
          <h2 className="text-sm font-semibold text-slate-400 mb-3">Phase Deliverables</h2>
          <div className="space-y-3">
            {PHASE_CONFIG.map(phase => (
              <PhaseDeliverableCard
                key={phase.key}
                phase={phase}
                data={phases[phase.key] || {}}
              />
            ))}
          </div>
        </div>

      </div>
    </div>
  )
}
