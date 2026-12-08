/**
 * Phase1Form — Entrepreneur Discovery
 *
 * Guided first-stage form that:
 *  1. Collects venture context + founder readiness data
 *  2. POSTs to /api/v1/phase1/submit → creates FounderReadinessProfile
 *  3. Receives the atomically completed assessment/profile result
 *  4. Shows the resulting route recommendation + readiness summary
 */

import { useState, useCallback, useRef, useEffect } from 'react'
import { useNavigate } from 'react-router'
import { CheckCircle, Check, ArrowLeft, ArrowRight, ChevronDown, AlertTriangle, ShieldAlert, Zap, ClipboardList, Users, RefreshCw, Cloud, Lightbulb, Clock } from 'lucide-react'
import { Link } from 'react-router'
import { useI18n } from '../../contexts/I18nContext.jsx'
import UnsavedDraftGuard from '../layout/UnsavedDraftGuard.jsx'
import './guidedAssessment.css'
import './phase1Guided.css'
import apiService from '../../services/api'
import { readinessStatusLabel } from '../../lib/readinessStatus.js'
import { phase1Progress, phase1QuestionGroups, phase1ResultDestination, phase1ReviewAnswer } from './phase1GuidedExperience.js'
import { mapOnboardingToPhase1Prefill } from './journeyDependencyGraph.js'
import AnswerCoachPanel from './AnswerCoachPanel.jsx'
import SmartQuestionNavigator from './SmartQuestionNavigator.jsx'
import { summarizeAnswerPreview } from './smartQuestionNavigatorState.js'
import {
  BURNOUT_SIGNAL_OPTIONS,
  LIFE_CHAOS_SIGNAL_OPTIONS,
  buildPhase1Payload,
  buildPhase1RoutingResponses,
  computePhase1CashflowMonths,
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

const QUESTION_GROUPS = phase1QuestionGroups(STEPS, [
  { id: 'idea', nl: 'Jouw idee', en: 'Your idea', firstStep: 'idea', icon: Lightbulb },
  { id: 'capacity', nl: 'Ruimte om te bouwen', en: 'Room to build', firstStep: 'time', icon: Clock },
  { id: 'readiness', nl: 'Veilig en haalbaar', en: 'Safe and realistic', firstStep: 'legal', icon: ShieldAlert },
])
const ROUTING_TRIGGER_STEPS = new Set(['financial', 'validation', 'legal'])

const WELLBEING_RATINGS = [0, 1, 2, 3, 4, 5]

function RatingGroup({ id, legend, description, value, onChange }) {
  const descriptionId = `${id}-description`
  return (
    <fieldset className="space-y-3" aria-describedby={descriptionId}>
      <legend className="text-sm font-semibold text-foreground">{legend}</legend>
      <p id={descriptionId} className="text-xs leading-relaxed text-muted-foreground">{description}</p>
      <div className="grid grid-cols-3 gap-2 sm:grid-cols-6">
        {WELLBEING_RATINGS.map(rating => (
          <label
            key={rating}
            className={`flex min-h-12 cursor-pointer items-center justify-center gap-2 rounded-lg border px-3 py-2 text-sm transition-colors ${
              value === rating
                ? 'border-primary/60 bg-primary/10 text-foreground'
                : 'border-border bg-background text-foreground hover:border-border'
            }`}
          >
            <input
              type="radio"
              name={id}
              value={rating}
              checked={value === rating}
              onChange={() => onChange(rating)}
              className="h-6 w-6 shrink-0 accent-primary"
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
      <legend className="text-sm font-semibold text-foreground">{legend}</legend>
      <p id={descriptionId} className="text-xs leading-relaxed text-muted-foreground">{description}</p>
      <div className="space-y-2">
        {options.map(option => (
          <label
            key={option.value}
            className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground transition-colors hover:border-border"
          >
            <input
              type="checkbox"
              name={id}
              value={option.value}
              checked={answered && value.includes(option.value)}
              onChange={event => onChange(
                updateSignalSelection(value, option.value, event.target.checked),
              )}
              className="h-6 w-6 shrink-0 accent-primary"
            />
            <span>{option.label}</span>
          </label>
        ))}
        <label className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border border-dashed border-primary/30 bg-primary/5 px-3 py-2 text-sm font-medium text-primary transition-colors hover:border-primary/50">
          <input
            type="checkbox"
            name={`${id}-none`}
            checked={answered && value.length === 0}
            onChange={event => onChange(markNoSignals(event.target.checked))}
            className="h-6 w-6 shrink-0 accent-primary"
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

export function ResultScreen({ result, onContinue }) {
  const { locale } = useI18n()
  const nl = locale === 'nl'
  const resultHeadingRef = useRef(null)
  useEffect(() => { resultHeadingRef.current?.focus({ preventScroll: true }) }, [])
  const matrix = result?.founder_matrix || {}
  const dims = matrix.dimensions || result?.dimensions || {}
  const recommendation = matrix.operating_recommendation || result?.ai_narrative?.next_step_explanation || ''
  const activeBlockers = result?.active_blockers || []
  const firstAction = result?.first_action || null
  const route = result?.recommended_route
  const destination = phase1ResultDestination(result)
  const aiNarrative = result?.ai_narrative?.narrative || ''
  const routeLabels = {
    CONTINUE: nl ? 'Verder opbouwen' : 'Continue building',
    STABILIZE: nl ? 'Eerst ruimte creëren' : 'Stabilize first',
    HARD_STOP: nl ? 'Eerst de blokkades oplossen' : 'Resolve blockers first',
    LOW_CAPITAL: nl ? 'Opbouwen met beperkt kapitaal' : 'Build with limited capital',
    OPERATIONS_CLEANUP: nl ? 'Organisatie op orde brengen' : 'Organize operations first',
    IMPACT_SOCIAL: nl ? 'Maatschappelijke impact' : 'Social impact',
    DEEP_TECH: nl ? 'Verdieping en technische validatie' : 'Technical validation',
    DEBT_CONSCIOUS: nl ? 'Rekening houden met schulden' : 'Debt-conscious planning',
    CORPORATE_TRANSITION: nl ? 'Zorgvuldige overstap' : 'A considered transition',
    ACCELERATE: nl ? 'Gericht versnellen' : 'Focused acceleration',
  }
  const dimensionLabels = {
    financial_readiness: nl ? 'Financiële ruimte' : 'Financial readiness',
    financial: nl ? 'Financiële ruimte' : 'Financial readiness',
    motivation_quality: nl ? 'Motivatie' : 'Motivation',
    time_capacity: nl ? 'Beschikbare tijd' : 'Time capacity',
    founder_market_fit: nl ? 'Aansluiting bij de markt' : 'Founder–market fit',
    founder_idea_fit: nl ? 'Aansluiting bij jouw idee' : 'Founder–idea fit',
    legal_employment: nl ? 'Juridisch en werk' : 'Legal and employment',
    skills_experience: nl ? 'Vaardigheden en ervaring' : 'Skills and experience',
    idea_clarity: nl ? 'Helderheid van je idee' : 'Idea clarity',
    personal_stability: nl ? 'Persoonlijke omstandigheden' : 'Personal stability',
    health_energy: nl ? 'Energie en welzijn' : 'Energy and wellbeing',
  }

  // Support both nested (founder_matrix.dimensions) and flat (result.dimensions) formats
  const dimEntries = Object.entries(dims).filter(([, v]) => {
    if (typeof v === 'object' && v !== null) return Number.isInteger(v.level) && v.level >= 0 && v.level <= 5
    return false
  })

  return (
    <section className="cp-guided-assessment cp-phase1-result" aria-labelledby="phase1-result-heading">
      <header className="cp-phase1-result-heading">
        <CheckCircle size={32} aria-hidden="true" />
        <div>
          <h1 id="phase1-result-heading" ref={resultHeadingRef} tabIndex={-1}>{nl ? 'Je vertrekpunt is vastgelegd.' : 'Your starting point is saved.'}</h1>
          <p>{nl ? 'Je antwoorden zijn opgeslagen in je ondernemersprofiel. Dit geeft richting, geen garantie op succes.' : 'Your answers are saved in your founder profile. This offers direction, not a guarantee of success.'}</p>
        </div>
      </header>

      {/* Route banner */}
      <section className="cp-phase1-route" data-tone={destination === '/prepare' ? 'warning' : undefined} aria-labelledby="phase1-route-heading">
        <h2 id="phase1-route-heading">{nl ? 'Voorgestelde richting' : 'Suggested direction'}</h2>
        <strong>{routeLabels[route] || (nl ? 'Bekijk je routeadvies' : 'Review your route guidance')}</strong>
        {recommendation && (
          <p>{recommendation}</p>
        )}
        {!recommendation && aiNarrative && (
          <p>{aiNarrative}</p>
        )}
      </section>

      {/* Active blockers — platform contradiction warnings */}
      {activeBlockers.length > 0 && (
        <section className="cp-phase1-blockers" aria-labelledby="phase1-blockers-heading">
          <h2 id="phase1-blockers-heading"><ShieldAlert size={20} aria-hidden="true" />{nl ? 'Dit vraagt aandacht' : 'This needs attention'}</h2>
          {activeBlockers.map((blocker, i) => {
            const isHard = (blocker.level || 0) >= 4 || (blocker.severity || 0) >= 4
            return (
              <div key={blocker.id || i} data-severity={isHard ? 'high' : 'review'}>
                <strong>{dimensionLabels[blocker.dimension] || (nl ? 'Aandachtspunt' : 'Review needed')}</strong>
                <p>{blocker.reason || blocker.message || blocker.explanation}</p>
                {blocker.unlock_condition && (
                  <p>{nl ? 'Nodig om verder te gaan: ' : 'Before moving forward: '}{blocker.unlock_condition}</p>
                )}
              </div>
            )
          })}
        </section>
      )}

      {result?.compensation_rules?.length > 0 && (
        <details className="cp-phase1-support">
          <summary>{nl ? 'Ondersteuning die kan helpen' : 'Support that may help'}</summary>
          <p>{nl ? 'Deze factoren kunnen een veiligere route ondersteunen. Ze nemen een blokkade niet weg voordat het gevraagde bewijs is beoordeeld.' : 'These factors can shape a safer route. They do not clear a blocker until the listed evidence is reviewed.'}</p>
          <ul>{result.compensation_rules.map(rule => <li key={rule.rule_id || `${rule.risk_compensated}-${rule.compensator}`}>
            <p>{rule.note}</p>{rule.condition && <p>{nl ? 'Volgende stap: ' : 'Next: '}{rule.condition}</p>}
          </li>)}</ul>
        </details>
      )}

      {/* Dimension snapshot */}
      {dimEntries.length > 0 && (
        <section className="cp-phase1-dimensions" aria-labelledby="phase1-dimensions-heading">
          <h2 id="phase1-dimensions-heading">{nl ? 'Jouw uitgangssituatie' : 'Your starting-point overview'}</h2>
          <p>{nl ? 'Dit overzicht is gebaseerd op je eigen antwoorden, niet op onafhankelijke verificatie.' : 'This overview is based on your own answers, not independent verification.'}</p>
          <dl>{dimEntries.map(([key, d]) => (
            <div key={key} className="flex items-center justify-between">
              <dt>{dimensionLabels[key] || key.replace(/_/g, ' ')}</dt>
              <dd data-level={d.level}>{nl ? ['Sterk', 'Voldoende', 'Aandacht nodig', 'Eerst verbeteren', 'Blokkade', 'Eerst stoppen'][d.level] : readinessStatusLabel(d.level)}</dd>
            </div>
          ))}</dl>
        </section>
      )}

      {/* First action proposed by platform */}
      {firstAction && (
        <section className="cp-phase1-first-action" aria-labelledby="phase1-first-action-heading">
          <Zap size={22} aria-hidden="true" />
          <div><h2 id="phase1-first-action-heading">{nl ? 'Je eerste voorgestelde actie' : 'Your first suggested action'}</h2><p>{firstAction.rationale}</p>
            <Link to="/action-center"><ClipboardList size={17} aria-hidden="true" />{nl ? 'Bekijk je acties' : 'Review your actions'}</Link>
          </div>
        </section>
      )}

      {/* CTA */}
      <footer className="cp-phase1-result-footer">
        <p>{nl ? 'Je routeadvies en bevestigde voortgang bepalen wat je hierna kunt openen.' : 'Your route guidance and verified progress determine what you can open next.'}</p>
        <button
          type="button"
          onClick={() => onContinue(destination)}
          className="cp-guided-button cp-guided-button-primary"
        >
          {destination === '/prepare'
            ? (nl ? 'Bekijk eerst je voorbereiding' : 'Review your preparation first')
            : destination === '/dashboard'
              ? (nl ? 'Open je venture-overzicht' : 'Open your venture overview')
              : (nl ? 'Verder met mijn idee' : 'Continue to my idea')}
          <ArrowRight size={18} aria-hidden="true" />
        </button>
      </footer>
    </section>
  )
}

// ─── TASK-15: Routing Decision Inline Card ────────────────────────────────────
const ROUTE_TYPE_META = {
  STABILIZE: {
    color: 'text-amber-800',
    bg: 'bg-amber-500/10 border-amber-500/25',
    icon: ShieldAlert,
    label: 'Stabilize First',
    cta: { text: 'View Preparation Track', to: '/prepare' },
  },
  VALIDATE: {
    color: 'text-primary',
    bg: 'bg-primary/10 border-primary/25',
    icon: ClipboardList,
    label: 'Validate Before Continuing',
    cta: null,
  },
  REFER: {
    color: 'text-primary',
    bg: 'bg-primary/10 border-primary/25',
    icon: Users,
    label: 'Seek Professional Advice',
    cta: null,
  },
  PAUSE: {
    color: 'text-amber-800',
    bg: 'bg-yellow-500/10 border-yellow-500/25',
    icon: AlertTriangle,
    label: 'Take a Moment',
    cta: null,
  },
}

function RoutingDecisionCard({ decision, onDismiss }) {
  const { locale } = useI18n()
  const nl = locale === 'nl'
  const actionType = decision.next_action?.type || 'REVIEW_CURRENT_PHASE'
  const meta = ROUTE_TYPE_META[actionType] || null
  if (!meta) return null

  const IconComp = meta.icon
  const rmsg = decision.reroute_message

  return (
    <aside className={`cp-phase1-routing rounded-xl border px-4 py-3 space-y-2 ${meta.bg}`} aria-label={nl ? 'Aandachtspunt bij je route' : 'Routing guidance'}>
      <div className="flex items-start gap-2.5">
        <IconComp className={`h-4 w-4 mt-0.5 flex-shrink-0 ${meta.color}`} />
        <div className="flex-1">
          <p className={`text-sm font-semibold ${meta.color}`}>{meta.label}</p>
          {rmsg?.full_text && (
            <p className="text-xs text-foreground mt-1 leading-relaxed">{rmsg.full_text}</p>
          )}
          {rmsg?.unlock_condition && (
            <p className="text-xs text-muted-foreground mt-1">
              <span className="font-semibold text-foreground">Unlock condition: </span>
              {rmsg.unlock_condition}
            </p>
          )}
          <div className="flex items-center gap-3 mt-2.5 flex-wrap">
            {meta.cta && (
              <Link to={meta.cta.to}
                className={`text-xs font-semibold px-3 py-1.5 rounded-lg bg-muted hover:bg-muted transition-colors ${meta.color}`}>
                {meta.cta.text}
              </Link>
            )}
            <button type="button" onClick={onDismiss} className="text-xs text-muted-foreground hover:text-foreground transition-colors">
              {nl ? 'Verder met de vragen' : 'Continue answering'}
            </button>
            <p className="cp-phase1-routing-note">{nl ? 'Dit sluit alleen deze melding. Het advies en eventuele toegangsvoorwaarden blijven gelden.' : 'This only closes the message. Guidance and any access requirements remain in effect.'}</p>
          </div>
        </div>
      </div>
    </aside>
  )
}


export default function Phase1Form({ onSubmitSuccess, onContinueToNextPhase }) {
  const navigate = useNavigate()
  const { locale } = useI18n()
  const nl = locale === 'nl'
  const [step, setStep] = useState(0)
  const [furthestStep, setFurthestStep] = useState(0)
  const [formData, setFormData] = useState({})
  const [reviewing, setReviewing] = useState(false)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)
  const [result, setResult] = useState(null)
  const submissionAttemptRef = useRef(null)
  const actionInFlight = useRef(false)
  const savedRef = useRef(false)
  const headingRef = useRef(null)
  const previousView = useRef(null)
  const [routingDecision, setRoutingDecision] = useState(null)
  const [routingLoading, setRoutingLoading] = useState(false)
  const [routingDismissed, setRoutingDismissed] = useState(false)
  const [routingError, setRoutingError] = useState(false)
  const [carriedSources, setCarriedSources] = useState({})
  const onboardingHydratedRef = useRef(false)
  const current = STEPS[step]
  const totalSteps = STEPS.length
  const progress = phase1Progress(STEPS, formData)
  const currentGroup = QUESTION_GROUPS.find(group => step >= group.start && step <= group.end)
  const stepTitleId = 'phase1-step-' + current.id + '-title'
  const stepDescriptionId = 'phase1-step-' + current.id + '-description'
  const busy = loading || routingLoading
  const hasDraft = Object.keys(formData).length > 0

  useEffect(() => {
    const heading = headingRef.current
    if (!heading) return
    heading.focus({ preventScroll: true })
    if (previousView.current) {
      const bounds = heading.getBoundingClientRect()
      if (bounds.top < 100 || bounds.bottom > window.innerHeight) heading.scrollIntoView({ block: 'start', behavior: 'instant' })
    }
    previousView.current = { step, reviewing }
  }, [step, reviewing])

  useEffect(() => {
    if (!hasDraft) return undefined
    const warnBeforeLeaving = event => {
      if (savedRef.current) return
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', warnBeforeLeaving)
    return () => window.removeEventListener('beforeunload', warnBeforeLeaving)
  }, [hasDraft])

  useEffect(() => {
    if (onboardingHydratedRef.current) return undefined
    let cancelled = false
    const hydrateFromOnboarding = async () => {
      try {
        let prefillCtx = null
        let explicitAnswers = null
        const ctxRes = await apiService.get('/v1/journey/context')
        if (ctxRes?.success && ctxRes.data) {
          prefillCtx = ctxRes.data
        }
        if (!prefillCtx?.stages?.onboarding?.answers) {
          const onboardingRes = await apiService.get('/v1/onboarding/state')
          explicitAnswers = onboardingRes?.data?.answers || onboardingRes?.answers || onboardingRes?.data || null
        }
        if (cancelled) return
        const { values, sources } = mapOnboardingToPhase1Prefill(prefillCtx, explicitAnswers)
        if (!values || Object.keys(values).length === 0) return
        onboardingHydratedRef.current = true
        const appliedSources = {}
        setFormData(prev => {
          const next = { ...prev }
          for (const [field, val] of Object.entries(values)) {
            if (prev[field] === undefined || prev[field] === null || prev[field] === '') {
              next[field] = val
              appliedSources[field] = sources[field] || 'Onboarding'
            }
          }
          return next
        })
        if (Object.keys(appliedSources).length > 0) {
          setCarriedSources(prev => ({ ...appliedSources, ...prev }))
        }
      } catch (_) {
        // Standalone / unauthenticated renders fail open cleanly
      }
    }
    void hydrateFromOnboarding()
    return () => { cancelled = true }
  }, [])

  const evaluateRouting = useCallback(async currentFormData => {
    setRoutingLoading(true)
    setRoutingError(false)
    try {
      const res = await apiService.request('/v1/routing/evaluate', {
        method: 'POST',
        body: JSON.stringify({ responses: buildPhase1RoutingResponses(currentFormData), current_phase: 1 }),
      })
      if (!res.success || !res.data) { setRoutingError(true); return }
      const decision = res.data
      if (decision.is_reroute || (decision.next_action?.type && decision.next_action.type !== 'REVIEW_CURRENT_PHASE')) {
        setRoutingDecision(decision)
        setRoutingDismissed(false)
      } else setRoutingDecision(null)
    } catch (_) {
      setRoutingError(true)
    } finally { setRoutingLoading(false) }
  }, [])

  const visitQuestion = index => {
    if (actionInFlight.current || index < 0 || index > furthestStep || index >= totalSteps) return
    setReviewing(false)
    setError(null)
    setStep(index)
  }
  async function handleNext() {
    if (actionInFlight.current || !isPhase1StepAnswered(current, formData)) return
    actionInFlight.current = true
    setError(null)
    try {
      if (ROUTING_TRIGGER_STEPS.has(current.id)) await evaluateRouting(formData)
      if (step === totalSteps - 1) {
        if (progress.complete) setReviewing(true)
        else {
          setStep(STEPS.findIndex(item => !isPhase1StepAnswered(item, formData)))
          setError(nl ? 'Vul dit antwoord nog aan voordat je jouw overzicht bekijkt.' : 'Complete this answer before reviewing your summary.')
        }
      } else {
        const nextStep = step + 1
        setFurthestStep(previous => Math.max(previous, nextStep))
        setStep(nextStep)
      }
    } finally { actionInFlight.current = false }
  }
  function handleChange(field, value) {
    if (actionInFlight.current) return
    setFormData(previous => ({ ...previous, [field]: value }))
  }
  function handleFinancialCalcChange(field, value) {
    if (actionInFlight.current) return
    setFormData(previous => {
      const next = { ...previous, [field]: value }
      if (
        field === 'liquid_savings'
        || field === 'monthly_essential_burn'
        || field === 'monthly_outside_income'
      ) {
        const derivedMonths = computePhase1CashflowMonths(next)
        if (derivedMonths !== null) {
          next.financial_runway_months = derivedMonths
        }
      }
      return next
    })
  }
  async function handleSubmit() {
    if (actionInFlight.current || !progress.complete || !reviewing) return
    actionInFlight.current = true
    setLoading(true)
    setError(null)
    try {
      const payload = buildPhase1Payload(formData)
      const submissionAttempt = resolvePhase1SubmissionAttempt(submissionAttemptRef.current, payload)
      submissionAttemptRef.current = submissionAttempt
      const res = await apiService.request('/v1/phase1/submit', {
        method: 'POST',
        headers: { 'Idempotency-Key': submissionAttempt.idempotencyKey },
        body: JSON.stringify(payload),
      })
      if (!res.success) {
        if (res.requiresCredits) { navigate(res.billingUrl || '/billing'); return }
        throw new Error(res.error || (nl ? 'Opslaan is niet gelukt. Probeer het opnieuw.' : 'Saving failed. Please retry.'))
      }
      const data = res.data
      if (!data || !Number.isInteger(data.profile_id) || data.profile_id < 1) throw new Error(nl ? 'De bevestiging ontbreekt. Probeer opnieuw met dezelfde antwoorden.' : 'The save confirmation is missing. Retry with the same answers.')
      submissionAttemptRef.current = null
      savedRef.current = true
      // This endpoint atomically owns profile and assessment completion.
      window.dispatchEvent(new CustomEvent('cp:phase-complete', { detail: { phase: 'self_discovery' } }))
      setResult(data)
      if (onSubmitSuccess) onSubmitSuccess(data)
    } catch (err) { setError(err.message) }
    finally { actionInFlight.current = false; setLoading(false) }
  }

  if (result) return <ResultScreen result={result} onContinue={destination => {
    if (onContinueToNextPhase) onContinueToNextPhase(destination)
    else navigate(destination)
  }} />

  return <section className="cp-guided-assessment cp-phase1" aria-label={nl ? 'Jouw vertrekpunt' : 'Your starting point'} aria-busy={busy}>
    <UnsavedDraftGuard when={() => hasDraft && !savedRef.current} busy={busy} />
    <div className="cp-guided-workspace">
      <nav className="cp-guided-section-rail" aria-label={nl ? 'Onderdelen van je vertrekpunt' : 'Starting point sections'}>
        <p className="cp-guided-rail-heading">{nl ? 'In deze stap' : 'In this step'}</p>
        {QUESTION_GROUPS.map(group => {
          const Icon = group.icon
          const groupProgress = phase1Progress(STEPS.slice(group.start, group.end + 1), formData)
          return <button className="cp-guided-section-button" type="button" key={group.id} disabled={busy || group.start > furthestStep} aria-current={!reviewing && currentGroup.id === group.id ? 'step' : undefined} onClick={() => visitQuestion(group.start)}><Icon size={19} strokeWidth={1.8} aria-hidden="true" /><span><strong>{nl ? group.nl : group.en}</strong><small>{groupProgress.answered}/{groupProgress.total} {nl ? 'beantwoord' : 'answered'}</small></span>{groupProgress.complete && <Check size={16} aria-hidden="true" />}</button>
        })}
        <button type="button" className="cp-guided-section-button" disabled={busy || !progress.complete} aria-current={reviewing ? 'step' : undefined} onClick={() => setReviewing(true)}><ClipboardList size={19} strokeWidth={1.8} aria-hidden="true" /><span><strong>{nl ? 'Controleren' : 'Review'}</strong></span></button>
      </nav>
      <div className="cp-guided-section-mobile"><label htmlFor="phase1-section">{nl ? 'Onderdeel' : 'Section'}</label><select id="phase1-section" disabled={busy} value={reviewing ? 'review' : currentGroup.id} onChange={event => event.target.value === 'review' ? setReviewing(true) : visitQuestion(QUESTION_GROUPS.find(group => group.id === event.target.value).start)}>{QUESTION_GROUPS.map(group => <option key={group.id} value={group.id} disabled={group.start > furthestStep}>{nl ? group.nl : group.en}</option>)}<option value="review" disabled={!progress.complete}>{nl ? 'Controleren' : 'Review'}</option></select></div>
      <div className="cp-guided-question-area">
        <div className="cp-guided-question-meta"><span>{reviewing ? (nl ? 'Je antwoorden controleren' : 'Review your answers') : (nl ? 'Vraag ' : 'Question ') + (step + 1) + (nl ? ' van ' : ' of ') + totalSteps}</span><span>{progress.answered}/{progress.total} {nl ? 'beantwoord' : 'answered'}</span></div>
        <div className="cp-phase1-progress" role="progressbar" aria-label={nl ? 'Beantwoorde vragen' : 'Answered questions'} aria-valuemin={0} aria-valuemax={totalSteps} aria-valuenow={progress.answered}><span style={{ width: progress.percent + '%' }} /></div>
        {reviewing ? <>
          <h2 className="cp-guided-question-heading" ref={headingRef} tabIndex={-1}>{nl ? 'Klopt dit beeld van jouw situatie?' : 'Does this reflect your situation?'}</h2>
          <p className="cp-guided-intro">{nl ? 'Controleer je antwoorden. Bij opslaan wordt je profiel bepaald en worden je antwoorden definitief vastgelegd.' : 'Review your answers. Saving creates your profile and stores these answers together.'}</p>
          <dl className="cp-phase1-review">{STEPS.map((item, index) => <div key={item.id}><dt>{item.title}</dt><dd>{phase1ReviewAnswer(item, formData, locale)}</dd><button className="cp-guided-text-button" type="button" disabled={busy} aria-label={(nl ? 'Wijzig: ' : 'Edit: ') + item.title} onClick={() => visitQuestion(index)}>{nl ? 'Wijzigen' : 'Edit'}</button></div>)}</dl>
        </> : <>
          <h2 id={stepTitleId} className="cp-guided-question-heading" ref={headingRef} tabIndex={-1}>{current.title}</h2>
          <p id={stepDescriptionId} className="cp-guided-intro">{current.description}</p>
          {carriedSources[current.field] && (
            <div className="cp-bridge-inline-meta" style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', alignItems: 'center', marginBottom: '0.9rem' }}>
              <span className="cp-bridge-badge-source">
                {nl ? 'Meegenomen uit startintake' : 'Carried from Onboarding'}
              </span>
            </div>
          )}
          <fieldset className="cp-phase1-controls" disabled={busy} aria-labelledby={stepTitleId}>
        {/* ── Textarea ── */}
        {current.type === 'textarea' && (
          <>
            <textarea
              id={`phase1-${current.field}`}
              rows={4}
              maxLength={4000}
              aria-labelledby={stepTitleId}
              aria-describedby={stepDescriptionId}
              className="cp-guided-input"
              placeholder={current.placeholder}
              value={formData[current.field] || ''}
              onChange={e => handleChange(current.field, e.target.value)}
            />
            <AnswerCoachPanel
              phaseId="self_discovery"
              questionId={current.field}
              questionText={current.title}
              value={formData[current.field] || ''}
              disabled={busy}
              onApply={nextText => handleChange(current.field, nextText)}
            />
            {current.id === 'idea' && (
              <details className="mt-4 rounded-xl border border-border bg-card/50 p-4">
                <summary className="cursor-pointer text-sm font-medium text-foreground">
                  Optional: Refine Concept Anatomy (Outcome, Buyer/Payer &amp; Kill Criterion)
                </summary>
                <div className="mt-3 space-y-3 text-sm">
                  <div>
                    <label
                      htmlFor="phase1-value_proposition"
                      className="mb-1 block text-xs font-medium text-muted-foreground"
                    >
                      Measurable outcome / value proposition
                    </label>
                    <textarea
                      id="phase1-value_proposition"
                      rows={2}
                      maxLength={2000}
                      className="cp-guided-input"
                      placeholder="E.g. Cuts monthly clinic invoice reconciliation from 12 hours to 20 minutes..."
                      value={formData.value_proposition || ''}
                      onChange={e => handleChange('value_proposition', e.target.value)}
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="phase1-first_use_case"
                      className="mb-1 block text-xs font-medium text-muted-foreground"
                    >
                      First concrete workflow / use case
                    </label>
                    <textarea
                      id="phase1-first_use_case"
                      rows={2}
                      maxLength={2000}
                      className="cp-guided-input"
                      placeholder="E.g. Automated Friday invoice follow-ups for solo physical therapy practices..."
                      value={formData.first_use_case || ''}
                      onChange={e => handleChange('first_use_case', e.target.value)}
                    />
                  </div>
                  <div>
                    <label
                      htmlFor="phase1-falsification_criteria"
                      className="mb-1 block text-xs font-medium text-muted-foreground"
                    >
                      Falsification / kill criterion (what signal proves this wrong?)
                    </label>
                    <textarea
                      id="phase1-falsification_criteria"
                      rows={2}
                      maxLength={2000}
                      className="cp-guided-input"
                      placeholder="E.g. Pivot or stop if fewer than 3 of 10 interviewed clinics book a workflow pilot..."
                      value={formData.falsification_criteria || ''}
                      onChange={e => handleChange('falsification_criteria', e.target.value)}
                    />
                  </div>
                  <fieldset className="space-y-1.5">
                    <legend className="text-xs font-medium text-muted-foreground">
                      User vs economic buyer clarity
                    </legend>
                    <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                      {[
                        { label: 'Not sure yet', val: undefined },
                        { label: 'Same person uses & pays', val: true },
                        { label: 'Different user vs economic buyer', val: false },
                      ].map(opt => {
                        const active = opt.val === undefined
                          ? formData.user_customer_payer_same === undefined || formData.user_customer_payer_same === null
                          : formData.user_customer_payer_same === opt.val
                        return (
                          <button
                            key={opt.label}
                            type="button"
                            onClick={() => handleChange('user_customer_payer_same', opt.val)}
                            className={`rounded-lg border px-3 py-2 text-left text-xs transition-colors ${
                              active
                                ? 'border-primary bg-primary/10 font-medium text-foreground'
                                : 'border-border bg-background text-muted-foreground hover:text-foreground'
                            }`}
                          >
                            {opt.label}
                          </button>
                        )
                      })}
                    </div>
                  </fieldset>
                </div>
              </details>
            )}
          </>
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
                className="flex-1 accent-primary"
              />
              <span className="text-2xl font-bold text-primary w-16 text-right tabular-nums">
                {displayedValue}
                <span className="text-sm font-normal text-muted-foreground ml-0.5">{current.suffix}</span>
              </span>
            </div>
            {!answered && (
              <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-primary/20 bg-primary/5 px-3 py-2">
                <p className="text-xs text-primary">
                  {nl ? 'Verplaats de schuif of bevestig de getoonde waarde om te antwoorden.' : 'Move the slider or confirm the displayed value to record your answer.'}
                </p>
                <button
                  type="button"
                  onClick={() => handleChange(current.field, displayedValue)}
                  className="min-h-11 rounded-lg border border-primary/40 px-3 py-2 text-xs font-semibold text-primary hover:border-primary"
                >
                  {nl ? 'Gebruik' : 'Use'} {displayedValue}{current.suffix}
                </button>
              </div>
            )}
                </>
              )
            })()}
            {current.additionalFields?.map(af => (
              <fieldset key={af.field} className="space-y-2 border-t border-border pt-4">
                <legend className="text-sm font-semibold text-foreground">{af.label}</legend>
                <div className="grid gap-2 sm:grid-cols-2">
                  {af.options.map(option => (
                    <label
                      key={String(option.value)}
                      className="flex min-h-12 cursor-pointer items-center gap-3 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground hover:border-border"
                    >
                      <input
                        type="radio"
                        name={`phase1-${af.field}`}
                        value={String(option.value)}
                        checked={formData[af.field] === option.value}
                        onChange={() => handleChange(af.field, option.value)}
                        className="h-6 w-6 shrink-0 accent-primary"
                      />
                      <span>{option.label}</span>
                    </label>
                  ))}
                </div>
              </fieldset>
            ))}
            {current.id === 'financial' && (
              <details className="rounded-lg border border-border bg-muted/20 p-3 text-xs space-y-3">
                <summary className="cursor-pointer font-semibold text-foreground select-none">
                  {nl
                    ? 'Optioneel: bereken uit kasstroom en beschermingsbuffers'
                    : 'Optional: Calculate from Cashflow & Protection Buffers'}
                </summary>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-2">
                  <div>
                    <label htmlFor="phase1-liquid-savings" className="block font-medium text-foreground mb-1">
                      {nl ? 'Liquide spaargeld' : 'Liquid savings'}
                    </label>
                    <input
                      id="phase1-liquid-savings"
                      type="number"
                      min="0"
                      step="100"
                      value={formData.liquid_savings ?? ''}
                      onChange={e => handleFinancialCalcChange('liquid_savings', e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                    />
                  </div>
                  <div>
                    <label htmlFor="phase1-monthly-burn" className="block font-medium text-foreground mb-1">
                      {nl ? 'Maandelijkse vaste lasten' : 'Monthly essential burn'}
                    </label>
                    <input
                      id="phase1-monthly-burn"
                      type="number"
                      min="0"
                      step="50"
                      value={formData.monthly_essential_burn ?? ''}
                      onChange={e => handleFinancialCalcChange('monthly_essential_burn', e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                    />
                  </div>
                  <div>
                    <label htmlFor="phase1-outside-income" className="block font-medium text-foreground mb-1">
                      {nl ? 'Maandelijks neveninkomen' : 'Monthly outside income'}
                    </label>
                    <input
                      id="phase1-outside-income"
                      type="number"
                      min="0"
                      step="50"
                      value={formData.monthly_outside_income ?? ''}
                      onChange={e => handleFinancialCalcChange('monthly_outside_income', e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                    />
                  </div>
                  <div>
                    <label htmlFor="phase1-experiment-budget" className="block font-medium text-foreground mb-1">
                      {nl ? 'Afgebakend experimentbudget' : 'Ringfenced experiment budget'}
                    </label>
                    <input
                      id="phase1-experiment-budget"
                      type="number"
                      min="0"
                      step="50"
                      value={formData.venture_experiment_budget ?? ''}
                      onChange={e => handleFinancialCalcChange('venture_experiment_budget', e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                    />
                  </div>
                  <div>
                    <label htmlFor="phase1-encumbered-pct" className="block font-medium text-foreground mb-1">
                      {nl ? 'Geblokkeerde/moeilijk opneembare buffer (%)' : 'Locked / penalized buffer (%)'}
                    </label>
                    <input
                      id="phase1-encumbered-pct"
                      type="number"
                      min="0"
                      max="95"
                      step="5"
                      value={formData.encumbered_runway_share_pct ?? ''}
                      onChange={e => handleFinancialCalcChange('encumbered_runway_share_pct', e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                    />
                  </div>
                  <div>
                    <label htmlFor="phase1-reemployment-months" className="block font-medium text-foreground mb-1">
                      {nl ? 'Terugvalperiode baan (maanden)' : 'Re-employment parachute (months)'}
                    </label>
                    <input
                      id="phase1-reemployment-months"
                      type="number"
                      min="0"
                      max="60"
                      step="0.5"
                      value={formData.reemployment_months ?? ''}
                      onChange={e => handleFinancialCalcChange('reemployment_months', e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                    />
                  </div>
                  <div>
                    <label htmlFor="phase1-debt-pressure" className="block font-medium text-foreground mb-1">
                      {nl ? 'Schuldendruk huishouden (0–5)' : 'Household debt pressure (0–5)'}
                    </label>
                    <input
                      id="phase1-debt-pressure"
                      type="number"
                      min="0"
                      max="5"
                      step="1"
                      value={formData.debt_pressure_level ?? ''}
                      onChange={e => handleFinancialCalcChange('debt_pressure_level', e.target.value)}
                      className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                    />
                  </div>
                  <label htmlFor="phase1-has-dependants" className="flex items-center gap-2 text-foreground self-end pb-1">
                    <input
                      id="phase1-has-dependants"
                      type="checkbox"
                      checked={Boolean(formData.has_dependants)}
                      onChange={e => handleFinancialCalcChange('has_dependants', e.target.checked)}
                    />
                    {nl ? 'Personen financieel afhankelijk van mij' : 'Dependants rely on my personal solvency'}
                  </label>
                </div>
              </details>
            )}
          </div>
        )}

        {/* ── Radio ── */}
        {(current.type === 'radio' || current.type === 'boolean-radio') && (
          <fieldset className="space-y-3" aria-describedby={stepDescriptionId}>
            <legend className="sr-only">
              {current.title}
            </legend>
            <div className="space-y-2">
            {current.options.map(opt => {
              const selected = formData[current.field] === opt.value
              return (
                <label
                  key={opt.value}
                  className={`w-full min-h-12 flex cursor-pointer items-center gap-3 p-3 rounded-xl border text-left transition-all duration-150 text-sm ${
                    selected
                      ? 'border-primary/50 bg-primary/8 text-foreground'
                      : 'border-border bg-background text-muted-foreground hover:border-border hover:text-foreground'
                  }`}
                >
                  <input
                    type="radio"
                    name={`phase1-${current.field}`}
                    value={String(opt.value)}
                    checked={selected}
                    onChange={() => handleChange(current.field, opt.value)}
                    className="h-6 w-6 shrink-0 accent-primary"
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
            <div className="border-t border-border pt-6">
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
            <div className="border-t border-border pt-6">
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
          </fieldset>
          {current.hint && <details className="cp-guided-help" key={current.id + '-hint'}><summary><ChevronDown size={18} aria-hidden="true" />{nl ? 'Waarom vragen we dit?' : 'Why do we ask this?'}</summary><p>{current.hint}</p></details>}
          <SmartQuestionNavigator
            items={STEPS.map((item, index) => ({
              id: item.id,
              index,
              title: item.title,
              answered: isPhase1StepAnswered(item, formData),
              locked: index > furthestStep,
              preview: item.field
                ? summarizeAnswerPreview(formData[item.field], locale)
                : phase1ReviewAnswer(item, formData, locale).replace(/\n/g, ' · '),
            }))}
            currentIndex={step}
            furthestIndex={furthestStep}
            disabled={busy}
            onSelectIndex={idx => visitQuestion(idx)}
          />
        </>}
        {routingLoading && <p role="status" className="cp-phase1-routing-status"><RefreshCw size={17} className="animate-spin" aria-hidden="true" />{nl ? 'We controleren welke route bij je antwoorden past…' : 'Checking which route fits your answers…'}</p>}
        {routingError && <p role="status" className="cp-phase1-routing-status"><AlertTriangle size={18} aria-hidden="true" />{nl ? 'Het tussentijdse routeadvies is nu niet beschikbaar. Je kunt de vragen verder invullen; je antwoorden zijn nog niet definitief opgeslagen.' : 'The interim routing advice is unavailable. You can keep answering; your answers are not yet finally saved.'}</p>}
        {routingDecision && !routingDismissed && <RoutingDecisionCard decision={routingDecision} onDismiss={() => setRoutingDismissed(true)} />}
        {error && <div role="alert" className="cp-phase1-error"><AlertTriangle size={20} aria-hidden="true" /><p>{error}</p></div>}
      </div>
      <footer className="cp-guided-footer">
        <div className="cp-guided-save-area"><div className="cp-guided-save"><Cloud size={24} aria-hidden="true" /><div><strong>{loading ? (nl ? 'Bezig met opslaan' : 'Saving') : (nl ? 'Nog niet definitief opgeslagen' : 'Not finally saved yet')}</strong><p role="status">{loading ? (nl ? 'Je antwoorden en profiel worden samen verwerkt.' : 'Your answers and profile are being processed together.') : (nl ? 'Je antwoorden blijven hier staan. We slaan ze na jouw controle op.' : 'Your answers stay here. We save them after your review.')}</p></div></div>{!reviewing && !isPhase1StepAnswered(current, formData) && <p id="phase1-required" className="cp-guided-blocked">{nl ? 'Beantwoord deze vraag voordat je verdergaat.' : 'Answer this question before continuing.'}</p>}</div>
        <div className="cp-guided-navigation"><button className="cp-guided-button cp-guided-button-secondary" type="button" disabled={busy || (!reviewing && step === 0)} onClick={() => reviewing ? setReviewing(false) : visitQuestion(step - 1)}><ArrowLeft size={18} aria-hidden="true" />{nl ? 'Vorige' : 'Previous'}</button>
          {reviewing ? <button type="button" className="cp-guided-button cp-guided-button-primary" onClick={handleSubmit} disabled={busy || !progress.complete} aria-busy={loading}>{loading ? (nl ? 'Opslaan…' : 'Saving…') : error ? (nl ? 'Opnieuw opslaan' : 'Retry saving') : (nl ? 'Opslaan en mijn route bekijken' : 'Save and view my route')}{loading ? <RefreshCw size={18} className="animate-spin" aria-hidden="true" /> : <ArrowRight size={18} aria-hidden="true" />}</button> : <button type="button" className="cp-guided-button cp-guided-button-primary" onClick={handleNext} disabled={busy || !isPhase1StepAnswered(current, formData)} aria-describedby={!isPhase1StepAnswered(current, formData) ? 'phase1-required' : undefined}>{routingLoading ? (nl ? 'Controleren…' : 'Checking…') : step === totalSteps - 1 ? (nl ? 'Controleer mijn antwoorden' : 'Review my answers') : (nl ? 'Volgende vraag' : 'Next question')}{routingLoading ? <RefreshCw size={18} className="animate-spin" aria-hidden="true" /> : <ArrowRight size={18} aria-hidden="true" />}</button>}
        </div>
      </footer>
    </div>
  </section>
}
