/**
 * GraduationPage — Sprint P5
 * ===========================
 * Graduation checklist for founders who have completed all 7 phases.
 * Shows pass/fail per criterion and a "Graduated" banner when all pass.
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import apiService from '../services/api'
import {
  Trophy, CheckCircle2, XCircle, Loader2, RefreshCw,
  ArrowRight, GraduationCap, Target, Zap, AlertTriangle,
  ChevronDown, ChevronUp, Download,
} from 'lucide-react'

export default function GraduationPage() {
  const [data, setData] = useState(null)
  const [decision, setDecision] = useState(null)
  const [loading, setLoading] = useState(true)
  const [checking, setChecking] = useState(false)
  const [err, setErr] = useState('')
  const [showCriteria, setShowCriteria] = useState(false)

  async function load() {
    setLoading(true)
    const [res, decisionRes] = await Promise.all([
      apiService.request('/v1/venture/graduation-status'),
      apiService.request('/v1/post-journey/decision'),
    ])
    setLoading(false)
    if (res.success) setData(res.data)
    else setErr('Could not load graduation status.')
    if (decisionRes.success && decisionRes.data?.journey_stage === 'POST_JOURNEY') {
      setDecision(decisionRes.data)
    }
  }

  async function handleExport() {
    try {
      const res = await apiService.request('/v1/post-journey/export-package')
      if (!res.success) return
      const blob = new Blob([JSON.stringify(res.data, null, 2)], { type: 'application/json' })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `changepreneurship-export-${Date.now()}.json`
      a.click()
      URL.revokeObjectURL(url)
    } catch { /* silent — non-blocking */ }
  }

  async function evaluate() {
    setChecking(true)
    const res = await apiService.request('/v1/venture/graduate', { method: 'POST' })
    setChecking(false)
    if (res.success) setData(res.data)
    else setErr('Evaluation failed.')
  }

  useEffect(() => { load() }, [])

  const graduated = data?.graduated ?? false
  const passed = data?.passed ?? 0
  const total = data?.total ?? 10
  const criteria = data?.criteria ?? []

  return (
    <div className="min-h-screen bg-[#0a0a0f] text-white">
      <div className="max-w-2xl mx-auto px-4 py-10">

        {/* Header */}
        <div className="flex items-center gap-3 mb-8">
          <div className="rounded-xl bg-amber-500/10 border border-amber-500/20 p-2.5">
            <GraduationCap className="h-5 w-5 text-amber-400" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-white">Graduation Check</h1>
            <p className="text-sm text-slate-500">Validate you're ready to move into your post-journey operating mode</p>
          </div>
        </div>

        {/* Graduated banner */}
        {decision && (
          <div className="rounded-xl border border-indigo-500/30 bg-indigo-500/5 p-6 mb-8">
            <div className="flex items-start gap-3">
              <Trophy className="h-6 w-6 text-indigo-300 mt-0.5 shrink-0" />
              <div className="flex-1 min-w-0">
                <p className="text-xs font-semibold text-indigo-300 uppercase tracking-wider mb-1">
                  {decision.graduation_label || decision.graduation_status}
                </p>
                <h2 className="text-lg font-bold text-white">{decision.mode_label}</h2>
                <p className="text-sm text-slate-400 mt-2 leading-relaxed">{decision.mode_reason}</p>
                {decision.next_responsible_action && (
                  <div className="mt-4 rounded-lg border border-white/8 bg-white/[0.03] p-3">
                    <p className="text-[10px] uppercase tracking-wider text-slate-600 mb-1">Next responsible action</p>
                    <p className="text-sm font-semibold text-white">{decision.next_responsible_action.title}</p>
                    {decision.next_responsible_action.why_now && (
                      <p className="text-xs text-slate-400 mt-1">{decision.next_responsible_action.why_now}</p>
                    )}
                  </div>
                )}
                <div className="mt-4 flex flex-wrap gap-2">
                  <Link to="/post-journey" className="px-4 py-2 rounded-xl bg-indigo-500/20 border border-indigo-500/30 text-sm text-indigo-200 hover:bg-indigo-500/30 transition-colors">
                    Open Post-Journey Cockpit
                  </Link>
                  <Link to="/action-center" className="px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-sm text-slate-300 hover:bg-white/10 transition-colors">
                    Action Center
                  </Link>
                  {/* TASK-23: Export venture package (CEO §2.4) */}
                  <button
                    onClick={handleExport}
                    className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-white/5 border border-white/10 text-sm text-slate-300 hover:bg-white/10 transition-colors"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download venture package
                  </button>
                  {/* TASK-19: Pivot/Rejection path forward (CEO §2.5 rule 10) */}
                  {['PIVOT_REQUIRED', 'REJECTED_NOT_VIABLE_CURRENT_FORM'].includes(decision?.graduation_status) && (
                    <Link
                      to="/pivot-or-close"
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-amber-500/15 border border-amber-500/25 text-sm text-amber-300 hover:bg-amber-500/25 transition-colors"
                    >
                      See your path forward <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  )}
                </div>
              </div>
            </div>
          </div>
        )}

        {graduated && !decision && (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-6 mb-8">
            <div className="flex items-start gap-3">
              <Trophy className="h-6 w-6 text-amber-400 mt-0.5 shrink-0" />
              <div className="flex-1">
                <h2 className="text-base font-bold text-amber-300 mb-1">Graduation criteria met</h2>
                <p className="text-sm text-slate-400 mb-3">{passed}/{total} criteria passed. Loading your canonical operating decision…</p>
                <Link to="/post-journey"
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl bg-amber-500/20 border border-amber-500/30 text-sm text-amber-300 hover:bg-amber-500/30 transition-colors">
                  Open Post-Journey Cockpit <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </div>
            </div>
          </div>
        )}

        {/* Graduation criteria — collapsible secondary section when post-journey decision is available */}
        <div className="rounded-xl border border-white/8 bg-white/[0.02] overflow-hidden mb-4">
          <button
            onClick={() => setShowCriteria(v => !v)}
            className="w-full flex items-center gap-2 px-4 py-3 text-left hover:bg-white/[0.03] transition-colors"
          >
            <span className="text-xs font-semibold text-slate-400 flex-1">
              Graduation criteria
              {!loading && (
                <span className={`ml-2 font-bold ${
                  graduated ? 'text-emerald-400' : passed >= 5 ? 'text-amber-400' : 'text-red-400'
                }`}>{passed}/{total} passing</span>
              )}
            </span>
            <button onClick={(e) => { e.stopPropagation(); evaluate() }} disabled={checking}
              className="flex items-center gap-1 px-2 py-1 rounded text-[11px] text-slate-500 hover:text-slate-300 transition-colors mr-2"
              title="Re-evaluate criteria">
              {checking ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
            </button>
            {showCriteria
              ? <ChevronUp className="h-4 w-4 text-slate-600 shrink-0" />
              : <ChevronDown className="h-4 w-4 text-slate-600 shrink-0" />}
          </button>

          {showCriteria && (
            <div className="border-t border-white/5 px-4 pt-3 pb-4">
              {/* Progress bar */}
              {!loading && (
                <div className="w-full h-1.5 rounded-full bg-white/5 mb-4">
                  <div
                    className={`h-1.5 rounded-full transition-all duration-700 ${graduated ? 'bg-emerald-400' : passed >= 5 ? 'bg-amber-400' : 'bg-red-400'}`}
                    style={{ width: `${total > 0 ? (passed / total) * 100 : 0}%` }}
                  />
                </div>
              )}

              {err && (
                <div className="mb-4 p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-400">{err}</div>
              )}

              {loading ? (
                <div className="flex items-center gap-2 py-6 justify-center text-slate-600">
                  <Loader2 className="h-4 w-4 animate-spin" />
                  <span className="text-sm">Evaluating criteria…</span>
                </div>
              ) : (
                <div className="space-y-2">
                  {criteria.map(c => (
                    <div key={c.id} className={`rounded-lg border p-3 flex items-start gap-2.5 ${
                      c.passed
                        ? 'border-emerald-500/20 bg-emerald-500/5'
                        : 'border-red-500/15 bg-red-500/5'
                    }`}>
                      {c.passed
                        ? <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400 mt-0.5 shrink-0" />
                        : <XCircle className="h-3.5 w-3.5 text-red-400 mt-0.5 shrink-0" />}
                      <div className="flex-1 min-w-0">
                        <p className="text-xs font-semibold text-white mb-0.5">{c.label}</p>
                        <p className="text-[11px] text-slate-500 leading-relaxed">{c.description}</p>
                        {c.detail && (
                          <p className={`text-[11px] mt-0.5 font-medium ${c.passed ? 'text-emerald-400' : 'text-red-400'}`}>
                            {c.detail}
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Not yet graduated help */}
              {!loading && !graduated && (
                <div className="mt-4 pt-3 border-t border-white/5 flex flex-wrap gap-3">
                  <Link to="/evidence-ledger" className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1">
                    Add Evidence <ArrowRight className="h-3 w-3" />
                  </Link>
                  <Link to="/venture-profile" className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1">
                    Approve Deliverables <ArrowRight className="h-3 w-3" />
                  </Link>
                  <Link to="/action-center" className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1">
                    Record Action Outcomes <ArrowRight className="h-3 w-3" />
                  </Link>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
