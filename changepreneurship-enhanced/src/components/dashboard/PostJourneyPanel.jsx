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
import { Link, useNavigate } from 'react-router'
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
  indigo:  { border: 'border-primary/25',  bg: 'bg-primary/5',   icon: 'text-primary', badge: 'bg-primary/10 border-primary/20 text-primary', btn: 'bg-primary/25 border-primary/30 text-primary hover:bg-primary/40' },
  emerald: { border: 'border-emerald-500/25', bg: 'bg-emerald-500/5',  icon: 'text-emerald-700', badge: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700', btn: 'bg-emerald-600/25 border-emerald-500/30 text-emerald-700 hover:bg-emerald-600/40' },
  orange:  { border: 'border-primary/25',  bg: 'bg-primary/5',   icon: 'text-primary', badge: 'bg-primary/10 border-primary/20 text-primary', btn: 'bg-primary/25 border-primary/30 text-primary hover:bg-primary/40' },
  yellow:  { border: 'border-yellow-500/25',  bg: 'bg-yellow-500/5',   icon: 'text-amber-800', badge: 'bg-yellow-500/10 border-yellow-500/20 text-amber-800', btn: 'bg-yellow-600/25 border-yellow-500/30 text-amber-800 hover:bg-yellow-600/40' },
  pink:    { border: 'border-primary/25',    bg: 'bg-primary/5',     icon: 'text-primary', badge: 'bg-primary/10 border-primary/20 text-primary', btn: 'bg-primary/25 border-primary/30 text-primary hover:bg-primary/40' },
  blue:    { border: 'border-primary/25',    bg: 'bg-primary/5',     icon: 'text-primary', badge: 'bg-primary/10 border-primary/20 text-primary', btn: 'bg-primary/25 border-primary/30 text-primary hover:bg-primary/40' },
  cyan:    { border: 'border-primary/20',    bg: 'bg-primary/5',     icon: 'text-primary', badge: 'bg-primary/10 border-primary/20 text-primary', btn: 'bg-primary/25 border-primary/30 text-primary hover:bg-primary/40' },
  slate:   { border: 'border-border/25',   bg: 'bg-muted/5',    icon: 'text-muted-foreground', badge: 'bg-muted/10 border-border/20 text-foreground', btn: 'bg-muted border-border/30 text-foreground hover:bg-muted' },
  red:     { border: 'border-red-500/25',     bg: 'bg-red-500/5',      icon: 'text-red-700', badge: 'bg-red-500/10 border-red-500/20 text-red-700', btn: 'bg-red-600/25 border-red-500/30 text-red-700 hover:bg-red-600/40' },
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
  }, [phaseGates, gatesLoading])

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
            <h2 className="text-lg font-bold text-foreground">Journey Complete</h2>
            <span className={`text-xs font-bold px-2.5 py-1 rounded-full border ${style.badge}`}>
              7 / 7 Phases
            </span>
            {scaleScore != null && (
              <span className="text-xs font-medium text-muted-foreground">
                Scale Score: <span className="text-foreground font-semibold">{scaleScore}/100</span>
              </span>
            )}
          </div>
          <p className="text-sm text-muted-foreground">You have completed the full Changepreneurship framework. The platform now enters your operational support phase.</p>
        </div>
      </div>

      {/* Operating mode card */}
      <div className="rounded-xl border border-border bg-muted p-4 mb-5">
        {reportUnavailable ? (
          <div className="flex items-start gap-3">
            <div className={`rounded-lg p-2 ${style.badge}`}>
              <AlertTriangle className="h-5 w-5" />
            </div>
            <div>
              <p className="text-xs text-muted-foreground uppercase tracking-widest font-bold">Recommended Mode</p>
              <p className="text-base font-bold text-amber-800">Phase 7 verdict unavailable</p>
              <p className="text-xs text-muted-foreground leading-relaxed mt-1">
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
            <p className="text-xs text-muted-foreground uppercase tracking-widest font-bold">Recommended Mode</p>
            <p className={`text-base font-bold ${style.icon}`}>{opMode.mode}</p>
          </div>
          <span className="ml-auto text-xs font-bold text-muted-foreground bg-muted border border-border px-2 py-1 rounded-full uppercase tracking-wider">
            {decision?.replace(/_/g, ' ')}
          </span>
          </div>
          <p className="text-xs text-muted-foreground leading-relaxed">{opMode.description}</p>
        </>
        )}
      </div>

      {/* Recommended actions */}
      {opMode && (
      <div className="mb-5">
        <p className="text-xs font-bold text-muted-foreground uppercase tracking-widest mb-2">Next Actions</p>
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
      <div className="flex items-center gap-2 flex-wrap border-t border-border pt-4">
        <p className="text-xs text-muted-foreground mr-1">Platform sections:</p>
        {[
          { label: 'Venture Profile',    path: '/venture-profile',  icon: Target       },
          { label: 'Action Center',      path: '/action-center',    icon: ClipboardList },
          { label: 'Post-Journey',       path: '/post-journey',     icon: Sparkles     },
          { label: 'Graduation',         path: '/graduation',       icon: Trophy       },
        ].map(({ label, path, icon: Icon }) => (
          <Link key={path} to={path}
            className="flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-border bg-muted text-xs text-muted-foreground hover:text-foreground hover:bg-muted transition-colors">
            <Icon className="h-3 w-3" />
            {label}
          </Link>
        ))}
      </div>

      {/* Operating mode shortcuts (Sprint P5) */}
      <div className="flex items-center gap-2 flex-wrap border-t border-border pt-3 mt-1">
        <p className="text-xs text-muted-foreground mr-1">Operating modes:</p>
        {['continue', 'pivot', 'pause', 'stop', 'scale'].map(m => (
          <Link key={m} to={`/mode/${m}`}
            className="flex items-center gap-1 px-2.5 py-1 rounded-full border border-border bg-muted text-xs text-muted-foreground hover:text-foreground hover:bg-muted transition-colors capitalize">
            {m}
          </Link>
        ))}
      </div>

      {/* Post-completion actions */}
      <div className="flex items-center gap-2 flex-wrap border-t border-border pt-4 mt-2">
        <button
          onClick={() => setShowCheckin(true)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-primary/20 bg-primary/8 text-xs text-primary hover:bg-primary/15 transition-colors"
        >
          <CheckSquare className="h-3 w-3" />
          Accountability Check-in
        </button>
        <button
          onClick={() => setShowNewVenture(true)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-primary/20 bg-primary/8 text-xs text-primary hover:bg-primary/15 transition-colors"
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
      <div className="bg-background border border-border rounded-2xl p-6 w-full max-w-md shadow-2xl">
        <div className="flex items-center gap-2 mb-4">
          <CheckSquare className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold text-foreground">Accountability Check-in</h3>
          <button onClick={onClose} className="ml-auto text-muted-foreground hover:text-muted-foreground">
            <X className="h-4 w-4" />
          </button>
        </div>

        {done ? (
          <div className="text-center py-4">
            <Sparkles className="h-8 w-8 text-primary mx-auto mb-2" />
            <p className="text-sm text-foreground font-medium">Check-in saved</p>
            <p className="text-xs text-muted-foreground mt-1">Keep showing up.</p>
          </div>
        ) : (
          <>
            <div className="mb-3">
              <label className="text-xs text-muted-foreground mb-1 block">Current venture status</label>
              <div className="flex gap-2 flex-wrap">
                {STATUS_OPTIONS.map(opt => (
                  <button key={opt.value} onClick={() => setStatus(opt.value)}
                    className={`px-2.5 py-1 rounded-lg text-xs border transition-colors ${
                      status === opt.value
                        ? 'bg-primary/20 border-primary/40 text-primary'
                        : 'bg-muted border-border text-muted-foreground hover:bg-muted'
                    }`}
                  >{opt.label}</button>
                ))}
              </div>
            </div>

            <div className="mb-3">
              <label className="text-xs text-muted-foreground mb-1 block">What's working / what you've done this week</label>
              <textarea
                className="w-full bg-muted border border-border rounded-xl text-sm text-foreground px-3 py-2 resize-none focus:outline-none focus:border-primary/50"
                rows={3}
                placeholder="Progress notes..."
                value={notes}
                onChange={e => setNotes(e.target.value)}
              />
            </div>

            <div className="mb-4">
              <label className="text-xs text-muted-foreground mb-1 block">Current blockers (one per line)</label>
              <textarea
                className="w-full bg-muted border border-border rounded-xl text-sm text-foreground px-3 py-2 resize-none focus:outline-none focus:border-primary/50"
                rows={2}
                placeholder="e.g. Can't reach target customers..."
                value={blockers}
                onChange={e => setBlockers(e.target.value)}
              />
            </div>

            {err && <p className="text-xs text-red-700 mb-2">{err}</p>}

            <div className="flex gap-2">
              <button onClick={onClose}
                className="flex-1 py-2 rounded-xl border border-border text-sm text-muted-foreground hover:bg-muted">
                Cancel
              </button>
              <button onClick={submit} disabled={saving}
                className="flex-1 py-2 rounded-xl bg-primary/30 border border-primary/40 text-sm text-primary hover:bg-primary/40 disabled:opacity-40">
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
      <div className="bg-background border border-border rounded-2xl p-6 w-full max-w-md shadow-2xl">
        <div className="flex items-center gap-2 mb-4">
          <PlusCircle className="h-4 w-4 text-primary" />
          <h3 className="text-sm font-semibold text-foreground">Start New Venture</h3>
          <button onClick={onClose} className="ml-auto text-muted-foreground hover:text-muted-foreground">
            <X className="h-4 w-4" />
          </button>
        </div>

        <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-3 mb-4 flex items-start gap-2">
          <AlertTriangle className="h-4 w-4 text-amber-800 mt-0.5 shrink-0" />
          <p className="text-xs text-amber-800 leading-relaxed">
            Your current venture will be archived. Your founder profile and all insights are preserved and will inform your new journey.
          </p>
        </div>

        <div className="mb-4">
          <label className="text-xs text-muted-foreground mb-1 block">Initial idea (optional)</label>
          <textarea
            className="w-full bg-muted border border-border rounded-xl text-sm text-foreground px-3 py-2 resize-none focus:outline-none focus:border-primary/40"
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
          <span className="text-xs text-muted-foreground">I understand my current venture will be archived</span>
        </label>

        {err && <p className="text-xs text-red-700 mb-2">{err}</p>}

        <div className="flex gap-2">
          <button onClick={onClose}
            className="flex-1 py-2 rounded-xl border border-border text-sm text-muted-foreground hover:bg-muted">
            Cancel
          </button>
          <button onClick={start} disabled={saving || !confirmed}
            className="flex-1 py-2 rounded-xl bg-primary/30 border border-primary/40 text-sm text-primary hover:bg-primary/40 disabled:opacity-40">
            {saving ? <Loader2 className="h-4 w-4 animate-spin mx-auto" /> : 'Start New Venture'}
          </button>
        </div>
      </div>
    </div>
  )
}
