/**
 * EvidencePromptBanner — Area 2: Evidence Ledger as Currency
 *
 * Inline callout embedded in phase screens (Phase 3, Phase 4) that shows:
 *   - Current evidence count for the phase
 *   - What evidence is needed to unlock downstream gates
 *   - Link to Evidence Ledger with phase pre-selected
 *
 * Props:
 *   phaseNum   — 1-7 (integer, for filtering evidence by phase)
 *   phaseLabel — human-readable label e.g. "Market Research"
 *   minDirect  — how many DIRECT/BEHAVIORAL items are required (default 1 for Phase 4)
 *   collapsed  — start collapsed (default false)
 */
import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router'
import { FlaskConical, ChevronDown, ChevronUp, CheckCircle2, AlertTriangle, Plus, ArrowRight } from 'lucide-react'
import apiService from '../../services/api'
import { useVentureState } from '../../contexts/VentureStateContext'

const STRENGTH_COLORS = {
  BEHAVIORAL: 'text-emerald-700',
  DIRECT:     'text-primary',
  INDIRECT:   'text-primary',
  AI_RESEARCH:'text-muted-foreground',
  DESK_RESEARCH: 'text-amber-800',
  OPINION:    'text-primary',
  BELIEF:     'text-red-700',
}

export default function EvidencePromptBanner({ phaseNum, phaseLabel = 'this phase', minDirect = 0, collapsed = false }) {
  const [open, setOpen] = useState(!collapsed)
  const [evidence, setEvidence] = useState([])
  const [evidenceTotal, setEvidenceTotal] = useState(0)
  const [directCount, setDirectCount] = useState(0)
  const [loading, setLoading] = useState(true)
  const { staleEvidence } = useVentureState()

  const fetchPhaseEvidence = useCallback(() => {
    setLoading(true)
    apiService.get(`/v1/evidence?phase=${phaseNum}&per_page=3`)
      .then(res => {
        if (res.success) {
          setEvidence(res.data?.entries ?? [])
          setEvidenceTotal(res.data?.total ?? 0)
          setDirectCount(res.data?.matching_direct_count ?? 0)
        }
      })
      .catch(() => {})
      .finally(() => setLoading(false))
  }, [phaseNum])

  useEffect(() => {
    fetchPhaseEvidence()
  }, [fetchPhaseEvidence])

  // Refresh when evidence is added anywhere on the page
  useEffect(() => {
    const onAdded = () => fetchPhaseEvidence()
    window.addEventListener('cp:evidence-added', onAdded)
    return () => window.removeEventListener('cp:evidence-added', onAdded)
  }, [fetchPhaseEvidence])

  const hasStale = staleEvidence.some(s => s.phase === phaseNum)
  const gapMet = minDirect === 0 ? true : directCount >= minDirect

  const borderColor = !gapMet
    ? 'border-amber-500/30 bg-amber-500/5'
    : hasStale
    ? 'border-yellow-500/20 bg-yellow-500/5'
    : 'border-emerald-500/20 bg-emerald-500/5'

  const ledgerUrl = `/evidence-ledger?phase=${phaseNum}`

  return (
    <div className={`rounded-xl border ${borderColor} mb-4`}>
      {/* Header */}
      <button
        type="button"
        onClick={() => setOpen(o => !o)}
        className="w-full flex items-center gap-3 px-4 py-3 text-left"
      >
        <FlaskConical className={`h-4 w-4 shrink-0 ${!gapMet ? 'text-amber-800' : 'text-emerald-700'}`} />
        <div className="flex-1 min-w-0">
          <span className="text-sm font-semibold text-foreground">
            Evidence for {phaseLabel}
          </span>
          <span className="ml-2 text-xs text-muted-foreground">
            {loading ? '…' : `${evidenceTotal} item${evidenceTotal !== 1 ? 's' : ''} recorded`}
            {minDirect > 0 && !loading && (
              <span className={`ml-2 ${gapMet ? 'text-emerald-700' : 'text-amber-800'}`}>
                · {directCount}/{minDirect} direct
              </span>
            )}
          </span>
        </div>
        {!gapMet && (
          <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-amber-500/15 border border-amber-500/30 text-amber-800 uppercase tracking-wide shrink-0">
            Needed for gate
          </span>
        )}
        {gapMet && evidenceTotal > 0 && (
          <CheckCircle2 className="h-4 w-4 text-emerald-700 shrink-0" />
        )}
        {open
          ? <ChevronUp className="h-4 w-4 text-muted-foreground shrink-0" />
          : <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0" />
        }
      </button>

      {/* Body */}
      {open && (
        <div className="px-4 pb-4 border-t border-border pt-3 space-y-3">

          {/* Evidence requirement context */}
          {minDirect > 0 && (
            <p className={`text-xs leading-relaxed ${!gapMet ? 'text-amber-800' : 'text-muted-foreground'}`}>
              {!gapMet
                ? `Phase ${phaseNum + 1 === 5 ? 4 : phaseNum} gate requires at least ${minDirect} DIRECT or BEHAVIORAL evidence item${minDirect > 1 ? 's' : ''} (customer interview, survey, payment, pilot).`
                : `Gate evidence requirement met. ${hasStale ? 'Some items may be stale — consider refreshing.' : 'Keep adding more to strengthen your case.'}`
              }
            </p>
          )}

          {/* Stale alert */}
          {hasStale && (
            <div className="flex items-start gap-2 text-xs text-amber-800">
              <AlertTriangle className="h-3.5 w-3.5 mt-0.5 shrink-0" />
              <span>Some evidence for this phase is stale and may weaken your gate status.</span>
            </div>
          )}

          {/* Recent evidence list */}
          {!loading && evidence.length > 0 && (
            <div className="space-y-1.5">
              {evidence.slice(0, 3).map(e => (
                <div key={e.id} className="flex items-start gap-2 text-xs">
                  <span className={`font-semibold shrink-0 ${STRENGTH_COLORS[e.strength] || 'text-muted-foreground'}`}>
                    {e.strength}
                  </span>
                  <span className="text-muted-foreground truncate">{e.description}</span>
                </div>
              ))}
              {evidenceTotal > evidence.length && (
                <p className="text-xs text-muted-foreground">+{evidenceTotal - evidence.length} more in ledger</p>
              )}
            </div>
          )}

          {!loading && evidenceTotal === 0 && (
            <p className="text-xs text-muted-foreground italic">No evidence recorded for this phase yet.</p>
          )}

          {/* Actions */}
          <div className="flex gap-2 pt-1">
            <Link
              to={ledgerUrl}
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-primary/15 border border-primary/25 text-primary hover:bg-primary/25 transition-colors text-xs font-medium"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Evidence
            </Link>
            <Link
              to="/evidence-ledger"
              className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-muted border border-border text-muted-foreground hover:text-foreground transition-colors text-xs"
            >
              View Ledger
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </div>
      )}
    </div>
  )
}
