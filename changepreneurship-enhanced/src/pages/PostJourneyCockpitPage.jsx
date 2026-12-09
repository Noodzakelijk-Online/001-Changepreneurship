/**
 * PostJourneyCockpitPage — P1
 * ============================
 * The primary destination for graduated founders.
 * Shows:
 *  - Graduation status + recommended mode (from PostJourneyDecisionService)
 *  - Next responsible action
 *  - 30/60/90-day roadmap
 *  - Evidence basis and risk flags
 *  - Links to export package and action center
 *
 * CEO §2.4: "The user knows the next 30, 60, and 90 days of work."
 *
 * API:
 *   GET /api/v1/post-journey/decision  → { graduation_status, mode_label, ... }
 *   GET /api/v1/post-journey/roadmap?mode=  → { roadmap: { days_0_30, ... } }
 */
import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router'
import apiService from '../services/api'
import { useI18n } from '../contexts/I18nContext.jsx'
import {
  Trophy, Map, Zap, AlertTriangle, CheckCircle2, Clock,
  ChevronDown, ChevronUp, RefreshCw, ArrowRight, FileDown,
  Loader2, Target, TrendingUp, Shield, ExternalLink,
  Rocket, BarChart2, Settings, Users, Compass, BookOpen,
  Landmark, Lock,
} from 'lucide-react'

const HANDOVER_COPY = {
  en: {
    gateTitle: 'Launch-Readiness Certification Gate (0 Credits)',
    gateSubtitle: 'Deterministic graduation boundary for commercial companies and Dutch stichtingen before Day-1 handover to 019-FAB.',
    statusReady: 'LAUNCH READY',
    statusBlocked: 'BLOCKED',
    trackCommercial: 'Commercial Company Track',
    trackStichting: 'Dutch Stichting / ANBI Track',
    phasesLabel: 'Phases 1–7 VALIDATED_COMPLETE (DRAFT_COMPLETE excluded)',
    statutoryLabel: 'Statutory Commercial / Stichting ANBI Checklist',
    evidenceLabel: 'Direct / Behavioral Evidence Verified (no AI_RESEARCH)',
    realityLabel: 'Reality Checks (0 Critical Blockers)',
    missingTitle: 'Missing Requirements to Unlock Launch Readiness',
    bundleTitle: 'Day-1 Handover Bundle for 019-FAB (0 Credits)',
    bundleSubtitle: 'Includes opening cash & runway budgets, unit-economics / ANBI baselines, KvK/ANBI compliance pack, co-founder/board commitments, and open risk register.',
    downloadJson: 'Download JSON (019-FAB)',
    downloadCsv: 'Download CSV',
    downloadPdf: 'Download PDF',
    boundaryTitle: 'Pre-Launch Scope Boundary (019-FAB)',
    boundaryBody: '001-Changepreneurship guides companies and Dutch stichtingen from Step 0 through validated launch readiness. Ongoing post-launch daily bookkeeping, BTW/VAT return filing, payroll, and operational invoicing are out of scope here and hand over cleanly to 019-FAB.',
    bundleError: 'Could not export Day-1 Handover Bundle.',
    bundlePreviewReady: 'Day-1 Handover Bundle ready for 019-FAB import',
  },
  nl: {
    gateTitle: 'Lanceergereedheids-certificeringspoort (0 Credits)',
    gateSubtitle: 'Deterministische grens voor commerciële bedrijven en Nederlandse stichtingen vóór Dag-1 overdracht aan 019-FAB.',
    statusReady: 'KLAAR VOOR LANCERING',
    statusBlocked: 'GEBLOKKEERD',
    trackCommercial: 'Commerciële Onderneming',
    trackStichting: 'Nederlandse Stichting / ANBI',
    phasesLabel: 'Fasen 1–7 VALIDATED_COMPLETE (DRAFT_COMPLETE telt nooit)',
    statutoryLabel: 'Wettelijke KvK / Stichting ANBI-checklist',
    evidenceLabel: 'Direct / Gedragsbewijs geverifieerd (geen AI_RESEARCH)',
    realityLabel: 'Realiteitschecks (0 kritieke blokkades)',
    missingTitle: 'Ontbrekende vereisten voor lanceergereedheid',
    bundleTitle: 'Dag-1 Overdrachtspakket voor 019-FAB (0 Credits)',
    bundleSubtitle: 'Bevat startkas & runwaybudgetten, unit-economics / ANBI-baselines, KvK/ANBI-compliancepakket, oprichters-/bestuursafspraken en open risicoregister.',
    downloadJson: 'Download JSON (019-FAB)',
    downloadCsv: 'Download CSV',
    downloadPdf: 'Download PDF',
    boundaryTitle: 'Pre-launch afbakening (019-FAB)',
    boundaryBody: '001-Changepreneurship begeleidt bedrijven en stichtingen van Stap 0 tot gevalideerde lanceergereedheid. Doorlopende dagelijkse boekhouding, btw-aangifte, loonadministratie en operationele facturatie horen thuis in 019-FAB.',
    bundleError: 'Kon Dag-1 Overdrachtspakket niet exporteren.',
    bundlePreviewReady: 'Dag-1 Overdrachtspakket gereed voor import in 019-FAB',
  },
}

// ── Mode metadata ────────────────────────────────────────────────────────────
const MODE_META = {
  operations:     { icon: Settings,    label: 'Operations Mode',   color: 'emerald',  url: '/venture-profile' },
  growth:         { icon: TrendingUp,  label: 'Growth Mode',       color: 'sky',      url: '/evidence-ledger' },
  funding:        { icon: BarChart2,   label: 'Funding Mode',      color: 'violet',   url: '/venture-profile' },
  optimization:   { icon: Target,      label: 'Optimization Mode', color: 'amber',    url: '/post-journey' },
  accountability: { icon: Shield,      label: 'Accountability',    color: 'rose',     url: '/action-center' },
  monitoring:     { icon: Compass,     label: 'Monitoring Mode',   color: 'slate',    url: '/post-journey' },
  new_venture:    { icon: Rocket,      label: 'Pivot / New Venture', color: 'fuchsia', url: '/assessment/idea-discovery' },
}

const STATUS_COLORS = {
  GRADUATED_READY_TO_OPERATE:       'emerald',
  GRADUATED_READY_TO_SEEK_FUNDING:  'violet',
  GRADUATED_FUNDING_PREP_REQUIRED:  'amber',
  GRADUATED_READY_TO_PILOT:         'sky',
  GRADUATED_STABLE_SMALL_VENTURE:   'amber',
  GRADUATED_FIX_OPERATIONS_FIRST:   'orange',
  PAUSED_STABILIZATION_REQUIRED:    'rose',
  PIVOT_REQUIRED:                   'fuchsia',
  REJECTED_NOT_VIABLE_CURRENT_FORM: 'red',
  POST_JOURNEY_REVIEW_REQUIRED:     'slate',
}

const COLOR_CLASSES = {
  emerald: { border: 'border-emerald-500/30', bg: 'bg-emerald-500/5',   text: 'text-emerald-700',  badge: 'bg-emerald-500/20 text-emerald-700' },
  violet:  { border: 'border-violet-500/30',  bg: 'bg-violet-500/5',    text: 'text-violet-300',   badge: 'bg-violet-500/20  text-violet-300'  },
  sky:     { border: 'border-sky-500/30',     bg: 'bg-sky-500/5',       text: 'text-sky-300',      badge: 'bg-sky-500/20     text-sky-300'      },
  amber:   { border: 'border-amber-500/30',   bg: 'bg-amber-500/5',     text: 'text-amber-800',    badge: 'bg-amber-500/20   text-amber-800'    },
  orange:  { border: 'border-primary/30',  bg: 'bg-primary/5',    text: 'text-primary',   badge: 'bg-primary/20  text-primary'   },
  rose:    { border: 'border-rose-500/30',    bg: 'bg-rose-500/5',      text: 'text-rose-700',     badge: 'bg-rose-500/20    text-rose-700'     },
  fuchsia: { border: 'border-fuchsia-500/30', bg: 'bg-fuchsia-500/5',   text: 'text-fuchsia-300',  badge: 'bg-fuchsia-500/20 text-fuchsia-300' },
  red:     { border: 'border-red-500/30',     bg: 'bg-red-500/5',       text: 'text-red-700',      badge: 'bg-red-500/20     text-red-700'      },
  slate:   { border: 'border-border/30',   bg: 'bg-muted/5',     text: 'text-foreground',    badge: 'bg-muted/20   text-foreground'    },
}

function colorFor(status) {
  return STATUS_COLORS[status] || 'slate'
}

const SOURCE_TYPE_LABELS = {
  PHASE_7_REPORT: 'Prototype test report',
  FOUNDER_OPERATING_MATRIX: 'Founder operating matrix',
  EVIDENCE_LEDGER: 'Evidence ledger',
  DELIVERABLE: 'Approved deliverable',
  PHASE_GATE: 'Phase gate status',
  VENTURE_STATE: 'Venture state',
}

const SOURCE_FIELD_LABELS = {
  what_broke: 'Operational issue',
  operational_lessons: 'Operational lesson',
  decision: 'Phase 7 decision',
  scale_score: 'Scale score',
  scale_readiness: 'Scale readiness',
  traction_evidence: 'Traction signal',
  what_worked: 'What worked',
  what_must_change: 'Required change',
  direct_count: 'Direct evidence count',
  summary: 'Summary',
}

function humanSourceLabel(source) {
  if (typeof source === 'string') return source
  const type = SOURCE_TYPE_LABELS[source?.type] || 'Decision input'
  const field = SOURCE_FIELD_LABELS[source?.field] || String(source?.field || '').replace(/_/g, ' ')
  return field ? `${type}: ${field}` : type
}

function isMissingSource(summary) {
  return /did not capture|not richly populated|missing|data-quality gap/i.test(summary || '')
}

function RoadmapList({ title, items, tone = 'slate' }) {
  const safeItems = (items || []).filter(Boolean)
  if (!safeItems.length) return null
  const toneClass = {
    slate: 'text-muted-foreground',
    emerald: 'text-emerald-700',
    amber: 'text-amber-800',
    rose: 'text-rose-700',
    cyan: 'text-primary',
  }[tone] || 'text-muted-foreground'
  return (
    <div>
      <p className={`text-xs font-semibold uppercase tracking-wider mb-1 ${toneClass}`}>{title}</p>
      <ul className="space-y-1">
        {safeItems.map((item, i) => (
          <li key={`${title}-${i}`} className="flex gap-2 text-xs text-foreground leading-relaxed">
            <span className={`mt-1.5 h-1 w-1 rounded-full shrink-0 ${tone === 'rose' ? 'bg-rose-300' : tone === 'amber' ? 'bg-amber-300' : 'bg-primary'}`} />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  )
}

// ── RoadmapItem component ─────────────────────────────────────────────────────
function RoadmapItem({ item, index }) {
  const [open, setOpen] = useState(index === 0)
  const sources = Array.isArray(item.source) ? item.source : []
  return (
    <div className="rounded-xl border border-border bg-muted overflow-hidden">
      <button
        onClick={() => setOpen(v => !v)}
        className="w-full flex items-start gap-3 p-4 text-left hover:bg-muted transition-colors"
      >
        <span className="mt-0.5 h-5 w-5 rounded-full bg-muted border border-border flex-shrink-0 flex items-center justify-center text-xs text-muted-foreground font-mono">
          {index + 1}
        </span>
        <div className="flex-1 min-w-0">
          <p className="text-sm font-semibold text-foreground leading-snug">{item.title}</p>
          <p className="text-xs text-muted-foreground mt-0.5 truncate">{item.success_metric}</p>
        </div>
        <div className="flex items-center gap-2 flex-shrink-0">
          {item.requires_approval && (
            <span className="px-1.5 py-0.5 rounded text-xs bg-amber-500/15 border border-amber-500/25 text-amber-800">
              Approval required
            </span>
          )}
          {open ? <ChevronUp className="h-4 w-4 text-muted-foreground" /> : <ChevronDown className="h-4 w-4 text-muted-foreground" />}
        </div>
      </button>

      {open && (
        <div className="px-4 pb-4 border-t border-border space-y-3">
          <div className="pt-3">
            <p className="text-xs text-foreground leading-relaxed">{item.why}</p>
          </div>
          {(item.strategic_objective || item.concrete_output) && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {item.strategic_objective && (
                <div className="border-l border-primary/30 pl-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-primary mb-1">Strategic objective</p>
                  <p className="text-xs text-foreground leading-relaxed">{item.strategic_objective}</p>
                </div>
              )}
              {item.concrete_output && (
                <div className="border-l border-primary/30 pl-3">
                  <p className="text-xs font-semibold uppercase tracking-wider text-primary mb-1">Concrete output</p>
                  <p className="text-xs text-foreground leading-relaxed">{item.concrete_output}</p>
                </div>
              )}
            </div>
          )}
          <RoadmapList title="Action steps" items={item.action_steps} tone="cyan" />
          {item.success_metric && (
            <div className="rounded-lg bg-emerald-500/5 border border-emerald-500/15 p-3">
              <p className="text-xs font-semibold text-emerald-700 mb-0.5">Success metric</p>
              <p className="text-xs text-foreground">{item.success_metric}</p>
            </div>
          )}
          {item.decision_gate && (
            <div className="rounded-lg bg-amber-500/5 border border-amber-500/15 p-3">
              <p className="text-xs font-semibold text-amber-800 mb-0.5">Decision gate</p>
              <p className="text-xs text-foreground">{item.decision_gate}</p>
            </div>
          )}
          {(item.owner || item.cadence) && (
            <div className="flex flex-wrap gap-2 text-xs">
              {item.owner && <span className="rounded-full border border-border bg-muted px-2 py-1 text-muted-foreground">Owner: <span className="text-foreground">{item.owner}</span></span>}
              {item.cadence && <span className="rounded-full border border-border bg-muted px-2 py-1 text-muted-foreground">Cadence: <span className="text-foreground">{item.cadence}</span></span>}
            </div>
          )}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <RoadmapList title="Inputs needed" items={item.inputs_needed} />
            <RoadmapList title="Evidence to collect" items={item.evidence_to_collect} tone="emerald" />
          </div>
          <RoadmapList title="Do not do yet" items={item.do_not_do} tone="rose" />
          {item.risk_reduced && (
            <div className="flex items-center gap-2">
              <Shield className="h-3.5 w-3.5 text-rose-700" />
              <span className="text-xs text-muted-foreground">Risk reduced: <span className="text-muted-foreground">{item.risk_reduced.replace(/_/g, ' ')}</span></span>
            </div>
          )}
          {sources.length > 0 && (
            <div className="rounded-lg bg-sky-500/5 border border-sky-500/15 p-3">
              <p className="text-xs font-semibold text-sky-400 mb-2">Why the platform recommends this</p>
              <div className="space-y-2">
                {sources.slice(0, 3).map((source, i) => {
                  const label = humanSourceLabel(source)
                  const summary = typeof source === 'string' ? source : source.summary
                  const missing = isMissingSource(summary)
                  return (
                    <div
                      key={i}
                      className={`rounded-lg border px-3 py-2 text-xs ${
                        missing
                          ? 'border-amber-500/20 bg-amber-500/5'
                          : 'border-border bg-background'
                      }`}
                    >
                      <div className="flex items-center gap-2 mb-1">
                        <span className={`text-xs font-semibold uppercase tracking-wider ${missing ? 'text-amber-800' : 'text-sky-300/80'}`}>
                          {missing ? 'Missing detail to add' : label}
                        </span>
                      </div>
                      {summary && <p className="text-foreground leading-relaxed">{summary}</p>}
                      {missing && (
                        <p className="mt-1 text-xs text-amber-800">
                          Do not treat this as validated evidence until the missing detail is added.
                        </p>
                      )}
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

// ── RoadmapPeriod component ───────────────────────────────────────────────────
function RoadmapPeriod({ title, items, icon: Icon, color }) {
  const cls = COLOR_CLASSES[color] || COLOR_CLASSES.slate
  if (!items || items.length === 0) return null
  return (
    <div>
      <div className={`flex items-center gap-2 mb-3 px-3 py-2 rounded-xl border ${cls.border} ${cls.bg}`}>
        <Icon className={`h-4 w-4 ${cls.text}`} />
        <span className={`text-sm font-semibold ${cls.text}`}>{title}</span>
        <span className="ml-auto text-xs text-muted-foreground">{items.length} item{items.length !== 1 ? 's' : ''}</span>
      </div>
      <div className="space-y-2">
        {items.map((item, i) => (
          <RoadmapItem key={item.id || i} item={item} index={i} />
        ))}
      </div>
    </div>
  )
}

// ── NextAction card ───────────────────────────────────────────────────────────
function NextActionCard({ action, modeColor }) {
  if (!action) return null
  const cls = COLOR_CLASSES[modeColor] || COLOR_CLASSES.emerald
  return (
    <div className={`rounded-xl border ${cls.border} ${cls.bg} p-5`}>
      <div className="flex items-start gap-3">
        <div className={`p-2 rounded-lg bg-muted border border-border`}>
          <Zap className={`h-4 w-4 ${cls.text}`} />
        </div>
        <div className="flex-1 min-w-0">
          <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-1">Next responsible action</p>
          <p className={`text-base font-bold ${cls.text} leading-snug`}>{action.title}</p>
          {action.why_now && (
            <p className="text-sm text-muted-foreground mt-2 leading-relaxed">{action.why_now}</p>
          )}
          {action.expected_effect && (
            <div className="mt-3 rounded-lg bg-muted border border-border px-3 py-2">
              <p className="text-xs font-semibold text-muted-foreground mb-0.5">Expected effect</p>
              <p className="text-xs text-foreground">{action.expected_effect}</p>
            </div>
          )}
        </div>
      </div>
      {action.requires_approval && (
        <div className="mt-3 flex items-center gap-2">
          <span className="text-xs bg-amber-500/15 border border-amber-500/25 text-amber-800 px-2 py-0.5 rounded">
            Requires your approval
          </span>
          <Link
            to="/action-center"
            className={`ml-auto text-xs flex items-center gap-1 ${cls.text} hover:underline`}
          >
            Go to Action Center <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      )}
      {!action.requires_approval && action.url && (
        <div className="mt-3 flex justify-end">
          <Link
            to={action.url}
            className={`text-xs flex items-center gap-1 ${cls.text} hover:underline`}
          >
            Open <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      )}
    </div>
  )
}

// ── EvidenceBasis ─────────────────────────────────────────────────────────────
function EvidenceBasis({ items }) {
  if (!items || items.length === 0) return null
  return (
    <div className="rounded-xl border border-border bg-muted p-4">
      <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3">Decision evidence basis</p>
      <div className="space-y-1.5">
        {items.map((item, i) => (
          <div key={i} className="flex items-start gap-2">
            <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700 mt-0.5 flex-shrink-0" />
            <span className="text-xs text-foreground">{item}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── RiskBasis ─────────────────────────────────────────────────────────────────
function RiskBasis({ items }) {
  if (!items || items.length === 0) return null
  return (
    <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">
      <p className="text-xs font-semibold text-amber-800 uppercase tracking-wider mb-3">Risks to monitor</p>
      <div className="space-y-1.5">
        {items.map((item, i) => (
          <div key={i} className="flex items-start gap-2">
            <AlertTriangle className="h-3.5 w-3.5 text-amber-800 mt-0.5 flex-shrink-0" />
            <span className="text-xs text-foreground">{item}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

function ReadinessPanel({ readiness }) {
  if (!readiness) return null
  const entries = Object.entries(readiness)
  if (!entries.length) return null
  return (
    <div className="rounded-xl border border-border bg-muted p-4">
      <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3">Readiness</p>
      <div className="grid grid-cols-2 gap-2">
        {entries.map(([key, value]) => (
          <div key={key} className="rounded-lg border border-border bg-muted px-3 py-2">
            <p className="text-xs uppercase tracking-wider text-muted-foreground">{key.replace(/_/g, ' ')}</p>
            <p className="text-xs font-semibold text-foreground mt-0.5">{String(value).replace(/_/g, ' ')}</p>
          </div>
        ))}
      </div>
    </div>
  )
}

function PrototypeReport({ report }) {
  if (!report) return null

  const textify = (value) => {
    if (value == null || value === '') return ''
    if (typeof value === 'string') return value
    if (typeof value === 'number' || typeof value === 'boolean') return String(value)
    if (Array.isArray(value)) return value.map(textify).filter(Boolean).join('; ')
    if (typeof value === 'object') {
      return Object.entries(value)
        .map(([key, val]) => `${key.replace(/_/g, ' ')}: ${textify(val)}`)
        .filter((item) => !item.endsWith(': '))
        .join('; ')
    }
    return String(value)
  }

  const list = (value) => {
    if (Array.isArray(value)) return value.map(textify).filter(Boolean)
    const text = textify(value)
    return text ? [text] : []
  }

  const signalCards = [
    ['Decision', report.decision],
    ['Readiness', report.scale_readiness],
    ['Ready to scale', report.ready_to_scale == null ? null : (report.ready_to_scale ? 'Yes' : 'Not yet')],
    ['Confidence', report.confidence],
  ].filter(([, value]) => value != null && value !== '')

  const highlights = [
    ['Prototype / Pilot Summary', report.prototype_or_pilot_summary, Rocket],
    ['Traction Evidence', report.traction_evidence, TrendingUp],
    ['Customer Response', report.sales_or_customer_response, Users],
    ['Founder Execution', report.founder_execution_analysis, Target],
  ].map(([title, value, Icon]) => {
    const items = list(value)
    return [title, items.length > 0 ? items : ['Not captured in the current Phase 7 report.'], Icon]
  })

  const sections = [
    ['What worked', list(report.what_worked)],
    ['What broke', list(report.what_broke)],
    ['What must change', list(report.what_must_change)],
    ['Operational lessons', list(report.operational_lessons)],
  ].filter(([, items]) => items.length > 0)

  const next90 = list(report.next_90_day_plan)
  const reportNext90 = next90.length > 0
    ? next90
    : ['Use the generated 30/60/90 operating roadmap below; no Phase 7-specific 90-day plan was stored in this report.']
  const evidence = list(report.evidence_basis)
  const reportEvidence = evidence.length > 0
    ? evidence
    : ['Decision evidence is shown below from the canonical post-journey decision.']
  const blockers = list(report.blockers)

  return (
    <div className="rounded-xl border border-primary/20 bg-primary/5 p-5">
      <div className="flex items-start justify-between gap-3 mb-4">
        <div>
          <p className="text-xs font-semibold text-primary uppercase tracking-wider">Phase 7 Verdict — Business Prototype Test</p>
          <p className="text-sm text-muted-foreground mt-1">
            What the prototype test found, what it proved, and why the operating mode was set accordingly.
          </p>
        </div>
        {report.scale_score != null && (
          <span className="rounded-full border border-primary/20 bg-primary/10 px-2.5 py-1 text-xs font-semibold text-primary">
            Scale {report.scale_score}/100
          </span>
        )}
      </div>

      {signalCards.length > 0 && (
        <div className="mb-4 grid grid-cols-2 lg:grid-cols-4 gap-2">
          {signalCards.map(([label, value]) => (
            <div key={label} className="rounded-lg border border-primary/15 bg-background px-3 py-2">
              <p className="text-xs uppercase tracking-wider text-primary">{label}</p>
              <p className="text-xs font-semibold text-foreground mt-0.5">{String(value).replace(/_/g, ' ')}</p>
            </div>
          ))}
        </div>
      )}

      {highlights.length > 0 && (
        <div className="mb-4 grid grid-cols-1 md:grid-cols-2 gap-3">
          {highlights.map(([title, items, Icon]) => (
            <div key={title} className="rounded-lg border border-border bg-muted p-3">
              <div className="mb-2 flex items-center gap-2">
                <Icon className="h-3.5 w-3.5 text-primary" />
                <p className="text-xs uppercase tracking-wider text-muted-foreground">{title}</p>
              </div>
              <ul className="space-y-1">
                {items.slice(0, 4).map((item, i) => (
                  <li key={i} className="text-xs text-foreground leading-relaxed">- {item}</li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      )}

      {report.financial_reality_check && (
        <div className="mb-3 rounded-lg border border-border bg-muted p-3">
          <p className="text-xs uppercase tracking-wider text-muted-foreground mb-1">Financial reality check</p>
          <p className="text-xs text-foreground">{report.financial_reality_check}</p>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {sections.map(([title, items]) => (
          <div key={title} className="rounded-lg border border-border bg-muted p-3">
            <p className="text-xs uppercase tracking-wider text-muted-foreground mb-2">{title}</p>
            <ul className="space-y-1">
              {items.slice(0, 4).map((item, i) => (
                <li key={i} className="text-xs text-foreground leading-relaxed">- {item}</li>
              ))}
            </ul>
          </div>
        ))}
      </div>

      {(reportNext90.length > 0 || reportEvidence.length > 0 || blockers.length > 0) && (
        <div className="mt-3 grid grid-cols-1 lg:grid-cols-3 gap-3">
          {reportNext90.length > 0 && (
            <div className="rounded-lg border border-emerald-500/15 bg-emerald-500/5 p-3">
              <div className="mb-2 flex items-center gap-2">
                <Clock className="h-3.5 w-3.5 text-emerald-700" />
                <p className="text-xs uppercase tracking-wider text-emerald-700">Next 90 Days</p>
              </div>
              <ul className="space-y-1">
                {reportNext90.slice(0, 5).map((item, i) => (
                  <li key={i} className="text-xs text-foreground leading-relaxed">- {item}</li>
                ))}
              </ul>
            </div>
          )}
          {reportEvidence.length > 0 && (
            <div className="rounded-lg border border-sky-500/15 bg-sky-500/5 p-3">
              <div className="mb-2 flex items-center gap-2">
                <Shield className="h-3.5 w-3.5 text-sky-300" />
                <p className="text-xs uppercase tracking-wider text-sky-300/80">Evidence Basis</p>
              </div>
              <ul className="space-y-1">
                {reportEvidence.slice(0, 5).map((item, i) => (
                  <li key={i} className="text-xs text-foreground leading-relaxed">- {item}</li>
                ))}
              </ul>
            </div>
          )}
          {blockers.length > 0 && (
            <div className="rounded-lg border border-amber-500/15 bg-amber-500/5 p-3">
              <div className="mb-2 flex items-center gap-2">
                <AlertTriangle className="h-3.5 w-3.5 text-amber-800" />
                <p className="text-xs uppercase tracking-wider text-amber-800">Blockers</p>
              </div>
              <ul className="space-y-1">
                {blockers.slice(0, 5).map((item, i) => (
                  <li key={i} className="text-xs text-foreground leading-relaxed">- {item}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

function LaunchReadinessGateCard({ launchReadiness, copy }) {
  if (!launchReadiness) return null
  const isReady = launchReadiness.status === 'LAUNCH_READY'
  const summary = launchReadiness.checklist_summary || {}
  const missing = launchReadiness.missing_requirements || []
  const isStichting = launchReadiness.entity_track === 'STICHTING'

  return (
    <div
      data-testid="launch-readiness-gate"
      className={`rounded-2xl border p-6 space-y-4 ${
        isReady ? 'border-emerald-500/30 bg-emerald-500/5' : 'border-amber-500/30 bg-amber-500/5'
      }`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <div className="rounded-xl border border-border bg-background p-2.5">
            {isReady ? (
              <Shield className="h-5 w-5 text-emerald-700" />
            ) : (
              <Lock className="h-5 w-5 text-amber-800" />
            )}
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h2 className="text-base font-bold text-foreground">{copy.gateTitle}</h2>
              <span
                className={`px-2 py-0.5 rounded-full text-xs font-bold ${
                  isReady
                    ? 'bg-emerald-500/20 text-emerald-700'
                    : 'bg-amber-500/20 text-amber-800'
                }`}
              >
                {isReady ? copy.statusReady : copy.statusBlocked}
              </span>
            </div>
            <p className="text-xs text-muted-foreground mt-1">{copy.gateSubtitle}</p>
            <p className="text-xs font-medium text-foreground mt-1">
              {isStichting ? copy.trackStichting : copy.trackCommercial}
              {launchReadiness.legal_form ? ` · ${String(launchReadiness.legal_form).toUpperCase()}` : ''}
            </p>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
        <div className="rounded-xl border border-border bg-background px-3 py-2.5">
          <p className="text-xs text-muted-foreground">{copy.phasesLabel}</p>
          <p className="text-sm font-bold text-foreground mt-1">
            {summary.phases_validated ?? 0} / {summary.total_phases ?? 7}
          </p>
        </div>
        <div className="rounded-xl border border-border bg-background px-3 py-2.5">
          <p className="text-xs text-muted-foreground">{copy.statutoryLabel}</p>
          <p className="text-sm font-bold text-foreground mt-1">
            {summary.statutory_completed ?? 0} / {summary.statutory_total ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-border bg-background px-3 py-2.5">
          <p className="text-xs text-muted-foreground">{copy.evidenceLabel}</p>
          <p className="text-sm font-bold text-foreground mt-1">
            {summary.direct_behavioral_evidence_count ?? 0}
          </p>
        </div>
        <div className="rounded-xl border border-border bg-background px-3 py-2.5">
          <p className="text-xs text-muted-foreground">{copy.realityLabel}</p>
          <p className="text-sm font-bold text-foreground mt-1">
            {summary.reality_checks_blocking_count ?? 0} blockers
          </p>
        </div>
      </div>

      {missing.length > 0 && (
        <div className="rounded-xl border border-amber-500/20 bg-background p-4 space-y-2">
          <p className="text-xs font-semibold uppercase tracking-wider text-amber-800">
            {copy.missingTitle} ({missing.length})
          </p>
          <ul className="space-y-2">
            {missing.map((req, idx) => (
              <li key={`${req.code}-${idx}`} className="flex flex-wrap items-start justify-between gap-2 text-xs border-b border-border/60 pb-2 last:border-0 last:pb-0">
                <div>
                  <p className="font-semibold text-foreground">{req.title}</p>
                  {req.detail && <p className="text-muted-foreground mt-0.5">{req.detail}</p>}
                  {req.remediation && <p className="text-amber-800 mt-0.5">{req.remediation}</p>}
                </div>
                {req.route && (
                  <Link to={req.route} className="text-primary hover:underline shrink-0 inline-flex items-center gap-1">
                    Open <ArrowRight className="h-3 w-3" />
                  </Link>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  )
}

function HandoverBundleCard({ copy, bundlePreview, exportingFormat, onDownload, bundleErr }) {
  return (
    <div data-testid="handover-bundle-card" className="rounded-2xl border border-border bg-muted p-6 space-y-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <Landmark className="h-5 w-5 text-primary" />
            <h2 className="text-base font-bold text-foreground">{copy.bundleTitle}</h2>
          </div>
          <p className="text-xs text-muted-foreground mt-1 max-w-3xl">{copy.bundleSubtitle}</p>
        </div>
        <div className="flex flex-wrap gap-2">
          {['json', 'csv', 'pdf'].map((fmt) => (
            <button
              key={fmt}
              type="button"
              onClick={() => onDownload(fmt)}
              disabled={Boolean(exportingFormat)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-border bg-background px-3.5 py-2 text-xs font-semibold text-foreground hover:bg-muted disabled:opacity-50"
            >
              {exportingFormat === fmt ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin" />
              ) : (
                <FileDown className="h-3.5 w-3.5 text-primary" />
              )}
              {fmt === 'json' ? copy.downloadJson : fmt === 'csv' ? copy.downloadCsv : copy.downloadPdf}
            </button>
          ))}
        </div>
      </div>

      {bundleErr && (
        <p role="alert" className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-700">
          {bundleErr}
        </p>
      )}

      {bundlePreview && (
        <div className="rounded-xl border border-emerald-500/20 bg-background p-4 space-y-2 text-xs">
          <p className="font-semibold text-emerald-700">{copy.bundlePreviewReady}</p>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
            <div className="rounded-lg border border-border p-2.5">
              <p className="text-muted-foreground">Opening Cash / Runway</p>
              <p className="font-semibold text-foreground mt-0.5">
                EUR {bundlePreview.opening_cash_and_runway?.opening_cash_eur ?? '—'} ·{' '}
                {bundlePreview.opening_cash_and_runway?.runway_months ?? '—'} mo
              </p>
            </div>
            <div className="rounded-lg border border-border p-2.5">
              <p className="text-muted-foreground">Compliance & Commitments</p>
              <p className="font-semibold text-foreground mt-0.5">
                {bundlePreview.venture_identity?.entity_track} ·{' '}
                {bundlePreview.kvk_and_anbi_compliance_pack?.statutory_complete ? 'Verified' : 'Pending'}
              </p>
            </div>
            <div className="rounded-lg border border-border p-2.5">
              <p className="text-muted-foreground">Open Risk Register</p>
              <p className="font-semibold text-foreground mt-0.5">
                {bundlePreview.open_risk_register?.open_count ?? 0} open item(s)
              </p>
            </div>
          </div>
        </div>
      )}

      <div data-testid="fab-boundary-notice" className="rounded-xl border border-amber-500/25 bg-amber-500/5 p-3.5 text-xs">
        <p className="font-semibold text-amber-800">{copy.boundaryTitle}</p>
        <p className="text-foreground mt-1 leading-relaxed">{copy.boundaryBody}</p>
      </div>
    </div>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
export default function PostJourneyCockpitPage() {
  const { locale } = useI18n()
  const copy = locale === 'nl' ? HANDOVER_COPY.nl : HANDOVER_COPY.en
  const [decision, setDecision] = useState(null)
  const [launchReadiness, setLaunchReadiness] = useState(null)
  const [roadmap, setRoadmap] = useState(null)
  const [loadingDecision, setLoadingDecision] = useState(true)
  const [loadingRoadmap, setLoadingRoadmap] = useState(true)
  const [err, setErr] = useState('')
  const [activeMode, setActiveMode] = useState(null)
  const [exporting, setExporting] = useState(false)
  const [exportData, setExportData] = useState(null)
  const [exportingHandover, setExportingHandover] = useState(null)
  const [handoverPreview, setHandoverPreview] = useState(null)
  const [handoverErr, setHandoverErr] = useState('')

  const load = useCallback(async () => {
    setErr('')
    setLoadingDecision(true)
    const [res, readinessRes] = await Promise.all([
      apiService.request('/v1/post-journey/decision'),
      apiService.request('/v1/post-journey/launch-readiness'),
    ])
    setLoadingDecision(false)
    if (readinessRes?.success) {
      setLaunchReadiness(readinessRes.data)
    }
    if (res.success) {
      setDecision(res.data)
      if (res.data?.launch_readiness && !readinessRes?.success) {
        setLaunchReadiness(res.data.launch_readiness)
      }
      const mode = res.data?.recommended_mode || 'operations'
      setActiveMode(mode)
      setLoadingRoadmap(true)
      const rmRes = await apiService.request(`/v1/post-journey/roadmap?mode=${mode}`)
      setLoadingRoadmap(false)
      if (rmRes.success) setRoadmap(rmRes.data?.roadmap)
      else setErr('Could not load roadmap.')
    } else {
      setErr('Could not load post-journey decision. Make sure all 7 phases are validated.')
    }
  }, [])

  async function handleHandoverDownload(format) {
    setHandoverErr('')
    setExportingHandover(format)
    try {
      if (format === 'json') {
        const res = await apiService.request('/v1/post-journey/handover-bundle?format=json')
        if (!res.success) {
          setHandoverErr(res.error || copy.bundleError)
          return
        }
        setHandoverPreview(res.data)
        const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' })
        const url = URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = `019-fab-day1-handover-${Date.now()}.json`
        a.click()
        URL.revokeObjectURL(url)
        return
      }
      const response = await fetch(
        `${apiService.getApiBaseUrl()}/v1/post-journey/handover-bundle?format=${encodeURIComponent(format)}`,
        {
          method: 'GET',
          credentials: 'include',
          headers: apiService.getHeaders(),
        },
      )
      if (!response.ok) {
        setHandoverErr(copy.bundleError)
        return
      }
      const blob = await response.blob()
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `019-fab-day1-handover-bundle.${format}`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      setHandoverErr(copy.bundleError)
    } finally {
      setExportingHandover(null)
    }
  }

  async function loadRoadmapForMode(mode) {
    setLoadingRoadmap(true)
    setActiveMode(mode)
    const res = await apiService.request(`/v1/post-journey/roadmap?mode=${mode}`)
    setLoadingRoadmap(false)
    if (res.success) setRoadmap(res.data?.roadmap)
  }

  async function handleExport() {
    setExporting(true)
    const res = await apiService.request('/v1/post-journey/export-package')
    setExporting(false)
    if (res.success) {
      setExportData(res.data)
      // TASK-23: also trigger file download (CEO §2.4)
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `changepreneurship-export-${Date.now()}.json`
      a.click()
      URL.revokeObjectURL(url)
    }
  }

  useEffect(() => { load() }, [load])

  const color = decision ? colorFor(decision.graduation_status) : 'slate'
  const cls = COLOR_CLASSES[color] || COLOR_CLASSES.slate
  const modeInfo = activeMode ? (MODE_META[activeMode] || MODE_META.operations) : null

  // NOT graduated yet
  if (!loadingDecision && decision && decision.journey_stage !== 'POST_JOURNEY') {
    return (
      <div className="min-h-screen bg-background text-foreground px-4 py-10">
        <div className="max-w-4xl mx-auto space-y-6">
          <div className="rounded-2xl border border-border bg-muted p-8 text-center">
            <Clock className="h-10 w-10 text-muted-foreground mx-auto mb-4" />
            <h2 className="text-lg font-bold text-foreground mb-2">Journey still in progress</h2>
            <p className="text-sm text-muted-foreground mb-5">
              {decision.validated_count || 0}/7 phases validated. Complete all 7 phases to access the Post-Journey Cockpit.
            </p>
            <Link
              to="/dashboard"
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-background border border-border text-sm text-foreground hover:bg-muted transition-colors"
            >
              Back to Dashboard <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
          <LaunchReadinessGateCard launchReadiness={launchReadiness} copy={copy} />
          <HandoverBundleCard
            copy={copy}
            bundlePreview={handoverPreview}
            exportingFormat={exportingHandover}
            onDownload={handleHandoverDownload}
            bundleErr={handoverErr}
          />
        </div>
      </div>
    )
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="w-full max-w-[1600px] mx-auto px-4 sm:px-6 xl:px-8 py-8 space-y-8">

        {/* ── Header ── */}
        <div className="flex items-start gap-4">
          <div className={`rounded-xl border ${cls.border} ${cls.bg} p-3 flex-shrink-0`}>
            <Trophy className={`h-6 w-6 ${cls.text}`} />
          </div>
          <div className="flex-1">
            <h1 className="text-2xl font-bold text-foreground">Post-Journey Cockpit</h1>
            <p className="text-sm text-muted-foreground mt-1">
              You have graduated the core 7-phase journey. This is your operating room —
              mode, next action, roadmap, and evidence all in one place.
            </p>
          </div>
          <button
            onClick={load}
            className="p-2 rounded-xl border border-border bg-muted text-muted-foreground hover:text-foreground transition-colors flex-shrink-0"
            title="Refresh"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>

        {/* ── Error ── */}
        {err && (
          <div className="rounded-xl border border-red-500/30 bg-red-500/5 p-4 text-sm text-red-700">
            {err}
          </div>
        )}

        {/* ── Loading ── */}
        {loadingDecision && (
          <div className="flex items-center gap-3 text-muted-foreground">
            <Loader2 className="h-5 w-5 animate-spin" />
            <span className="text-sm">Computing post-journey status…</span>
          </div>
        )}

        {decision && (
          <>
            {/* ── 3-stat summary bar ── */}
            <div className="grid grid-cols-3 gap-3">
              <div className="rounded-xl border border-border bg-muted px-4 py-3 text-center">
                <p className="text-xs uppercase tracking-wider text-muted-foreground mb-1">Operating mode</p>
                <p className={`text-sm font-bold ${cls.text}`}>{decision.mode_label || '—'}</p>
              </div>
              <div className="rounded-xl border border-border bg-muted px-4 py-3 text-center">
                <p className="text-xs uppercase tracking-wider text-muted-foreground mb-1">Confidence</p>
                <p className="text-sm font-bold text-foreground">
                  {decision.confidence != null ? `${Math.round(decision.confidence * 100)}%` : '—'}
                </p>
              </div>
              <div className="rounded-xl border border-border bg-muted px-4 py-3 text-center">
                <p className="text-xs uppercase tracking-wider text-muted-foreground mb-1">Phases validated</p>
                <p className="text-sm font-bold text-foreground">{decision.validated_count ?? '—'} / 7</p>
              </div>
            </div>

            {/* ── Graduation status card ── */}
            <div className={`rounded-2xl border ${cls.border} ${cls.bg} p-6`}>
              <div className="flex items-start justify-between gap-4 flex-wrap">
                <div>
                  <span className={`text-xs font-bold uppercase tracking-widest ${cls.text}`}>
                    {decision.graduation_label || decision.graduation_status}
                  </span>
                  <h2 className="text-xl font-bold text-foreground mt-1">
                    {decision.mode_label || 'Operating Mode'}
                  </h2>
                  <p className="text-sm text-muted-foreground mt-2 max-w-xl leading-relaxed">
                    {decision.mode_description}
                  </p>
                </div>
                {modeInfo && React.createElement(modeInfo.icon, { className: `h-10 w-10 ${cls.text} opacity-60 flex-shrink-0` })}
              </div>

              {decision.mode_reason && (
                <div className="mt-4 pt-4 border-t border-border">
                  <p className="text-xs text-muted-foreground leading-relaxed">{decision.mode_reason}</p>
                </div>
              )}

              {(decision.what_this_means || decision.what_this_does_not_mean) && (
                <div className="mt-4 grid grid-cols-1 md:grid-cols-2 gap-3">
                  {decision.what_this_means && (
                    <div className="rounded-lg border border-border bg-muted p-3">
                      <p className="text-xs uppercase tracking-wider text-muted-foreground mb-1">What this means</p>
                      <p className="text-xs text-foreground">{decision.what_this_means}</p>
                    </div>
                  )}
                  {decision.what_this_does_not_mean && (
                    <div className="rounded-lg border border-amber-500/15 bg-amber-500/5 p-3">
                      <p className="text-xs uppercase tracking-wider text-amber-800 mb-1">What this does not mean</p>
                      <p className="text-xs text-foreground">{decision.what_this_does_not_mean}</p>
                    </div>
                  )}
                </div>
              )}

              {decision.phase7_decision && (
                <div className="mt-3 flex items-center gap-2">
                  <span className="text-xs text-muted-foreground">Phase 7 decision:</span>
                  <span className={`px-2 py-0.5 rounded text-xs font-mono font-semibold ${cls.badge}`}>
                    {decision.phase7_decision}
                  </span>
                </div>
              )}
            </div>

            {/* ── Next responsible action ── */}
            <NextActionCard action={decision.next_responsible_action} modeColor={color} />

            <PrototypeReport report={decision.business_prototype_test_report} />

            {/* ── Evidence + Risk ── */}
            {((decision.evidence_basis?.length > 0) || (decision.risk_basis?.length > 0)) && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <EvidenceBasis items={decision.evidence_basis} />
                <RiskBasis items={decision.risk_basis} />
              </div>
            )}

            <ReadinessPanel readiness={decision.readiness} />

            {/* ── Launch-Readiness Certification Gate & 019-FAB Day-1 Handover ── */}
            <LaunchReadinessGateCard launchReadiness={launchReadiness} copy={copy} />
            <HandoverBundleCard
              copy={copy}
              bundlePreview={handoverPreview}
              exportingFormat={exportingHandover}
              onDownload={handleHandoverDownload}
              bundleErr={handoverErr}
            />

            {/* ── Mode switcher ── */}
            <div>
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-3">
                Available operating modes
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-4 gap-2">
                {Object.entries(MODE_META).map(([modeId, meta]) => {
                  const Icon = meta.icon
                  const isActive = activeMode === modeId
                  const isRecommended = decision.recommended_mode === modeId
                  const modeCls = COLOR_CLASSES[meta.color] || COLOR_CLASSES.slate
                  return (
                    <button
                      key={modeId}
                      onClick={() => loadRoadmapForMode(modeId)}
                      className={`
                        relative rounded-xl border p-3 text-left transition-all
                        ${isActive
                          ? `${modeCls.border} ${modeCls.bg}`
                          : 'border-border bg-muted hover:bg-muted'
                        }
                      `}
                    >
                      <Icon className={`h-4 w-4 mb-2 ${isActive ? modeCls.text : 'text-muted-foreground'}`} />
                      <p className={`text-xs font-semibold leading-tight ${isActive ? modeCls.text : 'text-muted-foreground'}`}>
                        {meta.label}
                      </p>
                      {isRecommended && (
                        <span className={`absolute top-1.5 right-1.5 px-1 text-xs rounded ${modeCls.badge}`}>★</span>
                      )}
                    </button>
                  )
                })}
              </div>
            </div>

            {/* ── Roadmap ── */}
            <div>
              <div className="flex items-center gap-3 mb-4">
                <Map className="h-5 w-5 text-muted-foreground" />
                <h2 className="text-base font-bold text-foreground">
                  30/60/90-Day Roadmap
                  {modeInfo && <span className={`ml-2 text-sm font-normal ${cls.text}`}>— {modeInfo.label}</span>}
                </h2>
                {loadingRoadmap && <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />}
              </div>

              {roadmap && (
                <div className="grid grid-cols-1 xl:grid-cols-3 gap-6 items-start">
                  <RoadmapPeriod
                    title="Days 0–30"
                    items={roadmap.days_0_30}
                    icon={Target}
                    color="emerald"
                  />
                  <RoadmapPeriod
                    title="Days 31–60"
                    items={roadmap.days_31_60}
                    icon={TrendingUp}
                    color="sky"
                  />
                  <RoadmapPeriod
                    title="Days 61–90"
                    items={roadmap.days_61_90}
                    icon={Rocket}
                    color="violet"
                  />
                </div>
              )}

              {!loadingRoadmap && !roadmap && (
                <div className="rounded-xl border border-border bg-muted p-6 text-center text-muted-foreground text-sm">
                  No roadmap available for this mode yet.
                </div>
              )}
            </div>

            {/* ── Export + links ── */}
            <div className="rounded-xl border border-border bg-muted p-5">
              <p className="text-xs font-semibold text-muted-foreground uppercase tracking-wider mb-4">Actions</p>
              <div className="flex flex-wrap gap-3">
                <Link
                  to="/action-center"
                  className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-muted border border-border text-sm text-foreground hover:bg-muted transition-colors"
                >
                  <Zap className="h-4 w-4 text-amber-800" />
                  Action Center
                  <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" />
                </Link>
                <Link
                  to="/venture-profile"
                  className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-muted border border-border text-sm text-foreground hover:bg-muted transition-colors"
                >
                  <BookOpen className="h-4 w-4 text-sky-400" />
                  Venture Profile
                  <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" />
                </Link>
                <Link
                  to="/evidence-ledger"
                  className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-muted border border-border text-sm text-foreground hover:bg-muted transition-colors"
                >
                  <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                  Evidence Ledger
                  <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" />
                </Link>
                <button
                  onClick={handleExport}
                  disabled={exporting}
                  className="flex items-center gap-2 px-4 py-2.5 rounded-xl bg-muted border border-border text-sm text-foreground hover:bg-muted transition-colors disabled:opacity-50"
                >
                  {exporting ? (
                    <Loader2 className="h-4 w-4 animate-spin text-muted-foreground" />
                  ) : (
                    <FileDown className="h-4 w-4 text-muted-foreground" />
                  )}
                  Export Package
                </button>
              </div>

              {exportData && (
                <div className="mt-4 rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-4">
                  <div className="flex items-center gap-2 mb-2">
                    <CheckCircle2 className="h-4 w-4 text-emerald-700" />
                    <p className="text-sm font-semibold text-emerald-700">Export package ready</p>
                  </div>
                  <p className="text-xs text-muted-foreground mb-3">
                    Generated {exportData.generated_at?.split('T')[0]}.
                    Contains venture summary, phase gates, deliverables, post-journey decision, roadmap, founder matrix, and evidence summary.
                  </p>
                  {exportData.artifacts?.length > 0 && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                      {exportData.artifacts.map(item => {
                        const labelColors = {
                          EXTERNAL_READY: 'text-emerald-700 bg-emerald-500/10 border-emerald-500/20',
                          INTERNAL_ONLY: 'text-sky-300 bg-sky-500/10 border-sky-500/20',
                          NEEDS_REVIEW: 'text-amber-800 bg-amber-500/10 border-amber-500/20',
                          STALE: 'text-primary bg-primary/10 border-primary/20',
                          BLOCKED: 'text-red-700 bg-red-500/10 border-red-500/20',
                        }
                        const badgeCls = labelColors[item.readiness_label] || 'text-muted-foreground bg-muted border-border'
                        return (
                          <div key={item.artifact_id} className="rounded-lg border border-border bg-background px-3 py-2.5 space-y-1.5">
                            <div className="flex items-start justify-between gap-2">
                              <p className="text-xs font-medium text-foreground leading-tight">{item.title}</p>
                              <span className={`shrink-0 text-xs font-semibold px-1.5 py-0.5 rounded border ${badgeCls}`}>
                                {item.readiness_label?.replace(/_/g, ' ')}
                              </span>
                            </div>
                            {item.readiness_reason && (
                              <p className="text-xs text-muted-foreground leading-relaxed">{item.readiness_reason}</p>
                            )}
                          </div>
                        )
                      })}
                    </div>
                  )}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
