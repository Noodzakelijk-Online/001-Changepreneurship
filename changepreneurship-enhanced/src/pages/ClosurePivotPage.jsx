/**
 * ClosurePivotPage — TASK-19
 * CEO §2.4, §2.5 rule 10: "Platform must never say 'no' without explaining 'what next'."
 * Route: /pivot-or-close
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router'
import {
  Lightbulb, Package, TrendingUp, ListChecks, ArrowRight,
  RefreshCw, AlertTriangle,
} from 'lucide-react'
import apiService from '../services/api'

export default function ClosurePivotPage() {
  const [plan, setPlan] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [notApplicable, setNotApplicable] = useState(false)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => {
    let live = true
    setLoading(true); setError(null); setNotApplicable(false)
    ;(async () => {
      try {
        const res = await apiService.request('/v1/post-journey/closure-plan', { method: 'POST' })
        if (!live) return
        if (res.success) {
          setPlan(res.data)
        } else {
          if (res.status === 400 && (res.error || res.data?.error) === 'Not in closure or pivot state') setNotApplicable(true)
          else setError(res.error || 'Could not load your options. Please try again.')
        }
      } catch {
        if (live) setError('Could not load your options. Please try again.')
      } finally {
        if (live) setLoading(false)
      }
    })()
    return () => { live = false }
  }, [attempt])

  if (loading) {
    return (
      <div role="status" aria-label="Loading your options" className="min-h-screen bg-background flex items-center justify-center">
        <RefreshCw className="h-6 w-6 text-muted-foreground animate-spin" />
      </div>
    )
  }

  if (error || notApplicable) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center px-4">
        <div className="text-center max-w-md">
          <AlertTriangle className="h-8 w-8 text-amber-800 mx-auto mb-3" />
          <h1 className="text-xl font-semibold mb-3">{notApplicable ? 'Your current route is still open' : 'Your options could not be loaded'}</h1>
          <p role={error ? 'alert' : undefined} className="text-muted-foreground text-sm mb-4">{notApplicable ? 'Your latest review does not call for a pivot or closure plan. Continue with the next step in your overview.' : error}</p>
          {error && <button type="button" className="cp-action mb-4" onClick={() => setAttempt(value => value + 1)}>Try again</button>}
          <Link to="/dashboard" className="text-primary text-sm hover:underline">Back to dashboard</Link>
        </div>
      </div>
    )
  }

  const isPivot = plan?.graduation_status === 'PIVOT_REQUIRED'

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="max-w-3xl mx-auto px-4 py-10 space-y-8">
        {/* Header */}
        <div>
          <p className="text-xs font-semibold text-amber-800 uppercase tracking-wider mb-2">
            {isPivot ? 'Pivot Required' : 'Idea Not Viable — Current Form'}
          </p>
          <h1 className="text-2xl font-bold text-foreground leading-snug">
            This path isn't working — yet.{' '}
            <span className="text-muted-foreground">Let's figure out what's next.</span>
          </h1>
          <p className="text-sm text-muted-foreground mt-2">
            This isn't failure. It's an intelligent redirection. Everything you've built stays with you.
          </p>
        </div>

        {/* Section 1 — What you've learned */}
        {plan?.key_lessons?.length > 0 && (
          <section className="rounded-xl border border-border bg-muted p-5">
            <div className="flex items-center gap-2 mb-4">
              <Lightbulb className="h-4 w-4 text-amber-800" />
              <h2 className="text-sm font-semibold text-foreground">What you've learned</h2>
            </div>
            <ul className="space-y-2">
              {plan.key_lessons.map((lesson, i) => (
                <li key={i} className="text-sm text-foreground flex gap-2">
                  <span className="text-amber-800 mt-0.5 shrink-0">•</span>
                  {lesson}
                </li>
              ))}
            </ul>
          </section>
        )}

        {/* Section 2 — What you can keep */}
        {plan?.salvageable_assets?.length > 0 && (
          <section className="rounded-xl border border-border bg-muted p-5">
            <div className="flex items-center gap-2 mb-4">
              <Package className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold text-foreground">What you can keep</h2>
            </div>
            <div className="space-y-3">
              {plan.salvageable_assets.map((asset, i) => (
                <div key={i} className="rounded-lg border border-primary/15 bg-primary/5 px-4 py-3">
                  <p className="text-xs font-semibold text-primary uppercase tracking-wide mb-0.5">
                    {asset.type?.replace(/_/g, ' ')}
                  </p>
                  <p className="text-sm text-foreground">{asset.description}</p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Section 3 — Your options */}
        {plan?.pivot_options?.length > 0 && (
          <section className="rounded-xl border border-border bg-muted p-5">
            <div className="flex items-center gap-2 mb-4">
              <TrendingUp className="h-4 w-4 text-primary" />
              <h2 className="text-sm font-semibold text-foreground">Your options</h2>
            </div>
            <div className="space-y-4">
              {plan.pivot_options.map((opt, i) => (
                <div key={i} className="rounded-lg border border-primary/15 bg-primary/5 px-4 py-3">
                  <p className="text-sm font-semibold text-primary mb-1">{opt.title}</p>
                  <p className="text-xs text-muted-foreground mb-2 leading-relaxed">{opt.rationale}</p>
                  <p className="text-xs text-muted-foreground">
                    <span className="text-muted-foreground font-medium">First step:</span> {opt.first_step}
                  </p>
                </div>
              ))}
            </div>
          </section>
        )}

        {/* Section 4 — Next 30 days */}
        {plan?.next_30_days?.length > 0 && (
          <section className="rounded-xl border border-border bg-muted p-5">
            <div className="flex items-center gap-2 mb-4">
              <ListChecks className="h-4 w-4 text-emerald-700" />
              <h2 className="text-sm font-semibold text-foreground">Your next 30 days</h2>
            </div>
            <div className="space-y-3">
              {plan.next_30_days.map((item, i) => (
                <div key={i} className="flex gap-3 items-start">
                  <span className="text-xs font-semibold text-emerald-700 bg-emerald-500/10 border border-emerald-500/20 rounded px-1.5 py-0.5 shrink-0 mt-0.5">
                    Day {item.days_to_complete}
                  </span>
                  <div>
                    <p className="text-sm text-foreground">{item.task}</p>
                    <p className="text-xs text-muted-foreground mt-0.5">{item.why}</p>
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
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-primary/15 border border-primary/25 text-sm text-primary hover:bg-primary/25 transition-colors"
          >
            Start a new idea <ArrowRight className="h-3.5 w-3.5" />
          </Link>
          <Link
            to="/dashboard"
            className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl bg-muted border border-border text-sm text-muted-foreground hover:bg-muted transition-colors"
          >
            Back to dashboard
          </Link>
        </div>
      </div>
    </div>
  )
}
