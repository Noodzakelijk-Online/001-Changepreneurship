/**
 * PostJourneyPanel — Sprint eco-system-wiring / Sprint 3
 *
 * Appears when all 7 phases are COMPLETED.
 * Maps the Phase 7 decision to an operational mode and shows the founder
 * their post-journey path — keeping the platform alive beyond the 7-phase assessment.
 *
 * CEO doc §3.5: "Post-completion modes: Operations, Growth, Funding, Optimization,
 * Accountability, Monitoring, New Venture modes."
 *
 * APIs:
 *   GET /api/v1/progress/phases  → check all COMPLETED
 *   GET /api/v1/phase7/report    → scale decision
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../../services/api'
import {
  Trophy, Rocket, TrendingUp, Wrench, DollarSign, RefreshCw,
  PauseCircle, XCircle, BarChart3, Target, ClipboardList,
  Brain, ChevronRight, ArrowRight, Loader2, Sparkles,
} from 'lucide-react'

// ── Decision → Operating Mode mapping ────────────────────────────────────────
const OPERATING_MODES = {
  SCALE_CAREFULLY: {
    mode: 'Operations Mode',
    subtitle: 'Build systems and processes for sustainable delivery',
    icon: Rocket,
    color: 'indigo',
    actions: [
      { label: 'Systematize delivery pipeline', link: '/venture-profile' },
      { label: 'Document operating procedures', link: '/actions' },
      { label: 'Set 90-day operational metrics', link: '/ai-insights' },
    ],
    description: 'Your venture has sufficient traction to operate at scale. Focus on building repeatable processes, hiring key roles, and systematizing delivery before accelerating growth.',
  },
  SEEK_FUNDING: {
    mode: 'Funding Mode',
    subtitle: 'Prepare for investor conversations and capital raising',
    icon: DollarSign,
    color: 'emerald',
    actions: [
      { label: 'Prepare investor pitch materials', link: '/actions' },
      { label: 'Find funding-focused mentors', link: '/actions' },
      { label: 'Review venture profile for investors', link: '/venture-profile' },
    ],
    description: 'Your metrics indicate you are ready to seek external capital. Use the Action Center to find advisors and draft outreach to investors.',
  },
  FIX_OPERATIONS: {
    mode: 'Optimization Mode',
    subtitle: 'Resolve operational issues before scaling further',
    icon: Wrench,
    color: 'orange',
    actions: [
      { label: 'Audit delivery bottlenecks', link: '/venture-profile' },
      { label: 'Review Phase 6 environment', link: '/assessment/business-development' },
      { label: 'Find operations mentor', link: '/actions' },
    ],
    description: 'Scaling now would amplify current operational problems. Address delivery reliability, cost structure, or team capacity first.',
  },
  REVISE_PRICING: {
    mode: 'Pricing Optimization',
    subtitle: 'Rethink revenue model and pricing structure',
    icon: TrendingUp,
    color: 'yellow',
    actions: [
      { label: 'Revisit Phase 4 revenue model', link: '/assessment/business-pillars-planning' },
      { label: 'Run pricing experiments', link: '/actions' },
      { label: 'Customer WTP interviews', link: '/assessment/market-research' },
    ],
    description: 'Your product is validated but pricing is a barrier. Test new pricing tiers, payment models, or value packaging before scaling.',
  },
  REVISE_CUSTOMER: {
    mode: 'Customer Segment Pivot',
    subtitle: 'Redefine your target customer before proceeding',
    icon: Target,
    color: 'pink',
    actions: [
      { label: 'Revisit Phase 3 market research', link: '/assessment/market-research' },
      { label: 'Conduct new customer interviews', link: '/actions' },
      { label: 'Update venture profile', link: '/venture-profile' },
    ],
    description: 'Current customer segment is not generating enough traction. Identify whether an adjacent segment has stronger demand.',
  },
  REVISE_PRODUCT: {
    mode: 'Product Iteration',
    subtitle: 'Iterate on core product before scaling',
    icon: RefreshCw,
    color: 'blue',
    actions: [
      { label: 'Revisit Phase 5 concept testing', link: '/assessment/product-concept-testing' },
      { label: 'Draft user feedback outreach', link: '/actions' },
      { label: 'Review AI insights report', link: '/ai-insights' },
    ],
    description: 'Product-market fit is incomplete. Run another iteration cycle with focused user feedback before investing in operations.',
  },
  REMAIN_STABLE: {
    mode: 'Stability Mode',
    subtitle: 'Maintain current operations and grow organically',
    icon: BarChart3,
    color: 'cyan',
    actions: [
      { label: 'Set steady-state KPIs', link: '/ai-insights' },
      { label: 'Systematize customer success', link: '/actions' },
      { label: 'Monitor venture profile', link: '/venture-profile' },
    ],
    description: 'Your venture is operating sustainably. Focus on retaining customers, improving margins, and growing organically while building toward your next inflection point.',
  },
  PIVOT: {
    mode: 'Strategic Pivot',
    subtitle: 'Significant strategic direction change required',
    icon: RefreshCw,
    color: 'orange',
    actions: [
      { label: 'Restart from Phase 2: Idea Discovery', link: '/assessment/idea-discovery' },
      { label: 'Review all phase insights', link: '/ai-insights' },
      { label: 'Discuss pivot with a mentor', link: '/actions' },
    ],
    description: 'The current venture direction has fundamental blockers. Use your accumulated insights as a foundation for a strategic pivot — you are not starting from zero.',
  },
  PAUSE: {
    mode: 'Pause & Reflect',
    subtitle: 'Pause operations and recover capacity',
    icon: PauseCircle,
    color: 'slate',
    actions: [
      { label: 'Review founder readiness profile', link: '/assessment/entrepreneur-discovery' },
      { label: 'Talk to a mentor about reentry', link: '/actions' },
    ],
    description: 'Continuing now risks poor decisions due to exhaustion, financial pressure, or external circumstances. A planned pause protects the venture long-term.',
  },
  STOP: {
    mode: 'Venture Closure',
    subtitle: 'Structured wind-down or major rethink',
    icon: XCircle,
    color: 'red',
    actions: [
      { label: 'Review key learnings in AI Insights', link: '/ai-insights' },
      { label: 'Talk to a mentor about next steps', link: '/actions' },
    ],
    description: 'Evidence indicates this venture is not viable in its current form. Use the platform\'s learnings as a foundation for what comes next.',
  },
}

const COLOR_STYLE = {
  indigo:  { border: 'border-indigo-500/25',  bg: 'bg-indigo-500/5',   icon: 'text-indigo-400', badge: 'bg-indigo-500/10 border-indigo-500/20 text-indigo-300', btn: 'bg-indigo-600/25 border-indigo-500/30 text-indigo-300 hover:bg-indigo-600/40' },
  emerald: { border: 'border-emerald-500/25', bg: 'bg-emerald-500/5',  icon: 'text-emerald-400', badge: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300', btn: 'bg-emerald-600/25 border-emerald-500/30 text-emerald-300 hover:bg-emerald-600/40' },
  orange:  { border: 'border-orange-500/25',  bg: 'bg-orange-500/5',   icon: 'text-orange-400', badge: 'bg-orange-500/10 border-orange-500/20 text-orange-300', btn: 'bg-orange-600/25 border-orange-500/30 text-orange-300 hover:bg-orange-600/40' },
  yellow:  { border: 'border-yellow-500/25',  bg: 'bg-yellow-500/5',   icon: 'text-yellow-400', badge: 'bg-yellow-500/10 border-yellow-500/20 text-yellow-300', btn: 'bg-yellow-600/25 border-yellow-500/30 text-yellow-300 hover:bg-yellow-600/40' },
  pink:    { border: 'border-pink-500/25',    bg: 'bg-pink-500/5',     icon: 'text-pink-400', badge: 'bg-pink-500/10 border-pink-500/20 text-pink-300', btn: 'bg-pink-600/25 border-pink-500/30 text-pink-300 hover:bg-pink-600/40' },
  blue:    { border: 'border-blue-500/25',    bg: 'bg-blue-500/5',     icon: 'text-blue-400', badge: 'bg-blue-500/10 border-blue-500/20 text-blue-300', btn: 'bg-blue-600/25 border-blue-500/30 text-blue-300 hover:bg-blue-600/40' },
  cyan:    { border: 'border-cyan-500/20',    bg: 'bg-cyan-500/5',     icon: 'text-cyan-400', badge: 'bg-cyan-500/10 border-cyan-500/20 text-cyan-300', btn: 'bg-cyan-600/25 border-cyan-500/30 text-cyan-300 hover:bg-cyan-600/40' },
  slate:   { border: 'border-slate-500/25',   bg: 'bg-slate-500/5',    icon: 'text-slate-400', badge: 'bg-slate-500/10 border-slate-500/20 text-slate-300', btn: 'bg-slate-600/25 border-slate-500/30 text-slate-300 hover:bg-slate-600/40' },
  red:     { border: 'border-red-500/25',     bg: 'bg-red-500/5',      icon: 'text-red-400', badge: 'bg-red-500/10 border-red-500/20 text-red-300', btn: 'bg-red-600/25 border-red-500/30 text-red-300 hover:bg-red-600/40' },
}

export default function PostJourneyPanel() {
  const [show, setShow]       = useState(false) // only render if all 7 done
  const [decision, setDecision] = useState(null)
  const [scaleScore, setScaleScore] = useState(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    async function load() {
      const [phasesRes, reportRes] = await Promise.allSettled([
        apiService.request('/v1/progress/phases'),
        apiService.request('/v1/phase7/report'),
      ])

      // Check all 7 phases COMPLETED
      if (phasesRes.status === 'fulfilled' && phasesRes.value.success) {
        const phases = phasesRes.value.data?.phases || []
        const allDone = phases.length === 7 && phases.every(p => p.status === 'COMPLETED')
        if (!allDone) { setLoading(false); return }
        setShow(true)
      } else {
        setLoading(false); return
      }

      // Phase 7 decision
      if (reportRes.status === 'fulfilled' && reportRes.value.success) {
        const report = reportRes.value.data?.report || {}
        setDecision(report.decision || 'SCALE_CAREFULLY')
        setScaleScore(report.scale_score ?? null)
      } else {
        setDecision('SCALE_CAREFULLY') // safe fallback
      }

      setLoading(false)
    }
    load()
  }, [])

  if (loading || !show) return null

  const opMode = OPERATING_MODES[decision] || OPERATING_MODES.SCALE_CAREFULLY
  const { icon: ModeIcon, color } = opMode
  const style = COLOR_STYLE[color] || COLOR_STYLE.indigo

  return (
    <div className={`rounded-2xl border p-6 ${style.border} ${style.bg}`}>
      {/* Header */}
      <div className="flex items-start gap-4 mb-5">
        <div className={`rounded-xl p-3 shrink-0 ${style.badge}`}>
          <Trophy className="h-6 w-6" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <h2 className="text-lg font-bold text-white">Journey Complete</h2>
            <span className={`text-[11px] font-bold px-2.5 py-1 rounded-full border ${style.badge}`}>
              7 / 7 Phases
            </span>
            {scaleScore != null && (
              <span className="text-[11px] font-medium text-slate-500">
                Scale Score: <span className="text-white font-semibold">{scaleScore}/100</span>
              </span>
            )}
          </div>
          <p className="text-sm text-slate-400">You have completed the full Changepreneurship framework. The platform now enters your operational support phase.</p>
        </div>
      </div>

      {/* Operating mode card */}
      <div className="rounded-xl border border-white/8 bg-white/[0.03] p-4 mb-5">
        <div className="flex items-center gap-3 mb-2">
          <div className={`rounded-lg p-2 ${style.badge}`}>
            <ModeIcon className="h-5 w-5" />
          </div>
          <div>
            <p className="text-xs text-slate-500 uppercase tracking-widest font-bold">Recommended Mode</p>
            <p className={`text-base font-bold ${style.icon}`}>{opMode.mode}</p>
          </div>
          <span className="ml-auto text-[10px] font-bold text-slate-600 bg-white/5 border border-white/8 px-2 py-1 rounded-full uppercase tracking-wider">
            {decision?.replace(/_/g, ' ')}
          </span>
        </div>
        <p className="text-xs text-slate-400 leading-relaxed">{opMode.description}</p>
      </div>

      {/* Recommended actions */}
      <div className="mb-5">
        <p className="text-[10px] font-bold text-slate-600 uppercase tracking-widest mb-2">Next Actions</p>
        <div className="space-y-2">
          {opMode.actions.map((action, i) => (
            <Link
              key={i}
              to={action.link}
              className={`flex items-center gap-2 px-3 py-2 rounded-lg border text-xs font-medium transition-colors ${style.btn}`}
            >
              <span className="flex-1">{action.label}</span>
              <ArrowRight className="h-3 w-3 shrink-0" />
            </Link>
          ))}
        </div>
      </div>

      {/* Quick nav */}
      <div className="flex items-center gap-2 flex-wrap border-t border-white/5 pt-4">
        <p className="text-[11px] text-slate-600 mr-1">Platform sections:</p>
        {[
          { label: 'Venture Profile',  path: '/venture-profile',  icon: Target       },
          { label: 'Action Center',    path: '/actions',          icon: ClipboardList },
          { label: 'AI Insights',      path: '/ai-insights',      icon: Brain        },
        ].map(({ label, path, icon: Icon }) => (
          <Link key={path} to={path}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-white/8 bg-white/[0.03] text-[11px] text-slate-400 hover:text-white hover:bg-white/5 transition-colors">
            <Icon className="h-3 w-3" />
            {label}
          </Link>
        ))}
      </div>
    </div>
  )
}
