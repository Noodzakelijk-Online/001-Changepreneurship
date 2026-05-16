/**
 * ClosurePivotPage — TASK-19
 * CEO §2.4, §2.5 rule 10: "Platform must never say 'no' without explaining 'what next'."
 * Route: /pivot-or-close
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import {
  Lightbulb, Package, TrendingUp, ListChecks, ArrowRight,
  RefreshCw, AlertTriangle,
} from 'lucide-react'
import apiService from '../services/api'

export default function ClosurePivotPage() {
  const [plan, setPlan] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)

  useEffect(() => {
    ;(async () => {
      try {
        const res = await apiService.request('/v1/post-journey/closure-plan', { method: 'POST' })
        if (res.success) {
          setPlan(res.data)
        } else {
          setError(res.data?.error || 'Could not load closure plan.')
        }
      } catch {
        setError('Failed to load plan.')
      } finally {
        setLoading(false)
      }
    })()
  }, [])

  if (loading) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center">
        <RefreshCw className="h-6 w-6 text-slate-500 animate-spin" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="min-h-screen bg-black flex items-center justify-center px-4">
        <div className="text-center max-w-md">
          <AlertTriangle className="h-8 w-8 text-amber-400 mx-auto mb-3" />
          <p className="text-slate-400 text-sm mb-4">{error}</p>
          <Link to="/dashboard" className="text-cyan-400 text-sm hover:underline">Back to dashboard</Link>
        </div>
      </div>
    )
  }

  const isPivot = plan?.graduation_status === 'PIVOT_REQUIRED'

  return (
    <div className="min-h-screen bg-black text-white">
      <div className="max-w-3xl mx-auto px-4 py-10 space-y-8">
        {/* Header */}
        <div>
          <p className="text-xs font-semibold text-amber-400 uppercase tracking-wider mb-2">
            {isPivot ? 'Pivot Required' : 'Idea Not Viable — Current Form'}
          </p>
          <h1 className="text-2xl font-bold text-white leading-snug">
            This path isn't working — yet.{' '}
            <span className="text-slate-400">Let's figure out what's next.</span>
          </h1>
          <p className="text-sm text-slate-500 mt-2">
            This isn't failure. It's an intelligent redirection. Everything you've built stays with you.
          </p>
        </div>

        {/* Section 1 — What you've learned */}
        {plan?.key_lessons?.length > 0 && (
          <section className="rounded-xl border border-white/8 bg-white/[0.02] p-5">
            <div className="flex items-center gap-2 mb-4">
              <Lightbulb className="h-4 w-4 text-yellow-400" />
              <h2 className="text-sm font-semibold text-white">What you've learned</h2>
            </div>
            <ul className="space-y-2">
              {plan.key_lessons.map((lesson, i) => (
                <li key={i} className="text-sm text-slate-300 flex gap-2">
                  <span className="text-yellow-400 mt-0.5 shrink-0">•</span>
                  {lesson}
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* Section 2 — What you can keep */}
        {plan?.salvageable_assets?.length > 0 && (
          <section className="rounded-xl border border-white/8 bg-white/[0.02] p-5">
            <div className="flex items-center gap-2 mb-4">
              <Package className="h-4 w-4 text-cyan-400" />
              <h2 className="text-sm font-semibold text-white">What you can keep</h2>
            </div>
            <div className="space-y-3">
              {plan.salvageable_assets.map((asset, i) => (
                <div key={i} className="rounded-lg border border-cyan-500/15 bg-cyan-500/5 px-4 py-3">
                  <p className="text-[10px] font-semibold text-cyan-400 uppercase tracking-wide mb-0.5">
                    {asset.type?.replace(/_/g, ' ')}
                  </p>
                  <p className="text-sm text-slate-300">{asset.description}</p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Section 3 — Your options */}
        {plan?.pivot_options?.length > 0 && (
          <section className="rounded-xl border border-white/8 bg-white/[0.02] p-5">
            <div className="flex items-center gap-2 mb-4">
              <TrendingUp className="h-4 w-4 text-purple-400" />
              <h2 className="text-sm font-semibold text-white">Your options</h2>
            </div>
            <div className="space-y-4">
              {plan.pivot_options.map((opt, i) => (
                <div key={i} className="rounded-lg border border-purple-500/15 bg-purple-500/5 px-4 py-3">
                  <p className="text-sm font-semibold text-purple-300 mb-1">{opt.title}</p>
                  <p className="text-xs text-slate-400 mb-2 leading-relaxed">{opt.rationale}</p>
                  <p className="text-xs text-slate-500">
                    <span className="text-slate-400 font-medium">First step:</span> {opt.first_step}
                  </p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Section 4 — Next 30 days */}
        {plan?.next_30_days?.length > 0 && (
          <section className="rounded-xl border border-white/8 bg-white/[0.02] p-5">
            <div className="flex items-center gap-2 mb-4">
              <ListChecks className="h-4 w-4 text-emerald-400" />
              <h2 className="text-sm font-semibold text-white">Your next 30 days</h2>
            </div>
            <div className="space-y-3">
              {plan.next_30_days.map((item, i) => (
                <div key={i} className="flex gap-3 items-start">
                  <span className="text-[11px] font-semibold text-emerald-400 bg-emerald-500/10 border border-emerald-500/20 rounded px-1.5 py-0.5 shrink-0 mt-0.5">
                    Day {item.days_to_complete}
                  </span>
                  <div>
                    <p className="text-sm text-slate-200">{item.task}</p>
                    <p className="text-xs text-slate-500 mt-0.5">{item.why}</p>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* CTAs */}
        <div className="flex flex-wrap gap-3 pt-2">
          <Link
            to="/onboarding"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-cyan-500/15 border border-cyan-500/25 text-sm text-cyan-300 hover:bg-cyan-500/25 transition-colors"
          >
            Start a new idea <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-white/5 border border-white/10 text-sm text-slate-400 hover:bg-white/10 transition-colors"
          >
            Back to dashboard
          </Link>
        </div>
      </div>
    </div>
  )
}
