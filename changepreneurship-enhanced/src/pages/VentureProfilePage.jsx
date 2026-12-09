/**
 * VentureProfilePage — Cross-phase synthesis hub
 * Shows the Founder Operating Matrix + all 7 phase deliverables.
 *
 * API: GET /api/v1/ventures/profile
 *      GET /api/v1/ventures/active
 */
import React, { useState, useEffect, useCallback, useRef } from 'react'
import { Link } from 'react-router'
import apiService from '../services/api'
import { downloadDeliverableExport } from '../services/deliverableExport.js'
import { READINESS_STATUS_LEGEND, readinessStatusLabel } from '../lib/readinessStatus.js'
import { useVentureState } from '../contexts/VentureStateContext'
import { useI18n } from '../contexts/I18nContext.jsx'
import VersionHistoryDrawer from '../components/VersionHistoryDrawer.jsx' // TASK-10
import EnablementPulseCard from '../components/venture/EnablementPulseCard.jsx'
import TelemetryOverviewStrip from '../components/venture/TelemetryOverviewStrip.jsx'
import ReadinessSankeyPanel from '../components/venture/ReadinessSankeyPanel.jsx'
import StichtingAnbiPanel from '../components/venture/StichtingAnbiPanel.jsx'
import { STATUS_ACCENT_HEX, buildThirteenDimensionStrip } from '../components/venture/telemetryMatrixState.js'
import {
  Loader2, RefreshCw, ArrowLeft, Brain, Lightbulb, Search,
  Building2, TestTube, Briefcase, Rocket,
  CheckCircle2, Lock, ChevronRight, Target, TrendingUp,
  AlertTriangle, Zap, Tag, BarChart3, ShieldAlert,
  ThumbsUp, RotateCcw, Download, FlaskConical, History, Sparkles,
  Share2, Copy, Check, Trash2, X,
} from 'lucide-react'

const STATUS_COLORS = {
  'Strong':     'bg-emerald-500/10 border-emerald-500/25 text-emerald-800',
  'Adequate':   'bg-sky-500/10 border-sky-500/25 text-sky-800',
  'Watch':      'bg-amber-500/10 border-amber-500/25 text-amber-800',
  'Soft Block': 'bg-orange-500/10 border-orange-500/25 text-orange-800',
  'Hard Block': 'bg-rose-500/10 border-rose-500/25 text-rose-800',
  'Hard Stop':  'bg-red-700/15 border-red-700/30 text-red-900',
  'Unknown':    'bg-slate-500/10 border-slate-500/20 text-slate-700',
}

// CEO §5 matrix dimensions: what each dimension tells the founder
const DIMENSION_INFO = {
  idea_clarity:        { label: 'Idea Clarity',         description: 'How clearly the problem, target user, and value proposition are defined.' },
  founder_idea_fit:    { label: 'Founder–Idea Fit',     description: 'How well this venture fits your skills, background, and personal motivation.' },
  founder_market_fit:  { label: 'Founder–Market Fit',   description: 'Whether you can access, understand, and reach the target market.' },
  market_validity:     { label: 'Market Validity',      description: 'Evidence that real demand exists for the solution in this market.' },
  business_model:      { label: 'Business Model',       description: 'Whether revenue logic, pricing, and route to sustainability are coherent.' },
  motivation_quality:  { label: 'Motivation',           description: 'Whether your motivation is durable, mission-aligned, and resilient to setbacks.' },
  financial_readiness: { label: 'Financial Readiness',  description: 'Whether you can safely absorb the financial risk of this venture path.' },
  time_capacity:       { label: 'Time & Capacity',      description: 'Whether you have enough available hours and schedule flexibility to execute.' },
  personal_stability:  { label: 'Personal Stability',   description: 'Stress, burnout signals, and life conditions that affect consistent execution.' },
  skills_experience:   { label: 'Skills & Experience',  description: 'Domain expertise, technical skill, and relevant execution history.' },
  evidence_quality:    { label: 'Evidence Quality',     description: 'Whether assumptions are backed by real-world validation rather than belief.' },
  network_mentorship:  { label: 'Network & Mentorship', description: 'Access to relevant contacts, advisors, customers, and support structures.' },
  legal_employment:    { label: 'Legal & Employment',   description: 'Employment restrictions, IP ownership, or legal constraints that affect the venture.' },
  health_energy:       { label: 'Health & Energy',      description: 'Physical and mental energy reserve available to sustain steady execution.' },
}

const PHASE_CONFIG = [
  { num: 1, key: 'phase1', icon: Brain,     color: 'indigo',  label: 'Self Discovery',       deliverable: 'Founder Readiness Profile',    path: '/assessment/self-discovery-assessment' },
  { num: 2, key: 'phase2', icon: Lightbulb, color: 'yellow',  label: 'Idea Discovery',        deliverable: 'Clarified Venture Concept',    path: '/assessment/idea-discovery' },
  { num: 3, key: 'phase3', icon: Search,    color: 'blue',    label: 'Market Research',       deliverable: 'Market Validity Report',       path: '/assessment/market-research' },
  { num: 4, key: 'phase4', icon: Building2, color: 'purple',  label: 'Business Pillars',      deliverable: 'Business Pillars Blueprint',   path: '/assessment/business-pillars-planning' },
  { num: 5, key: 'phase5', icon: TestTube,  color: 'pink',    label: 'Concept Testing',       deliverable: 'Concept Test Result',          path: '/assessment/product-concept-testing' },
  { num: 6, key: 'phase6', icon: Briefcase, color: 'emerald', label: 'Business Development',  deliverable: 'Venture Environment',          path: '/assessment/business-development' },
  { num: 7, key: 'phase7', icon: Rocket,    color: 'cyan',    label: 'Prototype Testing',     deliverable: 'Prototype Test Report',        path: '/assessment/business-prototype-testing' },
]

const ICON_COLOR = {
  indigo:  'text-primary bg-primary/10',
  yellow:  'text-amber-800 bg-yellow-500/10',
  blue:    'text-primary   bg-primary/10',
  purple:  'text-primary bg-primary/10',
  pink:    'text-primary   bg-primary/10',
  emerald: 'text-emerald-700 bg-emerald-500/10',
  cyan:    'text-primary   bg-primary/10',
}

const DELIVERABLE_STATUS_BADGE = {
  APPROVED:    'bg-emerald-500/10 border-emerald-500/20 text-emerald-700',
  DRAFT:       'bg-muted/10 border-border/20 text-muted-foreground',
  STALE:       'bg-amber-500/10 border-amber-500/20 text-amber-800',
  INVALIDATED: 'bg-red-500/10 border-red-500/20 text-red-700',
}

// Map PHASE_CONFIG.key → backend phase key used in deliverables API
const PHASE_KEY_MAP = {
  phase1: 'phase_1',
  phase2: 'phase_2',
  phase3: 'phase_3',
  phase4: 'phase_4',
  phase5: 'phase_5',
  phase6: 'phase_6',
  phase7: 'phase_7',
}

function StatusBadge({ label }) {
  const cls = STATUS_COLORS[label] || STATUS_COLORS.Unknown
  return (
    <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${cls}`}>
      {label || 'Unknown'}
    </span>
  )
}

// phaseProgress: { [phase_id]: { is_completed, progress_percentage } }
// PHASE_CONFIG.num → phase_id map for the progress API
const PHASE_NUM_TO_ID = {
  1: 'self_discovery',
  2: 'idea_discovery',
  3: 'market_research',
  4: 'business_pillars',
  5: 'product_concept_testing',
  6: 'business_development',
  7: 'business_prototype_testing',
}

function PhaseDeliverableCard({ phase, data, phaseProgress, ventureDeliverables, onDeliverableAction, onViewHistory, onShareCreated }) {
  const IconComp = phase.icon
  const iconCls = ICON_COLOR[phase.color] || ICON_COLOR.cyan
  const hasData = data && Object.keys(data).length > 0
  const phaseId = PHASE_NUM_TO_ID[phase.num]
  const progressInfo = phaseProgress?.[phaseId]
  // T1-fix: ONLY VALIDATED_COMPLETE unlocks trusted deliverable UI.
  // DRAFT_COMPLETE = form done but evidence still pending → not treated as done.
  // is_completed / progress_percentage are form-completion signals, NOT validation signals.
  const assessmentDone = progressInfo?.status === 'VALIDATED_COMPLETE'

  // Sprint P2: deliverable status from venture state
  const backendKey = PHASE_KEY_MAP[phase.key]
  const dlvInfo = ventureDeliverables?.[backendKey] || {}
  const dlvStatus = dlvInfo.status  // APPROVED | DRAFT | STALE | INVALIDATED
  const [actioning, setActioning] = useState(null)
  const [exportError, setExportError] = useState(null)
  const [exportingFormat, setExportingFormat] = useState(null)
  const [sharing, setSharing] = useState(false)
  const [sharedUrl, setSharedUrl] = useState('')

  async function handleApprove() {
    setActioning('approve')
    // P0-4: Must send approval_confirmed: true — backend requires explicit confirmation
    const res = await apiService.request(`/v1/deliverables/${backendKey}/approve`, {
      method: 'POST',
      body: JSON.stringify({
        approval_confirmed: true,
        approval_note: 'User approved this deliverable as current internal truth',
      }),
    })
    setActioning(null)
    if (res.success) onDeliverableAction?.()
  }

  async function handleRegenerate() {
    setActioning('regen')
    const res = await apiService.request(`/v1/deliverables/${backendKey}/regenerate`, { method: 'POST' })
    setActioning(null)
    if (res.success) onDeliverableAction?.()
  }

  async function handleExport(format) {
    setExportError(null)
    setExportingFormat(format)
    const requestSession = apiService.captureSession()
    try {
      const result = await downloadDeliverableExport({
        apiService,
        backendKey,
        format,
      })
      if (!result.success && !result.stale && apiService.isSessionCurrent(requestSession)) {
        setExportError(result.error || 'Unable to export this deliverable.')
      }
    } catch {
      if (apiService.isSessionCurrent(requestSession)) {
        setExportError('Unable to export this deliverable. Please retry.')
      }
    } finally {
      setExportingFormat(null)
    }
  }

  async function handleShareLink() {
    setExportError(null)
    setSharing(true)
    try {
      const res = await apiService.post(`/v1/deliverables/${backendKey}/share-links`, { expires_in_days: 14 })
      if (res.success && res.data?.share_link?.share_path) {
        const fullUrl = `${window.location.origin}${res.data.share_link.share_path}`
        setSharedUrl(fullUrl)
        if (navigator.clipboard?.writeText) {
          navigator.clipboard.writeText(fullUrl).catch(() => null)
        }
        onShareCreated?.()
      } else {
        setExportError(res.error || 'Unable to create share link.')
      }
    } catch {
      setExportError('Unable to create share link.')
    } finally {
      setSharing(false)
    }
  }

  return (
    <div className={`rounded-xl border p-4 ${hasData || assessmentDone ? 'cp-telemetry-card' : 'border-border bg-transparent opacity-60'}`}>
      <div className="flex items-start gap-3">
        <div className={`rounded-lg p-2 shrink-0 ${iconCls}`}>
          <IconComp className="h-4 w-4" />
        </div>
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1 flex-wrap">
            <span className="text-[11px] font-mono uppercase tracking-wider text-primary font-semibold">PHASE 0{phase.num}</span>
            <span className="text-sm font-medium text-foreground">{phase.deliverable}</span>
            {dlvStatus && (
              <span className={`text-xs font-bold px-1.5 py-0.5 rounded-full border uppercase ml-auto ${DELIVERABLE_STATUS_BADGE[dlvStatus] || DELIVERABLE_STATUS_BADGE.DRAFT}`}>
                {dlvStatus}
              </span>
            )}
            {!dlvStatus && (
              hasData
                ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700 ml-auto shrink-0" />
                : assessmentDone
                ? <CheckCircle2 className="h-3.5 w-3.5 text-primary/70 ml-auto shrink-0" />
                : <Lock className="h-3.5 w-3.5 text-muted-foreground ml-auto shrink-0" />
            )}
          </div>
          {hasData ? (
            <PhaseDataPreview phase={phase} data={data} />
          ) : assessmentDone ? (
            <div className="flex items-center gap-2">
              <span className="text-xs text-primary">Assessment complete</span>
              <span className="text-xs text-muted-foreground">·</span>
              <Link to={phase.path} className="text-xs text-muted-foreground hover:text-foreground underline underline-offset-2">
                Review <ChevronRight className="h-3 w-3 inline" />
              </Link>
            </div>
          ) : (
            <div className="flex items-center gap-2">
              <p className="text-xs text-muted-foreground">Not completed yet.</p>
              <Link to={phase.path} className="text-xs text-primary hover:text-primary underline underline-offset-2">
                Start <ChevronRight className="h-3 w-3 inline" />
              </Link>
            </div>
          )}

          {/* Sprint P2: Approve / Regenerate / Export buttons */}
          {(hasData || assessmentDone) && (
            <div className="mt-2.5 flex flex-wrap items-center gap-2">
              {dlvStatus !== 'APPROVED' && (
                <button onClick={handleApprove} disabled={actioning === 'approve'}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-500/10 border border-emerald-500/20 text-xs text-emerald-700 hover:bg-emerald-500/20 disabled:opacity-40 transition-colors">
                  {actioning === 'approve' ? <Loader2 className="h-3 w-3 animate-spin" /> : <ThumbsUp className="h-3 w-3" />}
                  Approve
                </button>
              )}
              {(dlvStatus === 'STALE' || dlvStatus === 'INVALIDATED') && (
                <button onClick={handleRegenerate} disabled={actioning === 'regen'}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-500/10 border border-amber-500/20 text-xs text-amber-800 hover:bg-amber-500/20 disabled:opacity-40 transition-colors">
                  {actioning === 'regen' ? <Loader2 className="h-3 w-3 animate-spin" /> : <RotateCcw className="h-3 w-3" />}
                  Regenerate
                </button>
              )}
              <button type="button" onClick={() => handleExport('pdf')} disabled={Boolean(exportingFormat)}
                className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-primary/10 border border-primary/25 text-xs text-primary hover:bg-primary/20 disabled:opacity-40 transition-colors">
                {exportingFormat === 'pdf' ? <Loader2 className="h-3 w-3 animate-spin" /> : <Download className="h-3 w-3" />}
                PDF
              </button>
              <button type="button" onClick={() => handleExport('html')} disabled={Boolean(exportingFormat)}
                className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-muted border border-border text-xs text-muted-foreground hover:text-foreground hover:bg-muted/80 disabled:opacity-40 transition-colors">
                {exportingFormat === 'html' ? <Loader2 className="h-3 w-3 animate-spin" /> : <Download className="h-3 w-3" />}
                HTML
              </button>
              {/* Area 2: evidence basis link for phases 3+ */}
              {phase.num >= 3 && (
                <Link to={`/evidence-ledger?phase=${phase.num}`}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-primary/5 border border-primary/10 text-xs text-primary hover:text-primary hover:bg-primary/10 transition-colors">
                  <FlaskConical className="h-3 w-3" />
                  Evidence basis
                </Link>
              )}
              {/* TASK-07: Venture Environment deep-link for Phase 6 */}
              {phase.num === 6 && (
                <Link to="/venture-environment"
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-primary/10 border border-primary/20 text-xs text-primary hover:bg-primary/20 transition-colors">
                  <Building2 className="h-3 w-3" />
                  View Environment
                </Link>
              )}
              {/* TASK-10: Version History */}
              {onViewHistory && (
                <button onClick={onViewHistory}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-muted border border-border text-xs text-muted-foreground hover:text-foreground hover:bg-muted transition-colors">
                  <History className="h-3 w-3" />
                  History
                </button>
              )}
              {hasData && (
                <button type="button" onClick={handleShareLink} disabled={sharing}
                  className="flex items-center gap-1 px-2.5 py-1 rounded-lg bg-primary/10 border border-primary/20 text-xs text-primary hover:bg-primary/20 disabled:opacity-40 transition-colors">
                  {sharing ? <Loader2 className="h-3 w-3 animate-spin" /> : <Share2 className="h-3 w-3" />}
                  Share link
                </button>
              )}
            </div>
          )}
          {sharedUrl && (
            <div className="mt-2 rounded-lg border border-emerald-500/20 bg-emerald-500/5 px-2.5 py-1.5 text-xs text-emerald-700 flex items-center justify-between gap-2">
              <span className="truncate font-mono">{sharedUrl}</span>
              <span className="shrink-0 font-semibold">14-day read-only link copied</span>
            </div>
          )}
          {exportError && <p className="mt-2 text-xs text-rose-300" role="alert">{exportError}</p>}
        </div>
      </div>
    </div>
  )
}

function PhaseDataPreview({ phase, data }) {
  const { t } = useI18n()
  switch (phase.num) {
    case 1: return (
      <div className="space-y-1.5 mt-1">
        {data.recommended_route && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground">Route:</span>
            <span className={`text-xs font-bold px-1.5 py-0.5 rounded-full border ${
              data.recommended_route === 'CONTINUE' ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700'
              : data.recommended_route === 'PAUSE' ? 'bg-yellow-500/10 border-yellow-500/20 text-amber-800'
              : 'bg-red-500/10 border-red-500/20 text-red-700'
            }`}>{data.recommended_route}</span>
          </div>
        )}
        {data.founder_type && <p className="text-xs text-muted-foreground">Founder Type: <span className="text-foreground">{data.founder_type}</span></p>}
        {data.overall_readiness_level != null && <p className="text-xs text-muted-foreground">Readiness Level: <span className="text-foreground">{data.overall_readiness_level}/5</span></p>}
      </div>
    )
    case 2: return (
      <div className="space-y-1 mt-1">
        {data.problem_statement && <p className="text-xs text-foreground leading-relaxed line-clamp-2">{data.problem_statement}</p>}
        {data.target_user_hypothesis && <p className="text-xs text-muted-foreground">For: <span className="text-foreground">{data.target_user_hypothesis}</span></p>}
        {data.value_proposition && <p className="text-xs text-muted-foreground">Value: <span className="text-foreground">{data.value_proposition}</span></p>}
        {data.venture_type && <p className="text-xs text-muted-foreground">Type: {data.venture_type}</p>}
        {data.sector && (
          <div className="rounded-md border border-primary/20 bg-primary/5 p-2">
            <p className="text-xs text-foreground">{data.sector_label || data.sector.replaceAll('_', ' ')}</p>
            {data.sector_support_tier && <p className="mt-1 text-[11px] text-primary">Launch support tier {data.sector_support_tier}</p>}
            {data.sector_support_guidance && <p className="mt-1 text-[10px] leading-relaxed text-muted-foreground">{data.sector_support_guidance}</p>}
            {data.sector_professional_review_required && (
              <p role="note" className="mt-2 rounded border border-amber-500/25 bg-amber-500/10 px-2 py-1.5 text-[11px] leading-relaxed text-amber-800">
                {t('ventureProfile.sectorReview.caution')}
              </p>
            )}
          </div>
        )}
        {data.assumptions?.length > 0 && (
          <details className="pt-1">
            <summary className="cursor-pointer text-xs text-amber-700 font-medium">{data.assumptions.length} assumptions to test</summary>
            <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-muted-foreground">
              {data.assumptions.map((assumption) => (
                <li key={assumption.id || assumption.claim}>{assumption.claim || assumption.text}</li>
              ))}
            </ul>
          </details>
        )}
        {data.open_questions?.length > 0 && (
          <details className="pt-1">
            <summary className="cursor-pointer text-xs text-muted-foreground">{data.open_questions.length} open questions</summary>
            <ul className="mt-1 list-disc space-y-1 pl-4 text-xs text-muted-foreground">
              {data.open_questions.map((question) => (
                <li key={question.id || question.question}>{question.question || question.text}</li>
              ))}
            </ul>
          </details>
        )}
      </div>
    )
    case 3: return (
      <div className="space-y-1 mt-1">
        {data.validity_score != null && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground">Validity Score:</span>
            <span className={`text-sm font-bold ${data.validity_score >= 60 ? 'text-emerald-700' : data.validity_score >= 40 ? 'text-amber-800' : 'text-red-700'}`}>
              {data.validity_score}/100
            </span>
          </div>
        )}
        {data.verdict && <p className="text-xs text-muted-foreground">Verdict: <span className="text-foreground">{data.verdict}</span></p>}
        {data.recommendation && <p className="text-xs text-muted-foreground line-clamp-2">{data.recommendation}</p>}
      </div>
    )
    case 4: {
      const blueprint = data.blueprint_data || {}
      const financialModel = blueprint.financial_model || { status: 'NOT_PROVIDED' }
      const currency = new Intl.NumberFormat(undefined, { style: 'currency', currency: 'EUR', maximumFractionDigits: 0 })
      const blueprintSections = [
        ['Venture model', blueprint.venture_model_summary],
        ['Customer and funder map', blueprint.customer_funder_map],
        ['Value proposition', blueprint.value_proposition],
        ['Business model', blueprint.business_model],
        ['Pricing and funding assumptions', blueprint.pricing_funding_assumptions],
        ['Cost and margin logic', blueprint.cost_margin_logic],
        ['Delivery model', blueprint.delivery_model],
        ['Market positioning', blueprint.market_positioning],
        ['Operations', blueprint.operational_requirements],
        ['Legal and ethical notes', blueprint.legal_ethical_notes],
        ['Success metrics', blueprint.core_metrics],
        ['Major risks', blueprint.major_risks],
      ].filter(([, value]) => typeof value === 'string' && value.trim())
      return (
      <div className="space-y-2 mt-1">
        {data.coherence_score != null && <p className="text-xs text-muted-foreground">Coherence Score: <span className="text-foreground font-semibold">{data.coherence_score}/100</span></p>}
        {data.ready_for_concept_testing != null && (
          <p className="text-xs text-muted-foreground">Ready to test: <span className={data.ready_for_concept_testing ? 'text-emerald-700' : 'text-amber-800'}>{data.ready_for_concept_testing ? 'Yes' : 'Not yet'}</span></p>
        )}
        <div className="rounded-lg border border-emerald-500/20 bg-emerald-500/5 p-3">
          <p className="text-xs font-medium text-emerald-700">Financial outlook</p>
          {financialModel.status === 'COMPUTED' ? (
            <>
              <div className="mt-2 grid gap-2 sm:grid-cols-2">
                <p className="text-[11px] text-muted-foreground">Break-even: <span className="text-foreground font-medium">{financialModel.break_even_year ? `Year ${financialModel.break_even_year}` : 'Not reached in 3 years'}</span></p>
                <p className="text-[11px] text-muted-foreground">Estimated runway: <span className="text-foreground font-medium">{financialModel.estimated_runway_months == null ? 'No Year 1 operating burn projected' : `${financialModel.estimated_runway_months} months`}</span></p>
              </div>
              <div className="mt-2 overflow-x-auto">
                <table className="w-full min-w-[480px] text-left text-[10px]">
                  <thead className="text-muted-foreground"><tr><th className="py-1">Year</th><th>Revenue</th><th>Costs</th><th>Operating result</th><th>Margin</th></tr></thead>
                  <tbody>{financialModel.projections?.map((year) => (
                    <tr key={year.year} className="border-t border-border text-foreground">
                      <th scope="row" className="py-1.5 font-medium">{year.year}</th>
                      <td>{currency.format(year.revenue)}</td><td>{currency.format(year.costs)}</td>
                      <td className={year.operating_profit >= 0 ? 'text-emerald-700' : 'text-amber-800'}>{currency.format(year.operating_profit)}</td>
                      <td>{year.operating_margin_percent == null ? '—' : `${year.operating_margin_percent}%`}</td>
                    </tr>
                  ))}</tbody>
                </table>
              </div>
              <p className="mt-2 text-[10px] leading-relaxed text-muted-foreground">Indicative planning estimate. {financialModel.runway_method}</p>
            </>
          ) : (
            <p className="mt-1 text-[11px] text-muted-foreground">Not calculated yet — add all structured venture financial inputs in Phase 4. Personal runway is not used.</p>
          )}
        </div>
        {blueprintSections.length > 0 && (
          <details className="rounded-lg border border-border bg-muted/40 p-3">
            <summary className="cursor-pointer text-xs font-medium text-primary">View Business Pillars Blueprint</summary>
            <dl className="mt-3 grid gap-3 sm:grid-cols-2">
              {blueprintSections.map(([label, value]) => (
                <div key={label} className="min-w-0 rounded-md border border-border/60 bg-card/70 p-2.5">
                  <dt className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">{label}</dt>
                  <dd className="mt-1 whitespace-pre-wrap break-words text-xs leading-relaxed text-foreground">{value}</dd>
                </div>
              ))}
              {blueprint.market_validity_context && (
                <div className="sm:col-span-2 rounded-md border border-border/60 bg-card/70 p-2.5">
                  <dt className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Market validity context</dt>
                  <dd className="mt-1 text-xs leading-relaxed text-foreground">{blueprint.market_validity_context}</dd>
                </div>
              )}
            </dl>
            {blueprint.risk_register?.length > 0 && (
              <div className="mt-3 space-y-2">
                <h3 className="text-[10px] font-semibold uppercase tracking-wide text-muted-foreground">Structured risk register</h3>
                {blueprint.risk_register.map((risk, index) => (
                  <div key={`${risk.risk}-${index}`} className="grid gap-2 rounded-md border border-amber-500/20 bg-amber-500/5 p-2.5 sm:grid-cols-[1fr_auto]">
                    <div>
                      <p className="text-xs text-foreground">{risk.risk}</p>
                      {risk.mitigation && <p className="mt-1 text-[10px] text-muted-foreground">Mitigation: {risk.mitigation}</p>}
                    </div>
                    <p className="text-[10px] text-amber-800">Likelihood {risk.likelihood}/5 · Impact {risk.impact}/5</p>
                  </div>
                ))}
              </div>
            )}
          </details>
        )}
      </div>
      )
    }
    case 5: return (
      <div className="space-y-1 mt-1">
        {data.adoption_signal && <p className="text-xs text-muted-foreground">Adoption Signal: <span className="text-foreground font-medium">{data.adoption_signal}</span></p>}
        {data.decision && <p className="text-xs text-muted-foreground">Decision: <span className="text-foreground">{data.decision}</span></p>}
      </div>
    )
    case 6: return (
      <div className="space-y-1 mt-1">
        {data.readiness_score != null && <p className="text-xs text-muted-foreground">Readiness: <span className="text-foreground">{data.readiness_score}/100</span></p>}
        {data.decision && <p className="text-xs text-muted-foreground">Decision: <span className="text-foreground">{data.decision}</span></p>}
      </div>
    )
    case 7: return (
      <div className="space-y-1 mt-1">
        {data.scale_score != null && (
          <div className="flex items-center gap-2">
            <span className="text-xs text-muted-foreground">Scale Score:</span>
            <span className={`text-sm font-bold ${data.scale_score >= 60 ? 'text-emerald-700' : data.scale_score >= 40 ? 'text-amber-800' : 'text-red-700'}`}>
              {data.scale_score}/100
            </span>
          </div>
        )}
        {data.decision && <p className="text-xs text-muted-foreground">{data.decision?.replace(/_/g, ' ')}</p>}
      </div>
    )
    default: return null
  }
}

function AudienceBlueprintExportCard({ entityTrack = 'COMMERCIAL' }) {
  const [target, setTarget] = useState(entityTrack === 'STICHTING' ? 'GRANT_PROPOSAL' : 'INVESTOR_PITCH_DECK')
  const [branding, setBranding] = useState('NO_BRANDING')
  const [brandName, setBrandName] = useState('')
  const [exportingFormat, setExportingFormat] = useState(null)
  const [exportError, setExportError] = useState(null)

  useEffect(() => {
    if (entityTrack === 'STICHTING') {
      setTarget('GRANT_PROPOSAL')
    }
  }, [entityTrack])

  const TARGETS = [
    { value: 'INVESTOR_PITCH_DECK', label: 'Investor Pitch Deck & Brief' },
    { value: 'BANK_BUSINESS_PLAN', label: 'Bank Business Plan' },
    { value: 'MENTOR_BRIEF', label: 'Mentor Brief' },
    {
      value: 'GRANT_PROPOSAL',
      label: entityTrack === 'STICHTING'
        ? 'Grant Proposal & Stichting ANBI Beleidsplan'
        : 'Grant & Subsidy Proposal',
    },
    { value: 'COFOUNDER_BRIEF', label: 'Co-Founder Alignment Brief' },
    { value: 'PARTNER_PROPOSAL', label: 'Strategic Partner Proposal' },
  ]

  const handleExport = async (format) => {
    setExportError(null)
    setExportingFormat(format)
    try {
      const res = await downloadDeliverableExport({
        apiService,
        backendKey: `audience/${target.toLowerCase()}`,
        format,
        queryParams: {
          branding,
          brand_name: brandName,
        },
      })
      if (!res.success && !res.stale) {
        setExportError(res.error || `Unable to export ${format.toUpperCase()}.`)
      }
    } catch {
      setExportError(`Unable to export ${format.toUpperCase()}.`)
    } finally {
      setExportingFormat(null)
    }
  }

  return (
    <div className="cp-telemetry-card mb-8 rounded-xl p-5" data-testid="audience-blueprint-export-card">
      <div className="flex items-center gap-2 mb-2">
        <Sparkles className="h-5 w-5 text-primary" />
        <h2 className="text-sm font-semibold text-foreground">Startup Blueprint & Stakeholder Briefs</h2>
        <span className="ml-auto text-[10px] font-bold px-2 py-0.5 rounded-full border border-primary/30 bg-primary/10 text-primary uppercase">Audience Engine</span>
      </div>
      <p className="text-xs text-muted-foreground mb-4 leading-relaxed">
        Export tailored startup blueprints formatted specifically for external stakeholders—banks, investors, mentors, grants, or co-founders—using your validated venture foundations and financial projections.
      </p>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 mb-4">
        <div>
          <label className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground block mb-1">Target Stakeholder</label>
          <select value={target} onChange={e => setTarget(e.target.value)} className="w-full rounded-lg bg-card border border-border px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:ring-1 focus:ring-primary">
            {TARGETS.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
          </select>
        </div>
        <div>
          <label className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground block mb-1">Branding Mode</label>
          <select value={branding} onChange={e => setBranding(e.target.value)} className="w-full rounded-lg bg-card border border-border px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:ring-1 focus:ring-primary">
            <option value="NO_BRANDING">Standard (Platform)</option>
            <option value="CO_BRANDED">Co-Branded (Partner)</option>
            <option value="WHITE_LABEL">White-Label (Executive)</option>
          </select>
        </div>
        {branding !== 'NO_BRANDING' && (
          <div>
            <label className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground block mb-1">
              {branding === 'CO_BRANDED' ? 'Partner / Program Name' : 'Client / Recipient Name'}
            </label>
            <input
              type="text"
              value={brandName}
              onChange={e => setBrandName(e.target.value)}
              placeholder="e.g. Accelerator or Bank Name"
              maxLength={120}
              className="w-full rounded-lg bg-card border border-border px-2.5 py-1.5 text-xs text-foreground focus:outline-none focus:ring-1 focus:ring-primary"
            />
          </div>
        )}
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <button
          type="button"
          onClick={() => handleExport('pdf')}
          disabled={Boolean(exportingFormat)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-primary text-white text-xs font-medium hover:bg-primary/90 disabled:opacity-50 transition-colors"
        >
          {exportingFormat === 'pdf' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
          Download PDF
        </button>
        <button
          type="button"
          onClick={() => handleExport('html')}
          disabled={Boolean(exportingFormat)}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-border bg-card text-xs font-medium text-foreground hover:bg-muted disabled:opacity-50 transition-colors"
        >
          {exportingFormat === 'html' ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
          Download HTML
        </button>
        {exportError && <p className="text-xs text-rose-400 ml-2" role="alert">{exportError}</p>}
      </div>
    </div>
  )
}

function DeliverableShareLinksCard({ refreshToken }) {
  const [links, setLinks] = useState([])
  const [loadingLinks, setLoadingLinks] = useState(true)
  const [revokingId, setRevokingId] = useState(null)
  const [error, setError] = useState('')

  const loadLinks = useCallback(async () => {
    setLoadingLinks(true)
    try {
      const res = await apiService.get('/v1/deliverables/share-links')
      if (res.success) {
        setLinks(res.data?.share_links || [])
        setError('')
      } else {
        setError(res.error || 'Could not load share links.')
      }
    } catch {
      setError('Could not load share links.')
    } finally {
      setLoadingLinks(false)
    }
  }, [])

  useEffect(() => {
    loadLinks()
  }, [loadLinks, refreshToken])

  async function handleRevoke(link) {
    const linkId = link.id
    setRevokingId(linkId)
    setError('')
    try {
      const res = await apiService.delete(`/v1/deliverables/share-links/${linkId}`)
      if (res.success) {
        setLinks(prev => prev.map(item => (
          item.id === linkId ? { ...item, revoked_at: res.data?.share_link?.revoked_at || new Date().toISOString() } : item
        )))
      } else {
        setError(res.error || 'Could not revoke share link.')
      }
    } catch {
      setError('Could not revoke share link.')
    } finally {
      setRevokingId(null)
    }
  }

  const activeLinks = links.filter(l => !l.revoked_at)

  return (
    <div className="cp-telemetry-card mb-8 rounded-xl p-5 space-y-3">
      <div className="flex items-center justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-foreground flex items-center gap-2">
            <Share2 className="h-4 w-4 text-primary" />
            Active Read-Only Share Links
          </h2>
          <p className="text-xs text-muted-foreground mt-0.5">
            Time-bounded deliverable snapshots (/share/...) you can revoke anytime.
          </p>
        </div>
      </div>

      {error && <p role="alert" className="text-xs text-red-700">{error}</p>}

      {loadingLinks ? (
        <div className="text-xs text-muted-foreground flex items-center gap-2">
          <Loader2 className="h-3.5 w-3.5 animate-spin" /> Loading share links…
        </div>
      ) : activeLinks.length === 0 ? (
        <p className="text-xs text-muted-foreground">
          No active share links. Click “Share link” on any completed Phase Deliverable below to generate a read-only URL.
        </p>
      ) : (
        <div className="space-y-2">
          {activeLinks.map(link => (
            <div key={link.id} className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-muted/40 px-3 py-2 text-xs">
              <div>
                <span className="font-semibold text-foreground">{link.title}</span>
                <span className="text-muted-foreground ml-2">
                  {link.view_count || 0} view{link.view_count === 1 ? '' : 's'}
                  {link.expires_at ? ` · expires ${String(link.expires_at).slice(0, 10)}` : ''}
                </span>
              </div>
              <button
                type="button"
                disabled={revokingId === link.id}
                onClick={() => handleRevoke(link)}
                className="inline-flex items-center gap-1 rounded-lg border border-red-500/30 bg-red-500/10 px-2.5 py-1 text-xs font-medium text-red-700 hover:bg-red-500/20 disabled:opacity-40"
              >
                <Trash2 className="h-3 w-3" />
                {revokingId === link.id ? 'Revoking…' : 'Revoke'}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function VentureProfilePage() {
  const [profile, setProfile]             = useState(() => {
    const cached = apiService.peekCache?.('/v1/ventures/profile')
    return cached?.success ? cached.data : null
  })
  const [venture, setVenture]             = useState(() => {
    const cached = apiService.peekCache?.('/v1/ventures/active')
    return cached?.success ? (cached.data?.venture || null) : null
  })
  const [loading, setLoading]             = useState(() => !apiService.peekCache?.('/v1/ventures/profile')?.success)
  const [err, setErr]                     = useState('')
  const [historyPhase, setHistoryPhase]   = useState(null) // TASK-10
  const [shareRefreshToken, setShareRefreshToken] = useState(0)
  const [enablementHealth, setEnablementHealth] = useState(null)
  const [selectedMatrixLevel, setSelectedMatrixLevel] = useState(null)
  const [inspectedDimKey, setInspectedDimKey] = useState(null)
  const [ventureTree, setVentureTree] = useState(null)
  const [persistedTrackInfo, setPersistedTrackInfo] = useState({ entity_track: null, legal_form: null })
  const { ventureState, deliverables: ventureDeliverables, phaseGates, refresh: refreshVentureState } = useVentureState()

  const [refreshing, setRefreshing]       = useState(false)
  const hasLoadedRef                      = useRef(Boolean(profile))

  const load = useCallback(async (refresh = false) => {
    if (refresh) setRefreshing(true)
    else if (!hasLoadedRef.current) setLoading(true)

    const [profileRes, ventureRes, formationRes] = await Promise.allSettled([
      apiService.request('/v1/ventures/profile'),
      apiService.request('/v1/ventures/active'),
      apiService.get('/v1/venture/formation-checklist'),
    ])

    if (profileRes.status === 'fulfilled' && profileRes.value.success) {
      hasLoadedRef.current = true
      setProfile(profileRes.value.data)
    } else {
      setErr('Could not load venture profile. Complete Phase 1 to generate your profile.')
    }
    if (ventureRes.status === 'fulfilled' && ventureRes.value.success) {
      setVenture(ventureRes.value.data?.venture || null)
    }
    if (formationRes.status === 'fulfilled' && formationRes.value.success) {
      const fData = formationRes.value.data || {}
      setPersistedTrackInfo({
        entity_track: fData.persisted_entity_track || null,
        legal_form: fData.persisted_legal_form || null,
      })
    }
    apiService.getVentureTree().then(treeRes => {
      if (treeRes?.success && treeRes.data) setVentureTree(treeRes.data)
    }).catch(() => null)
    setLoading(false)
    setRefreshing(false)
  }, [])

  useEffect(() => { load() }, [load])

  if (loading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center">
        <Loader2 className="h-6 w-6 text-muted-foreground animate-spin" />
      </div>
    )
  }

  const founderMatrix = ventureState?.founder_matrix || null
  const matrix    = founderMatrix || {}
  const phases    = profile?.deliverables || {}
  const patternTags   = matrix.pattern_tags || []
  const operatingRec  = matrix.operating_recommendation || ''
  const route         = matrix.recommended_route || ''
  const dimensions    = matrix.dimensions || {}
  const thirteenStrip = buildThirteenDimensionStrip(dimensions, DIMENSION_INFO)
  const visibleDimensions = Object.entries(dimensions).filter(([, dim]) => (
    selectedMatrixLevel === null || dim?.level === selectedMatrixLevel
  ))
  const inspectedDim = inspectedDimKey ? dimensions[inspectedDimKey] : null
  const inspectedInfo = inspectedDimKey ? (DIMENSION_INFO[inspectedDimKey] || { label: inspectedDimKey.replace(/_/g, ' '), description: '' }) : null
  // Build a map: dimension_key → blocker for quick lookup
  const blockersByDim = {}
  ;(matrix.active_blockers || []).forEach(b => {
    if (b.dimension) blockersByDim[b.dimension] = b
  })

  const resolvedLegalForm = venture?.legal_form || persistedTrackInfo.legal_form || null
  const resolvedEntityTrack =
    venture?.entity_track
    || persistedTrackInfo.entity_track
    || ((resolvedLegalForm === 'stichting' || resolvedLegalForm === 'stichting_anbi' || venture?.venture_type === 'NONPROFIT')
      ? 'STICHTING'
      : 'COMMERCIAL')
  const isStichtingVenture = resolvedEntityTrack === 'STICHTING'

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="w-full max-w-[1500px] mx-auto px-4 sm:px-6 xl:px-8 py-6">

        {/* Telemetry Header */}
        <div className="cp-telemetry-card rounded-2xl px-5 py-4 mb-6 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <div className="rounded-xl bg-primary/15 border border-primary/30 p-2.5 shrink-0">
              <Target className="h-5 w-5 text-primary" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 text-[11px] font-mono uppercase tracking-wider text-emerald-700 font-semibold">
                  <span className="h-2 w-2 rounded-full bg-emerald-500 cp-pulse-dot" />
                  Live Telemetry
                </span>
                {venture?.venture_type && (
                  <span className="text-[11px] font-mono text-muted-foreground">
                    · {venture.venture_type} · {venture.status}
                  </span>
                )}
              </div>
              <h1 className="text-xl font-bold text-foreground truncate">Venture Profile</h1>
              <p className="text-xs text-muted-foreground">Cross-phase synthesis of your entire journey</p>
            </div>
          </div>
          <button
            type="button" aria-label="Refresh venture profile"
            onClick={() => load(true)}
            disabled={refreshing}
            className="cp-icon-button"
          >
            <RefreshCw className={`h-4 w-4 ${refreshing ? 'animate-spin' : ''}`} />
          </button>
        </div>

        {err && (
          <div className="mb-6 p-4 rounded-xl bg-muted border border-border text-sm text-muted-foreground">
            {err}
            <div className="mt-3">
              <Link to="/assessment/self-discovery-assessment" className="text-primary hover:text-primary underline underline-offset-2 text-sm">
                Start Phase 1 →
              </Link>
            </div>
          </div>
        )}

        {/* Top 5 Telemetry KPI Cards */}
        <TelemetryOverviewStrip
          founderMatrix={founderMatrix}
          enablementHealth={enablementHealth}
          venture={venture}
          deliverables={phases}
        />

        {/* Active Venture */}
        {venture && (
          <div className="cp-telemetry-card mb-6 rounded-xl p-4">
            <p className="text-xs font-bold text-muted-foreground uppercase tracking-widest mb-1">Active Venture</p>
            <p className="text-sm font-medium text-foreground">{venture.idea_clarified || venture.idea_raw || 'Unnamed venture'}</p>
            {venture.venture_type && <p className="text-xs text-muted-foreground mt-0.5">{venture.venture_type} · {venture.status}</p>}
          </div>
        )}

        {/* Operating recommendation */}
        {operatingRec && !operatingRec.startsWith('Canonical') && (
          <div className="cp-telemetry-card mb-6 rounded-xl border-primary/30 p-4">
            <div className="flex items-start gap-2.5">
              <Zap className="h-4 w-4 text-primary mt-0.5 shrink-0" />
              <div>
                <p className="text-xs font-semibold text-primary mb-1">Operating Recommendation</p>
                <p className="text-sm text-foreground leading-relaxed">{operatingRec}</p>
                {route && route !== 'CONTINUE' && (
                  <span className={`mt-2 inline-block text-xs font-bold px-2 py-0.5 rounded-full border ${
                    route === 'PAUSE'  ? 'bg-yellow-500/10  border-yellow-500/20  text-amber-800'
                    : 'bg-red-500/10 border-red-500/20 text-red-700'
                  }`}>{route}</span>
                )}
              </div>
            </div>
          </div>
        )}

        {/* Longitudinal Human Enablement & Sustainment Cockpit */}
        <EnablementPulseCard
          onHealthLoaded={setEnablementHealth}
          onPulseSaved={() => { load(true); refreshVentureState(); }}
        />

        {/* Founder Operating Matrix */}
        {Object.keys(dimensions).length > 0 && (
          <div id="operating-matrix" className="mb-8 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-foreground flex items-center gap-1.5">
                <BarChart3 className="h-4 w-4 text-primary" />
                Founder Operating Matrix
              </h2>
              <span className="text-xs text-muted-foreground">Score out of 100 · click a status tier to filter or Inspect for details</span>
            </div>

            {/* Canonical 0-indexed interactive legend */}
            <div className="grid grid-cols-2 sm:grid-cols-3 xl:grid-cols-6 gap-1.5" aria-label="Founder readiness status legend">
              {READINESS_STATUS_LEGEND.map(({ level, label, className }) => {
                const active = selectedMatrixLevel === level
                return (
                  <button
                    key={level}
                    type="button"
                    aria-pressed={active}
                    onClick={() => setSelectedMatrixLevel(active ? null : level)}
                    className={`text-left text-[11px] px-2.5 py-1.5 rounded-lg border transition-all ${className} ${
                      active ? 'ring-2 ring-primary' : 'hover:opacity-90'
                    }`}
                  >
                    <strong>{level}: {label}</strong>
                  </button>
                )
              })}
            </div>

            {/* 12-col Split: Sankey (5 cols) + Synchronized Telemetry Cards (7 cols) */}
            <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
              <div className="xl:col-span-5">
                <ReadinessSankeyPanel
                  dimensions={dimensions}
                  selectedLevel={selectedMatrixLevel}
                  onSelectLevel={setSelectedMatrixLevel}
                />
              </div>

              <div className="xl:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-3">
                {visibleDimensions.length === 0 ? (
                  <div className="cp-telemetry-card sm:col-span-2 rounded-xl p-6 text-center space-y-2">
                    <p className="text-sm font-medium text-foreground">No assessed dimensions match the selected status tier.</p>
                    <button
                      type="button"
                      onClick={() => setSelectedMatrixLevel(null)}
                      className="text-xs font-semibold text-primary hover:underline"
                    >
                      Show all assessed dimensions
                    </button>
                  </div>
                ) : (
                  visibleDimensions.map(([key, dim]) => {
                    const blocker = blockersByDim[key]
                    const statusLabel = dim?.status_label || readinessStatusLabel(dim?.level)
                    const info = DIMENSION_INFO[key] || { label: key.replace(/_/g, ' '), description: '' }
                    const score = dim?.score
                    const accentHex = STATUS_ACCENT_HEX[statusLabel] || STATUS_ACCENT_HEX.Unknown
                    const arcLen = score != null ? (Math.max(0, Math.min(100, score)) / 100) * 101 : 0
                    const evidenceBasis = Array.isArray(dim?.evidence_basis) && dim.evidence_basis.length > 0
                      ? dim.evidence_basis
                      : ['Venture State, phase deliverables, and evidence ledger signals']
                    return (
                      <div key={key} className="cp-telemetry-card cp-kpi-tile rounded-xl px-3.5 py-3 flex flex-col justify-between gap-2">
                        <div className="cp-kpi-accent" style={{ backgroundColor: accentHex }} />
                        <div>
                          <div className="flex items-center justify-between gap-2 mb-1.5">
                            <span className="text-xs font-semibold text-foreground">{info.label}</span>
                            <StatusBadge label={statusLabel} />
                          </div>

                          {score != null && (
                            <div className="flex items-center gap-3 mb-2">
                              <svg viewBox="0 0 80 44" className="w-14 h-8 shrink-0" aria-hidden="true">
                                <path d="M 8 38 A 32 32 0 0 1 72 38" fill="none" className="stroke-border" strokeWidth="6" strokeLinecap="round" />
                                <path
                                  d="M 8 38 A 32 32 0 0 1 72 38"
                                  fill="none"
                                  stroke={accentHex}
                                  strokeWidth="6"
                                  strokeLinecap="round"
                                  strokeDasharray={`${arcLen.toFixed(1)} 110`}
                                />
                              </svg>
                              <div className="flex-1 space-y-1">
                                <div className="flex items-baseline justify-between">
                                  <span className="text-base font-extrabold text-foreground leading-none">{score}</span>
                                  <span className="text-[11px] font-mono text-muted-foreground">/ 100</span>
                                </div>
                                <div className="h-1.5 rounded-full bg-muted overflow-hidden">
                                  <div className="h-full rounded-full transition-all" style={{ width: `${score}%`, backgroundColor: accentHex }} />
                                </div>
                              </div>
                            </div>
                          )}

                          {info.description && (
                            <p className="text-xs text-muted-foreground leading-snug">{info.description}</p>
                          )}
                          {dim?.meaning && (
                            <p className="text-xs text-foreground mt-1.5 leading-snug">{dim.meaning}</p>
                          )}
                          {dim?.impact_on_route && (
                            <p className="text-xs text-primary mt-1 leading-snug">
                              Route impact: {dim.impact_on_route}
                            </p>
                          )}
                          {dim?.recommended_action && (
                            <p className="text-xs text-emerald-700 mt-1 leading-snug">
                              Next action: {dim.recommended_action}
                            </p>
                          )}
                          <p className="text-xs text-muted-foreground mt-1 leading-snug">
                            Evidence: {evidenceBasis.slice(0, 2).join(', ')}
                          </p>
                          {blocker?.reason && (
                            <p className="text-xs text-primary mt-1 leading-snug">⚠ {blocker.reason}</p>
                          )}
                          {blocker?.unlock_condition && (
                            <p className="text-xs text-muted-foreground mt-0.5 leading-snug">
                              Unlock: {blocker.unlock_condition}
                            </p>
                          )}
                        </div>

                        <div className="pt-1.5 border-t border-border/60 flex justify-end">
                          <button
                            type="button"
                            onClick={() => setInspectedDimKey(key)}
                            aria-label={`Inspect ${info.label}`}
                            className="text-xs font-semibold text-primary hover:underline"
                          >
                            Inspect →
                          </button>
                        </div>
                      </div>
                    )
                  })
                )}
              </div>
            </div>

            {/* 13-Dimension Coverage Heat Strip */}
            <div className="cp-telemetry-card rounded-xl p-4 space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-semibold text-foreground">13-Dimension Capability Coverage</p>
                <span className="text-xs text-muted-foreground">Live T0→Tn dimensions + Phase 3–4 expansion slots</span>
              </div>
              <div className="grid grid-cols-2 sm:grid-cols-4 lg:grid-cols-7 gap-2">
                {thirteenStrip.map(slot => (
                  <div key={slot.key} className="cp-telemetry-subcard rounded-lg p-2.5 space-y-1">
                    <div className="text-[11px] font-semibold text-foreground truncate">{slot.label}</div>
                    <div className="flex items-center justify-between gap-1">
                      <span className="text-xs font-bold text-foreground">{slot.score != null ? slot.score : '—'}</span>
                      <StatusBadge label={slot.assessed ? slot.statusLabel : 'Unknown'} />
                    </div>
                    <div className="text-[10px] font-mono text-muted-foreground">{slot.cadence}</div>
                  </div>
                ))}
              </div>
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
                  isWarn ? 'bg-primary/10 text-primary border-primary/20'
                         : 'bg-emerald-500/10 text-emerald-700 border-emerald-500/20'
                }`}>
                  <Tag className="h-2.5 w-2.5" />
                  {tag}
                </span>
              )
            })}
          </div>
        )}

        {/* P7-1: Founder Operating Matrix — overlay classification */}
        {founderMatrix && (
          <div className="cp-telemetry-card mb-8 rounded-xl p-4">
            <div className="flex items-center gap-2 mb-3">
              <Brain className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold text-foreground">Founder Type Overlay</h2>
              <span className={`ml-auto text-xs font-bold px-1.5 py-0.5 rounded-full border uppercase ${
                founderMatrix.confidence === 'HIGH'   ? 'bg-emerald-500/10 border-emerald-500/20 text-emerald-700' :
                founderMatrix.confidence === 'MEDIUM' ? 'bg-yellow-500/10 border-yellow-500/20 text-amber-800' :
                                                        'bg-muted border-border text-muted-foreground'
              }`}>{founderMatrix.confidence} confidence</span>
            </div>

            {/* Primary overlay */}
            {founderMatrix.overlay_details?.[founderMatrix.primary_overlay] && (
              <div className="mb-3 rounded-lg border border-primary/20 bg-primary/5 px-3 py-2">
                <p className="text-xs font-semibold text-primary">
                  {founderMatrix.overlay_details[founderMatrix.primary_overlay].label}
                </p>
                <p className="text-xs text-muted-foreground mt-0.5 leading-snug">
                  {founderMatrix.overlay_details[founderMatrix.primary_overlay].description}
                </p>
              </div>
            )}

            {/* Secondary overlays */}
            {founderMatrix.secondary_overlays?.length > 0 && (
              <div className="flex flex-wrap gap-1.5 mb-3">
                {founderMatrix.secondary_overlays.map(o => (
                  <span key={o} className="text-xs px-2 py-0.5 rounded-full border border-border bg-muted text-muted-foreground">
                    {founderMatrix.overlay_details?.[o]?.label || o}
                  </span>
                ))}
              </div>
            )}

            {/* Modifiers */}
            {(founderMatrix.routing_modifiers?.length > 0 || founderMatrix.safety_modifiers?.length > 0) && (
              <div className="mt-2 pt-2 border-t border-border flex flex-wrap gap-1.5">
                {founderMatrix.routing_modifiers?.map(m => (
                  <span key={m} className="text-xs px-1.5 py-0.5 rounded-full border border-primary/20 bg-primary/5 text-primary">
                    {m.replace(/_/g, ' ')}
                  </span>
                ))}
                {founderMatrix.safety_modifiers?.map(m => (
                  <span key={m} className="text-xs px-1.5 py-0.5 rounded-full border border-primary/20 bg-primary/5 text-primary">
                    {m.replace(/_/g, ' ')}
                  </span>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Dual-Axis Blueprint & Safety Ladder Summary */}
        {ventureTree && (
          <div className="cp-telemetry-card rounded-2xl p-4 mb-5" data-testid="profile-blueprint-card">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-2.5">
                <Target className="h-4 w-4 text-primary" aria-hidden="true" />
                <div>
                  <h2 className="text-sm font-semibold text-foreground">
                    Dual-Axis Venture Blueprint ({ventureTree.safety_ladder?.current_tier || 'N1'})
                  </h2>
                  <p className="text-xs text-muted-foreground">
                    Track A: {ventureTree.summary?.founder_completion_pct || 0}% · Track B: {ventureTree.summary?.business_completion_pct || 0}% · {ventureTree.active_failure_warnings?.length || 0} active guardrails
                  </p>
                </div>
              </div>
              <Link
                to="/venture-blueprint"
                className="text-xs font-semibold text-primary hover:underline underline-offset-2"
              >
                Open Master Blueprint →
              </Link>
            </div>
          </div>
        )}

        {/* Stichting ANBI Beleidsplan & Social-Impact KPI Scorecard */}
        {isStichtingVenture && (
          <div className="mb-8 space-y-3" data-testid="stichting-profile-card">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-foreground flex items-center gap-2">
                <Building2 className="h-4 w-4 text-teal-700" />
                Stichting ANBI Beleidsplan & Social-Impact KPI Scorecard
              </h2>
              <Link
                to="/startup-toolkit"
                className="text-xs font-semibold text-teal-700 hover:underline underline-offset-2"
              >
                Open Stichting & ANBI Toolkit →
              </Link>
            </div>
            <StichtingAnbiPanel
              legalForm={resolvedLegalForm === 'stichting' ? 'stichting' : 'stichting_anbi'}
              sectionFilter="all"
              compact
              ventureName={venture?.idea_clarified || venture?.idea_raw || ''}
            />
          </div>
        )}

        {/* Audience-Tailored Startup Blueprint Suite */}
        <AudienceBlueprintExportCard entityTrack={resolvedEntityTrack} />

        {/* Read-only share links */}
        <DeliverableShareLinksCard refreshToken={shareRefreshToken} />

        {/* Phase deliverables */}
        <div>
          <h2 className="text-sm font-semibold text-muted-foreground mb-3">Phase Deliverables</h2>
          <div className="space-y-3">
            {PHASE_CONFIG.map(phase => (
              <PhaseDeliverableCard
                key={phase.key}
                phase={phase}
                data={phases[phase.key] || {}}
                phaseProgress={phaseGates}
                ventureDeliverables={ventureDeliverables}
                onDeliverableAction={() => { load(true); refreshVentureState(); }}
                onViewHistory={phase.num <= 6 ? () => setHistoryPhase(phase.num) : undefined} // TASK-10
                onShareCreated={() => setShareRefreshToken(n => n + 1)}
              />
            ))}
          </div>
        </div>

      </div>

      {/* TASK-10: Version History Drawer */}
      <VersionHistoryDrawer
        phaseNum={historyPhase}
        open={historyPhase !== null}
        onClose={() => setHistoryPhase(null)}
      />

      {/* Slide-Over Dimension Inspector Drawer */}
      {inspectedDimKey && inspectedDim && inspectedInfo && (
        <div
          className="fixed inset-0 z-50 bg-black/60 backdrop-blur-[1px] flex justify-end"
          onClick={e => { if (e.target === e.currentTarget) setInspectedDimKey(null) }}
        >
          <aside
            role="dialog"
            aria-modal="true"
            aria-label={`${inspectedInfo.label} Inspector`}
            className="cp-telemetry-card w-full max-w-md h-full overflow-y-auto border-l border-border p-5 space-y-4 shadow-2xl"
          >
            <div className="flex items-center justify-between border-b border-border pb-3">
              <div>
                <p className="text-[11px] font-mono uppercase text-primary">Dimension Inspector</p>
                <h3 className="text-base font-bold text-foreground">{inspectedInfo.label}</h3>
              </div>
              <button
                type="button"
                aria-label="Close inspector"
                onClick={() => setInspectedDimKey(null)}
                className="cp-icon-button"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="cp-telemetry-subcard rounded-xl p-4 flex items-center justify-between">
              <div>
                <p className="text-xs text-muted-foreground">Score</p>
                <p className="text-2xl font-extrabold text-foreground">
                  {inspectedDim.score != null ? `${inspectedDim.score}/100` : '—'}
                </p>
              </div>
              <StatusBadge label={inspectedDim.status_label || readinessStatusLabel(inspectedDim.level)} />
            </div>

            {inspectedInfo.description && (
              <div className="cp-telemetry-subcard rounded-xl p-3.5 text-xs space-y-1">
                <p className="font-semibold text-foreground">What this measures</p>
                <p className="text-muted-foreground leading-relaxed">{inspectedInfo.description}</p>
              </div>
            )}

            {inspectedDim.meaning && (
              <div className="cp-telemetry-subcard rounded-xl p-3.5 text-xs space-y-1">
                <p className="font-semibold text-primary">Diagnostic Reading</p>
                <p className="text-foreground leading-relaxed">{inspectedDim.meaning}</p>
              </div>
            )}

            {inspectedDim.impact_on_route && (
              <div className="cp-telemetry-subcard rounded-xl p-3.5 text-xs space-y-1">
                <p className="font-semibold text-amber-700">Impact on Venture Route</p>
                <p className="text-muted-foreground leading-relaxed">{inspectedDim.impact_on_route}</p>
              </div>
            )}

            {inspectedDim.recommended_action && (
              <div className="cp-telemetry-subcard rounded-xl p-3.5 text-xs space-y-1">
                <p className="font-semibold text-emerald-700">Next Action</p>
                <p className="text-foreground leading-relaxed">{inspectedDim.recommended_action}</p>
              </div>
            )}

            {blockersByDim[inspectedDimKey]?.unlock_condition && (
              <div className="rounded-xl border border-rose-500/30 bg-rose-500/10 p-3.5 text-xs space-y-1">
                <p className="font-semibold text-rose-700">Unlock Condition</p>
                <p className="text-foreground leading-relaxed">{blockersByDim[inspectedDimKey].unlock_condition}</p>
              </div>
            )}
          </aside>
        </div>
      )}
    </div>
  )
}
