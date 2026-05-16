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
  APPROVED:    { text: 'Approved',    color: 'text-emerald-400' },
  DRAFT:       { text: 'Draft',       color: 'text-yellow-400' },
  STALE:       { text: 'Stale',       color: 'text-orange-400' },
  INVALIDATED: { text: 'Invalidated', color: 'text-red-400' },
  CLARIFIED:   { text: 'Clarified',   color: 'text-cyan-400' },
  COMPLETE:    { text: 'Complete',    color: 'text-emerald-400' },
  PROCEED_TO_PROTOTYPE:    { text: 'Proceed to Prototype', color: 'text-emerald-400' },
  REVISE_COMPONENTS:       { text: 'Revise Components',    color: 'text-yellow-400' },
  SEEK_PROFESSIONAL_SUPPORT: { text: 'Seek Support',       color: 'text-orange-400' },
  PAUSE_AND_VALIDATE:      { text: 'Pause & Validate',     color: 'text-red-400' },
}

function statusStyle(val) {
  return STATUS_LABEL[val] || { text: val, color: 'text-gray-400' }
}

function VersionRow({ entry, isLatest }) {
  const dateStr = entry.created_at
    ? new Date(entry.created_at).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' })
    : 'Unknown date'
  const timeStr = entry.created_at
    ? new Date(entry.created_at).toLocaleTimeString(undefined, { hour: '2-digit', minute: '2-digit' })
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
            ? 'w-8 h-8 bg-indigo-500/20 border-2 border-indigo-500/60'
            : 'w-6 h-6 bg-gray-800 border border-gray-700 mt-1'
        }`}>
          {isLatest
            ? <CheckCircle2 className="h-3.5 w-3.5 text-indigo-400" />
            : <Clock className="h-3 w-3 text-gray-600" />}
        </div>
        <div className="w-px flex-1 bg-gray-800 mt-1 last:hidden" />
      </div>

      {/* Content */}
      <div className={`flex-1 bg-gray-900/60 border rounded-xl px-4 py-3 ${
        isLatest ? 'border-indigo-500/25' : 'border-gray-700/50'
      }`}>
        <div className="flex items-center gap-2 flex-wrap mb-1">
          <span className={`text-xs font-bold ${isLatest ? 'text-white' : 'text-gray-400'}`}>
            Version {entry.version}
          </span>
          {isLatest && (
            <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded-full bg-indigo-500/15 border border-indigo-500/25 text-indigo-300">
              Current
            </span>
          )}
          {st && (
            <span className={`text-[10px] ${st.color}`}>{st.text}</span>
          )}
          {score !== null && score !== undefined && (
            <span className="text-[10px] text-gray-500">{score}/100</span>
          )}
          {entry.venture_type && (
            <span className="text-[10px] text-gray-500">{entry.venture_type}</span>
          )}
        </div>
        <div className="flex items-center gap-1.5 text-[11px] text-gray-600">
          <Clock className="h-3 w-3" />
          <span>{dateStr}</span>
          {timeStr && <span>at {timeStr}</span>}
        </div>
        {Array.isArray(entry.blockers) && entry.blockers.length > 0 && (
          <div className="mt-1.5">
            <p className="text-[10px] text-red-400">{entry.blockers.length} blocker{entry.blockers.length > 1 ? 's' : ''} at this version</p>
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
      <div className="fixed right-0 top-0 bottom-0 w-full max-w-md bg-gray-950 border-l border-gray-800 z-50 flex flex-col shadow-2xl">
        {/* Header */}
        <div className="flex items-center justify-between px-5 py-4 border-b border-gray-800">
          <div className="flex items-center gap-2.5">
            <History className="h-4 w-4 text-indigo-400" />
            <div>
              <p className="text-sm font-bold text-white">
                {data?.deliverable || `Phase ${phaseNum} History`}
              </p>
              {data?.phase_label && (
                <p className="text-[11px] text-gray-500">Phase {phaseNum} — {data.phase_label}</p>
              )}
            </div>
          </div>
          <button onClick={onClose} className="text-gray-500 hover:text-white transition-colors p-1">
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto px-5 py-5">
          {loading && (
            <div className="flex items-center justify-center py-16">
              <Loader2 className="h-5 w-5 animate-spin text-indigo-400 mr-2" />
              <span className="text-gray-400 text-sm">Loading history…</span>
            </div>
          )}

          {!loading && error && (
            <div className="bg-red-500/10 border border-red-500/25 rounded-xl p-4 text-red-300 text-sm">
              {error}
            </div>
          )}

          {!loading && !error && data && (data.versions || []).length === 0 && (
            <div className="text-center py-12">
              <History className="h-8 w-8 text-gray-700 mx-auto mb-3" />
              <p className="text-gray-400 text-sm">No version history yet.</p>
              <p className="text-gray-600 text-xs mt-1">
                Complete this phase to create the first version.
              </p>
            </div>
          )}

          {!loading && !error && data && (data.versions || []).length > 0 && (
            <div>
              <p className="text-xs text-gray-600 mb-4 uppercase tracking-wide font-semibold">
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
          <p className="text-[10px] text-gray-700 text-center mt-6">
            CEO §3.5: "Preserve version history for learning, accountability, and traceability."
          </p>
        </div>
      </div>
    </>
  )
}
