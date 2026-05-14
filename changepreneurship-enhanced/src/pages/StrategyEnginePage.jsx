/**
 * StrategyEnginePage — Phase 3 Market Validity Report viewer
 * Renamed from /routing sidebar link
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../services/api'
import { useVentureState } from '../contexts/VentureStateContext'
import { BarChart3, Loader2, RefreshCw, ArrowRight, TrendingUp, AlertTriangle, CheckCircle2, XCircle, Info } from 'lucide-react'

// Evidence strength hierarchy (weakest → strongest, per CEO doc)
const EVIDENCE_HIERARCHY = [
  { key: 'BELIEF',     label: 'Belief',    color: 'bg-red-500',    text: 'text-red-400',    desc: 'Personal conviction without validation' },
  { key: 'OPINION',    label: 'Opinion',   color: 'bg-orange-500', text: 'text-orange-400', desc: 'Others agree but no real behavior tested' },
  { key: 'ANECDOTAL',  label: 'Anecdotal', color: 'bg-yellow-500', text: 'text-yellow-400', desc: 'A few informal observations' },
  { key: 'INDIRECT',   label: 'Indirect',  color: 'bg-cyan-500',   text: 'text-cyan-400',   desc: 'Secondary research (reports, studies)' },
  { key: 'DIRECT',     label: 'Direct',    color: 'bg-blue-500',   text: 'text-blue-400',   desc: 'Real conversations with target users' },
  { key: 'BEHAVIORAL', label: 'Behavioral',color: 'bg-emerald-500',text: 'text-emerald-400',desc: 'People actually took an action (paid, signed up, etc.)' },
]

const EVIDENCE_REC_STYLE = {
  PROCEED:                 { label: 'Evidence Sufficient',      color: 'text-emerald-400', bg: 'bg-emerald-500/10 border-emerald-500/20' },
  PROCEED_WITH_CAUTION:    { label: 'Proceed With Caution',     color: 'text-yellow-400',  bg: 'bg-yellow-500/10 border-yellow-500/20'  },
  MORE_VALIDATION_NEEDED:  { label: 'More Validation Needed',   color: 'text-orange-400',  bg: 'bg-orange-500/10 border-orange-500/20'  },
  INSUFFICIENT_EVIDENCE:   { label: 'Insufficient Evidence',    color: 'text-red-400',     bg: 'bg-red-500/10 border-red-500/20'        },
  NO_EVIDENCE:             { label: 'No Evidence Submitted',    color: 'text-red-400',     bg: 'bg-red-500/10 border-red-500/20'        },
}

function EvidenceQualityPanel({ evidenceScore }) {
  if (!evidenceScore) return null
  const breakdown = evidenceScore.breakdown || {}
  const total = evidenceScore.evidence_count || 0
  const rec = EVIDENCE_REC_STYLE[evidenceScore.recommendation] || EVIDENCE_REC_STYLE.NO_EVIDENCE

  // Warn if dominant evidence is weak
  const weakCount = (breakdown.BELIEF || 0) + (breakdown.OPINION || 0) + (breakdown.ANECDOTAL || 0)
  const strongCount = (breakdown.DIRECT || 0) + (breakdown.BEHAVIORAL || 0)
  const isWeakDominated = weakCount > strongCount && total > 0

  return (
    <div className="rounded-xl border border-white/8 bg-white/[0.02] p-5 space-y-4">
      <div className="flex items-center justify-between">
        <p className="text-xs font-bold text-slate-500 uppercase tracking-wider">Evidence Quality</p>
        <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${rec.bg} ${rec.color}`}>
          {rec.label}
        </span>
      </div>

      {/* Strength bar chart */}
      <div className="space-y-2">
        {EVIDENCE_HIERARCHY.map(({ key, label, color, text, desc }) => {
          const count = breakdown[key] || 0
          const pct = total > 0 ? Math.round((count / total) * 100) : 0
          return (
            <div key={key} className="flex items-center gap-3">
              <div className="w-20 shrink-0">
                <p className={`text-xs font-medium ${count > 0 ? text : 'text-slate-700'}`}>{label}</p>
              </div>
              <div className="flex-1 h-3 bg-slate-800 rounded-full overflow-hidden">
                {count > 0 && (
                  <div
                    className={`h-full rounded-full transition-all ${color}`}
                    style={{ width: `${pct}%`, opacity: 0.7 }}
                  />
                )}
              </div>
              <span className={`w-6 text-right text-xs ${count > 0 ? 'text-slate-400' : 'text-slate-700'}`}>
                {count}
              </span>
            </div>
          )
        })}
      </div>

      {/* Warning if evidence is weak-dominated */}
      {isWeakDominated && (
        <div className="flex items-start gap-2 p-3 rounded-lg bg-red-500/8 border border-red-500/15">
          <AlertTriangle className="h-4 w-4 text-red-400 shrink-0 mt-0.5" />
          <div>
            <p className="text-xs font-semibold text-red-400 mb-0.5">Evidence quality is low</p>
            <p className="text-xs text-slate-500 leading-relaxed">
              {weakCount} of {total} data points are belief, opinion, or anecdotal.
              Proceeding to Phase 4 with this evidence base creates a high risk of building the wrong product.
              Target at least 2–3 direct customer conversations.
            </p>
          </div>
        </div>
      )}

      {/* No strong evidence warning */}
      {!evidenceScore.has_behavioral && !evidenceScore.has_direct && total > 0 && (
        <div className="flex items-start gap-2 p-3 rounded-lg bg-orange-500/8 border border-orange-500/15">
          <Info className="h-4 w-4 text-orange-400 shrink-0 mt-0.5" />
          <p className="text-xs text-slate-400 leading-relaxed">
            No direct or behavioral evidence yet. Talk to actual potential users — secondary research and opinions are not enough to validate product-market fit.
          </p>
        </div>
      )}
    </div>
  )
}

function RoadmapPreview({ roadmap }) {
  if (!roadmap) return null
  const items = [
    ...(roadmap.days_0_30 || []),
    ...(roadmap.days_31_60 || []),
    ...(roadmap.days_61_90 || []),
  ].slice(0, 5)
  if (!items.length) return null
  return (
    <div className="rounded-xl border border-white/8 bg-white/[0.02] p-5">
      <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">Current Strategic Roadmap</p>
      <div className="space-y-3">
        {items.map((item, idx) => (
          <div key={item.id || idx} className="rounded-lg border border-white/8 bg-black/20 p-3">
            <div className="flex items-start gap-3">
              <span className="h-5 w-5 rounded-full bg-indigo-500/10 border border-indigo-500/20 text-indigo-300 text-[11px] flex items-center justify-center shrink-0">
                {idx + 1}
              </span>
              <div className="min-w-0">
                <p className="text-sm font-semibold text-white">{item.title}</p>
                {item.why && <p className="text-xs text-slate-400 leading-relaxed mt-1">{item.why}</p>}
                {item.strategic_objective && (
                  <p className="text-xs text-cyan-300/80 mt-2">Objective: {item.strategic_objective}</p>
                )}
                {item.concrete_output && (
                  <p className="text-xs text-indigo-300/80 mt-1">Output: {item.concrete_output}</p>
                )}
                {Array.isArray(item.action_steps) && item.action_steps.length > 0 && (
                  <p className="text-xs text-slate-400 mt-1">First action: {item.action_steps[0]}</p>
                )}
                {item.success_metric && (
                  <p className="text-xs text-emerald-300/80 mt-2">Success: {item.success_metric}</p>
                )}
                {item.decision_gate && (
                  <p className="text-xs text-amber-300/80 mt-1">Decision gate: {item.decision_gate}</p>
                )}
              </div>
            </div>
          </div>
        ))}
      </div>
      <Link to="/post-journey" className="inline-flex items-center gap-1.5 text-xs text-indigo-300 hover:underline mt-4">
        Open full Post-Journey Cockpit <ArrowRight className="h-3.5 w-3.5" />
      </Link>
    </div>
  )
}

function StrategyWarnings({ guidance }) {
  const warnings = guidance?.do_not_do_yet || []
  const pending = guidance?.pending_approvals || []
  const waiting = guidance?.waiting_items || []

  return (
    <div className="rounded-xl border border-rose-500/20 bg-rose-500/5 p-5">
      <p className="text-xs font-bold text-rose-300 uppercase tracking-wider mb-3">Do not do yet</p>
      {warnings.length ? (
        <div className="space-y-2">
          {warnings.slice(0, 4).map((warning, idx) => (
            <div key={idx} className="flex gap-2 text-xs text-slate-300">
              <AlertTriangle className="h-3.5 w-3.5 text-rose-300 mt-0.5 shrink-0" />
              <span>{typeof warning === 'string' ? warning : warning.reason || warning.title || JSON.stringify(warning)}</span>
            </div>
          ))}
        </div>
      ) : (
        <p className="text-xs text-slate-500">No strategic do-not-do warnings are active right now.</p>
      )}

      {(pending.length > 0 || waiting.length > 0) && (
        <div className="mt-4 grid grid-cols-1 sm:grid-cols-2 gap-2">
          {pending.length > 0 && (
            <Link to="/action-center" className="rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 hover:bg-amber-500/10">
              <p className="text-[10px] uppercase tracking-wider text-amber-300 mb-1">Pending approval</p>
              <p className="text-xs text-slate-300">{pending[0].title || `${pending.length} actions need approval`}</p>
            </Link>
          )}
          {waiting.length > 0 && (
            <Link to="/action-center" className="rounded-lg border border-sky-500/20 bg-sky-500/5 p-3 hover:bg-sky-500/10">
              <p className="text-[10px] uppercase tracking-wider text-sky-300 mb-1">Awaiting completion/outcome</p>
              <p className="text-xs text-slate-300">{waiting[0].title || `${waiting.length} actions need follow-up`}</p>
            </Link>
          )}
        </div>
      )}
    </div>
  )
}

function PostJourneyStrategyPanel({ decision, roadmap, guidance }) {
  const evidence = decision?.evidence_basis || []
  const risks = decision?.risk_basis || []
  const nextAction = decision?.next_responsible_action

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-cyan-500/25 bg-cyan-500/5 p-5">
        <div className="flex items-start gap-3">
          <BarChart3 className="h-5 w-5 text-cyan-300 mt-0.5 shrink-0" />
          <div>
            <p className="text-xs font-bold text-cyan-300 uppercase tracking-wider">Strategic Control Room</p>
            <h2 className="text-xl font-bold text-white mt-1">{decision.mode_label || 'Operating Mode'}</h2>
            <p className="text-sm text-slate-300 mt-2 leading-relaxed">{decision.mode_description}</p>
            {decision.mode_reason && <p className="text-xs text-slate-500 mt-3 leading-relaxed">{decision.mode_reason}</p>}
          </div>
        </div>
      </div>

      {nextAction && (
        <div className="rounded-xl border border-indigo-500/25 bg-indigo-500/5 p-5">
          <p className="text-xs font-bold text-indigo-300 uppercase tracking-wider mb-2">Decision the system is asking from you</p>
          <p className="text-base font-semibold text-white">{nextAction.title}</p>
          {nextAction.why_now && <p className="text-sm text-slate-300 mt-2">{nextAction.why_now}</p>}
          {nextAction.expected_effect && (
            <div className="mt-3 rounded-lg border border-emerald-500/15 bg-emerald-500/5 p-3">
              <p className="text-[10px] uppercase tracking-wider text-emerald-300 mb-1">Expected effect</p>
              <p className="text-xs text-slate-300">{nextAction.expected_effect}</p>
            </div>
          )}
          <div className="mt-4 flex flex-wrap gap-2">
            <Link to="/action-center" className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-indigo-500/15 border border-indigo-500/30 text-xs text-indigo-200 hover:bg-indigo-500/25">
              Approve or execute action <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            <Link to="/post-journey" className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-white/5 border border-white/10 text-xs text-slate-300 hover:bg-white/10">
              See full plan <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-5">
          <p className="text-xs font-bold text-emerald-300 uppercase tracking-wider mb-3">Evidence behind the current strategy</p>
          {evidence.length ? evidence.slice(0, 5).map((item, idx) => (
            <div key={idx} className="flex gap-2 mb-2 text-xs text-slate-300">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-300 mt-0.5 shrink-0" />
              <span>{item}</span>
            </div>
          )) : <p className="text-xs text-slate-500">No evidence basis available yet.</p>}
        </div>
        <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-5">
          <p className="text-xs font-bold text-amber-300 uppercase tracking-wider mb-3">Risks this strategy is trying to reduce</p>
          {risks.length ? risks.slice(0, 5).map((item, idx) => (
            <div key={idx} className="flex gap-2 mb-2 text-xs text-slate-300">
              <AlertTriangle className="h-3.5 w-3.5 text-amber-300 mt-0.5 shrink-0" />
              <span>{item}</span>
            </div>
          )) : <p className="text-xs text-slate-500">No active risk basis available.</p>}
        </div>
      </div>

      <StrategyWarnings guidance={guidance} />
      <RoadmapPreview roadmap={roadmap} />
    </div>
  )
}

export default function StrategyEnginePage() {
  const [report, setReport] = useState(null)
  const [decision, setDecision] = useState(null)
  const [roadmap, setRoadmap] = useState(null)
  const [guidance, setGuidance] = useState(null)
  const [loading, setLoading] = useState(true)
  const { phaseGates } = useVentureState()
  const phase3Gate = phaseGates?.market_research
  const phase3Done = phase3Gate?.status === 'VALIDATED_COMPLETE' ||
    phase3Gate?.compat_status === 'COMPLETED'
  // Note: DRAFT_COMPLETE does NOT unlock full strategy report — evidence validation required.

  useEffect(() => {
    async function load() {
      try {
        const decisionRes = await apiService.request('/v1/post-journey/decision')
        if (decisionRes.success && decisionRes.data?.journey_stage === 'POST_JOURNEY') {
          setDecision(decisionRes.data)
          const mode = decisionRes.data?.recommended_mode || 'operations'
          const roadmapRes = await apiService.request(`/v1/post-journey/roadmap?mode=${mode}`)
          if (roadmapRes.success) setRoadmap(roadmapRes.data?.roadmap || null)
          const guidanceRes = await apiService.request('/v1/venture/guidance')
          if (guidanceRes.success) setGuidance(guidanceRes.data?.guidance || null)
        }

        const phase3Res = await apiService.request('/v1/phase3/report')
        if (phase3Res.success) setReport(phase3Res.data?.report || null)
      } catch {
        // The page can still render the unlocked fallback states below.
      } finally {
        setLoading(false)
      }
    }
    load()
  }, [])

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="w-full max-w-[1500px] mx-auto px-4 sm:px-6 xl:px-8 py-8">
        <div className="flex items-center gap-3 mb-8">
          <div className="rounded-xl bg-blue-500/10 border border-blue-500/20 p-2.5">
            <BarChart3 className="h-5 w-5 text-blue-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Strategy Engine</h1>
            <p className="text-sm text-slate-500">Market validation insights and strategic roadmap</p>
          </div>
        </div>

        {loading ? (
          <div className="flex items-center gap-2 text-slate-600"><Loader2 className="h-5 w-5 animate-spin" /> Loading...</div>
        ) : decision?.journey_stage === 'POST_JOURNEY' ? (
          <PostJourneyStrategyPanel decision={decision} roadmap={roadmap} guidance={guidance} />
        ) : !report && !phase3Done ? (
          <div className="rounded-xl border border-white/8 bg-white/[0.03] p-8 text-center">
            <BarChart3 className="h-10 w-10 text-slate-700 mx-auto mb-3" />
            <p className="text-sm text-slate-500 mb-4">Complete Phase 3 to generate your Market Validity Report</p>
            <Link to="/assessment/market-research"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-blue-500/15 border border-blue-500/30 text-sm text-blue-300 hover:bg-blue-500/25">
              Go to Market Research <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        ) : !report && phase3Done ? (
          <div className="rounded-xl border border-yellow-500/20 bg-yellow-500/5 p-8 text-center">
            <Loader2 className="h-10 w-10 text-yellow-600 mx-auto mb-3 animate-spin" />
            <p className="text-sm text-yellow-400 font-medium mb-1">Generating your Market Validity Report…</p>
            <p className="text-xs text-slate-500 mb-4">Phase 3 is complete. Your report is being assembled from your assessment responses.</p>
            <button
              onClick={() => {
                setLoading(true)
                apiService.request('/v1/phase3/report').then(res => {
                  if (res.success) setReport(res.data?.report || null)
                }).catch(() => {}).finally(() => setLoading(false))
              }}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-yellow-500/15 border border-yellow-500/30 text-sm text-yellow-300 hover:bg-yellow-500/25"
            >
              <RefreshCw className="h-4 w-4" /> Retry
            </button>
          </div>
        ) : (
          <div className="space-y-6">
            {/* Overall validity score */}
            <div className={`rounded-xl border p-5 ${
              (report.validity_score || 0) >= 60 ? 'border-emerald-500/25 bg-emerald-500/5'
              : (report.validity_score || 0) >= 40 ? 'border-yellow-500/25 bg-yellow-500/5'
              : 'border-red-500/20 bg-red-500/5'
            }`}>
              <div className="flex items-center gap-3 mb-2">
                <TrendingUp className={`h-5 w-5 ${(report.validity_score || 0) >= 60 ? 'text-emerald-400' : (report.validity_score || 0) >= 40 ? 'text-yellow-400' : 'text-red-400'}`} />
                <span className="text-2xl font-bold text-white">{report.validity_score || 0}/100</span>
                <span className="text-sm text-slate-400">Market Validity Score</span>
              </div>
              {report.final_recommendation && (
                <p className={`text-xs font-bold uppercase tracking-wider mb-2 ${
                  report.final_recommendation === 'PROCEED_TO_PHASE4' ? 'text-emerald-400'
                  : report.final_recommendation === 'MORE_VALIDATION_NEEDED' ? 'text-yellow-400'
                  : 'text-red-400'
                }`}>
                  {report.final_recommendation.replace(/_/g, ' ')}
                </p>
              )}
              {report.verdict && <p className="text-sm text-slate-300">{report.verdict}</p>}
            </div>

            {/* Evidence quality — the critical CEO gap */}
            <EvidenceQualityPanel evidenceScore={report.evidence_score} />

            {/* Validation gaps */}
            {report.validation_gaps?.length > 0 && (
              <div className="rounded-xl border border-white/8 bg-white/[0.02] p-4">
                <p className="text-xs font-bold text-slate-500 uppercase tracking-wider mb-3">What's Missing</p>
                <ul className="space-y-2">
                  {report.validation_gaps.map((gap, i) => (
                    <li key={i} className="flex items-start gap-2">
                      <XCircle className="h-3.5 w-3.5 text-red-400 mt-0.5 shrink-0" />
                      <span className="text-xs text-slate-400">{gap}</span>
                    </li>
                  ))}
                </ul>
              </div>
            )}

            <Link to="/assessment/market-research"
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-sm text-slate-400 hover:text-white">
              Update Market Research <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        )}
      </div>
    </div>
  )
}
