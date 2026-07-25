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
 *   POST /api/v1/actions/<id>/reject
 *   POST /api/v1/actions/<id>/outcome
 *   GET  /api/v1/actions/mentors?q=  → mentor search + auto-creates SEARCH_MENTORS action
 */
import React, { useState, useEffect, useCallback, useRef } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../services/api'
import { useVentureState } from '../contexts/VentureStateContext' // Sprint E6
import VentureGuidancePanel from '../components/VentureGuidancePanel'
import MentorSearchPanel from '../components/MentorSearchPanel.jsx' // TASK-11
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
    text: 'text-amber-300',
    icon: Send,
    heading: 'Manual action required',
  },
  DRAFT_ARTIFACT_READY: {
    border: 'border-sky-500/30',
    bg: 'bg-sky-500/8',
    text: 'text-sky-300',
    icon: FileText,
    heading: 'Draft artifact ready',
  },
  PLAN_ACTIVATION_REQUIRED: {
    border: 'border-indigo-500/30',
    bg: 'bg-indigo-500/8',
    text: 'text-indigo-300',
    icon: PlayCircle,
    heading: 'Operating plan activated',
  },
  OUTCOME_RECORDING_REQUIRED: {
    border: 'border-emerald-500/30',
    bg: 'bg-emerald-500/8',
    text: 'text-emerald-300',
    icon: CheckCheck,
    heading: 'Record what happened',
  },
  APPROVED_READY_TO_EXECUTE: {
    border: 'border-violet-500/30',
    bg: 'bg-violet-500/8',
    text: 'text-violet-300',
    icon: Zap,
    heading: 'Ready to execute',
  },
}

function PostApprovalBanner({ state, onDismiss, onRecordOutcome }) {
  if (!state?.status) return null
  const m = POST_APPROVAL_META[state.status] || POST_APPROVAL_META.APPROVED_READY_TO_EXECUTE
  const IconComp = m.icon
  return (
    <div className={`mt-3 rounded-lg border ${m.border} ${m.bg} p-3`} data-testid="post-approval-banner">
      <div className="flex items-start justify-between gap-2">
        <div className="flex items-start gap-2">
          <IconComp className={`h-4 w-4 mt-0.5 shrink-0 ${m.text}`} />
          <div>
            <p className={`text-xs font-semibold ${m.text}`}>{m.heading}</p>
            {state.label && <p className="text-xs text-slate-300 mt-0.5">{state.label}</p>}
            {state.description && (
              <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">{state.description}</p>
            )}
            {state.next_step && (
              <p className="text-[11px] text-slate-300 mt-1">
                <span className="text-slate-500">Next: </span>{state.next_step}
              </p>
            )}
            <div className="flex items-center gap-2 mt-2">
              {state.outcome_url && (
                <Link
                  to={state.outcome_url}
                  className={`flex items-center gap-1 text-[11px] font-medium ${m.text} hover:underline`}
                >
                  <ArrowRight className="h-3 w-3" />
                  {state.outcome_url === '/post-journey' ? 'Open Operating Plan' : 'View deliverable'}
                </Link>
              )}
              {state.status === 'OUTCOME_RECORDING_REQUIRED' && onRecordOutcome && (
                <button
                  onClick={onRecordOutcome}
                  className={`flex items-center gap-1 text-[11px] font-medium ${m.text} hover:underline`}
                >
                  <CheckCheck className="h-3 w-3" />
                  Record outcome
                </button>
              )}
            </div>
          </div>
        </div>
        <button onClick={onDismiss} className="shrink-0 text-slate-600 hover:text-slate-400 transition-colors">
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  )
}

// ─── Action type labels + icons ──────────────────────────────────────────────
const ACTION_META = {
  SEND_MESSAGE:                { label: 'Send Message',            icon: Send,          color: 'blue' },
  SUBMIT_APPLICATION:          { label: 'Submit Application',      icon: FileText,      color: 'purple' },
  CHANGE_PROFILE:              { label: 'Update Profile',          icon: Users,         color: 'slate' },
  SEND_OUTREACH:               { label: 'Send Outreach',           icon: Send,          color: 'indigo' },
  POST_CONTENT:                { label: 'Post Content',            icon: FileText,      color: 'pink' },
  HIGH_IMPACT_ACTION:          { label: 'High-Impact Action',      icon: Zap,           color: 'orange' },
  DRAFT_DOCUMENT:              { label: 'Draft Document',          icon: FileText,      color: 'slate' },
  SEARCH_MENTORS:              { label: 'Find Mentors',            icon: Search,        color: 'cyan' },
  DRAFT_OUTREACH:              { label: 'Draft Outreach Email',    icon: MessageSquare, color: 'blue' },
  DRAFT_FOLLOWUP:              { label: 'Draft Follow-up',         icon: MessageSquare, color: 'slate' },
  IMPROVE_PROFILE_SUGGESTION:  { label: 'Profile Improvement',     icon: Star,          color: 'yellow' },
  CREATE_90_DAY_OPERATING_PLAN:{ label: '90-Day Operating Plan',   icon: ClipboardList, color: 'indigo' },
  APPROVE_OPERATING_MODE:      { label: 'Approve Operating Mode',  icon: CheckCheck,    color: 'emerald' },
  DOCUMENT_OPERATING_PROCEDURES:{ label: 'Operating Procedures',   icon: FileText,      color: 'slate' },
  REVIEW_FUNDING_READINESS:    { label: 'Funding Readiness',       icon: Star,          color: 'purple' },
  DEFINE_PIVOT_HYPOTHESIS:     { label: 'Pivot Hypothesis',        icon: Zap,           color: 'orange' },
  REVIEW_CLOSURE_OR_PIVOT:     { label: 'Closure / Pivot Review',  icon: AlertTriangle, color: 'orange' },
  SCHEDULE_ACCOUNTABILITY_CHECKIN: { label: 'Accountability Check-in', icon: Clock,     color: 'cyan' },
  REGENERATE_PHASE7_REPORT:    { label: 'Regenerate Phase 7',      icon: RefreshCw,     color: 'slate' },
  // P2-5: Sandbox executor type — internal test delivery only
  SANDBOX_OUTREACH:            { label: 'Sandbox Outreach [TEST]',  icon: Zap,           color: 'cyan'  },
}

const STATUS_META = {
  PROPOSED:              { label: 'Awaiting Approval',    cls: 'bg-amber-500/10   border-amber-500/20   text-amber-400'   },
  APPROVED:              { label: 'Ready to Execute',     cls: 'bg-indigo-500/10  border-indigo-500/20  text-indigo-400'  },
  EXECUTING:             { label: 'Executing…',          cls: 'bg-violet-500/10  border-violet-500/20  text-violet-300'  },
  MANUAL_SEND_REQUIRED:  { label: 'Manual Send Required', cls: 'bg-amber-500/10   border-amber-500/30   text-amber-300'   },
  CONNECTION_REQUIRED:   { label: 'Connection Required',  cls: 'bg-orange-500/10  border-orange-500/20  text-orange-400'  },
  DRAFT_ONLY:            { label: 'Draft Ready',          cls: 'bg-sky-500/10     border-sky-500/20     text-sky-400'     },
  EXECUTED:              { label: 'Awaiting Outcome',     cls: 'bg-emerald-500/10 border-emerald-500/20 text-emerald-400' },
  STALE:                 { label: 'Stale — Refresh VS',   cls: 'bg-orange-500/10  border-orange-500/20  text-orange-400'  },
  OUTCOME_RECORDED:      { label: 'Done ✓',               cls: 'bg-green-500/10   border-green-500/20   text-green-400'   },
  REJECTED:              { label: 'Rejected',             cls: 'bg-red-500/10     border-red-500/20     text-red-400'     },
  FAILED:                { label: 'Failed',               cls: 'bg-red-500/10     border-red-500/20     text-red-400'     },
  CANCELLED:             { label: 'Cancelled',            cls: 'bg-slate-500/10   border-slate-500/20   text-slate-500'   },
}

// History requests exclude pending proposals, so do not offer a filter that
// can never match the endpoint's include_pending=false contract.
const HISTORY_STATUS_META = Object.fromEntries(
  Object.entries(STATUS_META).filter(([status]) => status !== 'PROPOSED'),
)

// P0-4: Legacy statuses — not created in new code paths, only rendered for existing DB rows
const LEGACY_STATUS_META = {
  REVIEWED: { label: 'Reviewed (legacy)', cls: 'bg-sky-500/10     border-sky-500/20     text-sky-400'   },
  QUEUED:   { label: 'Queued (legacy)',   cls: 'bg-purple-500/10  border-purple-500/20  text-purple-400' },
  EXPIRED:  { label: 'Expired (legacy)',  cls: 'bg-slate-500/10   border-slate-500/20   text-slate-500'  },
}

const ICON_COLORS = {
  blue:   'text-blue-400   bg-blue-500/10',
  indigo: 'text-indigo-400 bg-indigo-500/10',
  purple: 'text-purple-400 bg-purple-500/10',
  cyan:   'text-cyan-400   bg-cyan-500/10',
  pink:   'text-pink-400   bg-pink-500/10',
  orange: 'text-orange-400 bg-orange-500/10',
  yellow: 'text-yellow-400 bg-yellow-500/10',
  slate:  'text-slate-400  bg-slate-500/10',
}

function fmtDate(iso) {
  if (!iso) return ''
  const d = new Date(iso)
  return d.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
}

function timeAgo(iso) {
  if (!iso) return ''
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 2)  return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24)  return `${hrs}h ago`
  return `${Math.floor(hrs / 24)}d ago`
}

// ─── Status badge ─────────────────────────────────────────────────────────────
function StatusBadge({ status }) {
  const m = STATUS_META[status] || LEGACY_STATUS_META[status] || { label: status, cls: 'bg-white/5 border-white/10 text-slate-400' }
  return (
    <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full border ${m.cls}`}>
      {m.label}
    </span>
  )
}

// ─── Reject modal ─────────────────────────────────────────────────────────────
function RejectModal({ actionId, onDone, onCancel }) {
  const [reason, setReason] = useState('')
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')

  async function submit() {
    if (!reason.trim()) { setErr('Please provide a reason.'); return }
    setLoading(true)
    const res = await apiService.request(`/v1/actions/${actionId}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    })
    setLoading(false)
    if (res.success) onDone()
    else setErr(res.data?.error || 'Reject failed.')
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
      <div className="bg-[#13131a] border border-white/10 rounded-2xl p-6 w-full max-w-sm shadow-2xl">
        <h3 className="text-sm font-semibold text-white mb-3">Reason for rejecting</h3>
        <textarea
          className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 resize-none focus:outline-none focus:border-indigo-500/50"
          rows={3}
          placeholder="Not relevant right now..."
          value={reason}
          onChange={e => { setReason(e.target.value); setErr('') }}
        />
        {err && <p className="text-xs text-red-400 mt-1">{err}</p>}
        <div className="flex gap-2 mt-4">
          <button onClick={onCancel} className="flex-1 py-2 rounded-xl border border-white/10 text-sm text-slate-400 hover:bg-white/5">
            Cancel
          </button>
          <button onClick={submit} disabled={loading} className="flex-1 py-2 rounded-xl bg-red-500/20 border border-red-500/30 text-sm text-red-300 hover:bg-red-500/30 disabled:opacity-40">
            {loading ? <Loader2 className="h-4 w-4 animate-spin mx-auto" /> : 'Reject'}
          </button>
        </div>
      </div>
    </div>
  )
}

// ─── Outcome modal (Sprint 1: canonical types + evidence capture) ──────────────────
const CANONICAL_OUTCOME_TYPES = [
  { value: 'SENT',                   label: 'Sent — awaiting reply',         positive: false },
  { value: 'REPLIED_POSITIVE',       label: 'Got a positive reply',          positive: true  },
  { value: 'REPLIED_NEGATIVE',       label: 'Got a negative reply',          positive: false },
  { value: 'NO_RESPONSE',            label: 'No response',                   positive: false },
  { value: 'MEETING_BOOKED',         label: 'Meeting booked ✓',              positive: true  },
  { value: 'INSIGHT_COLLECTED',      label: 'Key insight collected',         positive: true  },
  { value: 'VALIDATED_ASSUMPTION',   label: 'Assumption validated',          positive: true  },
  { value: 'VALIDATION_SIGNAL_POSITIVE', label: 'Validation signal positive', positive: true },
  { value: 'CUSTOMER_INTEREST',      label: 'Customer interest confirmed',   positive: true  },
  { value: 'INVALIDATED_ASSUMPTION', label: 'Assumption invalidated',        positive: false },
  { value: 'BLOCKED',                label: 'Blocked — needs follow-up',     positive: false },
]

function OutcomeModal({ actionId, onDone, onCancel }) {
  const [notes, setNotes] = useState('')
  const [outcomeType, setOutcomeType] = useState('SENT')
  const [evidenceType, setEvidenceType] = useState('')
  const [outcomeSummary, setOutcomeSummary] = useState('')
  const [loading, setLoading] = useState(false)
  const [err, setErr] = useState('')
  const [evidenceCreated, setEvidenceCreated] = useState(null)

  const EVIDENCE_TYPES = [
    { value: '', label: 'No evidence to capture' },
    { value: 'customer_interview', label: 'Customer interview' },
    { value: 'market_signal', label: 'Market signal' },
    { value: 'survey', label: 'Survey result' },
    { value: 'revenue_signal', label: 'Revenue / payment signal' },
    { value: 'pilot_result', label: 'Pilot result' },
    { value: 'letter_of_intent', label: 'Letter of Intent (LOI)' },
    { value: 'mentor_feedback', label: 'Mentor feedback' },
    { value: 'prototype_test', label: 'Prototype test result' },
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
      setErr(res.data?.error || 'Could not record outcome.')
    }
  }

  if (evidenceCreated) {
    return (
      <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
        <div className="bg-[#13131a] border border-emerald-500/30 rounded-2xl p-6 w-full max-w-sm shadow-2xl text-center">
          <CheckCheck className="h-8 w-8 text-emerald-400 mx-auto mb-3" />
          <h3 className="text-sm font-semibold text-white mb-1">Outcome & Evidence Saved</h3>
          <p className="text-xs text-emerald-400/80 mb-1">Evidence added to your ledger as <strong>DIRECT</strong>.</p>
          <p className="text-xs text-slate-500 mb-4">Venture state has been refreshed — check if a new phase is unlocked.</p>
          <button onClick={onDone} className="w-full py-2 rounded-xl bg-emerald-500/20 border border-emerald-500/30 text-sm text-emerald-300">
            Done
          </button>
        </div>
      </div>
    )
  }

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm">
      <div className="bg-[#13131a] border border-white/10 rounded-2xl p-6 w-full max-w-sm shadow-2xl">
        <h3 className="text-sm font-semibold text-white mb-1">Record Outcome</h3>
        <p className="text-xs text-slate-500 mb-4">How did this action go? The platform uses this to learn.</p>
        {/* Canonical outcome type selector (Sprint 1) */}
        <div className="mb-3 grid grid-cols-2 gap-1.5">
          {CANONICAL_OUTCOME_TYPES.map(o => (
            <button key={o.value} onClick={() => setOutcomeType(o.value)}
              className={`py-1.5 px-2 rounded-lg text-[11px] font-medium border text-left transition-colors ${
                outcomeType === o.value
                  ? o.positive
                    ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                    : 'bg-slate-500/20 border-slate-500/40 text-slate-300'
                  : 'bg-white/5 border-white/10 text-slate-500 hover:bg-white/8'
              }`}
            >{o.label}</button>
          ))}
        </div>
        {/* Evidence capture (Sprint E6 / Sprint 1) */}
        {isPositive && (
          <div className="mb-3">
            <label className="text-[11px] text-slate-400 mb-1 block">Capture as evidence (optional)</label>
            <select
              value={evidenceType}
              onChange={e => setEvidenceType(e.target.value)}
              className="w-full bg-white/5 border border-white/10 rounded-xl text-xs text-slate-300 px-3 py-2 focus:outline-none focus:border-indigo-500/40"
            >
              {EVIDENCE_TYPES.map(et => <option key={et.value} value={et.value}>{et.label}</option>)}
            </select>
            {evidenceType && (
              <textarea
                className="w-full mt-2 bg-white/5 border border-white/10 rounded-xl text-xs text-slate-300 px-3 py-2 resize-none focus:outline-none focus:border-indigo-500/40"
                rows={2}
                placeholder="Brief description of what you learned..."
                value={outcomeSummary}
                onChange={e => setOutcomeSummary(e.target.value)}
              />
            )}
          </div>
        )}
        <textarea
          className="w-full bg-white/5 border border-white/10 rounded-xl text-sm text-slate-300 px-3 py-2 resize-none focus:outline-none focus:border-indigo-500/50"
          rows={2}
          placeholder="Optional notes..."
          value={notes}
          onChange={e => setNotes(e.target.value)}
        />
        {err && <p className="text-xs text-red-400 mt-1">{err}</p>}
        <div className="flex gap-2 mt-4">
          <button onClick={onCancel} className="flex-1 py-2 rounded-xl border border-white/10 text-sm text-slate-400 hover:bg-white/5">Cancel</button>
          <button onClick={submit} disabled={loading} className="flex-1 py-2 rounded-xl bg-indigo-600/30 border border-indigo-500/40 text-sm text-indigo-300 hover:bg-indigo-600/40 disabled:opacity-40">
            {loading ? <Loader2 className="h-4 w-4 animate-spin mx-auto" /> : 'Save Outcome'}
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
      <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500 mb-1">{title}</div>
      <ul className="space-y-1">
        {safeItems.map((item, idx) => (
          <li key={`${title}-${idx}`} className="flex gap-2 text-[11px] leading-relaxed text-slate-300">
            <span className="mt-1 h-1 w-1 rounded-full bg-cyan-400/70 shrink-0" />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

function OperatingPlanBlock({ label, items }) {
  const safeItems = (items || []).filter(item => textFrom(item?.title || item))
  if (!safeItems.length) return null
  return (
    <div className="rounded-lg border border-white/10 bg-black/20 p-2">
      <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-indigo-300 mb-1">{label}</div>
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
            <div key={`${label}-${idx}`} className="text-[11px] leading-relaxed">
              <div className="text-white">{title}</div>
              {why && <div className="text-slate-500">{why}</div>}
              {objective && <div className="mt-1 text-cyan-300/80">Objective: {objective}</div>}
              {output && <div className="text-indigo-300/80">Output: {output}</div>}
              {steps.length > 0 && (
                <ol className="mt-1 space-y-0.5 text-slate-400 list-decimal list-inside">
                  {steps.slice(0, 3).map((step, stepIdx) => (
                    <li key={`${label}-${idx}-step-${stepIdx}`}>{textFrom(step)}</li>
                  ))}
                </ol>
              )}
              {metric && <div className="text-emerald-400/80">Success: {metric}</div>}
              {decisionGate && <div className="text-amber-300/80">Decision gate: {decisionGate}</div>}
              {evidence.length > 0 && (
                <div className="text-emerald-300/70">Evidence to collect: {evidence.slice(0, 2).map(textFrom).join('; ')}</div>
              )}
              {dont.length > 0 && (
                <div className="text-rose-300/70">Do not do yet: {dont.slice(0, 2).map(textFrom).join('; ')}</div>
              )}
            </div>
          )
        })}
      </div>
    </div>
  )
}

function ExecutionArtifactPanel({ artifact }) {
  if (!artifact) return null

  const artifactLabel = artifact.artifact_type === 'OPERATING_ACTION_HANDOFF'
    ? 'Operating handoff'
    : artifact.artifact_type === 'MANUAL_CONFIRMATION'
    ? 'Manual confirmation'
    : artifact.artifact_type === 'MANUAL_EXECUTION_REQUIRED'
    ? 'Manual execution required'
    : textFrom(artifact.artifact_type || 'Execution artifact')

  const plan = artifact.operating_plan || {}
  const hasPlan = ['days_0_30', 'days_31_60', 'days_61_90'].some(k => (plan[k] || []).length > 0)
  const title = textFrom(artifact.title)
  const message = textFrom(artifact.message)
  const whyNow = textFrom(artifact.why_now)
  const expectedEffect = textFrom(artifact.expected_effect)
  const draft = artifact.draft

  return (
    <div className="space-y-3 text-slate-300">
      <div className="flex items-center gap-2 flex-wrap">
        <span className="text-[10px] font-bold uppercase tracking-[0.16em] text-amber-300">
          {artifactLabel}
        </span>
        {artifact.mode_label && (
          <span className="text-[10px] text-indigo-300 bg-indigo-500/10 border border-indigo-500/20 rounded-full px-2 py-0.5">
            {artifact.mode_label}
          </span>
        )}
        {artifact.phase7_decision && (
          <span className="text-[10px] text-slate-400 bg-white/5 border border-white/10 rounded-full px-2 py-0.5">
            {String(artifact.phase7_decision).replace(/_/g, ' ')}
          </span>
        )}
      </div>

      {(title || message) && (
        <div>
          {title && <div className="text-sm font-semibold text-white mb-1">{title}</div>}
          {message && <p className="text-xs leading-relaxed text-slate-400">{message}</p>}
        </div>
      )}

      {(whyNow || expectedEffect) && (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {whyNow && (
            <div className="rounded-lg border border-amber-500/15 bg-amber-500/5 p-2">
              <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-amber-300 mb-1">Why now</div>
              <p className="text-[11px] leading-relaxed text-amber-100/80">{whyNow}</p>
            </div>
          )}
          {expectedEffect && (
            <div className="rounded-lg border border-emerald-500/15 bg-emerald-500/5 p-2">
              <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-emerald-300 mb-1">Expected effect</div>
              <p className="text-[11px] leading-relaxed text-emerald-100/80">{expectedEffect}</p>
            </div>
          )}
        </div>
      )}

      {hasPlan && (
        <div>
          <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500 mb-1.5">90-day operating plan</div>
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-2">
            <OperatingPlanBlock label="0-30 days" items={plan.days_0_30} />
            <OperatingPlanBlock label="31-60 days" items={plan.days_31_60} />
            <OperatingPlanBlock label="61-90 days" items={plan.days_61_90} />
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        <ArtifactList title="Evidence basis" items={artifact.evidence_basis} />
        <ArtifactList title="Risk basis" items={artifact.risk_basis} />
      </div>
      <ArtifactList title="Instructions" items={artifact.instructions} />

      {draft && (
        <div className="rounded-lg border border-white/10 bg-black/30 p-2">
          <div className="text-[10px] font-bold uppercase tracking-[0.16em] text-slate-500 mb-1">Generated draft</div>
          <pre className="whitespace-pre-wrap text-[11px] leading-relaxed text-slate-300 font-sans">
            {typeof draft === 'string' ? draft : JSON.stringify(draft, null, 2)}
          </pre>
        </div>
      )}

      {!title && !message && !hasPlan && (
        <p className="text-xs text-slate-400">
          {artifact.content_preview || artifact.summary || artifact.outcome || 'No execution result recorded yet'}
        </p>
      )}
    </div>
  )
}

// ─── Single action card ───────────────────────────────────────────────────────
function ActionCard({ action, onRefresh }) {
  const meta = ACTION_META[action.action_type] || { label: action.action_type, icon: Activity, color: 'slate' }
  const IconComp = meta.icon
  const iconCls  = ICON_COLORS[meta.color] || ICON_COLORS.slate

  const [approving, setApproving]         = useState(false)
  const [showReject, setShowReject]       = useState(false)
  const [showOutcome, setShowOutcome]     = useState(false)
  const [expanded, setExpanded]           = useState(false)
  const [draftCopied, setDraftCopied]     = useState(false)
  // S3-1: post-approval state
  const [postApprovalState, setPostApprovalState] = useState(null)

  const isPending  = action.approval_status === 'PROPOSED'
  const isApproved = action.approval_status === 'APPROVED'
  const isExecuting = action.approval_status === 'EXECUTING'
  // P0-2: MANUAL_SEND_REQUIRED means system handed off to user for manual completion.
  const isManualSendRequired = action.approval_status === 'MANUAL_SEND_REQUIRED'
  const isExecuted = action.approval_status === 'EXECUTED'
  const isStale    = action.is_stale || action.approval_status === 'STALE'
  const isTerminal = ['OUTCOME_RECORDED', 'REJECTED', 'FAILED', 'CANCELLED', 'STALE', 'EXPIRED'].includes(action.approval_status)

  const [executing, setExecuting] = useState(false)

  async function handleApprove() {
    setApproving(true)
    const approveRes = await apiService.request(`/v1/actions/${action.id}/approve`, { method: 'POST' })
    if (approveRes.success) {
      // S3-1: capture and display post-approval state
      const pas = approveRes.data?.post_approval_state
      if (pas?.status) setPostApprovalState(pas)
      if (action.action_data?.journey_stage === 'POST_JOURNEY') {
        await apiService.request(`/v1/actions/${action.id}/execute`, { method: 'POST' })
      }
    }
    setApproving(false)
    onRefresh()
  }

  async function handleExecute() {
    setExecuting(true)
    await apiService.request(`/v1/actions/${action.id}/execute`, { method: 'POST' })
    setExecuting(false)
    onRefresh()
  }

  async function handleConfirmManual() {
    setExecuting(true)
    await apiService.request(`/v1/actions/${action.id}/confirm-manual-execution`, {
      method: 'POST',
      body: JSON.stringify({
        confirmation: true,
        result_summary: action.title ? `Completed: ${action.title}` : 'Manually completed by user.',
        notes: 'Confirmed from Action Center.',
      }),
    })
    setExecuting(false)
    onRefresh()
  }

  const confirmManualLabel = /OUTREACH|SEND|MESSAGE/i.test(action.action_type || '')
    ? 'Confirm Sent'
    : 'Confirm Completed'
  const outreachDraft = action.action_type === 'DRAFT_OUTREACH' ? action.action_data : null
  const outreachDraftText = outreachDraft?.subject && outreachDraft?.body
    ? `Subject: ${outreachDraft.subject}\n\n${outreachDraft.body}`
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

  return (
    <>
      <div className={`rounded-xl border p-4 transition-all ${
        isPending
          ? 'border-indigo-500/20 bg-indigo-500/5 hover:border-indigo-500/30'
          : isTerminal && !isExecuted
          ? 'border-white/5 bg-white/[0.02] opacity-60'
          : 'border-white/8 bg-white/[0.03]'
      }`}>
        <div className="flex items-start gap-3">
          {/* Icon */}
          <div className={`mt-0.5 rounded-lg p-2 shrink-0 ${iconCls}`}>
            <IconComp className="h-4 w-4" />
          </div>

          {/* Body */}
          <div className="flex-1 min-w-0">
            <div className="flex items-center gap-2 flex-wrap mb-1">
              <span className="text-sm font-semibold text-white">
                {action.title || meta.label}
              </span>
              <StatusBadge status={action.approval_status} />
              {isStale && action.approval_status !== 'STALE' && (
                <span className="text-[10px] font-bold text-orange-400 bg-orange-500/10 border border-orange-500/20 px-1.5 py-0.5 rounded-full">
                  Stale
                </span>
              )}
              {action.phase_id && (
                <span className="text-[10px] text-slate-500 bg-white/5 border border-white/8 px-1.5 py-0.5 rounded-full capitalize">
                  {action.phase_id.replace(/_/g, ' ')}
                </span>
              )}
              {action.requires_approval && isPending && (
                <span className="text-[10px] font-bold text-orange-400 bg-orange-500/10 border border-orange-500/20 px-1.5 py-0.5 rounded-full">
                  Requires Approval
                </span>
              )}
              {action.external_platform && (
                <span className="text-[10px] text-slate-500 bg-white/5 border border-white/8 px-1.5 py-0.5 rounded-full">
                  {action.external_platform}
                </span>
              )}
            </div>

            {action.rationale && (
              <p className="text-xs text-slate-400 leading-relaxed mb-2">{action.rationale}</p>
            )}

            {outreachDraftText && (
              <div className="mb-2 rounded-lg border border-sky-500/20 bg-sky-500/5 p-3">
                <div className="mb-2 flex items-center justify-between gap-2">
                  <span className="text-[10px] font-bold uppercase tracking-[0.16em] text-sky-300">Saved outreach draft</span>
                  <button
                    onClick={copyOutreachDraft}
                    className="text-[11px] text-sky-300 hover:underline"
                  >
                    {draftCopied ? 'Copied' : 'Copy draft'}
                  </button>
                </div>
                <p className="text-xs text-slate-300"><span className="text-slate-500">Subject: </span>{outreachDraft.subject}</p>
                <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-slate-400">{outreachDraft.body}</pre>
                <p className="mt-2 text-[11px] text-slate-500">Draft only — review and send it yourself when ready.</p>
              </div>
            )}

            {/* Action data preview */}
            {action.action_data && Object.keys(action.action_data).length > 0 && (
              <button onClick={() => setExpanded(v => !v)} className="flex items-center gap-1 text-[11px] text-slate-600 hover:text-slate-400 mb-2">
                {expanded ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                {expanded ? 'Hide details' : 'Show details'}
              </button>
            )}
            {expanded && action.action_data && (
              <div className="bg-black/30 rounded-lg p-3 mb-2 text-xs text-slate-400 font-mono leading-relaxed max-h-32 overflow-y-auto">
                {JSON.stringify(action.action_data, null, 2)}
              </div>
            )}

            {/* Result data if executed or manual-send-required */}
            {action.result_data && (
              <div className={`border rounded-lg p-2 mb-2 text-xs ${
                action.result_data.execution_mode === 'MANUAL_SEND_REQUIRED' || action.result_data.execution_mode === 'MANUAL'
                  ? 'bg-amber-500/5 border-amber-500/15 text-amber-400'
                  : action.result_data.execution_mode === 'LIVE_EXTERNAL_SEND'
                  ? 'bg-cyan-500/5 border-cyan-500/15 text-cyan-300'
                  : 'bg-emerald-500/5 border-emerald-500/15 text-emerald-400'
              }`}>
                {(action.result_data.execution_mode === 'MANUAL_SEND_REQUIRED' || action.result_data.execution_mode === 'MANUAL') && (
                  <span className="font-semibold mr-1">[Manual]</span>
                )}
                {/* P2-5: Sandbox live execution receipt — clearly labeled as test, not real send */}
                {action.result_data.execution_mode === 'LIVE_EXTERNAL_SEND' && (
                  <div>
                    <span className="font-semibold text-cyan-400 mr-1">[Sandbox Test Delivery]</span>
                    <span className="text-cyan-500/70">Not a real external send.</span>
                    {action.result_data.result_summary && (
                      <div className="mt-1">{action.result_data.result_summary}</div>
                    )}
                    {action.result_data.external_receipt_id && (
                      <div className="mt-1 font-mono text-[10px] text-cyan-600">
                        Receipt: {action.result_data.external_receipt_id}
                      </div>
                    )}
                    {action.result_data.execution_finished_at && (
                      <div className="text-[10px] text-cyan-700 mt-0.5">
                        Delivered: {fmtDate(action.result_data.execution_finished_at)}
                      </div>
                    )}
                  </div>
                )}
                {action.result_data.execution_mode !== 'LIVE_EXTERNAL_SEND' && (
                  <ExecutionArtifactPanel artifact={action.result_data} />
                )}
              </div>
            )}

            <div className="flex items-center justify-between mt-2">
              <span className="text-[11px] text-slate-600">{timeAgo(action.proposed_at)}</span>

              {/* Action buttons */}
              <div className="flex items-center gap-2">
                {isPending && (
                  <>
                    <button
                      onClick={() => setShowReject(true)}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-red-400 border border-red-500/20 hover:bg-red-500/10 transition-colors"
                    >
                      <XCircle className="h-3 w-3" />
                      Reject
                    </button>
                    <button
                      onClick={handleApprove}
                      disabled={approving}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-emerald-300 bg-emerald-500/15 border border-emerald-500/30 hover:bg-emerald-500/25 transition-colors disabled:opacity-40"
                    >
                      {approving
                        ? <Loader2 className="h-3 w-3 animate-spin" />
                        : <CheckCircle2 className="h-3 w-3" />}
                      {action.action_data?.journey_stage === 'POST_JOURNEY' ? 'Approve & Generate Plan' : 'Approve'}
                    </button>
                  </>
                )}
                {isApproved && (
                  <>
                    <button
                      onClick={handleExecute}
                      disabled={executing}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-violet-300 bg-violet-500/15 border border-violet-500/30 hover:bg-violet-500/25 transition-colors disabled:opacity-40"
                    >
                      {executing
                        ? <Loader2 className="h-3 w-3 animate-spin" />
                        : <Zap className="h-3 w-3" />}
                      Execute
                    </button>
                  </>
                )}
                {isManualSendRequired && (
                  <>
                    <span className="text-[11px] text-amber-400/70 bg-amber-500/5 border border-amber-500/15 px-2 py-0.5 rounded-lg">
                      Awaiting your action
                    </span>
                    <button
                      onClick={handleConfirmManual}
                      disabled={executing}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-emerald-300 bg-emerald-500/15 border border-emerald-500/30 hover:bg-emerald-500/25 transition-colors disabled:opacity-40"
                      title="Confirm you have completed this action manually"
                    >
                      {executing
                        ? <Loader2 className="h-3 w-3 animate-spin" />
                        : <CheckCircle2 className="h-3 w-3" />}
                      {confirmManualLabel}
                    </button>
                  </>
                )}
                {isExecuting && (
                  <span className="flex items-center gap-1 px-2.5 py-1 text-xs text-violet-300 bg-violet-500/10 border border-violet-500/20 rounded-lg">
                    <Loader2 className="h-3 w-3 animate-spin" />
                    Executing…
                  </span>
                )}
                {isExecuted && (
                  <button
                    onClick={() => setShowOutcome(true)}
                    className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs text-indigo-300 bg-indigo-500/15 border border-indigo-500/30 hover:bg-indigo-500/25 transition-colors"
                  >
                    <CheckCheck className="h-3 w-3" />
                    Record Outcome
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
    </>
  )
}

// ─── Page ─────────────────────────────────────────────────────────────────────
function RecommendedActionHero({ recommendation }) {
  if (!recommendation) return null
  const action = recommendation.action || {}
  return (
    <div className="mb-6 rounded-xl border border-emerald-500/25 bg-emerald-500/5 p-5">
      <div className="flex items-center gap-2 mb-2">
        <Zap className="h-4 w-4 text-emerald-400" />
        <span className="text-xs font-bold text-emerald-400 uppercase tracking-wide">Recommended Next Action</span>
      </div>
      <p className="text-sm font-semibold text-white mb-1">{action.message || recommendation.type}</p>
      <p className="text-xs text-slate-400 mb-3 leading-relaxed">
        <strong className="text-slate-300">Why now: </strong>{recommendation.why_now}
      </p>
      {recommendation.evidence_it_addresses && (
        <p className="text-xs text-slate-500 mb-3">
          <strong className="text-slate-400">Addresses: </strong>{recommendation.evidence_it_addresses}
        </p>
      )}
      <div className="flex items-center gap-4 text-[11px] text-slate-500 mb-3">
        <span>Effort: <strong className="text-slate-400">{recommendation.estimated_effort}</strong></span>
        <span>Risk: <strong className="text-slate-400">{recommendation.risk_level}</strong></span>
        <span>Expected: <strong className="text-slate-400">{recommendation.expected_outcome}</strong></span>
      </div>
      {action.url && (
        <Link
          to={action.url}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-emerald-500/20 border border-emerald-500/30 text-sm text-emerald-300 hover:bg-emerald-500/30 transition-colors"
        >
          Start <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      )}
    </div>
  )
}

export default function ActionCenterPage() {
  const [pending, setPending]             = useState([])
  const [history, setHistory]             = useState([])
  const [historyMeta, setHistoryMeta]     = useState({ pages: 0, has_next: false, has_previous: false, total: 0 })
  const [historyPage, setHistoryPage]     = useState(1)
  const [historySearch, setHistorySearch] = useState('')
  const [debouncedHistorySearch, setDebouncedHistorySearch] = useState('')
  const [historyStatus, setHistoryStatus] = useState('')
  const [historySort, setHistorySort]     = useState('newest')
  const [recommendations, setRecs]        = useState([]) // Sprint E6
  const [loading, setLoading]             = useState(true)
  const [showHistory, setShowHistory]     = useState(false)
  const [err, setErr]                     = useState('')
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
    if (
      (pendRes.status === 'rejected' || !pendRes.value?.success) &&
      (histRes.status === 'rejected' || !histRes.value?.success)
    ) {
      setErr('Could not load actions. Make sure you are logged in.')
    }
  }, [historyPage, debouncedHistorySearch, historySort, historyStatus])

  useEffect(() => { load() }, [load])

  // After an outcome is recorded, re-fetch + refresh venture state
  const handleOutcomeRecorded = useCallback(async () => {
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
    const res = await apiService.request('/v1/actions/sync-from-state', { method: 'POST' })
    setSyncing(false)
    if (res.success) {
      setSyncResult({ ok: true, created: res.data.created, stale_replaced: res.data.stale_replaced })
      load() // refresh pending list
    } else {
      setSyncResult({ ok: false, error: res.data?.error || 'Could not sync from venture state' })
    }
  }, [load])

  // Keep the legacy guard even though the API excludes these states when
  // include_pending=false; old deployments may still return them.
  const activeHistory = history.filter(a =>
    a.approval_status !== 'PROPOSED' && a.approval_status !== 'REVIEWED'
  )
  const pendingCount  = pending.length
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
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="w-full max-w-[1500px] mx-auto px-4 sm:px-6 xl:px-8 py-8">

        {/* Header */}
        <div className="mb-8">
          <div className="flex items-center gap-3 mb-2">
            <div className="rounded-xl bg-indigo-500/10 border border-indigo-500/20 p-2.5">
              <ClipboardList className="h-5 w-5 text-indigo-400" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">Action Center</h1>
              <p className="text-sm text-slate-500">Tasks the platform recommends based on your progress</p>
            </div>
            <button
              onClick={load}
              disabled={loading}
              className="ml-auto p-2 rounded-lg hover:bg-white/5 text-slate-500 hover:text-white transition-colors"
              title="Refresh"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
            {/* Sprint 1: canonical sync */}
            <button
              onClick={handleSyncFromState}
              disabled={syncing}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-medium text-emerald-300 bg-emerald-500/15 border border-emerald-500/30 hover:bg-emerald-500/25 transition-colors disabled:opacity-40"
              title="Create a new action from your current Venture State"
            >
              {syncing ? <Loader2 className="h-3 w-3 animate-spin" /> : <Zap className="h-3 w-3" />}
              Sync from State
            </button>
          </div>

          {/* Info strip */}
          <div className="flex items-start gap-2 mt-3 px-4 py-3 rounded-xl bg-white/[0.03] border border-white/8">
            <Info className="h-4 w-4 text-slate-500 mt-0.5 shrink-0" />
            <p className="text-xs text-slate-500 leading-relaxed">
              The platform proposes actions based on your venture journey — outreach, applications, documents.
              <strong className="text-slate-400"> Nothing is sent or submitted without your explicit approval.</strong>
            </p>
          </div>
        </div>

        {err && (
          <div className="mb-6 p-4 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-400">
            {err}
          </div>
        )}

        {/* Sprint 1: sync result banner */}
        {syncResult && (
          <div className={`mb-4 p-3 rounded-xl border text-xs flex items-center gap-2 ${
            syncResult.ok
              ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-300'
              : 'bg-red-500/10 border-red-500/20 text-red-400'
          }`}>
            {syncResult.ok ? <CheckCircle2 className="h-3.5 w-3.5 shrink-0" /> : <AlertTriangle className="h-3.5 w-3.5 shrink-0" />}
            {syncResult.ok
              ? syncResult.created
                ? syncResult.stale_replaced
                  ? 'Venture state changed — stale action replaced with a fresh one.'
                  : 'New action created from your venture state. Review it below.'
                : 'Action already up-to-date with your current venture state.'
              : syncResult.error}
            <button onClick={() => setSyncResult(null)} className="ml-auto text-current opacity-60 hover:opacity-100">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* P4-2: Guidance panel — compact, same source as dashboard and mind map */}
        <div className="mb-6">
          <VentureGuidancePanel compact />
        </div>

        {/* TASK-11: Mentor Search Panel */}
        <div className="mb-6">
          <MentorSearchPanel
            blockers={(ventureState?.blockers || []).slice(0, 3)}
            userType={ventureState?.user_type || 'STANDARD'}
          />
        </div>

        {/* Sprint E6: Recommended Action Hero */}
        <RecommendedActionHero recommendation={recommendations[0]} />

        {/* Routing update — shown after outcome recorded */}
        {updatedRoute && (
          <div className="mb-6 rounded-xl border border-indigo-500/25 bg-indigo-500/5 p-4 flex items-start gap-3">
            <RefreshCw className="h-4 w-4 text-indigo-400 mt-0.5 shrink-0" />
            <div className="flex-1">
              <p className="text-xs font-bold text-indigo-400 mb-0.5">Platform updated your routing</p>
              <p className="text-xs text-slate-400 leading-relaxed">
                Based on your outcome,
                your recommended next step is: <span className="text-white font-medium">{updatedRoute.action}</span>
                {updatedRoute.reason && ` — ${updatedRoute.reason}`}
              </p>
            </div>
            <button onClick={() => setUpdatedRoute(null)} className="text-slate-600 hover:text-slate-400">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* T6: Canonical State Actions — derived from venture state engine */}
        {stateActions.length > 0 && (
          <section className="mb-8">
            <div className="flex items-center gap-2 mb-3">
              <Zap className="h-4 w-4 text-emerald-400" />
              <h2 className="text-sm font-semibold text-white">From Your Venture State</h2>
              <span className="text-[11px] text-slate-500 ml-auto">Auto-derived · no approval needed</span>
            </div>
            <div className="space-y-2">
              {stateActions.map(action => {
                const priorityStyle = {
                  CRITICAL: 'border-red-500/25 bg-red-500/5',
                  HIGH:     'border-amber-500/20 bg-amber-500/5',
                  MEDIUM:   'border-indigo-500/15 bg-indigo-500/5',
                  LOW:      'border-white/8 bg-white/[0.02]',
                }[action.priority] || 'border-white/8 bg-white/[0.02]'
                const priorityTextStyle = {
                  CRITICAL: 'text-red-400',
                  HIGH:     'text-amber-400',
                  MEDIUM:   'text-indigo-400',
                  LOW:      'text-slate-500',
                }[action.priority] || 'text-slate-500'
                return (
                  <div key={action.id} className={`rounded-xl border p-4 flex items-start gap-3 ${priorityStyle}`}>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1">
                        <span className={`text-[10px] font-bold uppercase tracking-wide ${priorityTextStyle}`}>
                          {action.priority}
                        </span>
                        <span className="text-[10px] text-slate-600">{action.type?.replace(/_/g, ' ')}</span>
                        {action.phase_order && (
                          <span className="text-[10px] text-slate-600 ml-auto">Phase {action.phase_order}</span>
                        )}
                      </div>
                      <p className="text-sm font-semibold text-white mb-0.5">{action.title}</p>
                      {action.description && (
                        <p className="text-xs text-slate-400 leading-relaxed">{action.description}</p>
                      )}
                    </div>
                    {action.url && (
                      <Link
                        to={action.url}
                        className="shrink-0 px-3 py-1.5 rounded-lg bg-white/5 border border-white/10 text-xs text-slate-300 hover:bg-white/10 transition-colors flex items-center gap-1"
                      >
                        Go <ArrowRight className="h-3 w-3" />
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
            <Clock className="h-4 w-4 text-amber-400" />
            <h2 className="text-sm font-semibold text-white">Awaiting Your Decision</h2>
            {pendingCount > 0 && (
              <span className="ml-1 text-[11px] font-bold text-amber-400 bg-amber-500/10 border border-amber-500/20 px-1.5 py-0.5 rounded-full">
                {pendingCount}
              </span>
            )}
          </div>

          {loading ? (
            <div className="flex items-center gap-2 py-8 justify-center text-slate-600">
              <Loader2 className="h-5 w-5 animate-spin" />
              <span className="text-sm">Loading actions...</span>
            </div>
          ) : pendingCount === 0 && postJourneyProposal ? (
            <div className="rounded-xl border border-indigo-500/25 bg-indigo-500/5 p-5">
              <div className="flex items-start gap-3">
                <Zap className="h-5 w-5 text-indigo-300 mt-0.5 shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-xs font-semibold text-indigo-300 uppercase tracking-wider mb-1">
                    Proposed next operating action
                  </p>
                  <p className="text-sm font-semibold text-white">
                    {postJourneyProposal.title || postJourneyProposal.message || 'Create your next operating action'}
                  </p>
                  {(postJourneyProposal.why_now || postJourneyProposal.description) && (
                    <p className="text-xs text-slate-400 mt-1 leading-relaxed">
                      {postJourneyProposal.why_now || postJourneyProposal.description}
                    </p>
                  )}
                  <div className="flex flex-wrap gap-2 mt-4">
                    <button
                      onClick={handleSyncFromState}
                      disabled={syncing}
                      className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-500/20 border border-indigo-500/30 text-xs text-indigo-200 hover:bg-indigo-500/30 disabled:opacity-40"
                    >
                      {syncing ? <Loader2 className="h-3 w-3 animate-spin" /> : <CheckCircle2 className="h-3 w-3" />}
                      Create approval item
                    </button>
                    {postJourneyProposal.url && (
                      <Link to={postJourneyProposal.url} className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white/5 border border-white/10 text-xs text-slate-300 hover:bg-white/10">
                        Open context <ArrowRight className="h-3 w-3" />
                      </Link>
                    )}
                  </div>
                </div>
              </div>
            </div>
          ) : pendingCount === 0 ? (
            <div className="rounded-xl border border-white/8 bg-white/[0.02] p-8 text-center">
              <CheckCircle2 className="h-10 w-10 text-slate-700 mx-auto mb-3" />
              <p className="text-sm font-medium text-slate-500 mb-1">All caught up</p>
              <p className="text-xs text-slate-600 max-w-xs mx-auto">
                Actions are generated automatically as you complete phases and the platform analyses your journey.
                Complete more phases to unlock recommendations.
              </p>
              <Link to="/dashboard" className="inline-flex items-center gap-1 mt-4 text-xs text-indigo-400 hover:text-indigo-300">
                Go to Journey Map <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          ) : (
            <div className="space-y-3">
              {pending.map(action => (
                <ActionCard key={action.id} action={action} onRefresh={handleOutcomeRecorded} />
              ))}
            </div>
          )}
        </section>

        {/* Mentor search */}
        <section className="mb-8">
          <MentorSearchPanel onRefresh={load} />
        </section>

        {/* History section */}
        <section>
          <button
            onClick={() => setShowHistory(v => !v)}
            className="w-full flex items-center gap-2 mb-3 group"
          >
            <Activity className="h-4 w-4 text-slate-500" />
            <h2 className="text-sm font-semibold text-slate-400 group-hover:text-white transition-colors">
              Action History
            </h2>
            {historyMeta.total > 0 && (
              <span className="text-[11px] text-slate-600 ml-1">{historyMeta.total} actions</span>
            )}
            <div className="ml-auto text-slate-600 group-hover:text-slate-400">
              {showHistory ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            </div>
          </button>

          {showHistory && (
            <div className="space-y-2">
              <div className="flex flex-wrap gap-2">
                <input
                  value={historySearch}
                  onChange={e => { setHistorySearch(e.target.value); setHistoryPage(1) }}
                  placeholder="Search history"
                  className="rounded border border-white/10 bg-white/5 px-2 py-1.5 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none"
                />
                <select
                  value={historyStatus}
                  onChange={e => { setHistoryStatus(e.target.value); setHistoryPage(1) }}
                  className="rounded border border-white/10 bg-white/5 px-2 py-1.5 text-xs text-slate-300 focus:outline-none"
                >
                  <option value="">All statuses</option>
                  {Object.entries(HISTORY_STATUS_META).map(([status, meta]) => (
                    <option key={status} value={status}>{meta.label}</option>
                  ))}
                </select>
                <select
                  value={historySort}
                  onChange={e => { setHistorySort(e.target.value); setHistoryPage(1) }}
                  className="rounded border border-white/10 bg-white/5 px-2 py-1.5 text-xs text-slate-300 focus:outline-none"
                >
                  <option value="newest">Newest first</option>
                  <option value="oldest">Oldest first</option>
                  <option value="type">Action type</option>
                </select>
              </div>
              {activeHistory.length === 0 ? (
                <p className="text-xs text-slate-600 py-4 text-center">No action history yet.</p>
              ) : (
                activeHistory.map(action => (
                  <ActionCard key={action.id} action={action} onRefresh={handleOutcomeRecorded} />
                ))
              )}
              {historyMeta.pages > 1 && (
                <div className="flex items-center justify-between pt-2 text-xs text-slate-500">
                  <button
                    onClick={() => setHistoryPage(current => Math.max(current - 1, 1))}
                    disabled={!historyMeta.has_previous}
                    className="rounded border border-white/10 px-2.5 py-1.5 hover:text-slate-300 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    Previous
                  </button>
                  <span>Page {historyPage} of {historyMeta.pages}</span>
                  <button
                    onClick={() => setHistoryPage(current => current + 1)}
                    disabled={!historyMeta.has_next}
                    className="rounded border border-white/10 px-2.5 py-1.5 hover:text-slate-300 disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    Next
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
