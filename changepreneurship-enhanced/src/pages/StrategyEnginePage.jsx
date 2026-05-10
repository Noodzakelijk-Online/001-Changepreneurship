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

export default function StrategyEnginePage() {
  const [report, setReport] = useState(null)
  const [loading, setLoading] = useState(true)
  const { phaseGates } = useVentureState()
  const phase3Gate = phaseGates?.market_research
  const phase3Done = phase3Gate?.status === 'VALIDATED_COMPLETE' ||
    phase3Gate?.compat_status === 'COMPLETED'
  // Note: DRAFT_COMPLETE does NOT unlock full strategy report — evidence validation required.

  useEffect(() => {
    apiService.request('/v1/phase3/report').then(res => {
      if (res.success) setReport(res.data?.report || null)
    }).catch(() => {}).finally(() => setLoading(false))
  }, [])

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-3xl mx-auto px-4 py-10">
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
