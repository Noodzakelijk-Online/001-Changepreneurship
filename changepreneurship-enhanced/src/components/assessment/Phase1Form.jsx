/**
 * Phase1Form — Entrepreneur Discovery
 *
 * Dark-themed multi-step form that:
 *  1. Collects venture context + founder readiness data
 *  2. POSTs to /api/v1/phase1/submit → creates FounderReadinessProfile
 *  3. Receives the atomically completed assessment/profile result
 *  4. Shows the resulting route recommendation + readiness summary
 */

import { useState, useCallback, useRef } from 'react'
import { useNavigate } from 'react-router'
import { CheckCircle, ArrowRight, ChevronRight, AlertTriangle, ShieldAlert, Zap, ClipboardList, Users, RefreshCw } from 'lucide-react'
import { Link } from 'react-router'
import apiService from '../../services/api'
import { readinessStatusLabel } from '../../lib/readinessStatus.js'
import {
  BURNOUT_SIGNAL_OPTIONS,
  LIFE_CHAOS_SIGNAL_OPTIONS,
  buildPhase1Payload,
  buildPhase1RoutingResponses,
  isPhase1StepAnswered,
  markNoSignals,
  resolvePhase1SubmissionAttempt,
  updateSignalSelection,
} from './phase1FormContract'

// ─── Step definitions ──────────────────────────────────────────────────────────

const STEPS = [
  {
    id: 'idea',
    title: "What are you trying to build or explore?",
    description: "Describe the idea, problem, or area you are exploring. It is okay if it is still vague.",
    field: 'idea_description',
    type: 'textarea',
    placeholder: "E.g. An app to help freelancers manage invoices automatically, without needing an accountant...",
  },
  {
    id: 'motivation',
    title: "Why does this matter to you personally?",
    description: "Be honest — your reasons do not need to sound impressive.",
    field: 'motivation_raw',
    type: 'textarea',
    placeholder: "E.g. I lost my job and need income. / I genuinely believe this problem is underserved...",
  },
  {
    id: 'target_user',
    title: "Who do you think this is for?",
    description: "Describe the specific type of person you imagine using or buying this.",
    field: 'target_user_description',
    type: 'textarea',
    placeholder: "E.g. Freelance designers in their 30s who work solo and hate admin...",
  },
  {
    id: 'time',
    title: "How many hours per week can you realistically commit?",
    description: "Think about a normal week — not your best-case week.",
    field: 'weekly_available_hours',
    type: 'slider',
    min: 0,
    max: 80,
    step: 1,
    defaultValue: 10,
    suffix: 'h',
    hint: null,
  },
  {
    id: 'financial',
    title: "Do you have financial runway?",
    description: "Roughly how many months could you cover your basic costs if this earns nothing?",
    field: 'financial_runway_months',
    type: 'slider',
    min: 0,
    max: 36,
    step: 1,
    defaultValue: 6,
    suffix: 'mo',
    hint: "We ask this to give you honest guidance. Low runway does not stop you — it shapes which path is safest.",
    additionalFields: [
      {
        field: 'income_stable',
        label: 'Do you have a stable income source right now?',
        type: 'boolean-radio',
        options: [
          { value: true, label: 'Yes — my income is currently stable' },
          { value: false, label: 'No — my income is not currently stable' },
        ],
      },
    ],
  },
  {
    id: 'validation',
    title: "Have you spoken to real people who have this problem?",
    description: "This means conversations, not surveys or internet research.",
    field: 'has_spoken_to_users',
    type: 'radio',
    options: [
      { value: 'yes_multiple', label: 'Yes — I have spoken to multiple people in depth' },
      { value: 'yes_briefly', label: 'Yes — I have had some conversations' },
      { value: 'no_but_know_them', label: 'Not yet — but I know people who have this problem' },
      { value: 'no', label: 'Not yet' },
    ],
  },
  {
    id: 'experience',
    title: 'What experience can you build on?',
    description: 'A practical snapshot helps us suggest a sensible first step. It is not a pass-or-fail score.',
    type: 'skills-profile',
  },
  {
    id: 'support',
    title: 'What support or delivery route is already in place?',
    description: 'Answer yes only when the support is real for this venture. Reported support may still need evidence before it clears a risk.',
    type: 'skills-support',
  },
  {
    id: 'customers',
    title: 'Do you currently have any paying customers?',
    description: 'Answer for this venture or the work that directly became this venture.',
    field: 'paying_customers_exist',
    type: 'boolean-radio',
    options: [
      { value: true, label: 'Yes — at least one customer is paying now' },
      { value: false, label: 'No — nobody is paying yet' },
    ],
  },
  {
    id: 'legal',
    title: "Any legal or employment restrictions?",
    description: "These questions help us give you accurate guidance — not to disqualify you.",
    field: 'legal_restrictions',
    type: 'checklist',
    hint: "Honest answers let us guide you correctly. None of these are automatic disqualifiers, but some require legal advice first.",
    options: [
      { value: 'has_non_compete', label: 'I have a non-compete agreement with a current or former employer' },
      { value: 'employer_ip_risk', label: "I am building this using my employer's tools, time, or data" },
      { value: 'immigration_restriction', label: 'My visa or immigration status may restrict self-employment' },
      { value: 'illegal_venture', label: 'The venture involves activities that may be illegal in my country' },
    ],
  },
  {
    id: 'fears',
    title: "What are you most afraid could go wrong?",
    description: "This helps us understand your risk tolerance. There are no wrong answers.",
    field: 'primary_fear',
    type: 'textarea',
    placeholder: "E.g. Running out of money / Embarrassing myself / Not being taken seriously...",
  },
  {
    id: 'wellbeing',
    title: 'How is your capacity right now?',
    description: 'Use today and the last two weeks as your reference point. These answers shape the safest pace for your next steps.',
    type: 'wellbeing',
  },
  {
    id: 'stability',
    title: 'Are any of these affecting you right now?',
    description: 'Choose every item that applies, or explicitly choose “None apply” for each group.',
    type: 'signal-groups',
  },
]

// ─── Route colours ─────────────────────────────────────────────────────────────

const ROUTE_STYLE = {
  CONTINUE: { bar: 'bg-emerald-500', badge: 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30' },
  PAUSE:    { bar: 'bg-yellow-500',  badge: 'bg-yellow-500/15  text-yellow-300  border-yellow-500/30'  },
  STOP:     { bar: 'bg-red-500',     badge: 'bg-red-500/15     text-red-300     border-red-500/30'     },
  PIVOT:    { bar: 'bg-orange-500',  badge: 'bg-orange-500/15  text-orange-300  border-orange-500/30'  },
}

const WELLBEING_RATINGS = [0, 1, 2, 3, 4, 5]

function RatingGroup({ id, legend, description, value, onChange }) {
  const descriptionId = `${id}-description`
  return (
    <fieldset className="space-y-3" aria-describedby={descriptionId}>
      <legend className="text-sm font-semibold text-gray-200">{legend}</legend>
      <p id={descriptionId} className="text-xs leading-relaxed text-gray-400">{description}</p>
      <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
        {WELLBEING_RATINGS.map(rating => (
          <label
            key={rating}
            className={`flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-lg border px-3 py-2 text-sm transition-colors ${
              value === rating
                ? 'border-cyan-500/60 bg-cyan-500/10 text-white'
                : 'border-white/10 bg-black/20 text-gray-300 hover:border-white/20'
            }`}
          >
            <input
              type="radio"
              name={id}
              value={rating}
              checked={value === rating}
              onChange={() => onChange(rating)}
              className="h-6 w-6 shrink-0 accent-cyan-500"
            />
            <span className="font-semibold tabular-nums">{rating}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

function SignalCheckboxGroup({ id, legend, description, options, value, onChange }) {
  const descriptionId = `${id}-description`
  const answered = Array.isArray(value)
  return (
    <fieldset className="space-y-3" aria-describedby={descriptionId}>
      <legend className="text-sm font-semibold text-gray-200">{legend}</legend>
      <p id={descriptionId} className="text-xs leading-relaxed text-gray-400">{description}</p>
      <div className="space-y-2">
        {options.map(option => (
          <label
            key={option.value}
            className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border border-white/10 bg-black/20 px-3 py-2 text-sm text-gray-300 transition-colors hover:border-white/20"
          >
            <input
              type="checkbox"
              name={id}
              value={option.value}
              checked={answered && value.includes(option.value)}
              onChange={event => onChange(
                updateSignalSelection(value, option.value, event.target.checked),
              )}
              className="h-6 w-6 shrink-0 accent-cyan-500"
            />
            <span>{option.label}</span>
          </label>
        ))}
        <label className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border border-dashed border-cyan-500/30 bg-cyan-500/5 px-3 py-2 text-sm font-medium text-cyan-200 transition-colors hover:border-cyan-500/50">
          <input
            type="checkbox"
            name={`${id}-none`}
            checked={answered && value.length === 0}
            onChange={event => onChange(markNoSignals(event.target.checked))}
            className="h-6 w-6 shrink-0 accent-cyan-500"
          />
          <span>None apply</span>
        </label>
      </div>
    </fieldset>
  )
}

function BooleanQuestionGroup({ id, legend, description, value, onChange }) {
  return (
    <fieldset className="space-y-2 border-t border-white/10 pt-4">
      <legend className="text-sm font-semibold text-gray-200">{legend}</legend>
      <p className="text-xs text-gray-400">{description}</p>
      <div className="grid gap-2 sm:grid-cols-2">
        {[{ value: true, label: 'Yes' }, { value: false, label: 'Not currently' }].map(option => (
          <label
            key={String(option.value)}
            className={`flex min-h-12 cursor-pointer items-center gap-3 rounded-xl border px-3 py-2 text-sm transition-colors ${
              value === option.value
                ? 'border-cyan-500/50 bg-cyan-500/8 text-white'
                : 'border-white/10 bg-black/20 text-gray-300 hover:border-white/20'
            }`}
          >
            <input
              type="radio"
              name={id}
              value={String(option.value)}
              checked={value === option.value}
              onChange={() => onChange(option.value)}
              className="h-6 w-6 shrink-0 accent-cyan-500"
            />
            <span>{option.label}</span>
          </label>
        ))}
      </div>
    </fieldset>
  )
}

// ─── Result screen ─────────────────────────────────────────────────────────────

function ResultScreen({ result, onContinue }) {
  const route = result?.recommended_route || 'CONTINUE'
  const style = ROUTE_STYLE[route] || ROUTE_STYLE.CONTINUE
  const matrix = result?.founder_matrix || {}
  const dims = matrix.dimensions || result?.dimensions || {}
  const recommendation = matrix.operating_recommendation || result?.ai_narrative?.next_step_explanation || ''
  const aiNarrative = result?.ai_narrative?.narrative || ''
  const activeBlockers = result?.active_blockers || []
  const firstAction = result?.first_action || null

  const DIM_LABELS = {
    financial_readiness: 'Financial Readiness',
    motivation_quality: 'Motivation Quality',
    time_capacity: 'Time Capacity',
    founder_market_fit: 'Founder–Market Fit',
    legal_employment: 'Legal & Employment',
    financial: 'Financial Readiness',
    skills_experience: 'Skills & Experience',
    idea_clarity: 'Idea Clarity',
    health_energy: 'Energy & Wellbeing',
  }

  const STATUS_COLORS = {
    'Strong':      'text-emerald-400',
    'Adequate':    'text-sky-400',
    'Watch':       'text-yellow-400',
    'Soft Block':  'text-orange-400',
    'Hard Block':  'text-red-400',
    'Hard Stop':   'text-red-500',
  }

  // Support both nested (founder_matrix.dimensions) and flat (result.dimensions) formats
  const dimEntries = Object.entries(dims).filter(([, v]) => {
    if (typeof v === 'object' && v !== null) return Number.isFinite(v.level)
    return false
  })

  return (
    <div className="max-w-2xl mx-auto px-4 py-10 space-y-6">
      {/* Header */}
      <div className="text-center space-y-2">
        <div className="inline-flex items-center justify-center w-14 h-14 rounded-2xl bg-emerald-500/10 mb-2">
          <CheckCircle className="w-8 h-8 text-emerald-400" />
        </div>
        <h1 className="text-2xl font-bold text-white">Analysis Complete</h1>
        <p className="text-gray-400 text-sm">Your founder profile has been created.</p>
      </div>

      {/* Route banner */}
      <div className={`rounded-xl border p-5 ${style.badge}`}>
        <div className="flex items-center gap-3 mb-2">
          <span className={`text-xs font-bold uppercase tracking-widest px-2 py-0.5 rounded border ${style.badge}`}>
            {route}
          </span>
          <span className="text-white font-semibold text-sm">Recommended Path</span>
        </div>
        {recommendation && (
          <p className="text-sm leading-relaxed opacity-90">{recommendation}</p>
        )}
        {!recommendation && aiNarrative && (
          <p className="text-sm leading-relaxed opacity-90">{aiNarrative.slice(0, 300)}{aiNarrative.length > 300 ? '…' : ''}</p>
        )}
      </div>

      {/* Active blockers — platform contradiction warnings */}
      {activeBlockers.length > 0 && (
        <div className="space-y-2">
          <h3 className="text-xs font-semibold text-slate-500 uppercase tracking-wider flex items-center gap-1.5">
            <ShieldAlert className="h-3.5 w-3.5" />
            Issues to address
          </h3>
          {activeBlockers.slice(0, 3).map((blocker, i) => {
            const isHard = (blocker.level || 0) >= 4 || (blocker.severity || 0) >= 4
            return (
              <div key={i} className={`rounded-xl border p-3 text-xs leading-relaxed ${
                isHard
                  ? 'border-red-500/30 bg-red-500/5 text-red-300'
                  : 'border-orange-500/20 bg-orange-500/5 text-orange-300'
              }`}>
                <p className="font-semibold mb-0.5">
                  {(blocker.type || blocker.dimension || 'Blocker').replace(/_/g, ' ')}
                </p>
                <p className="opacity-80">{blocker.reason || blocker.message || blocker.explanation}</p>
                {blocker.unlock_condition && (
                  <p className="mt-1 opacity-60">To unlock: {blocker.unlock_condition}</p>
                )}
              </div>
            )
          })}
        </div>
      )}

      {result?.compensation_rules?.length > 0 && (
        <section className="space-y-3 rounded-xl border border-cyan-500/20 bg-cyan-500/5 p-4" aria-labelledby="phase1-support-heading">
          <div>
            <h3 id="phase1-support-heading" className="text-sm font-semibold text-cyan-200">Support that may help</h3>
            <p className="mt-1 text-xs leading-relaxed text-gray-400">These factors can shape a safer route. They do not clear a blocker until the listed evidence is reviewed.</p>
          </div>
          {result.compensation_rules.slice(0, 4).map(rule => (
            <div key={rule.rule_id || `${rule.risk_compensated}-${rule.compensator}`} className="border-t border-white/8 pt-3">
              <p className="text-xs font-medium text-white">{rule.note}</p>
              {rule.condition && <p className="mt-1 text-xs text-gray-400">Next: {rule.condition}</p>}
            </div>
          ))}
        </section>
      )}

      {/* Dimension snapshot */}
      {dimEntries.length > 0 && (
        <div className="bg-white/3 border border-white/5 rounded-xl p-5 space-y-3">
          <h3 className="text-xs font-semibold text-gray-500 uppercase tracking-wider">Founder Health Snapshot</h3>
          {dimEntries.map(([key, d]) => (
            <div key={key} className="flex items-center justify-between">
              <span className="text-sm text-gray-300">{DIM_LABELS[key] || key.replace(/_/g, ' ')}</span>
              <span className={`text-xs font-medium ${STATUS_COLORS[d.status_label] || STATUS_COLORS[d.level] || 'text-gray-400'}`}>
                {d.status_label || readinessStatusLabel(d.level)}
              </span>
            </div>
          ))}
        </div>
      )}

      {/* Pattern tags */}
      {matrix.pattern_tags?.length > 0 && (
        <div className="flex flex-wrap gap-2">
          {matrix.pattern_tags.map((tag, i) => {
            const isWarning = /risk|constraint|watch|gap|needed/i.test(tag)
            return (
              <span
                key={i}
                className={`text-xs px-2 py-0.5 rounded-full border font-medium ${
                  isWarning
                    ? 'bg-orange-500/10 text-orange-300 border-orange-500/20'
                    : 'bg-emerald-500/10 text-emerald-300 border-emerald-500/20'
                }`}
              >
                {tag}
              </span>
            )
          })}
        </div>
      )}

      {/* First action proposed by platform */}
      {firstAction && (
        <div className="rounded-xl border border-indigo-500/20 bg-indigo-500/5 p-4">
          <div className="flex items-start gap-2 mb-2">
            <Zap className="h-4 w-4 text-indigo-400 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs font-semibold text-indigo-300 mb-0.5">Platform proposed your first action</p>
              <p className="text-xs text-slate-400 leading-relaxed">{firstAction.rationale}</p>
            </div>
          </div>
          <Link
            to="/action-center"
            className="inline-flex items-center gap-1.5 text-xs text-indigo-400 hover:text-indigo-300 underline underline-offset-2"
          >
            <ClipboardList className="h-3 w-3" />
            Review in Action Center
          </Link>
        </div>
      )}

      {/* CTA */}
      <div className="space-y-3">
        <button
          onClick={onContinue}
          className="w-full flex items-center justify-center gap-2 py-3.5 px-6 bg-cyan-500 hover:bg-cyan-400 text-black font-bold rounded-xl transition-colors text-sm"
        >
          Continue to Phase 2: Idea Discovery
          <ArrowRight className="w-4 h-4" />
        </button>
        <p className="text-center text-xs text-gray-600">Phase 2 is now unlocked in your dashboard</p>
      </div>
    </div>
  )
}

// ─── TASK-15: Routing Decision Inline Card ────────────────────────────────────
const ROUTE_TYPE_META = {
  STABILIZE: {
    color: 'text-amber-300',
    bg: 'bg-amber-500/10 border-amber-500/25',
    icon: ShieldAlert,
    label: 'Stabilize First',
    cta: { text: 'View Preparation Track', to: '/prepare' },
  },
  VALIDATE: {
    color: 'text-cyan-300',
    bg: 'bg-cyan-500/10 border-cyan-500/25',
    icon: ClipboardList,
    label: 'Validate Before Continuing',
    cta: null,
  },
  REFER: {
    color: 'text-orange-300',
    bg: 'bg-orange-500/10 border-orange-500/25',
    icon: Users,
    label: 'Seek Professional Advice',
    cta: null,
  },
  PAUSE: {
    color: 'text-yellow-300',
    bg: 'bg-yellow-500/10 border-yellow-500/25',
    icon: AlertTriangle,
    label: 'Take a Moment',
    cta: null,
  },
}

function RoutingDecisionCard({ decision, onDismiss }) {
  const actionType = decision.next_action?.type || 'REVIEW_CURRENT_PHASE'
  const meta = ROUTE_TYPE_META[actionType] || null
  if (!meta) return null

  const IconComp = meta.icon
  const rmsg = decision.reroute_message

  return (
    <div className={`rounded-xl border px-4 py-3 space-y-2 ${meta.bg}`}>
      <div className="flex items-start gap-2.5">
        <IconComp className={`h-4 w-4 mt-0.5 flex-shrink-0 ${meta.color}`} />
        <div className="flex-1">
          <p className={`text-sm font-semibold ${meta.color}`}>{meta.label}</p>
          {rmsg?.full_text && (
            <p className="text-xs text-gray-300 mt-1 leading-relaxed">{rmsg.full_text}</p>
          )}
          {rmsg?.unlock_condition && (
            <p className="text-xs text-gray-400 mt-1">
              <span className="font-semibold text-gray-300">Unlock condition: </span>
              {rmsg.unlock_condition}
            </p>
          )}
          <div className="flex items-center gap-3 mt-2.5 flex-wrap">
            {meta.cta && (
              <Link to={meta.cta.to}
                className={`text-xs font-semibold px-3 py-1.5 rounded-lg bg-white/10 hover:bg-white/20 transition-colors ${meta.color}`}>
                {meta.cta.text}
              </Link>
            )}
            <button onClick={onDismiss} className="text-xs text-gray-500 hover:text-gray-300 transition-colors">
              Continue anyway
            </button>
          </div>
        </div>
      </div>
    </div>
  )
}

// ─── Main component ────────────────────────────────────────────────────────────

export default function Phase1Form({ onSubmitSuccess, onContinueToNextPhase }) {
  const navigate = useNavigate()

  const [step, setStep] = useState(0)
  const [formData, setFormData] = useState({})
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const submissionAttemptRef = useRef(null)

  // TASK-15: PathDecisionEngine routing state
  const [routingDecision, setRoutingDecision] = useState(null)
  const [routingLoading, setRoutingLoading] = useState(false)
  const [routingDismissed, setRoutingDismissed] = useState(false)

  // Significant steps that trigger routing evaluation (financial, validation, legal)
  const ROUTING_TRIGGER_STEPS = new Set(['financial', 'validation', 'legal'])

  const evaluateRouting = useCallback(async (currentFormData) => {
    setRoutingLoading(true)
    try {
      const res = await apiService.request('/v1/routing/evaluate', {
        method: 'POST',
        body: JSON.stringify({
          responses: buildPhase1RoutingResponses(currentFormData),
          current_phase: 1,
        }),
      })
      if (res.success && res.data) {
        // Only surface as a blocking card if it's a genuine reroute (not CONTINUE)
        const decision = res.data
        if (decision.is_reroute || (decision.next_action?.type && decision.next_action.type !== 'REVIEW_CURRENT_PHASE')) {
          setRoutingDecision(decision)
          setRoutingDismissed(false)
        }
      }
    } catch (_) {
      // Routing failure is non-blocking — swallow silently
    } finally {
      setRoutingLoading(false)
    }
  }, [])

  async function handleNext() {
    // Evaluate routing on significant questions
    if (ROUTING_TRIGGER_STEPS.has(current.id)) {
      await evaluateRouting(formData)
    }
    setStep(s => s + 1)
  }

  const current = STEPS[step]
  const totalSteps = STEPS.length
  const progressPct = Math.round(((step + 1) / totalSteps) * 100)
  const stepTitleId = `phase1-step-${current.id}-title`
  const stepDescriptionId = `phase1-step-${current.id}-description`
  const stepOwnsLegend = current.type === 'radio' || current.type === 'boolean-radio'

  function handleChange(field, value) {
    setFormData(prev => ({ ...prev, [field]: value }))
  }

  function canProceed() {
    return isPhase1StepAnswered(current, formData)
  }

  async function handleSubmit() {
    setLoading(true)
    setError(null)

    try {
      const payload = buildPhase1Payload(formData)
      const submissionAttempt = resolvePhase1SubmissionAttempt(
        submissionAttemptRef.current,
        payload,
      )
      submissionAttemptRef.current = submissionAttempt
      const res = await apiService.request('/v1/phase1/submit', {
        method: 'POST',
        headers: { 'Idempotency-Key': submissionAttempt.idempotencyKey },
        body: JSON.stringify(payload),
      })

      if (!res.success) {
        // A metered request may be blocked before cost is incurred.
        if (res.requiresCredits) {
          navigate(res.billingUrl || '/billing')
          return
        }
        throw new Error(res.error || 'Server error')
      }

      const data = res.data
      submissionAttemptRef.current = null

      // Phase 1 submit atomically creates the canonical profile and completes
      // the assessment. Notify state providers only after that request succeeds.
      window.dispatchEvent(new CustomEvent('cp:phase-complete', {
        detail: { phase: 'self_discovery' },
      }))

      if (onSubmitSuccess) {
        onSubmitSuccess(data)
      }
      setResult(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  // ── Result screen ──────────────────────────────────────────────────────────
  if (result) {
    return (
      <ResultScreen
        result={result}
        onContinue={() => {
          if (onContinueToNextPhase) {
            onContinueToNextPhase()
          } else {
            navigate('/assessment/idea-discovery')
          }
        }}
      />
    )
  }

  // ── Form ───────────────────────────────────────────────────────────────────
  return (
    <div className="max-w-2xl mx-auto px-4 py-8 space-y-6" aria-busy={loading || routingLoading}>
      {/* Header */}
      <div>
        <h1 className="text-2xl font-bold text-white mb-1">Entrepreneur Discovery</h1>
        <p className="text-gray-400 text-sm">
          Answer honestly — this shapes your recommended path. Step {step + 1} of {totalSteps}.
        </p>
      </div>

      {/* Progress bar */}
      <div className="space-y-1.5">
        <div className="flex justify-between text-xs text-gray-500">
          <span>{current.title.split(' ').slice(0, 4).join(' ')}…</span>
          <span>{progressPct}%</span>
        </div>
        <div
          className="w-full bg-white/5 rounded-full h-1.5"
          role="progressbar"
          aria-label="Assessment progress"
          aria-valuemin={0}
          aria-valuemax={100}
          aria-valuenow={progressPct}
        >
          <div
            className="bg-cyan-500 h-1.5 rounded-full transition-all duration-300"
            style={{ width: `${progressPct}%` }}
          />
        </div>
      </div>

      {/* Step card */}
      <div className="bg-white/3 border border-white/8 rounded-2xl p-6 space-y-4">
        {!stepOwnsLegend && (
          <div>
            <h2 id={stepTitleId} className="text-lg font-semibold text-white mb-1">{current.title}</h2>
            <p id={stepDescriptionId} className="text-gray-400 text-sm">{current.description}</p>
          </div>
        )}

        {/* Hint box */}
        {current.hint && (
          <div className="flex gap-2 bg-cyan-500/5 border border-cyan-500/15 rounded-lg px-4 py-3 text-sm text-cyan-200/80">
            <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5 text-cyan-400" />
            <span>{current.hint}</span>
          </div>
        )}

        {/* ── Textarea ── */}
        {current.type === 'textarea' && (
          <textarea
            id={`phase1-${current.field}`}
            rows={4}
            maxLength={4000}
            aria-labelledby={stepTitleId}
            aria-describedby={stepDescriptionId}
            className="w-full bg-black/40 border border-white/10 rounded-xl px-4 py-3 text-sm text-white placeholder-gray-600 focus:outline-none focus:border-cyan-500/50 focus:ring-1 focus:ring-cyan-500/20 resize-none transition-colors"
            placeholder={current.placeholder}
            value={formData[current.field] || ''}
            onChange={e => handleChange(current.field, e.target.value)}
          />
        )}

        {/* ── Slider ── */}
        {current.type === 'slider' && (
          <div className="space-y-3">
            {(() => {
              const answered = Number.isInteger(formData[current.field])
              const displayedValue = answered
                ? formData[current.field]
                : current.defaultValue
              return (
                <>
            <div className="flex items-center gap-4">
              <input
                id={`phase1-${current.field}`}
                type="range"
                min={current.min}
                max={current.max}
                step={current.step}
                value={displayedValue}
                onChange={e => handleChange(current.field, Number(e.target.value))}
                aria-labelledby={stepTitleId}
                aria-describedby={stepDescriptionId}
                className="flex-1 accent-cyan-500"
              />
              <span className="text-2xl font-bold text-cyan-400 w-16 text-right tabular-nums">
                {displayedValue}
                <span className="text-sm font-normal text-gray-500 ml-0.5">{current.suffix}</span>
              </span>
            </div>
            {!answered && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-cyan-500/20 bg-cyan-500/5 px-3 py-2">
                <p className="text-xs text-cyan-100/80">
                  Move the slider or confirm the displayed value to record your answer.
                </p>
                <button
                  type="button"
                  onClick={() => handleChange(current.field, displayedValue)}
                  className="min-h-11 rounded-lg border border-cyan-500/40 px-3 py-2 text-xs font-semibold text-cyan-200 hover:border-cyan-400"
                >
                  Use {displayedValue}{current.suffix}
                </button>
              </div>
            )}
                </>
              )
            })()}
            {current.additionalFields?.map(af => (
              <fieldset key={af.field} className="space-y-2 border-t border-white/10 pt-4">
                <legend className="text-sm font-semibold text-gray-200">{af.label}</legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {af.options.map(option => (
                    <label
                      key={String(option.value)}
                      className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border border-white/10 bg-black/20 px-3 py-2 text-sm text-gray-300 hover:border-white/20"
                    >
                      <input
                        type="radio"
                        name={`phase1-${af.field}`}
                        value={String(option.value)}
                        checked={formData[af.field] === option.value}
                        onChange={() => handleChange(af.field, option.value)}
                        className="h-6 w-6 shrink-0 accent-cyan-500"
                      />
                      <span>{option.label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            ))}
          </div>
        )}

        {/* ── Radio ── */}
        {(current.type === 'radio' || current.type === 'boolean-radio') && (
          <fieldset className="space-y-3" aria-describedby={stepDescriptionId}>
            <legend id={stepTitleId} className="text-lg font-semibold text-white">
              {current.title}
            </legend>
            <p id={stepDescriptionId} className="text-sm text-gray-400">{current.description}</p>
            <div className="space-y-2">
            {current.options.map(opt => {
              const selected = formData[current.field] === opt.value
              return (
                <label
                  key={opt.value}
                  className={`w-full min-h-12 flex cursor-pointer items-center gap-3 p-3 rounded-xl border text-left transition-all duration-150 text-sm ${
                    selected
                      ? 'border-cyan-500/50 bg-cyan-500/8 text-white'
                      : 'border-white/8 bg-black/20 text-gray-400 hover:border-white/15 hover:text-gray-300'
                  }`}
                >
                  <input
                    type="radio"
                    name={`phase1-${current.field}`}
                    value={String(opt.value)}
                    checked={selected}
                    onChange={() => handleChange(current.field, opt.value)}
                    className="h-6 w-6 shrink-0 accent-cyan-500"
                  />
                  <span>{opt.label}</span>
                </label>
              )
            })}
            </div>
          </fieldset>
        )}

        {/* ── Checklist ── */}
        {current.type === 'checklist' && (
          <SignalCheckboxGroup
            id="phase1-legal-restrictions"
            legend="Select every restriction that applies"
            description="If none apply, explicitly choose None apply."
            options={current.options}
            value={formData[current.field]}
            onChange={value => handleChange(current.field, value)}
          />
        )}

        {/* ── Required wellbeing ratings ── */}
        {current.type === 'wellbeing' && (
          <div className="space-y-6" aria-labelledby={stepTitleId}>
            <RatingGroup
              id="phase1-stress-level"
              legend="Current stress level"
              description="0 means minimal stress. 5 means the highest stress you can manage right now."
              value={formData.stress_level}
              onChange={value => handleChange('stress_level', value)}
            />
            <div className="border-t border-white/10 pt-6">
              <RatingGroup
                id="phase1-energy-level"
                legend="Current energy level"
                description="0 means no usable energy. 5 means consistently strong energy."
                value={formData.energy_level}
                onChange={value => handleChange('energy_level', value)}
              />
            </div>
          </div>
        )}

        {/* ── Required stability signals ── */}
        {current.type === 'signal-groups' && (
          <div className="space-y-6" aria-labelledby={stepTitleId}>
            <SignalCheckboxGroup
              id="phase1-burnout-signals"
              legend="Burnout signals"
              description="Select all signals you have noticed during the last two weeks."
              options={BURNOUT_SIGNAL_OPTIONS}
              value={formData.burnout_signals}
              onChange={value => handleChange('burnout_signals', value)}
            />
            <div className="border-t border-white/10 pt-6">
              <SignalCheckboxGroup
                id="phase1-life-chaos-signals"
                legend="Life disruptions"
                description="Select current disruptions that could make venture work unsafe or unrealistic."
                options={LIFE_CHAOS_SIGNAL_OPTIONS}
                value={formData.life_chaos_signals}
                onChange={value => handleChange('life_chaos_signals', value)}
              />
            </div>
          </div>
        )}

        {current.type === 'skills-profile' && (
          <div className="space-y-6" aria-labelledby={stepTitleId}>
            <RatingGroup
              id="phase1-domain-skill-level"
              legend="How confident are you doing the core work this venture needs?"
              description="0 means you have little experience with it today. 5 means you can do it independently and reliably."
              value={formData.domain_skill_level}
              onChange={value => handleChange('domain_skill_level', value)}
            />
            <div className="space-y-3 border-t border-white/10 pt-6">
              <label htmlFor="phase1-relevant-experience-years" className="text-sm font-semibold text-gray-200">
                Years of relevant experience in this field
              </label>
              <p className="text-xs text-gray-400">Count work, study, or hands-on experience that directly relates to the venture.</p>
              <div className="flex items-center gap-4">
                <input
                  id="phase1-relevant-experience-years"
                  type="range"
                  min="0"
                  max="30"
                  step="1"
                  value={Number.isInteger(formData.relevant_experience_years) ? formData.relevant_experience_years : 0}
                  onChange={event => handleChange('relevant_experience_years', Number(event.target.value))}
                  aria-describedby="phase1-experience-confirmation"
                  className="flex-1 accent-cyan-500"
                />
                <span className="w-20 text-right text-xl font-bold tabular-nums text-cyan-400">
                  {Number.isInteger(formData.relevant_experience_years) ? formData.relevant_experience_years : 0} yr
                </span>
              </div>
              {!Number.isInteger(formData.relevant_experience_years) && (
                <button
                  id="phase1-experience-confirmation"
                  type="button"
                  onClick={() => handleChange('relevant_experience_years', 0)}
                  className="min-h-11 rounded-lg border border-cyan-500/40 px-3 py-2 text-xs font-semibold text-cyan-200 hover:border-cyan-400"
                >
                  Confirm 0 years
                </button>
              )}
            </div>
            <BooleanQuestionGroup
              id="phase1-execution-history"
              legend="Have you completed a similar project before?"
              description="A completed project can show practical execution experience, even if it was not a business."
              value={formData.execution_history}
              onChange={value => handleChange('execution_history', value)}
            />
          </div>
        )}

        {current.type === 'skills-support' && (
          <div className="space-y-1" aria-labelledby={stepTitleId}>
            <BooleanQuestionGroup
              id="phase1-relevant-mentor"
              legend="Do you have an actively involved mentor or adviser with relevant experience?"
              description="Count someone who is already advising this venture, not a contact you might approach."
              value={formData.has_relevant_mentor}
              onChange={value => handleChange('has_relevant_mentor', value)}
            />
            <BooleanQuestionGroup
              id="phase1-technical-cofounder"
              legend="Is a technical co-founder or partner committed to this venture?"
              description="A possible future collaborator does not count as committed support."
              value={formData.has_technical_cofounder}
              onChange={value => handleChange('has_technical_cofounder', value)}
            />
            <BooleanQuestionGroup
              id="phase1-nocode-route"
              legend="Will your first test use a manual or no-code route instead of custom development?"
              description="This can reduce early technical exposure; it does not approve custom development or sensitive-data handling."
              value={formData.using_nocode_tools}
              onChange={value => handleChange('using_nocode_tools', value)}
            />
          </div>
        )}
      </div>

      {/* Error */}
      {error && (
        <div role="alert" className="flex gap-2 bg-red-500/10 border border-red-500/20 rounded-xl px-4 py-3 text-sm text-red-300">
          <AlertTriangle className="w-4 h-4 shrink-0 mt-0.5" />
          <span>{error}</span>
        </div>
      )}

      {/* TASK-15: Inline routing decision card */}
      {routingDecision && !routingDismissed && (
        <RoutingDecisionCard
          decision={routingDecision}
          onDismiss={() => setRoutingDismissed(true)}
        />
      )}

      {/* Navigation */}
      <div className="flex items-center justify-between pt-1">
        <button
          onClick={() => setStep(s => s - 1)}
          disabled={step === 0}
          className="px-4 py-2 text-sm text-gray-500 hover:text-gray-300 disabled:opacity-0 disabled:pointer-events-none transition-colors"
        >
          ← Back
        </button>

        {step < totalSteps - 1 ? (
          <button
            onClick={handleNext}
            disabled={!canProceed() || routingLoading}
            className="flex items-center gap-1.5 px-5 py-2.5 bg-cyan-500 hover:bg-cyan-400 text-black text-sm font-semibold rounded-xl disabled:opacity-30 disabled:pointer-events-none transition-colors"
          >
            {routingLoading ? (
              <><RefreshCw className="w-4 h-4 animate-spin" /> Checking…</>
            ) : (
              <>Continue <ChevronRight className="w-4 h-4" /></>
            )}
          </button>
        ) : (
          <button
            onClick={handleSubmit}
            disabled={loading || !canProceed()}
            className="flex items-center gap-1.5 px-5 py-2.5 bg-cyan-500 hover:bg-cyan-400 text-black text-sm font-semibold rounded-xl disabled:opacity-30 disabled:pointer-events-none transition-colors"
          >
            {loading ? (
              <>
                <span className="inline-block animate-spin w-4 h-4 border-2 border-black/30 border-t-black rounded-full" />
                Analysing...
              </>
            ) : (
              <>
                See My Results
                <ArrowRight className="w-4 h-4" />
              </>
            )}
          </button>
        )}
      </div>
    </div>
  )
}
