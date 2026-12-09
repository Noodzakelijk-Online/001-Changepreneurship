/**
 * Action Center — Sprint eco-system-wiring
 *
 * Surfaces the UserAction state machine to the founder.
 * CEO doc §13.2: "No action is taken without the user understanding what is being done."
 *
 * API:
 *   GET  /api/v1/actions/pending     → { pending: [...], count: N }
 *   GET  /api/v1/actions/history     → { history: [...] }
 *   POST /api/v1/actions/<id>/approve
 *   POST /api/v1/actions/<id>/execute
 *   POST /api/v1/actions/<id>/reject
 *   POST /api/v1/actions/<id>/outcome
 *   POST /api/v1/actions/mentors  → mentor search + auto-creates SEARCH_MENTORS action
 */
import React, { useState, useEffect, useCallback, useRef } from 'react'
import { Link, useLocation } from 'react-router'
import apiService from '../services/api'
import { useVentureState } from '../contexts/VentureStateContext' // Sprint E6
import { useI18n } from '../contexts/I18nContext.jsx'
import VentureGuidancePanel from '../components/VentureGuidancePanel'
import MentorSearchPanel from '../components/MentorSearchPanel.jsx' // TASK-11
import { COMMITMENT_DISCLOSURE_VERSION, COMMITMENT_TYPES, commitmentTypeForAction } from '../lib/commitmentGate.js'
import { actionApprovalReview, actionSyncResult, syncHeldActionView } from '../lib/actionReview.js'
import { useActionReview } from '../lib/useActionReview.js'
import {
  ClipboardList, CheckCircle2, XCircle, Clock, Zap, Send,
  Search, FileText, Users, ChevronDown, ChevronUp, RefreshCw,
  AlertTriangle, CheckCheck, Activity, Loader2,
  ArrowRight, Info, MessageSquare, Star, X, ExternalLink, PlayCircle,
} from 'lucide-react'

// ─── S3-1: Post-approval state banner ────────────────────────────────────────
const POST_APPROVAL_META = {
  MANUAL_SEND_REQUIRED: {
    border: 'border-amber-500/30',
    bg: 'bg-amber-500/8',
    text: 'text-amber-800',
    icon: Send,
    headingKey: 'action.postApproval.manual',
  },
  DRAFT_ARTIFACT_READY: {
    border: 'border-sky-500/30',
    bg: 'bg-sky-500/8',
    text: 'text-sky-700',
    icon: FileText,
    headingKey: 'action.postApproval.draft',
  },
  PLAN_ACTIVATION_REQUIRED: {
    border: 'border-primary/30',
    bg: 'bg-primary/8',
    text: 'text-primary',
    icon: PlayCircle,
    headingKey: 'action.postApproval.plan',
  },
  OUTCOME_RECORDING_REQUIRED: {
    border: 'border-emerald-500/30',
    bg: 'bg-emerald-500/8',
    text: 'text-emerald-700',
    icon: CheckCheck,
    headingKey: 'action.postApproval.outcome',
  },
  APPROVED_READY_TO_EXECUTE: {
    border: 'border-primary/30',
    bg: 'bg-primary/10',
    text: 'text-primary',
    icon: Zap,
    headingKey: 'action.postApproval.ready',
  },
}

function PostApprovalBanner({ state, onDismiss, onRecordOutcome }) {
  const { t } = useI18n()
  if (!state?.status) return null
  const m = POST_APPROVAL_META[state.status] || POST_APPROVAL_META.APPROVED_READY_TO_EXECUTE
  const IconComp = m.icon
  return (
    <div className={`mt-3 rounded-lg border ${m.border} ${m.bg} p-3`} data-testid="post-approval-banner">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <IconComp className={`h-4 w-4 mt-0.5 shrink-0 ${m.text}`} />
          <div>
            <p className={`text-xs font-semibold ${m.text}`}>{t(m.headingKey)}</p>
            {state.label && <p className="text-xs text-foreground mt-0.5">{state.label}</p>}
            {state.description && (
              <p className="text-xs text-muted-foreground mt-1 leading-relaxed">{state.description}</p>
            )}
            {state.next_step && (
              <p className="text-xs text-foreground mt-1">
                <span className="text-muted-foreground">{t('action.next')}: </span>{state.next_step}
              </p>
            )}
            <div className="flex items-center gap-2 mt-2">
              {state.outcome_url && (
                <Link
                  to={state.outcome_url}
                  className={`flex items-center gap-1 text-xs font-medium ${m.text} hover:underline`}
                >
                  <ArrowRight className="h-3 w-3" />
                  {t(state.outcome_url === '/post-journey' ? 'action.openPlan' : 'action.viewDeliverable')}
                </Link>
              )}
              {state.status === 'OUTCOME_RECORDING_REQUIRED' && onRecordOutcome && (
                <button
                  onClick={onRecordOutcome}
                  className={`flex items-center gap-1 text-xs font-medium ${m.text} hover:underline`}
                >
                  <CheckCheck className="h-3 w-3" />
                  {t('action.recordOutcome')}
                </button>
              )}
            </div>
          </div>
        </div>
        <button onClick={onDismiss} className="shrink-0 text-muted-foreground hover:text-muted-foreground transition-colors">
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  )
}

// ─── Action type labels + icons ──────────────────────────────────────────────
const ACTION_META = {
  SEND_MESSAGE:                { labelKey: 'action.type.sendMessage',            icon: Send,          color: 'blue' },
  SUBMIT_APPLICATION:          { labelKey: 'action.type.submitApplication',      icon: FileText,      color: 'purple' },
  CHANGE_PROFILE:              { labelKey: 'action.type.updateProfile',          icon: Users,         color: 'slate' },
  SEND_OUTREACH:               { labelKey: 'action.type.sendOutreach',           icon: Send,          color: 'indigo' },
  POST_CONTENT:                { labelKey: 'action.type.postContent',             icon: FileText,      color: 'pink' },
  HIGH_IMPACT_ACTION:          { labelKey: 'action.type.highImpact',              icon: Zap,           color: 'orange' },
  DRAFT_DOCUMENT:              { labelKey: 'action.type.draftDocument',           icon: FileText,      color: 'slate' },
  SEARCH_MENTORS:              { labelKey: 'action.type.findMentors',             icon: Search,        color: 'cyan' },
  DRAFT_OUTREACH:              { labelKey: 'action.type.draftOutreach',           icon: MessageSquare, color: 'blue' },
  DRAFT_FOLLOWUP:              { labelKey: 'action.type.draftFollowup',           icon: MessageSquare, color: 'slate' },
  IMPROVE_PROFILE_SUGGESTION:  { labelKey: 'action.type.profileImprovement',      icon: Star,          color: 'yellow' },
  CREATE_90_DAY_OPERATING_PLAN:{ labelKey: 'action.type.operatingPlan',           icon: ClipboardList, color: 'indigo' },
  APPROVE_OPERATING_MODE:      { labelKey: 'action.type.approveMode',             icon: CheckCheck,    color: 'emerald' },
  DOCUMENT_OPERATING_PROCEDURES:{ labelKey: 'action.type.procedures',             icon: FileText,      color: 'slate' },
  REVIEW_FUNDING_READINESS:    { labelKey: 'action.type.fundingReadiness',        icon: Star,          color: 'purple' },
  DEFINE_PIVOT_HYPOTHESIS:     { labelKey: 'action.type.pivotHypothesis',          icon: Zap,           color: 'orange' },
  REVIEW_CLOSURE_OR_PIVOT:     { labelKey: 'action.type.closurePivot',            icon: AlertTriangle, color: 'orange' },
  SCHEDULE_ACCOUNTABILITY_CHECKIN: { labelKey: 'action.type.accountability',      icon: Clock,         color: 'cyan' },
  REGENERATE_PHASE7_REPORT:    { labelKey: 'action.type.regeneratePhase7',        icon: RefreshCw,     color: 'slate' },
  // P2-5: Sandbox executor type — internal test delivery only
  SANDBOX_OUTREACH:            { labelKey: 'action.type.sandboxOutreach',          icon: Zap,           color: 'cyan'  },
}

const EMAIL_EXECUTION_TYPES = new Set([
  'SEND_VALIDATION_OUTREACH',
  'VALIDATION_OUTREACH',
  'SEND_MESSAGE',
  'SEND_OUTREACH',
])

function emailReviewPayload(action) {
  if (!EMAIL_EXECUTION_TYPES.has(action?.action_type)) return null
  const data = action?.action_data && typeof action.action_data === 'object'
    ? action.action_data
    : {}
  const recipient = typeof data.recipient_email === 'string' ? data.recipient_email : ''
  const subject = typeof data.subject === 'string' ? data.subject : ''
  const message = typeof data.message_body === 'string' ? data.message_body : ''
  return {
    recipient,
    subject,
    message,
    contentHash: action?.content_hash || '',
    complete: Boolean(
      recipient.trim()
      && subject.trim()
      && message.trim()
      && action?.content_hash
    ),
  }
}

const STATUS_META = {
  PROPOSED:              { labelKey: 'action.status.proposed',           cls: 'bg-amber-500/10   border-amber-500/20   text-amber-800'   },
  APPROVED:              { labelKey: 'action.status.approved',           cls: 'bg-primary/10  border-primary/20  text-primary'  },
  EXECUTING:             { labelKey: 'action.status.executing',          cls: 'bg-primary/10  border-primary/25  text-primary'  },
  MANUAL_SEND_REQUIRED:  { labelKey: 'action.status.manualSend',         cls: 'bg-amber-500/10   border-amber-500/30   text-amber-800'   },
  CONNECTION_REQUIRED:   { labelKey: 'action.status.connectionRequired', cls: 'bg-primary/10  border-primary/20  text-primary'  },
  DRAFT_ONLY:            { labelKey: 'action.status.draftReady',         cls: 'bg-sky-500/10     border-sky-500/25     text-sky-700'     },
  EXECUTED:              { labelKey: 'action.status.awaitingOutcome',    cls: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700' },
  STALE:                 { labelKey: 'action.status.stale', fallbackLabel: 'Stale', cls: 'bg-primary/10 border-primary/20 text-primary' },
  OUTCOME_RECORDED:      { labelKey: 'action.status.done',               cls: 'bg-green-500/10   border-green-500/20   text-green-700'   },
  REJECTED:              { labelKey: 'action.status.rejected',           cls: 'bg-red-500/10     border-red-500/20     text-red-700'     },
  FAILED:                { labelKey: 'action.status.failed',             cls: 'bg-red-500/10     border-red-500/20     text-red-700'     },
  CANCELLED:             { labelKey: 'action.status.cancelled',          cls: 'bg-muted/10   border-border/20   text-muted-foreground'   },
}

// History requests exclude pending proposals, so do not offer a filter that
// can never match the endpoint's include_pending=false contract.
const HISTORY_STATUS_META = Object.fromEntries(
  Object.entries(STATUS_META).filter(([status]) => status !== 'PROPOSED'),
)

// P0-4: Legacy statuses — not created in new code paths, only rendered for existing DB rows
const LEGACY_STATUS_META = {
  REVIEWED: { labelKey: 'action.status.reviewedLegacy', cls: 'bg-sky-500/10     border-sky-500/25     text-sky-700'   },
  QUEUED:   { labelKey: 'action.status.queuedLegacy',   cls: 'bg-primary/10  border-primary/20  text-primary' },
  EXPIRED:  { labelKey: 'action.status.expiredLegacy',  cls: 'bg-muted/10   border-border/20   text-muted-foreground'  },
}

const ICON_COLORS = {
  blue:   'text-primary   bg-primary/10',
  indigo: 'text-primary bg-primary/10',
  purple: 'text-primary bg-primary/10',
  cyan:   'text-primary   bg-primary/10',
  pink:   'text-primary   bg-primary/10',
  orange: 'text-primary bg-primary/10',
  yellow: 'text-amber-800 bg-yellow-500/10',
  slate:  'text-muted-foreground  bg-muted/10',
}

function timeAgo(iso, t) {
  if (!iso) return ''
  const timestamp = new Date(iso).getTime()
  if (Number.isNaN(timestamp)) return ''
  const diff = Math.max(0, Date.now() - timestamp)
  const mins = Math.floor(diff / 60000)
  if (mins < 2)  return t('action.time.justNow')
  if (mins < 60) return t('action.time.minutesAgo', { count: mins })
  const hrs = Math.floor(mins / 60)
  if (hrs < 24)  return t('action.time.hoursAgo', { count: hrs })
  return t('action.time.daysAgo', { count: Math.floor(hrs / 24) })
}

function isQueueOnlyExecution(result) {
  const status = result?.data?.action?.approval_status
    || result?.data?.approval_status
    || result?.data?.execution_status
  return status === 'APPROVED' || status === 'EXECUTING'
}

function postApprovalStateAfterExecution(result) {
  if (!result?.success) return undefined
  if (isQueueOnlyExecution(result)) return null
  const nextState = result.data?.post_approval_state
  return nextState?.status ? nextState : null
}

// ─── Status badge ─────────────────────────────────────────────────────────────
function statusLabel(meta, status, t) {
  if (!meta.labelKey) return meta.fallbackLabel || status
  const translated = t(meta.labelKey)
  return translated === meta.labelKey
    ? (meta.fallbackLabel || status)
    : translated
}

function StatusBadge({ status }) {
  const { t } = useI18n()
  const m = STATUS_META[status] || LEGACY_STATUS_META[status] || { labelKey: null, cls: 'bg-muted border-border text-muted-foreground' }
  return (
    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${m.cls}`}>
      {statusLabel(m, status, t)}
    </span>
  )
}

// ─── Reject modal ─────────────────────────────────────────────────────────────
function RejectModal({ actionId, onDone, onCancel }) {
  const { t } = useI18n()
  const [reason, setReason] = useState('')
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')

  async function submit() {
    if (!reason.trim()) { setErr(t('action.reject.reasonRequired')); return }
    setLoading(true)
    const res = await apiService.request(`/v1/actions/${actionId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    })
    setLoading(false)
    if (res.success) onDone()
    else setErr(res.error || res.data?.error || t('action.reject.failed'))
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
      <div className="bg-background border border-border rounded-2xl p-6 w-full max-w-sm shadow-2xl">
        <h3 className="text-sm font-semibold text-foreground mb-3">{t('action.reject.title')}</h3>
        <textarea
          className="w-full bg-muted border border-border rounded-xl text-sm text-foreground px-3 py-2 resize-none focus:outline-none focus:border-primary/50"
          rows={3}
          placeholder={t('action.reject.placeholder')}
          value={reason}
          onChange={e => { setReason(e.target.value); setErr('') }}
        />
        {err && <p className="text-xs text-red-700 mt-1">{err}</p>}
        <div className="flex gap-2 mt-4">
          <button onClick={onCancel} className="flex-1 py-2 rounded-xl border border-border text-sm text-muted-foreground hover:bg-muted">
            {t('common.cancel')}
          </button>
          <button onClick={submit} disabled={loading} className="flex-1 py-2 rounded-xl bg-red-500/20 border border-red-500/30 text-sm text-red-700 hover:bg-red-500/30 disabled:opacity-40">
            {loading ? <Loader2 className="h-4 w-4 animate-spin mx-auto" /> : t('action.reject.button')}
          </button>
        </div>
      </div>
    </div>
  )
}

// ─── Outcome modal (Sprint 1: canonical types + evidence capture) ──────────────────
const CANONICAL_OUTCOME_TYPES = [
  { value: 'SENT',                   labelKey: 'action.outcome.sent',               positive: false },
  { value: 'REPLIED_POSITIVE',       labelKey: 'action.outcome.positiveReply',      positive: true  },
  { value: 'REPLIED_NEGATIVE',       labelKey: 'action.outcome.negativeReply',      positive: false },
  { value: 'NO_RESPONSE',            labelKey: 'action.outcome.noResponse',         positive: false },
  { value: 'MEETING_BOOKED',         labelKey: 'action.outcome.meetingBooked',      positive: true  },
  { value: 'INSIGHT_COLLECTED',      labelKey: 'action.outcome.insightCollected',   positive: true  },
  { value: 'VALIDATED_ASSUMPTION',   labelKey: 'action.outcome.validated',          positive: true  },
  { value: 'VALIDATION_SIGNAL_POSITIVE', labelKey: 'action.outcome.positiveSignal', positive: true },
  { value: 'CUSTOMER_INTEREST',      labelKey: 'action.outcome.customerInterest',   positive: true  },
  { value: 'INVALIDATED_ASSUMPTION', labelKey: 'action.outcome.invalidated',        positive: false },
  { value: 'BLOCKED',                labelKey: 'action.outcome.blocked',            positive: false },
]

function OutcomeModal({ actionId, onDone, onCancel }) {
  const { t } = useI18n()
  const [notes, setNotes] = useState('')
  const [outcomeType, setOutcomeType] = useState('SENT')
  const [evidenceType, setEvidenceType] = useState('')
  const [outcomeSummary, setOutcomeSummary] = useState('')
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [evidenceCreated, setEvidenceCreated] = useState(null)

  const EVIDENCE_TYPES = [
    { value: '', labelKey: 'action.evidence.none' },
    { value: 'customer_interview', labelKey: 'action.evidence.interview' },
    { value: 'market_signal', labelKey: 'action.evidence.marketSignal' },
    { value: 'survey', labelKey: 'action.evidence.survey' },
    { value: 'revenue_signal', labelKey: 'action.evidence.revenue' },
    { value: 'pilot_result', labelKey: 'action.evidence.pilot' },
    { value: 'letter_of_intent', labelKey: 'action.evidence.loi' },
    { value: 'mentor_feedback', labelKey: 'action.evidence.mentor' },
    { value: 'prototype_test', labelKey: 'action.evidence.prototype' },
  ]

  const selectedType = CANONICAL_OUTCOME_TYPES.find(o => o.value === outcomeType)
  const isPositive = selectedType?.positive ?? false

  async function submit() {
    setLoading(true)
    const body = {
      outcome: { result: isPositive ? 'SUCCESS' : 'FAILED' },
      outcome_type: outcomeType,
      notes,
      outcome_summary: outcomeSummary || notes,
    }
    if (evidenceType) body.evidence_type = evidenceType
    const res = await apiService.request(`/v1/actions/${actionId}/outcome`, {
      method: 'POST',
      body: JSON.stringify(body),
    })
    setLoading(false)
    if (res.success) {
      if (res.data?.evidence_created) setEvidenceCreated(res.data.evidence_created)
      else onDone()
    } else {
      setErr(res.error || res.data?.error || t('action.outcome.error'))
    }
  }

  if (evidenceCreated) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
        <div className="bg-background border border-emerald-500/30 rounded-2xl p-6 w-full max-w-sm shadow-2xl text-center">
          <CheckCheck className="h-8 w-8 text-emerald-700 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-foreground mb-1">{t('action.outcome.savedTitle')}</h3>
          <p className="text-xs text-emerald-700 mb-1">{t('action.outcome.evidenceAdded')} <strong>DIRECT</strong>.</p>
          <p className="text-xs text-muted-foreground mb-4">{t('action.outcome.refreshed')}</p>
          <button onClick={onDone} className="w-full py-2 rounded-xl bg-emerald-500/20 border border-emerald-500/30 text-sm text-emerald-700">
            {t('action.outcome.done')}
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
      <div className="bg-background border border-border rounded-2xl p-6 w-full max-w-sm shadow-2xl">
        <h3 className="text-sm font-semibold text-foreground mb-1">{t('action.recordOutcome')}</h3>
        <p className="text-xs text-muted-foreground mb-4">{t('action.outcome.description')}</p>
        {/* Canonical outcome type selector (Sprint 1) */}
        <div className="mb-3 grid grid-cols-2 gap-1.5">
          {CANONICAL_OUTCOME_TYPES.map(o => (
            <button key={o.value} onClick={() => setOutcomeType(o.value)}
              className={`py-1.5 px-2 rounded-lg text-xs font-medium border text-left transition-colors ${
                outcomeType === o.value
                  ? o.positive
                    ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-700'
                    : 'bg-muted/20 border-border/40 text-foreground'
                  : 'bg-muted border-border text-muted-foreground hover:bg-muted'
              }`}
            >{t(o.labelKey)}</button>
          ))}
        </div>
        {/* Evidence capture (Sprint E6 / Sprint 1) */}
        {isPositive && (
          <div className="mb-3">
            <label className="text-xs text-muted-foreground mb-1 block">{t('action.evidence.capture')}</label>
            <select
              value={evidenceType}
              onChange={e => setEvidenceType(e.target.value)}
              className="w-full bg-muted border border-border rounded-xl text-xs text-foreground px-3 py-2 focus:outline-none focus:border-primary/40"
            >
              {EVIDENCE_TYPES.map(et => <option key={et.value} value={et.value}>{t(et.labelKey)}</option>)}
            </select>
            {evidenceType && (
              <textarea
                className="w-full mt-2 bg-muted border border-border rounded-xl text-xs text-foreground px-3 py-2 resize-none focus:outline-none focus:border-primary/40"
                rows={2}
                placeholder={t('action.outcome.summaryPlaceholder')}
                value={outcomeSummary}
                onChange={e => setOutcomeSummary(e.target.value)}
              />
            )}
          </div>
        )}
        <textarea
          className="w-full bg-muted border border-border rounded-xl text-sm text-foreground px-3 py-2 resize-none focus:outline-none focus:border-primary/50"
          rows={2}
          placeholder={t('action.outcome.notesPlaceholder')}
          value={notes}
          onChange={e => setNotes(e.target.value)}
        />
        {err && <p className="text-xs text-red-700 mt-1">{err}</p>}
        <div className="flex gap-2 mt-4">
          <button onClick={onCancel} className="flex-1 py-2 rounded-xl border border-border text-sm text-muted-foreground hover:bg-muted">{t('common.cancel')}</button>
          <button onClick={submit} disabled={loading} className="flex-1 py-2 rounded-xl bg-primary/30 border border-primary/40 text-sm text-primary hover:bg-primary/40 disabled:opacity-40">
            {loading ? <Loader2 className="h-4 w-4 animate-spin mx-auto" /> : t('action.outcome.save')}
          </button>
        </div>
      </div>
    </div>
  )
}

// ─── Execution artifact renderer ─────────────────────────────────────────────
function textFrom(value) {
  if (value == null) return ''
  if (typeof value === 'string') return value
  if (typeof value === 'number' || typeof value === 'boolean') return String(value)
  if (Array.isArray(value)) return value.map(textFrom).filter(Boolean).join(', ')
  return value.title || value.summary || value.description || value.success_metric || JSON.stringify(value)
}

function ArtifactList({ title, items }) {
  const safeItems = (items || []).map(textFrom).filter(Boolean)
  if (!safeItems.length) return null
  return (
    <div>
      <div className="text-xs font-bold uppercase tracking-[0.16em] text-muted-foreground mb-1">{title}</div>
      <ul className="space-y-1">
        {safeItems.map((item, idx) => (
          <li key={`${title}-${idx}`} className="flex gap-2 text-xs leading-relaxed text-foreground">
            <span className="mt-1 h-1 w-1 rounded-full bg-primary/70 shrink-0" />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function OperatingPlanBlock({ label, items }) {
  const { t } = useI18n()
  const safeItems = (items || []).filter(item => textFrom(item?.title || item))
  if (!safeItems.length) return null
  return (
    <div className="rounded-lg border border-border bg-background p-2">
      <div className="text-xs font-bold uppercase tracking-[0.16em] text-primary mb-1">{label}</div>
      <div className="space-y-1.5">
        {safeItems.map((item, idx) => {
          const title = textFrom(item.title || item)
          const metric = textFrom(item.success_metric)
          const why = textFrom(item.why)
          const objective = textFrom(item.strategic_objective)
          const output = textFrom(item.concrete_output)
          const decisionGate = textFrom(item.decision_gate)
          const steps = item.action_steps || []
          const evidence = item.evidence_to_collect || []
          const dont = item.do_not_do || []
          return (
            <div key={`${label}-${idx}`} className="text-xs leading-relaxed">
              <div className="text-foreground">{title}</div>
              {why && <div className="text-muted-foreground">{why}</div>}
              {objective && <div className="mt-1 text-primary">{t('action.artifact.objective')}: {objective}</div>}
              {output && <div className="text-primary">{t('action.artifact.output')}: {output}</div>}
              {steps.length > 0 && (
                <ol className="mt-1 space-y-0.5 text-muted-foreground list-decimal list-inside">
                  {steps.slice(0, 3).map((step, stepIdx) => (
                    <li key={`${label}-${idx}-step-${stepIdx}`}>{textFrom(step)}</li>
                  ))}
                </ol>
              )}
              {metric && <div className="text-emerald-700">{t('action.artifact.success')}: {metric}</div>}
              {decisionGate && <div className="text-amber-800">{t('action.artifact.decisionGate')}: {decisionGate}</div>}
              {evidence.length > 0 && (
                <div className="text-emerald-700">{t('action.artifact.evidenceCollect')}: {evidence.slice(0, 2).map(textFrom).join('; ')}</div>
              )}
              {dont.length > 0 && (
                <div className="text-rose-700">{t('action.artifact.doNotDo')}: {dont.slice(0, 2).map(textFrom).join('; ')}</div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

function ExecutionArtifactPanel({ artifact }) {
  const { t } = useI18n()
  if (!artifact) return null

  const artifactLabel = artifact.artifact_type === 'OPERATING_ACTION_HANDOFF'
    ? t('action.artifact.operatingHandoff')
    : artifact.artifact_type === 'MANUAL_CONFIRMATION'
    ? t('action.artifact.manualConfirmation')
    : artifact.artifact_type === 'MANUAL_EXECUTION_REQUIRED'
    ? t('action.artifact.manualRequired')
    : textFrom(artifact.artifact_type || t('action.artifact.execution'))

  const plan = artifact.operating_plan || {}
  const hasPlan = ['days_0_30', 'days_31_60', 'days_61_90'].some(k => (plan[k] || []).length > 0)
  const title = textFrom(artifact.title)
  const message = textFrom(artifact.message)
  const whyNow = textFrom(artifact.why_now)
  const expectedEffect = textFrom(artifact.expected_effect)
  const draft = artifact.draft

  return (
    <div className="space-y-3 text-foreground">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-xs font-bold uppercase tracking-[0.16em] text-amber-800">
          {artifactLabel}
        </span>
        {artifact.mode_label && (
          <span className="text-xs text-primary bg-primary/10 border border-primary/20 rounded-full px-2 py-0.5">
            {artifact.mode_label}
          </span>
        )}
        {artifact.phase7_decision && (
          <span className="text-xs text-muted-foreground bg-muted border border-border rounded-full px-2 py-0.5">
            {String(artifact.phase7_decision).replace(/_/g, ' ')}
          </span>
        )}
      </div>

      {(title || message) && (
        <div>
          {title && <div className="text-sm font-semibold text-foreground mb-1">{title}</div>}
          {message && <p className="text-xs leading-relaxed text-muted-foreground">{message}</p>}
        </div>
      )}

      {(whyNow || expectedEffect) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {whyNow && (
            <div className="rounded-lg border border-amber-500/15 bg-amber-500/5 p-2">
              <div className="text-xs font-bold uppercase tracking-[0.16em] text-amber-800 mb-1">{t('action.whyNow')}</div>
              <p className="text-xs leading-relaxed text-amber-800">{whyNow}</p>
            </div>
          )}
          {expectedEffect && (
            <div className="rounded-lg border border-emerald-500/15 bg-emerald-500/5 p-2">
              <div className="text-xs font-bold uppercase tracking-[0.16em] text-emerald-700 mb-1">{t('action.expectedEffect')}</div>
              <p className="text-xs leading-relaxed text-emerald-700">{expectedEffect}</p>
            </div>
          )}
        </div>
      )}

      {hasPlan && (
        <div>
          <div className="text-xs font-bold uppercase tracking-[0.16em] text-muted-foreground mb-1.5">{t('action.artifact.operatingPlan')}</div>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-2">
            <OperatingPlanBlock label={t('action.artifact.days0to30')} items={plan.days_0_30} />
            <OperatingPlanBlock label={t('action.artifact.days31to60')} items={plan.days_31_60} />
            <OperatingPlanBlock label={t('action.artifact.days61to90')} items={plan.days_61_90} />
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <ArtifactList title={t('action.artifact.evidenceBasis')} items={artifact.evidence_basis} />
        <ArtifactList title={t('action.artifact.riskBasis')} items={artifact.risk_basis} />
      </div>
      <ArtifactList title={t('action.artifact.instructions')} items={artifact.instructions} />

      {draft && (
        <div className="rounded-lg border border-border bg-background p-2">
          <div className="text-xs font-bold uppercase tracking-[0.16em] text-muted-foreground mb-1">{t('action.artifact.generatedDraft')}</div>
          <pre className="whitespace-pre-wrap text-xs leading-relaxed text-foreground font-sans">
            {typeof draft === 'string' ? draft : JSON.stringify(draft, null, 2)}
          </pre>
        </div>
      )}

      {!title && !message && !hasPlan && (
        <p className="text-xs text-muted-foreground">
          {artifact.content_preview || artifact.summary || artifact.outcome || t('action.artifact.noResult')}
        </p>
      )}
    </div>
  )
}

// ─── Single action card ───────────────────────────────────────────────────────
function ActionCard({ action, onRefresh, onMutationFailure }) {
  const { formatDate, t } = useI18n()
  const meta = ACTION_META[action.action_type] || { labelKey: null, icon: Activity, color: 'slate' }
  const IconComp = meta.icon
  const iconCls  = ICON_COLORS[meta.color] || ICON_COLORS.slate

  const [approving, setApproving]         = useState(false)
  const [showReject, setShowReject]       = useState(false)
  const [showOutcome, setShowOutcome]     = useState(false)
  const [commitmentPrompt, setCommitmentPrompt] = useState(null)
  const [commitmentAcknowledged, setCommitmentAcknowledged] = useState(false)
  const [commitmentSaving, setCommitmentSaving] = useState(false)
  const [expanded, setExpanded]           = useState(false)
  const [draftCopied, setDraftCopied]     = useState(false)
  // S3-1: post-approval state
  const [postApprovalState, setPostApprovalState] = useState(null)

  const isPending  = action.approval_status === 'PROPOSED'
  const reviewEligibility = useActionReview(action)
  const isQueued = action.approval_status === 'QUEUED' || (action.approval_status === 'APPROVED' && Boolean(action.queued_at))
  const isApproved = action.approval_status === 'APPROVED' && !isQueued
  const isExecuting = action.approval_status === 'EXECUTING'
  // P0-2: MANUAL_SEND_REQUIRED means system handed off to user for manual completion.
  const isManualSendRequired = action.approval_status === 'MANUAL_SEND_REQUIRED'
  const isExecuted = action.approval_status === 'EXECUTED'
  const isStale    = action.is_stale || action.approval_status === 'STALE'
  const isTerminal = ['OUTCOME_RECORDED', 'REJECTED', 'FAILED', 'CANCELLED', 'STALE', 'EXPIRED'].includes(action.approval_status)
  const isSandboxDelivery = action.result_data?.executor_type === 'SANDBOX_WEBHOOK'
    || action.result_data?.artifact_type === 'SANDBOX_WEBHOOK_DELIVERY'
  const isAmbiguousEmailDelivery = action.result_data?.executor_type === 'EMAIL_SMTP'
    && action.result_data?.delivery_status === 'AMBIGUOUS'
  const requiresManualResolution = action.result_data?.delivery_status === 'AMBIGUOUS'
  const failureReason = action.failure_reason || action.result_data?.reason || ''

  const [executing, setExecuting] = useState(false)
  const [resolutionVerified, setResolutionVerified] = useState(false)
  const [resolutionNote, setResolutionNote] = useState('')
  const [resolvingDelivery, setResolvingDelivery] = useState(false)
  const [resolutionError, setResolutionError] = useState('')
  const [mutationError, setMutationError] = useState('')
  const [emailPayloadAcknowledged, setEmailPayloadAcknowledged] = useState(false)
  const emailReview = emailReviewPayload(action)
  const commitmentType = commitmentTypeForAction(action)

  useEffect(() => {
    setEmailPayloadAcknowledged(false)
  }, [emailReview?.contentHash])

  useEffect(() => {
    if (action.approval_status !== 'APPROVED' || action.queued_at) {
      setPostApprovalState(null)
    }
  }, [action.approval_status, action.queued_at])

  const mutationFailure = result => (
    result?.error || result?.data?.error || t('action.error.mutation')
  )

  const clearMutationFailure = () => {
    setMutationError('')
    onMutationFailure?.('')
  }

  const reportMutationFailure = result => {
    const message = mutationFailure(result)
    setMutationError(message)
    onMutationFailure?.(message)
  }

  async function submitApproval() {
    const review = actionApprovalReview(action)
    if (!review.canApprove) {
      reportMutationFailure({ error: t(review.reason) })
      return
    }
    setApproving(true)
    clearMutationFailure()
    const approveRes = await apiService.request(`/v1/actions/${action.id}/approve`, {
      method: 'POST',
      body: JSON.stringify(emailReview
        ? { acknowledged_content_hash: emailReview.contentHash }
        : {}),
    })
    if (approveRes.success) {
      // S3-1: capture and display post-approval state
      const pas = approveRes.data?.post_approval_state
      if (pas?.status) setPostApprovalState(pas)
    } else {
      if (approveRes.data?.error_code === 'COMMITMENT_CONFIRMATION_REQUIRED') {
        setCommitmentPrompt({ type: approveRes.data.commitment_type || commitmentType, proceed: 'approve' })
        setCommitmentAcknowledged(false)
        setApproving(false)
        return
      }
      reportMutationFailure(approveRes)
    }
    setApproving(false)
    onRefresh()
  }

  async function submitExecution() {
    setExecuting(true)
    clearMutationFailure()
    const result = await apiService.request(`/v1/actions/${action.id}/execute`, {
      method: 'POST',
      body: JSON.stringify(emailReview
        ? { acknowledged_content_hash: emailReview.contentHash }
        : {}),
    })
    if (!result.success && result.data?.error_code === 'COMMITMENT_CONFIRMATION_REQUIRED') {
      setCommitmentPrompt({ type: result.data.commitment_type || commitmentType, proceed: 'execute' })
      setCommitmentAcknowledged(false)
      setExecuting(false)
      return
    }
    if (!result.success) reportMutationFailure(result)
    else setPostApprovalState(postApprovalStateAfterExecution(result))
    setExecuting(false)
    onRefresh()
  }

  async function handleApprove() {
    const review = actionApprovalReview(action)
    if (!review.canApprove) {
      reportMutationFailure({ error: t(review.reason) })
      return
    }
    if (commitmentType) {
      setCommitmentPrompt({ type: commitmentType, proceed: 'approve' })
      setCommitmentAcknowledged(false)
      return
    }
    return submitApproval()
  }

  async function handleExecute() {
    if (commitmentType) {
      setCommitmentPrompt({ type: commitmentType, proceed: 'execute' })
      setCommitmentAcknowledged(false)
      return
    }
    return submitExecution()
  }

  async function confirmCommitment() {
    if (!commitmentPrompt || !commitmentAcknowledged || commitmentSaving) return
    if (commitmentPrompt.proceed === 'approve') {
      const review = actionApprovalReview(action)
      if (!review.canApprove) {
        setCommitmentPrompt(null)
        reportMutationFailure({ error: t(review.reason) })
        return
      }
    }
    setCommitmentSaving(true)
    clearMutationFailure()
    const result = await apiService.request(`/v1/commitment-gates/${action.id}/confirm`, {
      method: 'POST',
      body: JSON.stringify({
        commitment_type: commitmentPrompt.type,
        acknowledged: true,
        disclosure_version: COMMITMENT_DISCLOSURE_VERSION,
      }),
    })
    setCommitmentSaving(false)
    if (!result.success) {
      reportMutationFailure(result)
      return
    }
    const proceed = commitmentPrompt.proceed
    setCommitmentPrompt(null)
    if (proceed === 'approve') return submitApproval()
    return submitExecution()
  }

  async function handleConfirmManual() {
    setExecuting(true)
    clearMutationFailure()
    const result = await apiService.request(`/v1/actions/${action.id}/confirm-manual-execution`, {
      method: 'POST',
      body: JSON.stringify({
        confirmation: true,
        result_summary: action.title
          ? t('action.manual.completedTitle', { title: action.title })
          : t('action.manual.completed'),
        notes: t('action.manual.confirmedFromCenter'),
      }),
    })
    if (!result.success) reportMutationFailure(result)
    setExecuting(false)
    onRefresh()
  }

  const confirmManualLabel = /OUTREACH|SEND|MESSAGE/i.test(action.action_type || '')
    ? t('action.manual.confirmSent')
    : t('action.manual.confirmCompleted')
  const outreachDraft = action.action_type === 'DRAFT_OUTREACH' ? action.action_data : null
  const outreachDraftText = outreachDraft?.subject && outreachDraft?.body
    ? `${t('action.draft.subject')}: ${outreachDraft.subject}\n\n${outreachDraft.body}`
    : ''

  async function copyOutreachDraft() {
    if (!outreachDraftText || !navigator.clipboard?.writeText) return
    try {
      await navigator.clipboard.writeText(outreachDraftText)
      setDraftCopied(true)
    } catch {
      setDraftCopied(false)
    }
  }

  async function resolveAmbiguousDelivery(resolution) {
    if (!resolutionVerified || resolvingDelivery) return
    setResolvingDelivery(true)
    setResolutionError('')
    try {
      const res = await apiService.request(`/v1/actions/${action.id}/resolve-ambiguous-delivery`, {
        method: 'POST',
        body: JSON.stringify({
          resolution,
          note: resolutionNote.trim(),
        }),
      })
      if (!res.success) {
        setResolutionError(res.error || res.data?.error || t('action.resolution.error'))
        return
      }
      onRefresh()
    } catch {
      setResolutionError(t('action.resolution.error'))
    } finally {
      setResolvingDelivery(false)
    }
  }

  return (
    <>
      <div className={`rounded-xl border p-4 transition-all ${
        isPending
          ? 'border-primary/20 bg-primary/5 hover:border-primary/30'
          : isTerminal && !isExecuted
          ? 'border-border bg-muted opacity-60'
          : 'border-border bg-muted'
      }`}>
        <div className="flex items-start gap-3">
          {/* Icon */}
          <div className={`mt-0.5 rounded-lg p-2 shrink-0 ${iconCls}`}>
            <IconComp className="h-4 w-4" />
          </div>

          {/* Body */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <span className="text-sm font-semibold text-foreground">
                {action.title || (meta.labelKey ? t(meta.labelKey) : action.action_type)}
              </span>
              <StatusBadge status={action.approval_status} />
              {isStale && action.approval_status !== 'STALE' && (
                <span className="text-xs font-bold text-primary bg-primary/10 border border-primary/20 px-1.5 py-0.5 rounded-full">
                  {t('action.status.stale')}
                </span>
              )}
              {action.phase_id && (
                <span className="text-xs text-muted-foreground bg-muted border border-border px-1.5 py-0.5 rounded-full capitalize">
                  {action.phase_id.replace(/_/g, ' ')}
                </span>
              )}
              {action.requires_approval && isPending && (
                <span className="text-xs font-bold text-primary bg-primary/10 border border-primary/20 px-1.5 py-0.5 rounded-full">
                  {t('action.requiresApproval')}
                </span>
              )}
              {action.external_platform && (
                <span className="text-xs text-muted-foreground bg-muted border border-border px-1.5 py-0.5 rounded-full">
                  {action.external_platform}
                </span>
              )}
            </div>

            {action.rationale && (
              <p className="text-xs text-muted-foreground leading-relaxed mb-2">{action.rationale}</p>
            )}

            {emailReview && (
              <section
                className="mb-3 rounded-xl border border-amber-400/30 bg-amber-500/[0.08] p-3"
                aria-labelledby={`email-review-title-${action.id}`}
                data-testid="email-payload-review"
              >
                <h3 id={`email-review-title-${action.id}`} className="text-xs font-semibold text-amber-800">
                  {t('action.emailReview.title')}
                </h3>
                <p className="mt-1 text-xs leading-relaxed text-amber-800">
                  {t('action.emailReview.description')}
                </p>
                <dl className="mt-3 space-y-2 text-xs">
                  <div>
                    <dt className="font-medium text-muted-foreground">{t('action.emailReview.recipient')}</dt>
                    <dd className="mt-0.5 break-all text-foreground">{emailReview.recipient || '—'}</dd>
                  </div>
                  <div>
                    <dt className="font-medium text-muted-foreground">{t('action.draft.subject')}</dt>
                    <dd className="mt-0.5 break-words text-foreground">{emailReview.subject || '—'}</dd>
                  </div>
                  <div>
                    <dt className="font-medium text-muted-foreground">{t('action.emailReview.message')}</dt>
                    <dd className="mt-1 max-h-48 overflow-y-auto whitespace-pre-wrap break-words rounded-lg border border-border bg-background p-2 leading-relaxed text-foreground">
                      {emailReview.message || '—'}
                    </dd>
                  </div>
                </dl>
                {!emailReview.complete ? (
                  <p className="mt-3 text-xs font-medium text-red-700" role="alert">
                    {t('action.emailReview.incomplete')}
                  </p>
                ) : (isPending || isApproved) ? (
                  <label className="mt-3 flex cursor-pointer items-start gap-2 text-xs text-amber-800">
                    <input
                      type="checkbox"
                      checked={emailPayloadAcknowledged}
                      onChange={event => setEmailPayloadAcknowledged(event.target.checked)}
                      className="mt-0.5 h-4 w-4 rounded border-border bg-background accent-amber-400"
                    />
                    <span>{t('action.emailReview.acknowledge')}</span>
                  </label>
                ) : null}
              </section>
            )}

            {outreachDraftText && (
              <div className="mb-2 rounded-lg border border-sky-500/25 bg-sky-500/5 p-3">
                <div className="mb-2 flex items-center justify-between gap-2">
                  <span className="text-xs font-bold uppercase tracking-[0.16em] text-sky-700">{t('action.draft.saved')}</span>
                  <button
                    onClick={copyOutreachDraft}
                    className="text-xs text-sky-700 hover:underline"
                  >
                    {draftCopied ? t('action.draft.copied') : t('action.draft.copy')}
                  </button>
                </div>
                <p className="text-xs text-foreground"><span className="text-muted-foreground">{t('action.draft.subject')}: </span>{outreachDraft.subject}</p>
                <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-muted-foreground">{outreachDraft.body}</pre>
                <p className="mt-2 text-xs text-muted-foreground">{t('action.draft.disclaimer')}</p>
              </div>
            )}

            {/* Action data preview */}
            {action.action_data && Object.keys(action.action_data).length > 0 && (
              <button onClick={() => setExpanded(v => !v)} className="flex items-center gap-1 text-xs text-muted-foreground hover:text-muted-foreground mb-2">
                {expanded ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                {expanded ? t('action.details.hide') : t('action.details.show')}
              </button>
            )}
            {expanded && action.action_data && (
              <div className="bg-background rounded-lg p-3 mb-2 text-xs text-muted-foreground font-mono leading-relaxed max-h-32 overflow-y-auto">
                {JSON.stringify(action.action_data, null, 2)}
              </div>
            )}

            {/* Result data if executed or manual-send-required */}
            {action.result_data && (
              <div className={`border rounded-lg p-2 mb-2 text-xs ${
                action.result_data.execution_mode === 'MANUAL_SEND_REQUIRED' || action.result_data.execution_mode === 'MANUAL'
                  ? 'bg-amber-500/5 border-amber-500/15 text-amber-800'
                  : action.result_data.delivery_status === 'AMBIGUOUS'
                  ? 'bg-amber-500/5 border-amber-500/15 text-amber-800'
                  : action.result_data.execution_mode === 'LIVE_EXTERNAL_SEND'
                  ? 'bg-primary/5 border-primary/15 text-primary'
                  : 'bg-emerald-500/5 border-emerald-500/15 text-emerald-700'
              }`}>
                {(action.result_data.execution_mode === 'MANUAL_SEND_REQUIRED' || action.result_data.execution_mode === 'MANUAL') && (
                  <span className="font-semibold mr-1">[{t('action.delivery.manual')}]</span>
                )}
                {/* Keep sandbox and real SMTP delivery claims distinct. */}
                {action.result_data.execution_mode === 'LIVE_EXTERNAL_SEND' && (
                  <div>
                    {isSandboxDelivery ? (
                      <>
                        <span className="font-semibold text-primary mr-1">[{t('action.delivery.sandbox')}]</span>
                        <span className="text-primary/70">{t('action.delivery.sandboxDisclaimer')}</span>
                      </>
                    ) : isAmbiguousEmailDelivery ? (
                      <>
                        <span className="font-semibold text-amber-800 mr-1">[{t('action.delivery.verify')}]</span>
                        <span className="text-amber-800">{t('action.delivery.noAutomaticResend')}</span>
                      </>
                    ) : action.result_data.executor_type === 'EMAIL_SMTP' ? (
                      <span className="font-semibold text-primary">[{t('action.delivery.emailSent')}]</span>
                    ) : (
                      <span className="font-semibold text-primary">[{t('action.delivery.externalRecorded')}]</span>
                    )}
                    {action.result_data.result_summary && (
                      <div className="mt-1">{action.result_data.result_summary}</div>
                    )}
                    {isAmbiguousEmailDelivery && action.result_data.reason && (
                      <div className="mt-1 text-amber-800">{action.result_data.reason}</div>
                    )}
                    {action.result_data.external_receipt_id && (
                      <div className="mt-1 font-mono text-xs text-primary">
                        {t('action.delivery.receipt')}: {action.result_data.external_receipt_id}
                      </div>
                    )}
                    {action.result_data.execution_finished_at && (
                      <div className="text-xs text-primary mt-0.5">
                        {t('action.delivered')}: {formatDate(action.result_data.execution_finished_at, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })}
                      </div>
                    )}
                  </div>
                )}
                {action.result_data.execution_mode !== 'LIVE_EXTERNAL_SEND' && (
                  <ExecutionArtifactPanel artifact={action.result_data} />
                )}
              </div>
            )}

            {(requiresManualResolution || (isTerminal && failureReason)) && (
              <div
                className={`mb-3 rounded-xl border p-4 ${
                  requiresManualResolution
                    ? 'border-amber-400/35 bg-amber-500/10'
                    : 'border-red-500/25 bg-red-500/5'
                }`}
                role="alert"
                data-testid={requiresManualResolution ? 'ambiguous-delivery-resolution' : 'failed-action-resolution'}
              >
                <div className="flex items-start gap-2">
                  <AlertTriangle className={`mt-0.5 h-4 w-4 shrink-0 ${requiresManualResolution ? 'text-amber-800' : 'text-red-700'}`} />
                  <div className="min-w-0 flex-1">
                    <p className={`text-xs font-semibold ${requiresManualResolution ? 'text-amber-800' : 'text-red-700'}`}>
                      {t(requiresManualResolution
                        ? (isSandboxDelivery ? 'action.resolution.sandboxTitle' : 'action.resolution.ambiguousTitle')
                        : 'action.resolution.failedTitle')}
                    </p>
                    <p className="mt-1 break-words text-xs text-foreground">
                      {failureReason || t('action.resolution.unknownReason')}
                    </p>
                    <p className="mt-2 text-xs leading-relaxed text-amber-800">
                      {requiresManualResolution
                        ? t(isSandboxDelivery
                          ? 'action.resolution.verifySandboxBeforeRetry'
                          : 'action.resolution.verifyBeforeRetry')
                        : t('action.resolution.failedGuidance')}
                    </p>

                    {requiresManualResolution && (
                      <div className="mt-3 space-y-3">
                        <label className="flex cursor-pointer items-start gap-2 text-xs text-foreground">
                          <input
                            type="checkbox"
                            checked={resolutionVerified}
                            onChange={event => {
                              setResolutionVerified(event.target.checked)
                              setResolutionError('')
                            }}
                            className="mt-0.5 h-4 w-4 rounded border-border bg-background accent-amber-400"
                          />
                          <span>{t(isSandboxDelivery
                            ? 'action.resolution.sandboxVerifiedCheckbox'
                            : 'action.resolution.verifiedCheckbox')}</span>
                        </label>
                        <label className="block text-xs text-foreground">
                          <span className="mb-1 block">{t('action.resolution.note')}</span>
                          <input
                            value={resolutionNote}
                            onChange={event => setResolutionNote(event.target.value)}
                            placeholder={t(isSandboxDelivery
                              ? 'action.resolution.sandboxNotePlaceholder'
                              : 'action.resolution.notePlaceholder')}
                            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-xs text-foreground placeholder:text-muted-foreground focus:border-amber-400/50 focus:outline-none"
                          />
                        </label>
                        {resolutionError && (
                          <p className="text-xs text-red-700" role="status" aria-live="polite">{resolutionError}</p>
                        )}
                        <div className="flex flex-wrap gap-2">
                          <button
                            type="button"
                            disabled={!resolutionVerified || resolvingDelivery}
                            onClick={() => resolveAmbiguousDelivery('DELIVERED')}
                            className="rounded-lg border border-emerald-500/30 bg-emerald-500/15 px-3 py-2 text-xs font-medium text-emerald-700 hover:bg-emerald-500/25 disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            {resolvingDelivery
                              ? t('action.resolution.saving')
                              : t(isSandboxDelivery
                                ? 'action.resolution.sandboxDelivered'
                                : 'action.resolution.delivered')}
                          </button>
                          <button
                            type="button"
                            disabled={!resolutionVerified || resolvingDelivery}
                            onClick={() => resolveAmbiguousDelivery('NOT_DELIVERED')}
                            className="rounded-lg border border-amber-500/30 bg-amber-500/15 px-3 py-2 text-xs font-medium text-amber-800 hover:bg-amber-500/25 disabled:cursor-not-allowed disabled:opacity-40"
                          >
                            {resolvingDelivery
                              ? t('action.resolution.saving')
                              : t(isSandboxDelivery
                                ? 'action.resolution.sandboxNotDelivered'
                                : 'action.resolution.notDelivered')}
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              </div>
            )}

            {isPending && !reviewEligibility.canApprove && (
              <div className="mb-2 rounded-lg border border-amber-500/25 bg-amber-500/10 px-3 py-2 text-xs text-amber-800" role="status">
                <p>{t(reviewEligibility.reason)}</p>
                {action.workspace_id != null && (
                  <Link to="/workspaces" className="mt-1 inline-flex font-medium underline">{t('action.review.openWorkspace')}</Link>
                )}
                {action.workspace_id == null && (
                  <Link to="/dashboard" className="mt-1 inline-flex font-medium underline">{t('action.review.openJourney')}</Link>
                )}
              </div>
            )}
            {mutationError && (
              <p className="mb-2 rounded-lg border border-red-500/25 bg-red-500/10 px-3 py-2 text-xs text-red-700" role="alert">
                {mutationError}
              </p>
            )}

            <div className="flex items-center justify-between mt-2">
              <span className="text-xs text-muted-foreground">{timeAgo(action.proposed_at, t)}</span>

              {/* Action buttons */}
              <div className="flex items-center gap-2">
                {isPending && (
                  <>
                    <button
                      onClick={() => setShowReject(true)}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-red-700 border border-red-500/20 hover:bg-red-500/10 transition-colors"
                    >
                      <XCircle className="h-3 w-3" />
                      {t('action.reject.button')}
                    </button>
                    <button
                      onClick={handleApprove}
                      disabled={approving || !reviewEligibility.canApprove || (emailReview && !emailPayloadAcknowledged)}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-emerald-700 bg-emerald-500/15 border border-emerald-500/30 hover:bg-emerald-500/25 transition-colors disabled:opacity-40"
                    >
                      {approving
                        ? <Loader2 className="h-3 w-3 animate-spin" />
                        : <CheckCircle2 className="h-3 w-3" />}
                      {t('action.approve')}
                    </button>
                  </>
                )}
                {isApproved && (
                  <>
                    <button
                      onClick={handleExecute}
                      disabled={executing || (emailReview && !emailPayloadAcknowledged)}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-primary bg-primary/15 border border-primary/30 hover:bg-primary/25 transition-colors disabled:opacity-40"
                    >
                      {executing
                        ? <Loader2 className="h-3 w-3 animate-spin" />
                        : <Zap className="h-3 w-3" />}
                      {t('action.execute')}
                    </button>
                  </>
                )}
                {isManualSendRequired && !requiresManualResolution && (
                  <>
                    <span className="text-xs text-amber-800 bg-amber-500/5 border border-amber-500/15 px-2 py-0.5 rounded-lg">
                      {t('action.manual.awaiting')}
                    </span>
                    <button
                      onClick={handleConfirmManual}
                      disabled={executing}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-emerald-700 bg-emerald-500/15 border border-emerald-500/30 hover:bg-emerald-500/25 transition-colors disabled:opacity-40"
                      title={t('action.manual.confirmTitle')}
                    >
                      {executing
                        ? <Loader2 className="h-3 w-3 animate-spin" />
                        : <CheckCircle2 className="h-3 w-3" />}
                      {confirmManualLabel}
                    </button>
                  </>
                )}
                {(isExecuting || isQueued) && (
                  <span className="flex items-center gap-1 px-2.5 py-1 text-xs text-primary bg-primary/10 border border-primary/25 rounded-lg">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    {t(isQueued ? 'action.queued' : 'action.executing')}
                  </span>
                )}
                {isExecuted && (
                  <button
                    onClick={() => setShowOutcome(true)}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-primary bg-primary/15 border border-primary/30 hover:bg-primary/25 transition-colors"
                  >
                    <CheckCheck className="h-3 w-3" />
                    {t('action.recordOutcome')}
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* S3-1: Post-approval result banner */}
        {postApprovalState && (
          <div className="px-1">
            <PostApprovalBanner
              state={postApprovalState}
              onDismiss={() => setPostApprovalState(null)}
              onRecordOutcome={() => { setShowOutcome(true); setPostApprovalState(null) }}
            />
          </div>
        )}
      </div>

      {showReject && (
        <RejectModal
          actionId={action.id}
          onDone={() => { setShowReject(false); onRefresh() }}
          onCancel={() => setShowReject(false)}
        />
      )}
      {showOutcome && (
        <OutcomeModal
          actionId={action.id}
          onDone={() => { setShowOutcome(false); onRefresh() }}
          onCancel={() => setShowOutcome(false)}
        />
      )}
      {commitmentPrompt && (
        <CommitmentConfirmationModal
          type={commitmentPrompt.type}
          acknowledged={commitmentAcknowledged}
          saving={commitmentSaving}
          onAcknowledge={setCommitmentAcknowledged}
          onConfirm={confirmCommitment}
          onCancel={() => setCommitmentPrompt(null)}
        />
      )}
    </>
  )
}

function CommitmentConfirmationModal({ type, acknowledged, saving, onAcknowledge, onConfirm, onCancel }) {
  const { t } = useI18n()
  const knownType = COMMITMENT_TYPES.includes(type)
    ? type
    : 'GENERAL'
  return (
    <div className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-950/80 p-4" role="presentation">
      <section role="alertdialog" aria-modal="true" aria-labelledby="commitment-confirmation-title" className="w-full max-w-lg rounded-2xl border border-amber-400/30 bg-slate-900 p-6 shadow-2xl">
        <div className="mb-3 flex items-center gap-3 text-amber-300"><AlertTriangle className="h-5 w-5" /><h2 id="commitment-confirmation-title" className="text-lg font-semibold">{t('action.commitment.title')}</h2></div>
        <p className="mb-2 text-sm font-semibold text-white">{t(`action.commitment.${knownType}.label`)}</p>
        <p className="mb-4 text-sm leading-relaxed text-slate-300">{t('action.commitment.description')}</p>
        <p className="mb-5 rounded-lg bg-amber-400/10 p-3 text-sm leading-relaxed text-amber-100">{t(`action.commitment.${knownType}.risk`)}</p>
        <label className="mb-6 flex cursor-pointer items-start gap-3 text-sm text-slate-200">
          <input type="checkbox" className="mt-1 accent-amber-400" checked={acknowledged} onChange={event => onAcknowledge(event.target.checked)} />
          <span>{t('action.commitment.acknowledge')}</span>
        </label>
        <div className="flex justify-end gap-3">
          <button type="button" className="rounded-lg border border-white/15 px-4 py-2 text-sm text-slate-200 hover:bg-white/5" onClick={onCancel}>{t('action.commitment.cancel')}</button>
          <button type="button" disabled={!acknowledged || saving} className="rounded-lg bg-amber-400 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:opacity-50" onClick={onConfirm}>{saving ? t('action.commitment.saving') : t('action.commitment.confirm')}</button>
        </div>
      </section>
    </div>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────
function RecommendedActionHero({ recommendation }) {
  const { t } = useI18n()
  if (!recommendation) return null
  const action = recommendation.action || {}
  return (
    <div className="mb-6 rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-5">
      <div className="flex items-center gap-2 mb-2">
        <Zap className="h-4 w-4 text-emerald-700" />
        <span className="text-xs font-bold text-emerald-700 uppercase tracking-wide">{t('action.recommended.title')}</span>
      </div>
      <p className="text-sm font-semibold text-foreground mb-1">{action.message || recommendation.type}</p>
      <p className="text-xs text-muted-foreground mb-3 leading-relaxed">
        <strong className="text-foreground">{t('action.whyNow')}: </strong>{recommendation.why_now}
      </p>
      {recommendation.evidence_it_addresses && (
        <p className="text-xs text-muted-foreground mb-3">
          <strong className="text-muted-foreground">{t('action.recommended.addresses')}: </strong>{recommendation.evidence_it_addresses}
        </p>
      )}
      <div className="flex items-center gap-4 text-xs text-muted-foreground mb-3">
        <span>{t('action.recommended.effort')}: <strong className="text-muted-foreground">{recommendation.estimated_effort}</strong></span>
        <span>{t('action.recommended.risk')}: <strong className="text-muted-foreground">{recommendation.risk_level}</strong></span>
        <span>{t('action.recommended.expected')}: <strong className="text-muted-foreground">{recommendation.expected_outcome}</strong></span>
      </div>
      {action.url && (
        <Link
          to={action.url}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500/20 border border-emerald-500/30 text-sm text-emerald-700 hover:bg-emerald-500/30 transition-colors"
        >
          {t('action.recommended.start')} <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      )}
    </div>
  )
}

function First15MinuteWedgeDraftPanel({ initialDraft, onQueued, onDismiss }) {
  const { t } = useI18n()
  const [recipientEmail, setRecipientEmail] = useState('')
  const [subject, setSubject] = useState(initialDraft?.subject || '')
  const [messageBody, setMessageBody] = useState(initialDraft?.message_body || '')
  const [queuing, setQueuing] = useState(false)
  const [formError, setFormError] = useState('')
  const [queuedNotice, setQueuedNotice] = useState('')

  useEffect(() => {
    if (initialDraft?.subject && !subject) setSubject(initialDraft.subject)
    if (initialDraft?.message_body && !messageBody) setMessageBody(initialDraft.message_body)
  }, [initialDraft, subject, messageBody])

  if (!initialDraft) return null

  async function handleQueue(event) {
    event.preventDefault()
    const cleanEmail = recipientEmail.trim()
    const cleanSubject = subject.trim()
    const cleanBody = messageBody.trim()
    if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(cleanEmail) || !cleanSubject || !cleanBody) {
      setFormError(t('action.wedge.validationError'))
      return
    }
    setFormError('')
    setQueuing(true)
    try {
      const res = await apiService.request('/v1/onboarding/wedge-outreach', {
        method: 'POST',
        body: JSON.stringify({
          recipient_email: cleanEmail,
          subject: cleanSubject,
          message_body: cleanBody,
          rationale: initialDraft.rationale || '',
        }),
      })
      if (!res.success) {
        setFormError(res.error || res.data?.error || t('action.error.mutation'))
        return
      }
      setQueuedNotice(t('action.wedge.queuedNotice'))
      try { sessionStorage.removeItem('cp_wedge_outreach_draft_v1') } catch (_) {}
      onQueued?.()
    } catch {
      setFormError(t('action.error.mutation'))
    } finally {
      setQueuing(false)
    }
  }

  return (
    <section
      className="mb-6 rounded-xl border border-primary/30 bg-primary/5 p-5"
      data-testid="wedge-outreach-draft-panel"
      aria-labelledby="wedge-outreach-draft-title"
    >
      <div className="flex items-start justify-between gap-3 mb-2">
        <div>
          <h2 id="wedge-outreach-draft-title" className="text-sm font-semibold text-foreground">
            {t('action.wedge.title')}
          </h2>
          <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
            {t('action.wedge.subtitle')}
          </p>
        </div>
        <button
          type="button"
          onClick={onDismiss}
          className="text-xs text-muted-foreground hover:text-foreground shrink-0"
        >
          {t('action.wedge.dismiss')}
        </button>
      </div>

      {queuedNotice ? (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-3 text-xs text-emerald-700" role="status">
          {queuedNotice}
        </div>
      ) : (
        <form onSubmit={handleQueue} className="space-y-3 mt-3">
          <div>
            <label htmlFor="wedge-recipient-email" className="block text-xs font-medium text-foreground mb-1">
              {t('action.wedge.recipientLabel')}
            </label>
            <input
              id="wedge-recipient-email"
              type="email"
              required
              value={recipientEmail}
              onChange={event => { setRecipientEmail(event.target.value); setFormError('') }}
              placeholder={t('action.wedge.recipientPlaceholder')}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-xs text-foreground placeholder:text-muted-foreground focus:border-primary focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="wedge-subject" className="block text-xs font-medium text-foreground mb-1">
              {t('action.wedge.subjectLabel')}
            </label>
            <input
              id="wedge-subject"
              type="text"
              required
              value={subject}
              onChange={event => { setSubject(event.target.value); setFormError('') }}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
            />
          </div>
          <div>
            <label htmlFor="wedge-message-body" className="block text-xs font-medium text-foreground mb-1">
              {t('action.wedge.bodyLabel')}
            </label>
            <textarea
              id="wedge-message-body"
              rows={5}
              required
              value={messageBody}
              onChange={event => { setMessageBody(event.target.value); setFormError('') }}
              className="w-full rounded-lg border border-border bg-background px-3 py-2 text-xs text-foreground focus:border-primary focus:outline-none"
            />
          </div>
          {formError && (
            <p className="text-xs text-red-700" role="alert">{formError}</p>
          )}
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={queuing}
              className="inline-flex items-center gap-1.5 rounded-lg border border-primary/30 bg-primary/15 px-3 py-2 text-xs font-semibold text-primary hover:bg-primary/25 disabled:opacity-50"
            >
              {queuing ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
              {queuing ? t('action.wedge.queuing') : t('action.wedge.queueButton')}
            </button>
          </div>
        </form>
      )}
    </section>
  )
}

export default function ActionCenterPage() {
  const { t } = useI18n()
  const location = useLocation()
  const [wedgeDraft, setWedgeDraft] = useState(() => {
    if (location?.state?.wedgeDraft) return location.state.wedgeDraft
    try {
      const raw = sessionStorage.getItem('cp_wedge_outreach_draft_v1')
      return raw ? JSON.parse(raw) : null
    } catch {
      return null
    }
  })
  const [pending, setPending]             = useState(() => {
    const cached = apiService.peekCache?.('/v1/actions/pending')
    return cached?.success ? (cached.data?.pending || []) : []
  })
  const [history, setHistory]             = useState([])
  const [historyMeta, setHistoryMeta]     = useState({ pages: 0, has_next: false, has_previous: false, total: 0 })
  const [historyPage, setHistoryPage]     = useState(1)
  const [historySearch, setHistorySearch] = useState('')
  const [debouncedHistorySearch, setDebouncedHistorySearch] = useState('')
  const [historyStatus, setHistoryStatus] = useState('')
  const [historySort, setHistorySort]     = useState('newest')
  const [recommendations, setRecs]        = useState([]) // Sprint E6
  const [loading, setLoading]             = useState(() => !apiService.peekCache?.('/v1/actions/pending')?.success)
  const [showHistory, setShowHistory]     = useState(false)
  const [loadFailures, setLoadFailures]   = useState([])
  const [mutationFailureAlert, setMutationFailureAlert] = useState('')
  const [updatedRoute, setUpdatedRoute]   = useState(null)  // routing update after outcome
  const [stateActions, setStateActions]   = useState([])    // T6: canonical state-derived actions
  const [syncing, setSyncing]             = useState(false) // Sprint 1: sync from venture state
  const [syncResult, setSyncResult]       = useState(null)  // Sprint 1: result of sync
  const historyLoadSequence = useRef(0)

  // Sprint E6: refresh venture state after outcome
  const { ventureState, refresh: refreshVentureState } = useVentureState()

  useEffect(() => {
    const timeoutId = window.setTimeout(() => {
      setDebouncedHistorySearch(historySearch)
    }, 300)
    return () => window.clearTimeout(timeoutId)
  }, [historySearch])

  const load = useCallback(async () => {
    const requestSequence = historyLoadSequence.current + 1
    historyLoadSequence.current = requestSequence
    setLoading(true)
    const [pendRes, histRes, recRes, stateRes] = await Promise.allSettled([
      apiService.request('/v1/actions/pending'),
      apiService.request(`/v1/actions/history?${new URLSearchParams({
        page: String(historyPage),
        per_page: '20',
        include_pending: 'false',
        sort: historySort,
        ...(debouncedHistorySearch ? { search: debouncedHistorySearch } : {}),
        ...(historyStatus ? { status: historyStatus } : {}),
      })}`),
      apiService.request('/v1/actions/recommended'), // Sprint E6
      apiService.request('/v1/venture/state/actions'), // T6: canonical state actions
    ])
    // A slower request from an earlier filter/page selection must not
    // overwrite the newer history response (or its canonical page metadata).
    if (requestSequence !== historyLoadSequence.current) return
    setLoading(false)
    const sourceResults = [
      { id: 'pending', labelKey: 'action.pending.heading', result: pendRes },
      { id: 'history', labelKey: 'action.history.heading', result: histRes },
      { id: 'recommended', labelKey: 'action.recommended.title', result: recRes },
      { id: 'state', labelKey: 'action.state.heading', result: stateRes },
    ]
    setLoadFailures(sourceResults
      .filter(source => source.result.status !== 'fulfilled' || !source.result.value?.success)
      .map(({ id, labelKey }) => ({ id, labelKey })))

    if (pendRes.status === 'fulfilled' && pendRes.value.success) {
      setPending(pendRes.value.data?.pending || [])
    }
    if (histRes.status === 'fulfilled' && histRes.value.success) {
      const historyData = histRes.value.data || {}
      setHistory(historyData.history || [])
      setHistoryMeta({
        pages: historyData.pages ?? 0,
        has_next: Boolean(historyData.has_next),
        has_previous: Boolean(historyData.has_previous),
        total: historyData.total ?? 0,
      })
      // The API clamps a page that became invalid after a refresh. Keep the
      // controls aligned with that canonical page instead of showing stale
      // page numbers or disabling the wrong navigation button.
      if (Number.isInteger(historyData.page) && historyData.page !== historyPage) {
        setHistoryPage(historyData.page)
      }
    }
    if (recRes.status === 'fulfilled' && recRes.value.success) {
      setRecs(recRes.value.data?.recommendations || [])
    }
    if (stateRes.status === 'fulfilled' && stateRes.value.success) {
      setStateActions(stateRes.value.data?.actions || [])
    }
  }, [historyPage, debouncedHistorySearch, historySort, historyStatus])

  useEffect(() => {
    const params = new URLSearchParams(location?.search || '')
    if (params.get('wedge') !== '1' || wedgeDraft) return
    let active = true
    apiService.request('/v1/onboarding/state').then(res => {
      if (active && res?.success && res.data?.recommended_outreach_draft) {
        setWedgeDraft(res.data.recommended_outreach_draft)
      }
    }).catch(() => {})
    return () => { active = false }
  }, [location?.search, wedgeDraft])

  useEffect(() => { load() }, [load])

  // After an outcome is recorded, re-fetch + refresh venture state
  const handleOutcomeRecorded = useCallback(async () => {
    setSyncResult(null) // A prior sync hold is not a fresh result after mutation.
    load()  // refresh lists
    refreshVentureState() // Sprint E6 — potential phase unlock
    const res = await apiService.request('/v1/progress/next-action')
    if (res.success && res.data?.next_action) {
      setUpdatedRoute(res.data.next_action)
    }
  }, [load, refreshVentureState])

  // Sprint 1: sync the canonical next required action from VentureState
  const handleSyncFromState = useCallback(async () => {
    setSyncing(true)
    setSyncResult(null)
    try {
      const res = await apiService.request('/v1/actions/sync-from-state', { method: 'POST' })
      const result = actionSyncResult(res)
      setSyncResult(result)
      if (result.ok) load() // refresh lists without pretending a hold was renewed
    } catch {
      setSyncResult({ ok: false, tone: 'error', messageKey: 'action.error.sync', error: t('action.error.sync') })
    } finally {
      setSyncing(false)
    }
  }, [load, t])

  // Keep the legacy guard even though the API excludes these states when
  // include_pending=false; old deployments may still return them.
  const activeHistory = history.filter(a =>
    a.approval_status !== 'PROPOSED' && a.approval_status !== 'REVIEWED'
  )
  const pendingCount  = pending.length
  const pendingLoadFailed = loadFailures.some(source => source.id === 'pending')
  const historyLoadFailed = loadFailures.some(source => source.id === 'history')
  const heldActionView = syncHeldActionView(syncResult, {
    pending, history: activeHistory, showHistory, loading,
    pendingUnavailable: pendingLoadFailed, historyUnavailable: historyLoadFailed,
  })
  const postJourneyProposal = stateActions.find(a =>
    a.journey_stage === 'POST_JOURNEY'
    || a.source === 'POST_JOURNEY_DECISION_ENGINE'
    || [
      'CREATE_90_DAY_OPERATING_PLAN',
      'APPROVE_OPERATING_MODE',
      'REVIEW_FUNDING_READINESS',
      'DEFINE_PIVOT_HYPOTHESIS',
      'REVIEW_CLOSURE_OR_PIVOT',
      'SCHEDULE_ACCOUNTABILITY_CHECKIN',
      'REGENERATE_PHASE7_REPORT',
    ].includes(a.type)
  )

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="w-full max-w-[1500px] mx-auto px-4 sm:px-6 xl:px-8 py-8">

        {/* Header */}
        <div className="mb-8">
          <div className="flex items-center gap-3 mb-2">
            <div className="rounded-xl bg-primary/10 border border-primary/20 p-2.5">
              <ClipboardList className="h-5 w-5 text-primary" />
            </div>
            <div>
              <p className="text-[11px] font-mono uppercase tracking-wider text-primary">ACTION QUEUE</p>
              <h1 className="text-xl font-bold text-foreground">{t('action.title')}</h1>
              <p className="text-sm text-muted-foreground">{t('action.subtitle')}</p>
            </div>
            <button
              onClick={load}
              disabled={loading}
              className="ml-auto p-2 rounded-lg hover:bg-muted text-muted-foreground hover:text-foreground transition-colors"
              title={t('common.refresh')}
              aria-label={t('common.refresh')}
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            {/* Sprint 1: canonical sync */}
            <button
              onClick={handleSyncFromState}
              disabled={syncing}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-emerald-700 bg-emerald-500/15 border border-emerald-500/30 hover:bg-emerald-500/25 transition-colors disabled:opacity-40"
              title={t('action.sync.title')}
            >
              {syncing ? <Loader2 className="h-3 w-3 animate-spin" /> : <Zap className="h-3 w-3" />}
              {t('action.sync.button')}
            </button>
          </div>

          {/* Info strip */}
          <div className="flex items-start gap-2 mt-3 px-4 py-3 rounded-xl bg-muted border border-border">
            <Info className="h-4 w-4 text-muted-foreground mt-0.5 shrink-0" />
            <p className="text-xs text-muted-foreground leading-relaxed">
              {t('action.safety.description')}
              <strong className="text-muted-foreground"> {t('action.safety.approval')}</strong>
            </p>
          </div>
        </div>

        {loadFailures.length > 0 && (
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/25 bg-amber-500/10 p-4 text-sm text-amber-800" role="alert">
            <span>
              {loadFailures.length === 4
                ? t('action.error.load')
                : t('action.error.partialLoad', {
                    sources: loadFailures.map(source => t(source.labelKey)).join(', '),
                  })}
            </span>
            <button type="button" onClick={load} disabled={loading} className="rounded-lg border border-amber-200/30 px-3 py-1.5 text-xs font-semibold hover:bg-amber-500/10 disabled:opacity-50">
              {t('common.tryAgain')}
            </button>
          </div>
        )}

        {mutationFailureAlert && (
          <div className="mb-6 flex items-start gap-3 rounded-xl border border-red-500/25 bg-red-500/10 p-4 text-sm text-red-700" role="alert">
            <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-red-700" aria-hidden="true" />
            <span className="min-w-0 flex-1 break-words">{mutationFailureAlert}</span>
            <button
              type="button"
              onClick={() => setMutationFailureAlert('')}
              className="rounded p-1 text-red-700 hover:bg-red-500/10 hover:text-red-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-red-300"
              aria-label={t('common.dismiss')}
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
            </button>
          </div>
        )}

        {/* Sprint 1: sync result banner */}
        {syncResult && (
          <div className={`mb-4 p-3 rounded-xl border text-xs flex items-center gap-2 ${
            syncResult.tone === 'warning'
              ? 'bg-amber-500/10 border-amber-500/20 text-amber-800'
              : syncResult.ok ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700'
                : 'bg-red-500/10 border-red-500/20 text-red-700'
          }`} role="status">
            {syncResult.tone === 'success' ? <CheckCircle2 className="h-3.5 w-3.5 shrink-0" /> : <AlertTriangle className="h-3.5 w-3.5 shrink-0" />}
            <div className="min-w-0">
              <p>{syncResult.error || t(syncResult.messageKey)}</p>
              {syncResult.refreshRequired && syncResult.messageKey !== 'action.sync.refreshRequired' && <p className="mt-1">{t('action.sync.refreshRequired')}</p>}
              {syncResult.hold === 'WORKSPACE_REVIEW_REQUIRED' ? (
                <Link to="/workspaces" className="mt-1 inline-flex font-medium underline">{t('action.review.openWorkspace')}</Link>
              ) : syncResult.hold ? (
                <button onClick={() => setShowHistory(true)} className="mt-1 font-medium underline">{t('action.review.openHistory')}</button>
              ) : null}
            </div>
            <button onClick={() => setSyncResult(null)} aria-label={t('action.review.dismiss')} className="ml-auto text-current opacity-60 hover:opacity-100">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* P4-2: Guidance panel — compact, same source as dashboard and mind map */}
        {heldActionView.showStandalone && heldActionView.action && (
          <section className="mb-4" aria-label={t('action.sync.heldAction')}>
            <h2 className="mb-2 text-sm font-semibold text-foreground">{t('action.sync.heldAction')}</h2>
            <ActionCard action={heldActionView.action} onRefresh={handleOutcomeRecorded} onMutationFailure={setMutationFailureAlert} />
          </section>
        )}
        <div className="mb-6">
          <VentureGuidancePanel compact />
        </div>

        {/* TASK-11: Mentor Search Panel */}
        <div className="mb-6">
          <MentorSearchPanel
            blockers={(ventureState?.blockers || []).slice(0, 3)}
            userType={ventureState?.user_type || 'STANDARD'}
            onRefresh={load}
          />
        </div>

        {/* Sprint E6: Recommended Action Hero */}
        <RecommendedActionHero recommendation={recommendations[0]} />

        {/* M1-5: Pre-populated First 15-Minute Validation Email Draft (still requires explicit content-hash approval) */}
        <First15MinuteWedgeDraftPanel
          initialDraft={wedgeDraft}
          onQueued={load}
          onDismiss={() => {
            setWedgeDraft(null)
            try { sessionStorage.removeItem('cp_wedge_outreach_draft_v1') } catch (_) {}
          }}
        />

        {/* Routing update — shown after outcome recorded */}
        {updatedRoute && (
          <div className="mb-6 rounded-xl border border-primary/25 bg-primary/5 p-4 flex items-start gap-3">
            <RefreshCw className="h-4 w-4 text-primary mt-0.5 shrink-0" />
            <div className="flex-1">
              <p className="text-xs font-bold text-primary mb-0.5">{t('action.routing.updated')}</p>
              <p className="text-xs text-muted-foreground leading-relaxed">
                {t('action.routing.basedOnOutcome')}{' '}
                {t('action.routing.nextStep')}: <span className="text-foreground font-medium">{updatedRoute.action}</span>
                {updatedRoute.reason && ` — ${updatedRoute.reason}`}
              </p>
            </div>
            <button onClick={() => setUpdatedRoute(null)} className="text-muted-foreground hover:text-muted-foreground">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* T6: Canonical State Actions — derived from venture state engine */}
        {stateActions.length > 0 && (
          <section className="mb-8">
            <div className="flex items-center gap-2 mb-3">
              <Zap className="h-4 w-4 text-emerald-700" />
              <h2 className="text-sm font-semibold text-foreground">{t('action.state.heading')}</h2>
              <span className="text-xs text-muted-foreground ml-auto">{t('action.state.autoDerived')}</span>
            </div>
            <div className="space-y-2">
              {stateActions.map(action => {
                const priorityStyle = {
                  CRITICAL: 'border-red-500/25 bg-red-500/5',
                  HIGH:     'border-amber-500/20 bg-amber-500/5',
                  MEDIUM:   'border-primary/15 bg-primary/5',
                  LOW:      'border-border bg-muted',
                }[action.priority] || 'border-border bg-muted'
                const priorityTextStyle = {
                  CRITICAL: 'text-red-700',
                  HIGH:     'text-amber-800',
                  MEDIUM:   'text-primary',
                  LOW:      'text-muted-foreground',
                }[action.priority] || 'text-muted-foreground'
                return (
                  <div key={action.id} className={`rounded-xl border p-4 flex items-start gap-3 ${priorityStyle}`}>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <span className={`text-xs font-bold uppercase tracking-wide ${priorityTextStyle}`}>
                          {t(`action.priority.${String(action.priority || 'LOW').toLowerCase()}`)}
                        </span>
                        <span className="text-xs text-muted-foreground">{action.type?.replace(/_/g, ' ')}</span>
                        {action.phase_order && (
                          <span className="text-xs text-muted-foreground ml-auto">{t('action.phase', { phase: action.phase_order })}</span>
                        )}
                      </div>
                      <p className="text-sm font-semibold text-foreground mb-0.5">{action.title}</p>
                      {action.description && (
                        <p className="text-xs text-muted-foreground leading-relaxed">{action.description}</p>
                      )}
                    </div>
                    {action.url && (
                      <Link
                        to={action.url}
                        className="shrink-0 px-3 py-1.5 rounded-lg bg-muted border border-border text-xs text-foreground hover:bg-muted transition-colors flex items-center gap-1"
                      >
                        {t('action.go')} <ArrowRight className="h-3 w-3" />
                      </Link>
                    )}
                  </div>
                )
              })}
            </div>
          </section>
        )}

        {/* Pending actions */}
        <section className="mb-8">
          <div className="flex items-center gap-2 mb-3">
            <Clock className="h-4 w-4 text-amber-800" />
            <h2 className="text-sm font-semibold text-foreground">{t('action.pending.heading')}</h2>
            {pendingCount > 0 && (
              <span className="ml-1 text-xs font-bold text-amber-800 bg-amber-500/10 border border-amber-500/20 px-1.5 py-0.5 rounded-full">
                {pendingCount}
              </span>
            )}
          </div>

        {loading && pendingCount === 0 ? (
            <div className="flex items-center gap-2 py-8 justify-center text-muted-foreground">
              <Loader2 className="h-5 w-5 animate-spin" />
              <span className="text-sm">{t('action.loading')}</span>
            </div>
          ) : pendingLoadFailed && pendingCount === 0 ? (
            <p className="rounded-xl border border-amber-500/20 bg-amber-500/[0.06] p-4 text-sm text-amber-800" role="status">
              {t('action.error.sourceUnavailable')}
            </p>
          ) : pendingCount === 0 && postJourneyProposal ? (
            <div className="rounded-xl border border-primary/25 bg-primary/5 p-5">
              <div className="flex items-start gap-3">
                <Zap className="h-5 w-5 text-primary mt-0.5 shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-semibold text-primary uppercase tracking-wider mb-1">
                    {t('action.proposal.heading')}
                  </p>
                  <p className="text-sm font-semibold text-foreground">
                    {postJourneyProposal.title || postJourneyProposal.message || t('action.proposal.defaultTitle')}
                  </p>
                  {(postJourneyProposal.why_now || postJourneyProposal.description) && (
                    <p className="text-xs text-muted-foreground mt-1 leading-relaxed">
                      {postJourneyProposal.why_now || postJourneyProposal.description}
                    </p>
                  )}
                  <div className="flex flex-wrap gap-2 mt-4">
                    <button
                      onClick={handleSyncFromState}
                      disabled={syncing}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-primary/20 border border-primary/30 text-xs text-primary hover:bg-primary/30 disabled:opacity-40"
                    >
                      {syncing ? <Loader2 className="h-3 w-3 animate-spin" /> : <CheckCircle2 className="h-3 w-3" />}
                      {t('action.proposal.createApproval')}
                    </button>
                    {postJourneyProposal.url && (
                      <Link to={postJourneyProposal.url} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-muted border border-border text-xs text-foreground hover:bg-muted">
                        {t('action.proposal.openContext')} <ArrowRight className="h-3 w-3" />
                      </Link>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ) : pendingCount === 0 ? (
            <div className="rounded-xl border border-border bg-muted p-8 text-center">
              <CheckCircle2 className="h-10 w-10 text-muted-foreground mx-auto mb-3" />
              <p className="text-sm font-medium text-muted-foreground mb-1">{t('action.empty.title')}</p>
              <p className="text-xs text-muted-foreground max-w-xs mx-auto">
                {t('action.empty.description')}
              </p>
              <Link to="/dashboard" className="inline-flex items-center gap-1 mt-4 text-xs text-primary hover:text-primary">
                {t('action.empty.openJourney')} <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              {pending.map(action => (
                <ActionCard
                  key={action.id}
                  action={action.id === heldActionView.action?.id ? heldActionView.action : action}
                  onRefresh={handleOutcomeRecorded}
                  onMutationFailure={setMutationFailureAlert}
                />
              ))}
            </div>
          )}
        </section>

        {/* History section */}
        <section>
          <button
            onClick={() => setShowHistory(v => !v)}
            className="w-full flex items-center gap-2 mb-3 group"
          >
            <Activity className="h-4 w-4 text-muted-foreground" />
            <h2 className="text-sm font-semibold text-muted-foreground group-hover:text-foreground transition-colors">
              {t('action.history.heading')}
            </h2>
            {historyMeta.total > 0 && (
              <span className="text-xs text-muted-foreground ml-1">{t('action.history.count', { count: historyMeta.total })}</span>
            )}
            <div className="ml-auto text-muted-foreground group-hover:text-muted-foreground">
              {showHistory ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </div>
          </button>

          {showHistory && (
            <div className="space-y-2">
              <div className="flex flex-wrap gap-2">
                <input
                  aria-label={t('action.history.searchLabel')}
                  value={historySearch}
                  onChange={e => { setHistorySearch(e.target.value); setHistoryPage(1) }}
                  placeholder={t('action.history.searchPlaceholder')}
                  className="rounded border border-border bg-muted px-2 py-1.5 text-xs text-foreground placeholder:text-muted-foreground focus:outline-none"
                />
                <select
                  aria-label={t('action.history.filterStatus')}
                  value={historyStatus}
                  onChange={e => { setHistoryStatus(e.target.value); setHistoryPage(1) }}
                  className="rounded border border-border bg-muted px-2 py-1.5 text-xs text-foreground focus:outline-none"
                >
                  <option value="">{t('action.history.allStatuses')}</option>
                  {Object.entries(HISTORY_STATUS_META).map(([status, meta]) => (
                    <option key={status} value={status}>{statusLabel(meta, status, t)}</option>
                  ))}
                </select>
                <select
                  aria-label={t('action.history.sort')}
                  value={historySort}
                  onChange={e => { setHistorySort(e.target.value); setHistoryPage(1) }}
                  className="rounded border border-border bg-muted px-2 py-1.5 text-xs text-foreground focus:outline-none"
                >
                  <option value="newest">{t('action.history.newest')}</option>
                  <option value="oldest">{t('action.history.oldest')}</option>
                  <option value="type">{t('action.history.type')}</option>
                </select>
              </div>
              {historyLoadFailed && activeHistory.length === 0 ? (
                <p className="rounded-lg border border-amber-500/20 bg-amber-500/[0.06] px-3 py-3 text-xs text-amber-800" role="status">{t('action.error.sourceUnavailable')}</p>
              ) : activeHistory.length === 0 ? (
                <p className="text-xs text-muted-foreground py-4 text-center">{t('action.history.empty')}</p>
              ) : (
                activeHistory.map(action => (
                  <ActionCard
                    key={action.id}
                    action={action.id === heldActionView.action?.id ? heldActionView.action : action}
                    onRefresh={handleOutcomeRecorded}
                    onMutationFailure={setMutationFailureAlert}
                  />
                ))
              )}
              {historyMeta.pages > 1 && (
                <div className="flex items-center justify-between pt-2 text-xs text-muted-foreground">
                  <button
                    onClick={() => setHistoryPage(current => Math.max(current - 1, 1))}
                    disabled={!historyMeta.has_previous}
                    className="rounded border border-border px-2.5 py-1.5 hover:text-foreground disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    {t('common.previous')}
                  </button>
                  <span>{t('common.pageOf', { page: historyPage, totalPages: historyMeta.pages })}</span>
                  <button
                    onClick={() => setHistoryPage(current => current + 1)}
                    disabled={!historyMeta.has_next}
                    className="rounded border border-border px-2.5 py-1.5 hover:text-foreground disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    {t('common.next')}
                  </button>
                </div>
              )}
            </div>
          )}
        </section>

      </div>
    </div>
  )
}
