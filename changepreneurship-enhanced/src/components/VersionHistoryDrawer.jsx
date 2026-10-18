/**
 * VersionHistoryDrawer — TASK-10
 * Slide-in drawer showing version history for any phase deliverable.
 * CEO §3.5: "Preserve version history for learning, accountability, and traceability."
 */
import React, { useEffect, useState } from 'react'
import { X, History, Clock, CheckCircle2, Loader2, ChevronRight } from 'lucide-react'
import apiService from '@/services/api.js'

// ── Config ────────────────────────────────────────────────────────────────────
const PHASE_HISTORY_ENDPOINT = {
  1: '/v1/phase1/history',
  2: '/v1/phase2/history',
  3: '/v1/phase3/history',
  4: '/v1/phase4/history',
  5: '/v1/phase5/history',
  6: '/v1/phase6/history',
}

const STATUS_LABEL = {
  APPROVED:    { text: 'Approved',    color: 'text-emerald-700' },
  DRAFT:       { text: 'Draft',       color: 'text-amber-800' },
  STALE:       { text: 'Stale',       color: 'text-primary' },
  INVALIDATED: { text: 'Invalidated', color: 'text-red-700' },
  CLARIFIED:   { text: 'Clarified',   color: 'text-primary' },
  COMPLETE:    { text: 'Complete',    color: 'text-emerald-700' },
  PROCEED_TO_PROTOTYPE:    { text: 'Proceed to Prototype', color: 'text-emerald-700' },
  REVISE_COMPONENTS:       { text: 'Revise Components',    color: 'text-amber-800' },
  SEEK_PROFESSIONAL_SUPPORT: { text: 'Seek Support',       color: 'text-primary' },
  PAUSE_AND_VALIDATE:      { text: 'Pause & Validate',     color: 'text-red-700' },
}

function statusStyle(val) {
  return STATUS_LABEL[val] || { text: val, color: 'text-muted-foreground' }
}

function VersionRow({ entry, isLatest }) {
  const dateStr = entry.created_at
    ? new Date(entry.created_at).toLocaleDateString('en-GB', { year: 'numeric', month: 'short', day: 'numeric' })
    : 'Unknown date'
  const timeStr = entry.created_at
    ? new Date(entry.created_at).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' })
    : ''

  // Pick a meaningful status field — could be decision, deliverable_status, status etc.
  const statusValue = entry.decision || entry.deliverable_status || entry.status
  const st = statusValue ? statusStyle(statusValue) : null
  const score = entry.readiness_score ?? entry.coherence_score ?? entry.overall_score ?? null

  return (
    <div className={`relative flex gap-4 pb-6 last:pb-0 ${isLatest ? '' : ''}`}>
      {/* Timeline line */}
      <div className="flex flex-col items-center">
        <div className={`rounded-full flex-shrink-0 flex items-center justify-center ${
          isLatest
            ? 'w-8 h-8 bg-primary/20 border-2 border-primary/60'
            : 'w-6 h-6 bg-card border border-border mt-1'
        }`}>
          {isLatest
            ? <CheckCircle2 className="h-3.5 w-3.5 text-primary" />
            : <Clock className="h-3 w-3 text-muted-foreground" />}
        </div>
        <div className="w-px flex-1 bg-card mt-1 last:hidden" />
      </div>

      {/* Content */}
      <div className={`flex-1 bg-card border rounded-xl px-4 py-3 ${
        isLatest ? 'border-primary/25' : 'border-border'
      }`}>
        <div className="flex items-center gap-2 flex-wrap mb-1">
          <span className={`text-xs font-bold ${isLatest ? 'text-foreground' : 'text-muted-foreground'}`}>
            Version {entry.version}
          </span>
          {isLatest && (
            <span className="text-xs font-semibold px-1.5 py-0.5 rounded-full bg-primary/15 border border-primary/25 text-primary">
              Current
            </span>
          )}
          {st && (
            <span className={`text-xs ${st.color}`}>{st.text}</span>
          )}
          {score !== null && score !== undefined && (
            <span className="text-xs text-muted-foreground">{score}/100</span>
          )}
          {entry.venture_type && (
            <span className="text-xs text-muted-foreground">{entry.venture_type}</span>
          )}
        </div>
        <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
          <Clock className="h-3 w-3" />
          <span>{dateStr}</span>
          {timeStr && <span>at {timeStr}</span>}
        </div>
        {Array.isArray(entry.blockers) && entry.blockers.length > 0 && (
          <div className="mt-1.5">
            <p className="text-xs text-red-700">{entry.blockers.length} blocker{entry.blockers.length > 1 ? 's' : ''} at this version</p>
          </div>
        )}
      </div>
    </div>
  )
}

/**
 * Props:
 *   phaseNum (number 1-6)
 *   open (bool)
 *   onClose (fn)
 */
export default function VersionHistoryDrawer({ phaseNum, open, onClose }) {
  const [data, setData] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  useEffect(() => {
    if (!open || !phaseNum) return
    setLoading(true); setError(null); setData(null)
    const endpoint = PHASE_HISTORY_ENDPOINT[phaseNum]
    if (!endpoint) { setError('History not available for this phase.'); setLoading(false); return }

    apiService.get(endpoint)
      .then(r => r.json?.())
      .then(d => setData(d))
      .catch(() => setError('Could not load version history.'))
      .finally(() => setLoading(false))
  }, [open, phaseNum])

  if (!open) return null

  return (
    <>
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-black/60 z-40"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Drawer */}
      <div className="fixed right-0 top-0 bottom-0 w-full max-w-md bg-background border-l border-border z-50 flex flex-col shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-border">
          <div className="flex items-center gap-2.5">
            <History className="h-4 w-4 text-primary" />
            <div>
              <p className="text-sm font-bold text-foreground">
                {data?.deliverable || `Phase ${phaseNum} History`}
              </p>
              {data?.phase_label && (
                <p className="text-xs text-muted-foreground">Phase {phaseNum} — {data.phase_label}</p>
              )}
            </div>
          </div>
          <button onClick={onClose} className="text-muted-foreground hover:text-foreground transition-colors p-1">
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-5 py-5">
          {loading && (
            <div className="flex items-center justify-center py-16">
              <Loader2 className="h-5 w-5 animate-spin text-primary mr-2" />
              <span className="text-muted-foreground text-sm">Loading history…</span>
            </div>
          )}

          {!loading && error && (
            <div className="bg-red-500/10 border border-red-500/25 rounded-xl p-4 text-red-700 text-sm">
              {error}
            </div>
          )}

          {!loading && !error && data && (data.versions || []).length === 0 && (
            <div className="text-center py-12">
              <History className="h-8 w-8 text-muted-foreground mx-auto mb-3" />
              <p className="text-muted-foreground text-sm">No version history yet.</p>
              <p className="text-muted-foreground text-xs mt-1">
                Complete this phase to create the first version.
              </p>
            </div>
          )}

          {!loading && !error && data && (data.versions || []).length > 0 && (
            <div>
              <p className="text-xs text-muted-foreground mb-4 uppercase tracking-wide font-semibold">
                {(data.versions || []).length} version{(data.versions || []).length !== 1 ? 's' : ''}
              </p>
              <div>
                {(data.versions || []).map((v, i) => (
                  <VersionRow key={v.version ?? i} entry={v} isLatest={v.is_latest === true || i === 0} />
                ))}
              </div>
            </div>
          )}

          {/* CEO note */}
          <p className="text-xs text-muted-foreground text-center mt-6">
            CEO §3.5: "Preserve version history for learning, accountability, and traceability."
          </p>
        </div>
      </div>
    </>
  )
}
