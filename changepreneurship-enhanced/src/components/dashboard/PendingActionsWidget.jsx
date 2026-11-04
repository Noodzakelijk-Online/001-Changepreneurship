/**
 * PendingActionsWidget — Sprint eco-system-wiring
 *
 * Shows the first pending action directly on the dashboard so the
 * founder cannot miss it. This makes the UserAction feedback loop
 * the centrepiece of the platform rather than a buried sidebar link.
 *
 * CEO doc §2.5: Platform fails when it provides insights without action.
 *
 * API:  GET /api/v1/actions/pending
 *       Approval is reviewed in the Action Center or workspace review queue.
 *       POST /api/v1/actions/<id>/reject
 */
import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router'
import apiService from '../../services/api'
import { prefetchRoute } from '../../lib/routePrefetch.js'
import { useI18n } from '../../contexts/I18nContext.jsx'
import { actionReviewPath } from '../../lib/actionReview.js'
import { useActionReview } from '../../lib/useActionReview.js'
import {
  CheckCircle2, XCircle, ChevronRight, Loader2,
  Zap, ClipboardList, ArrowRight,
} from 'lucide-react'

// Action type → human-readable label and colour
const ACTION_META = {
  CUSTOMER_INTERVIEW:      { label: 'Customer Interview',        color: 'cyan'    },
  MENTOR_OUTREACH:         { label: 'Mentor Outreach',           color: 'indigo'  },
  MARKET_VALIDATION:       { label: 'Market Validation',         color: 'violet'  },
  PIVOT_ANALYSIS:          { label: 'Pivot Analysis',            color: 'amber'   },
  TEAM_BUILDING:           { label: 'Team Building',             color: 'emerald' },
  FUNDING_RESEARCH:        { label: 'Funding Research',          color: 'blue'    },
  PRODUCT_TEST:            { label: 'Product Test',              color: 'pink'    },
  VALIDATION_OUTREACH:     { label: 'Validation Outreach',       color: 'violet'  },
  SYNC_CANONICAL_ARTIFACT: { label: 'Review Venture Insights',   color: 'teal'    },
  RESOLVE_BLOCKER:         { label: 'Resolve Blocker',           color: 'amber'   },
}

const COLOR_CLASSES = {
  cyan:    { border: 'border-primary/30',    bg: 'bg-primary/10',    text: 'text-primary',    badge: 'bg-primary/15 text-primary'    },
  indigo:  { border: 'border-primary/30',  bg: 'bg-primary/10',  text: 'text-primary',  badge: 'bg-primary/15 text-primary'  },
  violet:  { border: 'border-violet-500/30',  bg: 'bg-violet-500/10',  text: 'text-violet-400',  badge: 'bg-violet-500/15 text-violet-300'  },
  amber:   { border: 'border-amber-500/30',   bg: 'bg-amber-500/10',   text: 'text-amber-800',   badge: 'bg-amber-500/15 text-amber-800'   },
  emerald: { border: 'border-emerald-500/30', bg: 'bg-emerald-500/10', text: 'text-emerald-700', badge: 'bg-emerald-500/15 text-emerald-700' },
  blue:    { border: 'border-primary/30',    bg: 'bg-primary/10',    text: 'text-primary',    badge: 'bg-primary/15 text-primary'    },
  pink:    { border: 'border-primary/30',    bg: 'bg-primary/10',    text: 'text-primary',    badge: 'bg-primary/15 text-primary'    },
  teal:    { border: 'border-teal-500/30',    bg: 'bg-teal-500/10',    text: 'text-teal-400',    badge: 'bg-teal-500/15 text-teal-300'    },
  default: { border: 'border-border',    bg: 'bg-card',    text: 'text-foreground',    badge: 'bg-card text-muted-foreground'    },
}

function getColorClasses(actionType) {
  const meta = ACTION_META[actionType]
  if (!meta) return COLOR_CLASSES.default
  return COLOR_CLASSES[meta.color] || COLOR_CLASSES.default
}

function ActionCard({ action, onReject, processing }) {
  const { t } = useI18n()
  const reviewEligibility = useActionReview(action)
  const cc = getColorClasses(action.action_type)
  const meta = ACTION_META[action.action_type]
  const title = action.action_data?.title
    || action.action_data?.description
    || meta?.label
    || action.action_type.replace(/_/g, ' ')
  const rationale = action.rationale || action.action_data?.rationale || ''

  return (
    <div className={`rounded-xl border ${cc.border} ${cc.bg} p-4`}>
      <div className="flex items-start justify-between gap-3">
        <div className="flex-1 min-w-0">
          {/* Badge */}
          <span className={`inline-block px-2 py-0.5 rounded text-xs font-medium mb-2 ${cc.badge}`}>
            {meta?.label || action.action_type.replace(/_/g, ' ')}
          </span>
          {/* Title */}
          <p className="text-foreground font-semibold text-sm leading-snug">{title}</p>
          {/* Rationale */}
          {rationale && (
            <p className="text-muted-foreground text-xs mt-1 leading-relaxed line-clamp-2">{rationale}</p>
          )}
        </div>
      </div>

      {/* Action buttons */}
      {!reviewEligibility.canApprove && <p className="mt-2 text-xs text-amber-800" role="status">{t(reviewEligibility.reason)}</p>}
      <div className="flex items-center gap-2 mt-3 pt-3 border-t border-border">
        <Link
          to={actionReviewPath(action)}
          onMouseEnter={() => prefetchRoute(actionReviewPath(action))}
          onFocus={() => prefetchRoute(actionReviewPath(action))}
          className="flex-1 flex items-center justify-center gap-1.5 py-1.5 px-3 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/20 text-emerald-700 text-xs font-medium transition-colors disabled:opacity-50"
        >
          <CheckCircle2 className="h-3 w-3" />
          {t(action.workspace_id != null ? 'action.review.openWorkspace' : 'action.review.open')}
        </Link>
        <button
          onClick={() => onReject(action.id)}
          disabled={processing === action.id}
          className="flex items-center justify-center gap-1.5 py-1.5 px-3 rounded-lg bg-red-500/10 hover:bg-red-500/20 border border-red-500/20 text-red-700 text-xs font-medium transition-colors disabled:opacity-50"
        >
          <XCircle className="h-3 w-3" />
          Reject
        </button>
      </div>
    </div>
  )
}

export default function PendingActionsWidget({ onCountChange, onPendingActionsChange }) {
  const [actions, setActions]         = useState(() => {
    const cached = apiService.peekCache?.('/v1/actions/pending')
    return cached?.success ? (cached.data?.pending || []) : []
  })
  const [executedCount, setExecutedCount] = useState(() => {
    const cached = apiService.peekCache?.('/v1/actions/pending')
    return cached?.success ? (cached.data?.executed_count || 0) : 0
  })
  const [loading, setLoading]         = useState(() => !apiService.peekCache?.('/v1/actions/pending')?.success)
  const [processing, setProcessing]   = useState(null)   // id being processed

  const load = useCallback(async () => {
    const res = await apiService.request('/v1/actions/pending')
    if (res.success) {
      const list = res.data?.pending || []
      setActions(list)
      setExecutedCount(res.data?.executed_count || 0)
      onCountChange?.(list.length)
      onPendingActionsChange?.(list)
    }
    setLoading(false)
  }, [onCountChange, onPendingActionsChange])

  useEffect(() => { load() }, [load])

  const handleReject = async (id) => {
    setProcessing(id)
    const res = await apiService.request(`/v1/actions/${id}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason: 'Dismissed from dashboard' }),
    })
    if (res.success) {
      const remaining = actions.filter(a => a.id !== id)
      setActions(remaining)
      onPendingActionsChange?.(remaining)
      onCountChange?.(remaining.length)
    }
    setProcessing(null)
  }

  if (loading) return null   // silent load — no skeleton flash

  if (actions.length === 0 && executedCount === 0) return null   // nothing to show

  const visible = actions.slice(0, 2)
  const overflow = actions.length - visible.length

  return (
    <div className="rounded-2xl border border-emerald-500/25 bg-card   p-5">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <div className="p-1.5 rounded-lg bg-emerald-500/15">
            <Zap className="h-4 w-4 text-emerald-700" />
          </div>
          <div>
            <p className="text-foreground font-semibold text-sm">
              Action Required
              {actions.length > 0 && (
                <span className="ml-2 inline-flex items-center justify-center w-5 h-5 rounded-full bg-success text-foreground text-xs font-bold">
                  {actions.length}
                </span>
              )}
            </p>
            <p className="text-muted-foreground text-xs">
              Platform proposed actions awaiting your approval
              {executedCount > 0 && (
                <Link
                  to="/action-center"
                  className="ml-2 text-primary hover:text-primary transition-colors"
                >
                  · {executedCount} awaiting outcome
                </Link>
              )}
            </p>
          </div>
        </div>
        <Link
          to="/action-center"
          className="flex items-center gap-1 text-xs text-emerald-700 hover:text-emerald-700 transition-colors"
        >
          View all <ArrowRight className="h-3 w-3" />
        </Link>
      </div>

      {/* Action cards */}
      {visible.length > 0 && (
        <div className="space-y-3">
          {visible.map(action => (
            <ActionCard
              key={action.id}
              action={action}
              onReject={handleReject}
              processing={processing}
            />
          ))}
        </div>
      )}

      {/* Executed-only state — no pending approvals */}
      {actions.length === 0 && executedCount > 0 && (
        <Link
          to="/action-center"
          onMouseEnter={() => prefetchRoute('/action-center')}
          onFocus={() => prefetchRoute('/action-center')}
          className="flex items-center justify-between px-3 py-2 rounded-lg border border-primary/20 bg-primary/5 text-xs text-primary hover:bg-primary/10 transition-colors"
        >
          <span>{executedCount} action{executedCount !== 1 ? 's' : ''} awaiting outcome recording</span>
          <ArrowRight className="h-3 w-3" />
        </Link>
      )}

      {/* Overflow indicator */}
      {overflow > 0 && (
        <Link
          to="/action-center"
          onMouseEnter={() => prefetchRoute('/action-center')}
          onFocus={() => prefetchRoute('/action-center')}
          className="mt-3 flex items-center justify-center gap-1.5 w-full py-2 rounded-lg border border-border text-muted-foreground hover:text-foreground hover:border-border text-xs transition-colors"
        >
          <ClipboardList className="h-3.5 w-3.5" />
          +{overflow} more action{overflow > 1 ? 's' : ''} waiting
          <ChevronRight className="h-3 w-3" />
        </Link>
      )}
    </div>
  )
}
