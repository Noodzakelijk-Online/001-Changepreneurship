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
} from 'lucide-react'

export default function GraduationPage() {
  const [data, setData] = useState(null)
  const [decision, setDecision] = useState(null)
  const [loading, setLoading] = useState(true)
  const [checking, setChecking] = useState(false)
  const [err, setErr] = useState('')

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
                </div>
              </div>
            </div>
          </div>
        )}

        {graduated && !decision && (
          <div className="rounded-xl border border-amber-500/30 bg-amber-500/5 p-6 mb-8 text-center">
            <Trophy className="h-10 w-10 text-amber-400 mx-auto mb-3" />
            <h2 className="text-lg font-bold text-amber-300 mb-1">Congratulations — You've Graduated!</h2>
            <p className="text-sm text-slate-400 mb-4">{passed}/{total} criteria met. You are ready for your post-journey operating mode.</p>
            <div className="flex flex-wrap gap-2 justify-center">
              {['continue', 'pivot', 'pause', 'stop', 'scale'].map(mode => (
                <Link key={mode} to={`/mode/${mode}`}
                  className="px-4 py-2 rounded-xl bg-amber-500/20 border border-amber-500/30 text-sm text-amber-300 hover:bg-amber-500/30 transition-colors capitalize">
                  {mode} Mode
                </Link>
              ))}
            </div>
          </div>
        )}

        {/* Progress bar */}
        {!loading && (
          <div className="rounded-xl border border-white/8 bg-white/[0.02] p-4 mb-6">
            <div className="flex items-center justify-between mb-2">
              <span className="text-sm font-semibold text-white">{passed}/{total} criteria passing</span>
              <button onClick={evaluate} disabled={checking}
                className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-indigo-500/20 border border-indigo-500/30 text-xs text-indigo-300 hover:bg-indigo-500/30 disabled:opacity-40 transition-colors">
                {checking ? <Loader2 className="h-3 w-3 animate-spin" /> : <RefreshCw className="h-3 w-3" />}
                Re-evaluate
              </button>
            </div>
            <div className="w-full h-2 rounded-full bg-white/5">
              <div
                className={`h-2 rounded-full transition-all duration-700 ${graduated ? 'bg-amber-400' : passed >= 5 ? 'bg-indigo-400' : 'bg-red-400'}`}
                style={{ width: `${total > 0 ? (passed / total) * 100 : 0}%` }}
              />
            </div>
          </div>
        )}

        {err && (
          <div className="mb-6 p-3 rounded-xl bg-red-500/10 border border-red-500/20 text-sm text-red-400">{err}</div>
        )}

        {loading ? (
          <div className="flex items-center gap-2 py-12 justify-center text-slate-600">
            <Loader2 className="h-5 w-5 animate-spin" />
            <span className="text-sm">Evaluating criteria...</span>
          </div>
        ) : (
          <div className="space-y-3">
            {criteria.map(c => (
              <div key={c.id} className={`rounded-xl border p-4 flex items-start gap-3 ${
                c.passed
                  ? 'border-emerald-500/20 bg-emerald-500/5'
                  : 'border-red-500/15 bg-red-500/5'
              }`}>
                {c.passed
                  ? <CheckCircle2 className="h-4 w-4 text-emerald-400 mt-0.5 shrink-0" />
                  : <XCircle className="h-4 w-4 text-red-400 mt-0.5 shrink-0" />}
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold text-white mb-0.5">{c.label}</p>
                  <p className="text-xs text-slate-400 leading-relaxed">{c.description}</p>
                  {c.detail && (
                    <p className={`text-xs mt-1 font-medium ${c.passed ? 'text-emerald-400' : 'text-red-400'}`}>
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
          <div className="mt-8 rounded-xl border border-white/8 bg-white/[0.02] p-4">
            <div className="flex items-center gap-2 mb-3">
              <Target className="h-4 w-4 text-indigo-400" />
              <span className="text-sm font-semibold text-white">Complete remaining criteria</span>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link to="/evidence-ledger" className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1">
                Add Evidence <ArrowRight className="h-3 w-3" />
              </Link>
              <span className="text-slate-600">·</span>
              <Link to="/venture-profile" className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1">
                Approve Deliverables <ArrowRight className="h-3 w-3" />
              </Link>
              <span className="text-slate-600">·</span>
              <Link to="/action-center" className="text-xs text-indigo-400 hover:text-indigo-300 flex items-center gap-1">
                Record Action Outcomes <ArrowRight className="h-3 w-3" />
              </Link>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
