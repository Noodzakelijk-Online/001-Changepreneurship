/**
 * StaleDataBanner — Sprint eco-system-wiring / Sprint 4
 *
 * Shows when the user has been away and data may be outdated.
 * CEO doc §3.6: "Never force a full restart. Show where they left off,
 * what changed, and what needs review."
 *
 * Calls GET /api/v1/routing/reentry which returns:
 *   {inactivity_level, days_away, welcome_message, stale_outputs, needs_review}
 *
 * Only renders for inactivity_level >= 1 (7+ days away).
 */
import React, { useState, useEffect } from 'react'
import { Link } from 'react-router'
import apiService from '../../services/api'
import { Clock, RefreshCw, AlertCircle, ChevronDown, ChevronUp, X } from 'lucide-react'

// Map output types → readable labels and paths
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

const INACTIVITY_COLOR = {
  0: null,   // < 7 days — hidden
  1: 'border-sky-500/20 bg-sky-500/5',
  2: 'border-yellow-500/20 bg-yellow-500/5',
  3: 'border-primary/20 bg-primary/5',
  4: 'border-red-500/20 bg-red-500/5',
}

const ACTION_BADGE = {
  REVIEW:   'text-amber-800  bg-yellow-500/10  border-yellow-500/20',
  REFRESH:  'text-primary  bg-primary/10  border-primary/20',
  REBUILD:  'text-red-700     bg-red-500/10     border-red-500/20',
}

export default function StaleDataBanner() {
  const [snapshot, setSnapshot] = useState(null)
  const [dismissed, setDismissed] = useState(false)
  const [expanded, setExpanded] = useState(false)

  useEffect(() => {
    // Only fetch once per session
    const key = `reentry_checked_${new Date().toDateString()}`
    try { if (sessionStorage.getItem(key)) return } catch (_) {}

    apiService.request('/v1/routing/reentry').then(res => {
      if (res.success && res.data) {
        const data = res.data
        if ((data.inactivity_level || 0) >= 1) {
          setSnapshot(data)
        }
      }
    }).catch(() => {})

    try { sessionStorage.setItem(key, '1') } catch (_) {}
  }, [])

  if (!snapshot || dismissed) return null

  const level = snapshot.inactivity_level || 0
  const borderBg = INACTIVITY_COLOR[level] || INACTIVITY_COLOR[1]
  const staleItems = [...(snapshot.stale_outputs || []), ...(snapshot.needs_review || [])]
  // Deduplicate by output_type
  const seenTypes = new Set()
  const uniqueStale = staleItems.filter(item => {
    if (seenTypes.has(item.output_type)) return false
    seenTypes.add(item.output_type)
    return true
  })

  return (
    <div className={`rounded-xl border p-4 ${borderBg}`}>
      <div className="flex items-start gap-3">
        <Clock className="h-4 w-4 text-muted-foreground mt-0.5 shrink-0" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className="text-sm font-semibold text-foreground">
              {snapshot.days_away === 0
                ? 'Welcome back'
                : `Welcome back — ${snapshot.days_away} day${snapshot.days_away !== 1 ? 's' : ''} away`}
            </span>
            {uniqueStale.length > 0 && (
              <span className="text-xs text-primary bg-primary/10 border border-primary/20 px-1.5 py-0.5 rounded-full">
                {uniqueStale.length} items need review
              </span>
            )}
          </div>

          {snapshot.welcome_message && (
            <p className="text-xs text-muted-foreground leading-relaxed mb-2">
              {snapshot.welcome_message}
            </p>
          )}

          {/* TASK-05: deep re-entry link for >= 2 */}
          {level >= 2 && (
            <Link
              to="/welcome-back"
              className="inline-flex items-center gap-1 text-xs text-amber-800 hover:text-amber-800 underline underline-offset-2 mb-2"
            >
              <RefreshCw className="h-3 w-3" />
              Get full re-entry summary
            </Link>
          )}

          {uniqueStale.length > 0 && (
            <>
              <button
                onClick={() => setExpanded(v => !v)}
                className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground mb-2"
              >
                {expanded ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                {expanded ? 'Hide' : 'Show'} stale items
              </button>
              {expanded && (
                <div className="space-y-1.5 mt-1">
                  {uniqueStale.slice(0, 5).map((item, i) => {
                    const meta = OUTPUT_META[item.output_type] || { label: item.output_type?.replace(/_/g, ' '), path: '/dashboard' }
                    const badgeCls = ACTION_BADGE[item.action] || ACTION_BADGE.REVIEW
                    return (
                      <div key={i} className="flex items-center gap-2">
                        <span className={`text-xs font-semibold px-1.5 py-0.5 rounded-full border ${badgeCls}`}>
                          {item.label || item.action}
                        </span>
                        <Link
                          to={meta.path}
                          className="text-xs text-muted-foreground hover:text-foreground underline underline-offset-2"
                        >
                          {meta.label}
                        </Link>
                        {item.days_stale > 0 && (
                          <span className="text-xs text-muted-foreground">{item.days_stale}d old</span>
                        )}
                      </div>
                    )
                  })}
                </div>
              )}
            </>
          )}
        </div>

        <button
          onClick={() => setDismissed(true)}
          className="shrink-0 text-muted-foreground hover:text-muted-foreground transition-colors"
          title="Dismiss"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}
