/**
 * ChangeImpactBanner — TASK-04
 *
 * Shows unacknowledged high-severity change impacts (stored server-side).
 * CEO §2.8: "When a user changes a key answer, the system must surface
 * what that change means for their existing work."
 *
 * Calls GET /api/v1/venture/pending-impacts
 * Calls POST /api/v1/venture/impacts/<id>/acknowledge on dismiss
 */
import React, { useEffect, useState } from 'react'
import { Link } from 'react-router'
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  X,
} from 'lucide-react'
import apiService from '../../services/api'

const SEVERITY_STYLE = {
  5: 'border-red-500/20 bg-red-500/6',
  4: 'border-red-500/20 bg-red-500/6',
  3: 'border-primary/20 bg-primary/6',
  2: 'border-yellow-500/20 bg-yellow-500/5',
  1: 'border-sky-500/20 bg-sky-500/5',
}

export default function ChangeImpactBanner() {
  const [impacts, setImpacts] = useState([])
  const [expanded, setExpanded] = useState(false)

  useEffect(() => {
    apiService.get('/v1/venture/pending-impacts')
      .then(res => res.json?.().then(d => {
        if (Array.isArray(d?.impacts) && d.impacts.length > 0) {
          setImpacts(d.impacts)
        }
      }).catch(() => {}))
      .catch(() => {})
  }, [])

  const dismiss = async (id) => {
    try {
      await apiService.post(`/v1/venture/impacts/${id}/acknowledge`, {})
      setImpacts(prev => prev.filter(i => i.id !== id))
    } catch (_) {}
  }

  if (!impacts.length) return null

  // Parse rationale JSON for each impact
  const parsedImpacts = impacts.map(imp => {
    let detail = {}
    try { detail = JSON.parse(imp.rationale || '{}') } catch (_) {}
    return { ...imp, detail }
  })

  const topImpact = parsedImpacts[0]
  const severityStyle = SEVERITY_STYLE[topImpact.detail.severity_level || 3] || SEVERITY_STYLE[3]

  return (
    <div className={`rounded-xl border p-4 ${severityStyle}`}>
      <div className="flex items-start gap-3">
        <AlertTriangle className="h-4 w-4 text-primary mt-0.5 shrink-0" />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap mb-1">
            <span className="text-sm font-semibold text-foreground">
              {parsedImpacts.length === 1
                ? '1 change requires your attention'
                : `${parsedImpacts.length} changes require your attention`}
            </span>
          </div>

          <p className="text-xs text-muted-foreground mb-2">
            {topImpact.decision_text}
          </p>

          {topImpact.detail.recommendation && (
            <p className="text-xs text-primary mb-2">{topImpact.detail.recommendation}</p>
          )}

          {parsedImpacts.length > 1 && (
            <button
              onClick={() => setExpanded(v => !v)}
              className="flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground mb-2"
            >
              {expanded ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
              {expanded ? 'Hide' : 'Show'} all {parsedImpacts.length} impacts
            </button>
          )}

          {expanded && (
            <div className="space-y-2 mt-1">
              {parsedImpacts.slice(1).map(imp => (
                <div key={imp.id} className="flex items-center justify-between text-xs text-muted-foreground py-1 border-t border-border">
                  <span>{imp.decision_text}</span>
                  <button
                    onClick={() => dismiss(imp.id)}
                    className="text-muted-foreground hover:text-muted-foreground ml-3"
                    title="Dismiss"
                  >
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          )}

          <div className="flex items-center gap-3 mt-1">
            <Link
              to="/strategy-engine"
              className="text-xs text-primary hover:text-primary flex items-center gap-1"
            >
              Review in Strategy Engine <ArrowRight className="h-3 w-3" />
            </Link>
          </div>
        </div>

        <button
          onClick={() => dismiss(topImpact.id)}
          className="shrink-0 text-muted-foreground hover:text-muted-foreground transition-colors"
          title="Acknowledge"
        >
          <X className="h-4 w-4" />
        </button>
      </div>
    </div>
  )
}
