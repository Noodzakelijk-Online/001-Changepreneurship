/**
 * ReentryPage — TASK-05
 * Route: /welcome-back
 *
 * Full re-entry summary for users returning after 14+ days away.
 * CEO §3.6: "Never force a full restart. Show where they left off,
 * what changed, and what needs review."
 */
import React, { useEffect, useState } from 'react'
import { Link, useNavigate } from 'react-router'
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Clock,
  Loader2,
  RefreshCw,
  ShieldAlert,
  MapPin,
  List,
  AlertTriangle,
  XCircle,
} from 'lucide-react'
import { Button } from '@/components/ui/button.jsx'
import apiService from '@/services/api.js'

const OUTPUT_META = {
  FOUNDER_READINESS_PROFILE:  { label: 'Founder Readiness Profile', path: '/assessment/self-discovery-assessment' },
  FINANCIAL_RUNWAY:           { label: 'Financial Runway',          path: '/assessment/self-discovery-assessment' },
  MARKET_RESEARCH:            { label: 'Market Research',           path: '/assessment/market-research' },
  COMPETITOR_ANALYSIS:        { label: 'Competitor Analysis',       path: '/assessment/market-research' },
  PITCH_DECK:                 { label: 'Pitch Deck',                path: '/venture-profile' },
  TASK_ROADMAP:               { label: 'Task Roadmap',              path: '/action-center' },
  CLARIFIED_VENTURE_CONCEPT:  { label: 'Venture Concept',          path: '/assessment/idea-discovery' },
  VALUE_PROPOSITION:          { label: 'Value Proposition',        path: '/assessment/business-pillars-planning' },
  TARGET_USER_HYPOTHESIS:     { label: 'Target User Hypothesis',   path: '/assessment/market-research' },
  ASSUMPTIONS:                { label: 'Assumptions',              path: '/assessment/market-research' },
  BUSINESS_PLAN:              { label: 'Business Plan',            path: '/assessment/business-pillars-planning' },
}

const ACTION_BADGE = {
  REVIEW:  'bg-yellow-500/15 border-yellow-500/20 text-amber-800',
  REFRESH: 'bg-primary/15 border-primary/20 text-primary',
  REBUILD: 'bg-red-500/15 border-red-500/20 text-red-700',
}

const INACTIVITY_LABEL = {
  0: { label: 'Recent', color: 'text-primary' },
  1: { label: 'Short absence', color: 'text-sky-400' },
  2: { label: 'Moderate absence', color: 'text-amber-800' },
  3: { label: 'Long absence', color: 'text-primary' },
  4: { label: 'Extended absence', color: 'text-red-700' },
}

function StaleOutputItem({ item }) {
  const meta = OUTPUT_META[item.output_type] || {
    label: (item.output_type || '').replace(/_/g, ' '),
    path: '/dashboard',
  }
  const badge = ACTION_BADGE[item.action] || ACTION_BADGE.REVIEW
  return (
    <div className="flex items-center justify-between bg-card rounded-lg px-4 py-3 border border-border">
      <div className="flex items-center gap-3">
        <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${badge}`}>
          {item.label || item.action}
        </span>
        <span className="text-sm text-foreground">{meta.label}</span>
        {item.days_stale > 0 && (
          <span className="text-xs text-muted-foreground">{item.days_stale}d old</span>
        )}
      </div>
      <Link to={meta.path} className="text-xs text-primary hover:text-primary flex items-center gap-1">
        Review <ArrowRight className="h-3 w-3" />
      </Link>
    </div>
  )
}

export default function ReentryPage() {
  const [snapshot, setSnapshot] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const navigate = useNavigate()

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await apiService.request('/v1/routing/reentry')
      if (res.success && res.data) {
        setSnapshot(res.data)
      } else {
        setError('Could not load re-entry summary.')
      }
    } catch {
      setError('Network error. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  const inactivityInfo = INACTIVITY_LABEL[(snapshot?.inactivity_level) || 0]
  const staleItems = [
    ...(snapshot?.stale_outputs || []),
    ...(snapshot?.needs_review || []),
  ]
  // deduplicate
  const seen = new Set()
  const uniqueStale = staleItems.filter(i => {
    if (seen.has(i.output_type)) return false
    seen.add(i.output_type)
    return true
  })

  const stillValid = snapshot?.still_valid || []
  const blockers = snapshot?.updated_blockers || []
  const nextAction = snapshot?.recommended_next_action || null
  const avoidList = snapshot?.what_not_to_do_yet || []

  return (
    <div className="min-h-screen bg-background text-foreground">
      {/* Header */}
      <div className="bg-background border-b border-primary/20">
        <div className="max-w-3xl mx-auto px-4 sm:px-6 py-6 flex items-center gap-4">
          <Link to="/dashboard" className="text-muted-foreground hover:text-foreground transition-colors">
            <ArrowLeft className="h-5 w-5" />
          </Link>
          <div className="flex items-center gap-3">
            <div className="bg-primary/15 border border-primary/25 p-2.5 rounded-lg">
              <RefreshCw className="h-5 w-5 text-primary" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-foreground">Welcome Back</h1>
              {snapshot && (
                <p className="text-sm text-muted-foreground">
                  {snapshot.days_away > 0
                    ? `${snapshot.days_away} day${snapshot.days_away !== 1 ? 's' : ''} since your last session`
                    : 'Resuming your venture journey'}
                </p>
              )}
            </div>
          </div>
        </div>
      </div>

      <div className="max-w-3xl mx-auto px-4 sm:px-6 py-8 space-y-6">

        {/* Loading */}
        {loading && (
          <div className="flex items-center justify-center py-16">
            <Loader2 className="h-6 w-6 animate-spin text-primary mr-3" />
            <span className="text-muted-foreground">Loading your re-entry summary…</span>
          </div>
        )}

        {/* Error */}
        {!loading && error && (
          <div className="bg-red-500/10 border border-red-500/25 rounded-xl p-5 flex items-start gap-3">
            <XCircle className="h-5 w-5 text-red-700 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-red-700 font-medium">{error}</p>
              <Button variant="ghost" size="sm" onClick={load} className="mt-2 text-red-700 hover:text-red-700 p-0">
                <RefreshCw className="h-4 w-4 mr-1" /> Retry
              </Button>
            </div>
          </div>
        )}

        {!loading && !error && snapshot && (
          <>
            {/* Welcome message */}
            {snapshot.welcome_message && (
              <div className={`rounded-xl border px-5 py-4 ${
                (snapshot.inactivity_level || 0) >= 3
                  ? 'bg-primary/8 border-primary/20'
                  : 'bg-primary/8 border-primary/20'
              }`}>
                <div className="flex items-center gap-2 mb-1">
                  <span className={`text-xs font-semibold ${inactivityInfo?.color}`}>
                    {inactivityInfo?.label}
                  </span>
                </div>
                <p className="text-sm text-foreground leading-relaxed">{snapshot.welcome_message}</p>
              </div>
            )}

            {/* Where you left off */}
            {snapshot.where_left_off && Object.keys(snapshot.where_left_off).length > 0 && (
              <section>
                <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide flex items-center gap-2 mb-3">
                  <MapPin className="h-4 w-4" /> Where you left off
                </h2>
                <div className="bg-card border border-border rounded-xl px-5 py-4">
                  {Object.entries(snapshot.where_left_off).map(([k, v]) => (
                    <div key={k} className="flex justify-between text-sm py-1.5 border-b border-border last:border-0">
                      <span className="text-muted-foreground">{k.replace(/_/g, ' ')}</span>
                      <span className="text-foreground font-medium">{String(v)}</span>
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Recommended next action */}
            {nextAction && nextAction.action_type && (
              <section>
                <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide flex items-center gap-2 mb-3">
                  <ArrowRight className="h-4 w-4" /> Recommended next action
                </h2>
                <div className="bg-primary/8 border border-primary/20 rounded-xl px-5 py-4">
                  <p className="text-primary font-semibold text-sm">{nextAction.action_type?.replace(/_/g, ' ')}</p>
                  {nextAction.rationale && (
                    <p className="text-muted-foreground text-xs mt-1">{nextAction.rationale}</p>
                  )}
                  {nextAction.link && (
                    <Link to={nextAction.link} className="mt-3 inline-flex items-center gap-1 text-sm text-primary hover:text-primary">
                      Get started <ArrowRight className="h-3.5 w-3.5" />
                    </Link>
                  )}
                </div>
              </section>
            )}

            {/* Stale outputs */}
            {uniqueStale.length > 0 && (
              <section>
                <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide flex items-center gap-2 mb-3">
                  <AlertTriangle className="h-4 w-4 text-amber-800" />
                  {uniqueStale.length} item{uniqueStale.length !== 1 ? 's' : ''} need review
                </h2>
                <div className="space-y-2">
                  {uniqueStale.map((item, i) => (
                    <StaleOutputItem key={i} item={item} />
                  ))}
                </div>
              </section>
            )}

            {/* Still valid */}
            {stillValid.length > 0 && (
              <section>
                <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide flex items-center gap-2 mb-3">
                  <CheckCircle2 className="h-4 w-4 text-primary" /> Still valid
                </h2>
                <div className="bg-card border border-border rounded-xl px-5 py-3 space-y-1.5">
                  {stillValid.map((item, i) => {
                    const meta = OUTPUT_META[item] || { label: item.replace(/_/g, ' ') }
                    return (
                      <div key={i} className="flex items-center gap-2 text-sm text-foreground">
                        <CheckCircle2 className="h-3.5 w-3.5 text-primary flex-shrink-0" />
                        {meta.label}
                      </div>
                    )
                  })}
                </div>
              </section>
            )}

            {/* Blockers */}
            {blockers.length > 0 && (
              <section>
                <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide flex items-center gap-2 mb-3">
                  <ShieldAlert className="h-4 w-4 text-red-700" /> Active blockers
                </h2>
                <div className="space-y-2">
                  {blockers.map((b, i) => (
                    <div key={i} className="bg-red-500/8 border border-red-500/20 rounded-xl px-4 py-3">
                      <p className="text-sm text-red-700 font-medium">{b.message || b.type || 'Blocker detected'}</p>
                      {b.unlock_condition && (
                        <p className="text-xs text-muted-foreground mt-1">Unlock: {b.unlock_condition}</p>
                      )}
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* What not to do yet */}
            {avoidList.length > 0 && (
              <section>
                <h2 className="text-sm font-semibold text-muted-foreground uppercase tracking-wide flex items-center gap-2 mb-3">
                  <List className="h-4 w-4" /> Not yet — avoid these
                </h2>
                <div className="bg-card border border-border rounded-xl px-5 py-3 space-y-1.5">
                  {avoidList.map((item, i) => (
                    <div key={i} className="flex items-center gap-2 text-sm text-muted-foreground">
                      <XCircle className="h-3.5 w-3.5 text-red-700/60 flex-shrink-0" />
                      {item}
                    </div>
                  ))}
                </div>
              </section>
            )}

            {/* Footer CTA */}
            <div className="flex justify-end pt-2">
              <Button onClick={() => navigate('/dashboard')} className="bg-primary hover:bg-primary text-foreground">
                Go to Dashboard <ArrowRight className="h-4 w-4 ml-2" />
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  )
}
