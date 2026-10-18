/**
 * VentureGuidancePanel — P4-2
 *
 * Compact, deterministic guidance panel. Data comes from GET /api/v1/venture/guidance.
 * Same data rendered on every surface — no local computation of next action.
 *
 * Shows:
 *  - one next responsible action (type, title, why_now, expected_effect)
 *  - what it unlocks
 *  - blocked_by
 *  - do_not_do_yet warnings (collapsed by default)
 *  - pending approvals count
 *  - waiting items count
 *  - stale items count
 */
import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router'
import apiService from '../services/api'
import {
  ArrowRight, AlertTriangle, CheckCircle2, Clock,
  RefreshCw, ChevronDown, ChevronUp, Zap, ShieldAlert,
  Lock, AlertCircle, Loader2, Trophy, Users,
} from 'lucide-react'

// Priority level → display style
const PRIORITY_META = {
  0: { label: 'Graduated',          cls: 'border-emerald-500/40 bg-emerald-500/5 text-emerald-700' },
  1: { label: 'Hard Blocker',       cls: 'border-red-500/40    bg-red-500/5    text-red-700'    },
  2: { label: 'Stale Item',         cls: 'border-primary/40 bg-primary/5 text-primary' },
  3: { label: 'Needs Approval',     cls: 'border-amber-500/40  bg-amber-500/5  text-amber-800'  },
  4: { label: 'Awaiting Outcome',   cls: 'border-sky-500/40    bg-sky-500/5    text-sky-300'    },
  5: { label: 'Missing Evidence',   cls: 'border-violet-500/40 bg-violet-500/5 text-violet-300' },
  6: { label: 'Next Phase Task',    cls: 'border-primary/40 bg-primary/5 text-primary' },
  7: { label: 'Review',             cls: 'border-border/40  bg-muted/5  text-muted-foreground'  },
}

const ACTION_TYPE_ICONS = {
  CHOOSE_GRADUATION_MODE: Trophy,
  RESOLVE_BLOCKER:       AlertCircle,
  REFRESH_STALE_ITEM:    RefreshCw,
  APPROVE_PENDING_ACTION: CheckCircle2,
  RECORD_OUTCOME:        Clock,
  ADD_DIRECT_EVIDENCE:   Zap,
  REVIEW_CURRENT_PHASE:  ShieldAlert,
}

function timeAgo(iso) {
  if (!iso) return ''
  const diff = Date.now() - new Date(iso).getTime()
  const mins = Math.floor(diff / 60000)
  if (mins < 2)  return 'just now'
  if (mins < 60) return `${mins}m ago`
  const hrs = Math.floor(mins / 60)
  if (hrs < 24)  return `${hrs}h ago`
  return `${Math.floor(hrs / 24)}d ago`
}

export default function VentureGuidancePanel({ compact = false }) {
  const [guidance, setGuidance]   = useState(null)
  const [loading, setLoading]     = useState(true)
  const [error, setError]         = useState(null)
  const [showWarnings, setShowWarnings] = useState(true)

  const fetchGuidance = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await apiService.request('/v1/venture/guidance')
      if (res.success && res.data?.guidance) {
        setGuidance(res.data.guidance)
      } else {
        setError(res.data?.error || 'Failed to load guidance')
      }
    } catch {
      setError('Network error loading guidance')
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { fetchGuidance() }, [fetchGuidance])

  if (loading) return (
    <div className="flex items-center gap-2 text-muted-foreground text-xs py-2">
      <Loader2 className="h-3 w-3 animate-spin" />
      Loading guidance…
    </div>
  )
  if (error) return (
    <div className="text-xs text-red-700 py-1">{error}</div>
  )
  if (!guidance) return null

  const nextAction = guidance.next_responsible_action
  const priority   = nextAction?.priority || 6
  const pmeta      = PRIORITY_META[priority] || PRIORITY_META[6]
  const ActionIcon = ACTION_TYPE_ICONS[nextAction?.type] || ArrowRight

  const pendingCount = (guidance.pending_approvals || []).length
  const waitingCount = (guidance.waiting_items || []).length
  const staleCount   = (guidance.stale_items || []).length
  const warnCount    = (guidance.do_not_do_yet || []).length

  return (
    <div className="rounded-xl border border-border bg-muted p-4 space-y-3" data-testid="venture-guidance-panel">
      {/* Header */}
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold text-muted-foreground uppercase tracking-wider">
          Next Responsible Action
        </span>
        <button
          onClick={fetchGuidance}
          className="text-muted-foreground hover:text-muted-foreground transition-colors"
          aria-label="Refresh guidance"
        >
          <RefreshCw className="h-3 w-3" />
        </button>
      </div>

      {/* Next action card */}
      {nextAction && (
        <div className={`rounded-lg border p-3 ${pmeta.cls}`} data-testid="guidance-next-action">
          <div className="flex items-start gap-2">
            <ActionIcon className="h-4 w-4 mt-0.5 shrink-0" />
            <div className="flex-1 min-w-0">
              <div className="flex items-center gap-2 flex-wrap mb-0.5">
                <span className="text-xs font-semibold">{nextAction.title}</span>
                <span className="text-xs opacity-60 border border-current/20 px-1.5 py-px rounded-full">
                  {pmeta.label}
                </span>
              </div>
              {nextAction.why_now && (
                <p className="text-xs opacity-80 leading-snug mb-1">{nextAction.why_now}</p>
              )}
              {!compact && nextAction.expected_effect && (
                <p className="text-xs opacity-60 leading-snug">{nextAction.expected_effect}</p>
              )}
              {!compact && nextAction.unlocks?.length > 0 && (
                <div className="flex items-center gap-1 mt-1.5 flex-wrap">
                  <span className="text-xs opacity-50">Unlocks:</span>
                  {nextAction.unlocks.map((u, i) => (
                    <span key={i} className="text-xs bg-muted border border-border px-1.5 py-px rounded-full">
                      {u}
                    </span>
                  ))}
                </div>
              )}
              {nextAction.blocked_by?.length > 0 && (
                <div className="flex items-center gap-1 mt-1 flex-wrap">
                  <Lock className="h-2.5 w-2.5 opacity-50" />
                  <span className="text-xs opacity-50">Blocked by:</span>
                  {nextAction.blocked_by.map((b, i) => (
                    <span key={i} className="text-xs text-red-700">{b}</span>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Graduation modes — shown when priority === 0 (all 7 phases validated) */}
      {!compact && nextAction?.type === 'CHOOSE_GRADUATION_MODE' && nextAction?.graduation_modes?.length > 0 && (
        <div>
          <p className="text-xs font-bold text-muted-foreground uppercase tracking-widest mb-2">Choose Your Next Mode</p>
          <div className="grid grid-cols-1 gap-1.5">
            {nextAction.graduation_modes.map(m => {
              // Each mode links to the most relevant existing page
              const modeLinks = {
                operations:     '/mode/continue',
                growth:         '/mode/scale',
                funding:        '/mode/scale',
                optimization:   '/mode/optimization',
                accountability:  '/mode/pause',
                monitoring:     '/mode/monitoring',
                new_venture:    '/mode/pivot',
              }
              const to = modeLinks[m.id] || '/venture-profile'
              return (
                <Link
                  key={m.id}
                  to={to}
                  className="flex items-start gap-2 rounded-lg border border-border bg-muted hover:bg-muted px-3 py-2 transition-colors group"
                >
                  <Trophy className="h-3.5 w-3.5 text-emerald-700 mt-0.5 shrink-0" />
                  <div className="flex-1 min-w-0">
                    <p className="text-xs font-semibold text-foreground group-hover:text-foreground transition-colors">{m.label}</p>
                    <p className="text-xs text-muted-foreground leading-snug">{m.description}</p>
                  </div>
                  <ArrowRight className="h-3 w-3 text-muted-foreground group-hover:text-muted-foreground mt-0.5 shrink-0" />
                </Link>
              )
            })}
          </div>
        </div>
      )}

      {/* Counters row */}
      {!compact && (pendingCount > 0 || waitingCount > 0 || staleCount > 0) && (
        <div className="flex items-center gap-3 flex-wrap text-xs">
          {pendingCount > 0 && (
            <Link to="/action-center" className="flex items-center gap-1 text-amber-800 hover:text-amber-800 transition-colors">
              <CheckCircle2 className="h-3 w-3" />
              {pendingCount} pending approval{pendingCount !== 1 ? 's' : ''}
            </Link>
          )}
          {waitingCount > 0 && (
            <Link to="/action-center" className="flex items-center gap-1 text-sky-400/70 hover:text-sky-400 transition-colors">
              <Clock className="h-3 w-3" />
              {waitingCount} awaiting outcome
            </Link>
          )}
          {staleCount > 0 && (
            <span className="flex items-center gap-1 text-primary">
              <AlertTriangle className="h-3 w-3" />
              {staleCount} stale item{staleCount !== 1 ? 's' : ''}
            </span>
          )}
        </div>
      )}

      {/* Do-not-do-yet warnings (collapsible) */}
      {warnCount > 0 && (
        <div>
          <button
            onClick={() => setShowWarnings(v => !v)}
            className="flex items-center gap-1 text-xs text-primary hover:text-primary transition-colors"
          >
            <ShieldAlert className="h-3 w-3" />
            {warnCount} do-not-do-yet warning{warnCount !== 1 ? 's' : ''}
            {showWarnings ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
          </button>
          {showWarnings && (
            <ul className="mt-1.5 space-y-1">
              {guidance.do_not_do_yet.slice(0, 3).map((w, i) => (
                <li key={i} className="text-xs text-primary bg-primary/5 border border-primary/15 rounded px-2 py-1">
                  {w.reason || w.code || String(w)}
                </li>
              ))}
              {warnCount > 3 && (
                <li className="text-xs text-muted-foreground">+{warnCount - 3} more warnings</li>
              )}
            </ul>
          )}
        </div>
      )}

      {/* Position hint (compact) */}
      {guidance.current_position && (
        <div className="text-xs text-muted-foreground border-t border-border pt-2 flex items-center gap-2">
          <span className="capitalize">{guidance.current_position.phase_id?.replace(/_/g, ' ') || 'Phase unknown'}</span>
          <span>·</span>
          <span>{guidance.current_position.phase_status}</span>
          {guidance.computed_at && (
            <>
              <span>·</span>
              <span>{timeAgo(guidance.computed_at)}</span>
            </>
          )}
        </div>
      )}

      {/* TASK-11: Mentor CTA when action type suggests it */}
      {nextAction?.type === 'FIND_MENTOR' && (
        <Link to="/action-center"
          className="flex items-center gap-2 text-xs text-primary hover:text-primary bg-primary/5 border border-primary/15 rounded-lg px-3 py-2 transition-colors">
          <Users className="h-3.5 w-3.5 flex-shrink-0" />
          <span>Start mentor search in Action Center</span>
          <ArrowRight className="h-3 w-3 ml-auto" />
        </Link>
      )}
    </div>
  )
}
