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
 *       POST /api/v1/actions/<id>/approve
 *       POST /api/v1/actions/<id>/reject
 */
import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router'
import apiService from '../../services/api'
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
  cyan:    { border: 'border-cyan-500/30',    bg: 'bg-cyan-500/10',    text: 'text-cyan-400',    badge: 'bg-cyan-500/15 text-cyan-300'    },
  indigo:  { border: 'border-indigo-500/30',  bg: 'bg-indigo-500/10',  text: 'text-indigo-400',  badge: 'bg-indigo-500/15 text-indigo-300'  },
  violet:  { border: 'border-violet-500/30',  bg: 'bg-violet-500/10',  text: 'text-violet-400',  badge: 'bg-violet-500/15 text-violet-300'  },
  amber:   { border: 'border-amber-500/30',   bg: 'bg-amber-500/10',   text: 'text-amber-400',   badge: 'bg-amber-500/15 text-amber-300'   },
  emerald: { border: 'border-emerald-500/30', bg: 'bg-emerald-500/10', text: 'text-emerald-400', badge: 'bg-emerald-500/15 text-emerald-300' },
  blue:    { border: 'border-blue-500/30',    bg: 'bg-blue-500/10',    text: 'text-blue-400',    badge: 'bg-blue-500/15 text-blue-300'    },
  pink:    { border: 'border-pink-500/30',    bg: 'bg-pink-500/10',    text: 'text-pink-400',    badge: 'bg-pink-500/15 text-pink-300'    },
  teal:    { border: 'border-teal-500/30',    bg: 'bg-teal-500/10',    text: 'text-teal-400',    badge: 'bg-teal-500/15 text-teal-300'    },
  default: { border: 'border-gray-600/40',    bg: 'bg-gray-700/20',    text: 'text-gray-300',    badge: 'bg-gray-700/30 text-gray-400'    },
}

function getColorClasses(actionType) {
  const meta = ACTION_META[actionType]
  if (!meta) return COLOR_CLASSES.default
  return COLOR_CLASSES[meta.color] || COLOR_CLASSES.default
}

function ActionCard({ action, onApprove, onReject, processing }) {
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
          <p className="text-white font-semibold text-sm leading-snug">{title}</p>
          {/* Rationale */}
          {rationale && (
            <p className="text-gray-400 text-xs mt-1 leading-relaxed line-clamp-2">{rationale}</p>
          )}
        </div>
      </div>

      {/* Action buttons */}
      <div className="flex items-center gap-2 mt-3 pt-3 border-t border-white/5">
        <button
          onClick={() => onApprove(action.id)}
          disabled={processing === action.id}
          className="flex-1 flex items-center justify-center gap-1.5 py-1.5 px-3 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/20 text-emerald-400 text-xs font-medium transition-colors disabled:opacity-50"
        >
          {processing === action.id ? (
            <Loader2 className="h-3 w-3 animate-spin" />
          ) : (
            <CheckCircle2 className="h-3 w-3" />
          )}
          Approve & Queue
        </button>
        <button
          onClick={() => onReject(action.id)}
          disabled={processing === action.id}
          className="flex items-center justify-center gap-1.5 py-1.5 px-3 rounded-lg bg-red-500/10 hover:bg-red-500/20 border border-red-500/20 text-red-400 text-xs font-medium transition-colors disabled:opacity-50"
        >
          <XCircle className="h-3 w-3" />
          Reject
        </button>
      </div>
    </div>
  )
}

export default function PendingActionsWidget({ onCountChange, onPendingActionsChange }) {
  const [actions, setActions]         = useState([])
  const [executedCount, setExecutedCount] = useState(0)
  const [loading, setLoading]         = useState(true)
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

  const handleApprove = async (id) => {
    setProcessing(id)
    const res = await apiService.request(`/v1/actions/${id}/approve`, { method: 'POST' })
    if (res.success) {
      const remaining = actions.filter(a => a.id !== id)
      setActions(remaining)
      onPendingActionsChange?.(remaining)
      onCountChange?.(remaining.length)
    }
    setProcessing(null)
  }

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
    <div className="rounded-2xl border border-emerald-500/25 bg-gradient-to-br from-emerald-950/30 to-black p-5">
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <div className="p-1.5 rounded-lg bg-emerald-500/15">
            <Zap className="h-4 w-4 text-emerald-400" />
          </div>
          <div>
            <p className="text-white font-semibold text-sm">
              Action Required
              {actions.length > 0 && (
                <span className="ml-2 inline-flex items-center justify-center w-5 h-5 rounded-full bg-emerald-500 text-white text-xs font-bold">
                  {actions.length}
                </span>
              )}
            </p>
            <p className="text-gray-500 text-xs">
              Platform proposed actions awaiting your approval
              {executedCount > 0 && (
                <Link
                  to="/action-center"
                  className="ml-2 text-indigo-400 hover:text-indigo-300 transition-colors"
                >
                  · {executedCount} awaiting outcome
                </Link>
              )}
            </p>
          </div>
        </div>
        <Link
          to="/action-center"
          className="flex items-center gap-1 text-xs text-emerald-400 hover:text-emerald-300 transition-colors"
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
              onApprove={handleApprove}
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
          className="flex items-center justify-between px-3 py-2 rounded-lg border border-indigo-500/20 bg-indigo-500/5 text-xs text-indigo-400 hover:bg-indigo-500/10 transition-colors"
        >
          <span>{executedCount} action{executedCount !== 1 ? 's' : ''} awaiting outcome recording</span>
          <ArrowRight className="h-3 w-3" />
        </Link>
      )}

      {/* Overflow indicator */}
      {overflow > 0 && (
        <Link
          to="/action-center"
          className="mt-3 flex items-center justify-center gap-1.5 w-full py-2 rounded-lg border border-gray-700/50 text-gray-400 hover:text-white hover:border-gray-600 text-xs transition-colors"
        >
          <ClipboardList className="h-3.5 w-3.5" />
          +{overflow} more action{overflow > 1 ? 's' : ''} waiting
          <ChevronRight className="h-3 w-3" />
        </Link>
      )}
    </div>
  )
}
