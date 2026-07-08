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
 *   GET  /api/v1/progress/phases  → check all COMPLETED
 *   GET  /api/v1/phase7/report    → scale decision
 *   POST /api/v1/ventures/checkin → accountability check-in
 *   POST /api/v1/ventures/new     → new venture mode
 */
import React, { useState, useEffect } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import apiService from '../../services/api'
import { useVentureState } from '../../contexts/VentureStateContext'
import {
  Trophy, Rocket, TrendingUp, Wrench, DollarSign, RefreshCw,
  PauseCircle, XCircle, BarChart3, Target, ClipboardList,
  ArrowRight, Loader2, Sparkles, PlusCircle,
  CheckSquare, AlertTriangle, X,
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
      { label: 'Document operating procedures', link: '/action-center' },
      { label: 'Approve 90-day operating plan', link: '/post-journey' },
    ],
    description: 'Your venture has sufficient traction to operate at scale. Focus on building repeatable processes, hiring key roles, and systematizing delivery before accelerating growth.',
  },
  SEEK_FUNDING: {
    mode: 'Funding Mode',
    subtitle: 'Prepare for investor conversations and capital raising',
    icon: DollarSign,
    color: 'emerald',
    actions: [
      { label: 'Prepare investor pitch materials', link: '/action-center' },
      { label: 'Find funding-focused mentors', link: '/action-center' },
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
      { label: 'Find operations mentor', link: '/action-center' },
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
      { label: 'Run pricing experiments', link: '/action-center' },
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
      { label: 'Conduct new customer interviews', link: '/action-center' },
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
      { label: 'Draft user feedback outreach', link: '/action-center' },
      { label: 'Review product iteration plan', link: '/post-journey' },
    ],
    description: 'Product-market fit is incomplete. Run another iteration cycle with focused user feedback before investing in operations.',
  },
  REMAIN_STABLE: {
    mode: 'Stability Mode',
    subtitle: 'Maintain current operations and grow organically',
    icon: BarChart3,
    color: 'cyan',
    actions: [
      { label: 'Set steady-state KPIs', link: '/post-journey' },
      { label: 'Systematize customer success', link: '/action-center' },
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
      { label: 'Review pivot operating plan', link: '/post-journey' },
      { label: 'Discuss pivot with a mentor', link: '/action-center' },
    ],
    description: 'The current venture direction has fundamental blockers. Use your accumulated insights as a foundation for a strategic pivot — you are not starting from zero.',
  },
  PAUSE: {
    mode: 'Pause & Reflect',
    subtitle: 'Pause operations and recover capacity',
    icon: PauseCircle,
    color: 'slate',
    actions: [
      { label: 'Review founder readiness profile', link: '/assessment/self-discovery-assessment' },
      { label: 'Talk to a mentor about reentry', link: '/dashboard' },
    ],
    description: 'Continuing now risks poor decisions due to exhaustion, financial pressure, or external circumstances. A planned pause protects the venture long-term.',
  },
  STOP: {
    mode: 'Venture Closure',
    subtitle: 'Structured wind-down or major rethink',
    icon: XCircle,
    color: 'red',
    actions: [
      { label: 'Review closure or pivot plan', link: '/post-journey' },
      { label: 'Talk to a mentor about next steps', link: '/dashboard' },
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
  const [show, setShow]             = useState(false)
  const [decision, setDecision]     = useState(null)
  const [scaleScore, setScaleScore] = useState(null)
  const [loading, setLoading]       = useState(true)
  const [showCheckin, setShowCheckin]     = useState(false)
  const [showNewVenture, setShowNewVenture] = useState(false)
  const [reportUnavailable, setReportUnavailable] = useState(false)
  const navigate = useNavigate()
  const { phaseGates, gatesLoading } = useVentureState()

  useEffect(() => {
    if (gatesLoading) return // wait for venture state to load
    async function load() {
      // T4: All 7 phases must be VALIDATED_COMPLETE (not just DRAFT_COMPLETE) to show post-journey.
      // DRAFT_COMPLETE = form done but evidence pending — journey not yet fully validated.
      const gates = Object.values(phaseGates)
      const allDone = gates.length === 7 && gates.every(g => g.status === 'VALIDATED_COMPLETE')
      if (!allDone) { setLoading(false); return }
      setShow(true)

      const [reportRes] = await Promise.allSettled([
        apiService.request('/v1/phase7/report'),
      ])

      // Phase 7 decision
      if (reportRes.status === 'fulfilled' && reportRes.value.success) {
        const report = reportRes.value.data?.report || {}
        if (report.decision) {
          setDecision(report.decision)
          setReportUnavailable(false)
        } else {
          setDecision(null)
          setReportUnavailable(true)
        }
        setScaleScore(report.scale_score ?? null)
      } else {
        setDecision(null)
        setReportUnavailable(true)
      }

      setLoading(false)
    }
    load()
  }, [phaseGates, gatesLoading]) // eslint-disable-line react-hooks/exhaustive-deps

  if (loading || !show) return null

  const opMode = decision ? OPERATING_MODES[decision] : null
  const fallbackMode = opMode || OPERATING_MODES.PAUSE
  const { icon: ModeIcon, color } = fallbackMode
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
        {reportUnavailable ? (
          <div className="flex items-start gap-3">
            <div className={`rounded-lg p-2 ${style.badge}`}>
              <AlertTriangle className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs text-slate-500 uppercase tracking-widest font-bold">Recommended Mode</p>
              <p className="text-base font-bold text-yellow-400">Phase 7 verdict unavailable</p>
              <p className="text-xs text-slate-400 leading-relaxed mt-1">
                The platform will not infer an operating mode without a Phase 7 backend report. Complete or regenerate Phase 7 to unlock the post-journey recommendation.
              </p>
            </div>
          </div>
        ) : (
        <>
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
        </>
        )}
      </div>

      {/* Recommended actions */}
      {opMode && (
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
      )}

      {/* Quick nav */}
      <div className="flex items-center gap-2 flex-wrap border-t border-white/5 pt-4">
        <p className="text-[11px] text-slate-600 mr-1">Platform sections:</p>
        {[
          { label: 'Venture Profile',    path: '/venture-profile',  icon: Target       },
          { label: 'Action Center',      path: '/action-center',    icon: ClipboardList },
          { label: 'Post-Journey',       path: '/post-journey',     icon: Sparkles     },
          { label: 'Graduation',         path: '/graduation',       icon: Trophy       },
        ].map(({ label, path, icon: Icon }) => (
          <Link key={path} to={path}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-white/8 bg-white/[0.03] text-[11px] text-slate-400 hover:text-white hover:bg-white/5 transition-colors">
            <Icon className="h-3 w-3" />
            {label}
          </Link>
        ))}
      </div>

      {/* Operating mode shortcuts (Sprint P5) */}
      <div className="flex items-center gap-2 flex-wrap border-t border-white/5 pt-3 mt-1">
        <p className="text-[11px] text-slate-600 mr-1">Operating modes:</p>
        {['continue', 'pivot', 'pause', 'stop', 'scale'].map(m => (
          <Link key={m} to={`/mode/${m}`}
            className="flex items-center gap-1 px-2.5 py-1 rounded-full border border-white/8 bg-white/[0.03] text-[11px] text-slate-400 hover:text-white hover:bg-white/5 transition-colors capitalize">
            {m}
          </Link>
        ))}
      </div>

      {/* Post-completion actions */}
      <div className="flex items-center gap-2 flex-wrap border-t border-white/5 pt-4 mt-2">
        <button
          onClick={() => setShowCheckin(true)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-indigo-500/20 bg-indigo-500/8 text-[11px] text-indigo-300 hover:bg-indigo-500/15 transition-colors"
        >
          <CheckSquare className="h-3 w-3" />
          Accountability Check-in
        </button>
        <button
          onClick={() => setShowNewVenture(true)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-cyan-500/20 bg-cyan-500/8 text-[11px] text-cyan-300 hover:bg-cyan-500/15 transition-colors"
        >
          <PlusCircle className="h-3 w-3" />
          Start New Venture
        </button>
      </div>

      {showCheckin && (
        <CheckinModal onClose={() => setShowCheckin(false)} />
      )}
      {showNewVenture && (
        <NewVentureModal
          onClose={() => setShowNewVenture(false)}
          onStarted={() => navigate('/assessment/self-discovery')}
        />
      )}
    </div>
  )
}


// ─── Accountability Check-in Modal ───────────────────────────────────────────
function CheckinModal({ onClose }) {
  const [notes, setNotes]       = useState('')
  const [blockers, setBlockers] = useState('')
  const [status, setStatus]     = useState('')
  const [saving, setSaving]     = useState(false)
  const [done, setDone]         = useState(false)
  const [err, setErr]           = useState('')

  const STATUS_OPTIONS = [
    { value: 'OPERATIONAL', label: 'Operating normally' },
    { value: 'TESTING',     label: 'Still testing/validating' },
    { value: 'PAUSED',      label: 'Paused temporarily' },
  ]

  async function submit() {
    setSaving(true); setErr('')
    const blockerList = blockers.split('\n').map(b => b.trim()).filter(Boolean)
    const res = await apiService.post('/v1/ventures/checkin', {
      notes,
      blockers: blockerList,
      status: status || undefined,
    })
    setSaving(false)
    if (res.success) {
      setDone(true)
      setTimeout(onClose, 1800)
    } else {
      setErr(res.data?.error || 'Check-in failed.')
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
      <div className="bg-[#13131a] border border-white/10 rounded-2xl p-6 w-full max-w-md shadow-2xl">
        <div className="flex items-center gap-2 mb-4">
          <CheckSquare className="h-4 w-4 text-indigo-400" />
          <h3 className="text-sm font-semibold text-white">Accountability Check-in</h3>
          <button onClick={onClose} className="ml-auto text-slate-600 hover:text-slate-400">
            <X className="h-4 w-4" />
          </button>
        </div>

        {done ? (
          <div className="text-center py-4">
            <Sparkles className="h-8 w-8 text-indigo-400 mx-auto mb-2" />
            <p className="text-sm text-white font-medium">Check-in saved</p>
            <p className="text-xs text-slate-500 mt-1">Keep showing up.</p>
          </div>
        ) : (
          <>
            <div className="mb-3">
              <label className="text-[11px] text-slate-500 mb-1 block">Current venture status</label>
              <div className="flex gap-2 flex-wrap">
                {STATUS_OPTIONS.map(opt => (
                  <button key={opt.value} onClick={() => setStatus(opt.value)}
                    className={`px-2.5 py-1 rounded-lg text-[11px] border transition-colors ${
                      status === opt.value
                        ? 'bg-indigo-500/20 border-indigo-500/40 text-indigo-300'
                        : 'bg-white/5 border-white/10 text-slate-500 hover:bg-white/8'
                    }`}
                  >{opt.label}</button>
                ))}
              </div>
            </div>

            <div className="mb-3">
              <label className="text-[11px] text-slate-500 mb-1 block">What's working / what you've done this week</label>
              <textarea
                className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 resize-none focus:outline-none focus:border-indigo-500/50"
                rows={3}
                placeholder="Progress notes..."
                value={notes}
                onChange={e => setNotes(e.target.value)}
              />
            </div>

            <div className="mb-4">
              <label className="text-[11px] text-slate-500 mb-1 block">Current blockers (one per line)</label>
              <textarea
                className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 resize-none focus:outline-none focus:border-indigo-500/50"
                rows={2}
                placeholder="e.g. Can't reach target customers..."
                value={blockers}
                onChange={e => setBlockers(e.target.value)}
              />
            </div>

            {err && <p className="text-xs text-red-400 mb-2">{err}</p>}

            <div className="flex gap-2">
              <button onClick={onClose}
                className="flex-1 py-2 rounded-xl border border-white/10 text-sm text-slate-400 hover:bg-white/5">
                Cancel
              </button>
              <button onClick={submit} disabled={saving}
                className="flex-1 py-2 rounded-xl bg-indigo-600/30 border border-indigo-500/40 text-sm text-indigo-300 hover:bg-indigo-600/40 disabled:opacity-40">
                {saving ? <Loader2 className="h-4 w-4 animate-spin mx-auto" /> : 'Save Check-in'}
              </button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}


// ─── New Venture Modal ────────────────────────────────────────────────────────
function NewVentureModal({ onClose, onStarted }) {
  const [idea, setIdea]       = useState('')
  const [saving, setSaving]   = useState(false)
  const [err, setErr]         = useState('')
  const [confirmed, setConfirmed] = useState(false)

  async function start() {
    setSaving(true); setErr('')
    const res = await apiService.post('/v1/ventures/new', { idea_raw: idea })
    setSaving(false)
    if (res.success) {
      onStarted()
    } else {
      setErr(res.data?.error || 'Could not start new venture.')
    }
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
      <div className="bg-[#13131a] border border-white/10 rounded-2xl p-6 w-full max-w-md shadow-2xl">
        <div className="flex items-center gap-2 mb-4">
          <PlusCircle className="h-4 w-4 text-cyan-400" />
          <h3 className="text-sm font-semibold text-white">Start New Venture</h3>
          <button onClick={onClose} className="ml-auto text-slate-600 hover:text-slate-400">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-3 mb-4 flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-400 mt-0.5 shrink-0" />
          <p className="text-xs text-amber-300/80 leading-relaxed">
            Your current venture will be archived. Your founder profile and all insights are preserved and will inform your new journey.
          </p>
        </div>

        <div className="mb-4">
          <label className="text-[11px] text-slate-500 mb-1 block">Initial idea (optional)</label>
          <textarea
            className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 resize-none focus:outline-none focus:border-cyan-500/40"
            rows={2}
            placeholder="Describe your new venture idea..."
            value={idea}
            onChange={e => setIdea(e.target.value)}
          />
        </div>

        <label className="flex items-start gap-2 mb-4 cursor-pointer">
          <input
            type="checkbox"
            className="mt-0.5"
            checked={confirmed}
            onChange={e => setConfirmed(e.target.checked)}
          />
          <span className="text-xs text-slate-400">I understand my current venture will be archived</span>
        </label>

        {err && <p className="text-xs text-red-400 mb-2">{err}</p>}

        <div className="flex gap-2">
          <button onClick={onClose}
            className="flex-1 py-2 rounded-xl border border-white/10 text-sm text-slate-400 hover:bg-white/5">
            Cancel
          </button>
          <button onClick={start} disabled={saving || !confirmed}
            className="flex-1 py-2 rounded-xl bg-cyan-600/30 border border-cyan-500/40 text-sm text-cyan-300 hover:bg-cyan-600/40 disabled:opacity-40">
            {saving ? <Loader2 className="h-4 w-4 animate-spin mx-auto" /> : 'Start New Venture'}
          </button>
        </div>
      </div>
    </div>
  )
}
