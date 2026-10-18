/**
 * ContradictionBanner — Sprint eco-system-wiring
 *
 * Calls POST /api/v1/routing/contradictions with the user's current
 * assessment responses and surfaces any cross-phase logical conflicts.
 *
 * CEO doc §2.5: "Platform fails if it does not detect contradictions
 * across phases that reveal a flawed founder self-assessment."
 *
 * Example contradiction: Phase 1 says "no technical skills" but
 * Phase 4 defines a software product as the core deliverable.
 *
 * API: POST /api/v1/routing/contradictions
 *   Body: { responses: { question_id: answer, ... } }
 *   Response: { has_blocking_contradiction, max_level, summary, contradictions: [...] }
 *
 * This component fetches the user's current FRP responses via
 * GET /api/v1/phase1/report, which includes question-level data,
 * and passes them to the contradiction endpoint.
 */
import React, { useState, useEffect, useCallback } from 'react'
import apiService from '../../services/api'
import { macroDimensionLabel } from '../../lib/macroDimensionLabels.js'
import { AlertTriangle, ChevronDown, ChevronUp, X, RefreshCw } from 'lucide-react'

const LEVEL_STYLE = {
  5: { bar: 'bg-destructive',    border: 'border-red-500/40',    bg: 'bg-red-50',    text: 'text-red-700',    badge: 'bg-red-500/15 text-red-700 border-red-500/20',    icon: 'text-red-700'    },
  4: { bar: 'bg-destructive',    border: 'border-red-400/30',    bg: 'bg-red-50',    text: 'text-red-700',    badge: 'bg-red-400/15 text-red-700 border-red-400/20',    icon: 'text-red-700'    },
  3: { bar: 'bg-primary', border: 'border-primary/40', bg: 'bg-accent', text: 'text-primary', badge: 'bg-primary/15 text-primary border-primary/20', icon: 'text-primary' },
  2: { bar: 'bg-yellow-500', border: 'border-yellow-500/30', bg: 'bg-yellow-50', text: 'text-amber-800', badge: 'bg-yellow-500/15 text-amber-800 border-yellow-500/20', icon: 'text-amber-800' },
  1: { bar: 'bg-yellow-400', border: 'border-yellow-400/20', bg: 'bg-yellow-50', text: 'text-amber-800', badge: 'bg-yellow-400/10 text-amber-800 border-yellow-400/20', icon: 'text-amber-800' },
}

function ContradictionCard({ c }) {
  const [open, setOpen] = useState(false)
  const s = LEVEL_STYLE[c.level] || LEVEL_STYLE[1]
  const dimensionA = macroDimensionLabel(c.dimension_a)
  const dimensionB = macroDimensionLabel(c.dimension_b)
  const severity = c.level >= 5 ? 'Urgent' : c.level >= 4 ? 'Important' : c.level >= 3 ? 'Needs attention' : 'Worth checking'
  return (
    <div className={`rounded-lg border ${s.border} ${s.bg} overflow-hidden`}>
      <button
        className="w-full flex items-start gap-3 px-4 py-3 text-left"
        onClick={() => setOpen(o => !o)}
      >
        <AlertTriangle className={`h-4 w-4 mt-0.5 shrink-0 ${s.icon}`} />
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 flex-wrap">
            <span className={`text-xs font-bold px-1.5 py-0.5 rounded border ${s.badge}`}>{severity}</span>
            {dimensionA && dimensionB && (
              <span className={`text-xs ${s.text}`}>{dimensionA} ↔ {dimensionB}</span>
            )}
          </div>
          <p className="text-sm text-foreground mt-1 leading-snug">{c.explanation}</p>
        </div>
        {open
          ? <ChevronUp className="h-4 w-4 text-muted-foreground shrink-0 mt-0.5" />
          : <ChevronDown className="h-4 w-4 text-muted-foreground shrink-0 mt-0.5" />
        }
      </button>

      {open && (
        <div className="px-4 pb-3 pt-1 border-t border-border space-y-2">
          {c.recommendation && (
            <div>
              <p className="text-xs font-bold text-muted-foreground uppercase tracking-wider mb-1">Recommendation</p>
              <p className="text-xs text-muted-foreground leading-relaxed">{c.recommendation}</p>
            </div>
          )}
          {c.affected_actions?.length > 0 && (
            <div>
              <p className="text-xs font-bold text-muted-foreground uppercase tracking-wider mb-1">Affected Actions</p>
              <div className="flex flex-wrap gap-1">
                {c.affected_actions.map((a, i) => (
                  <span key={i} className="text-xs px-1.5 py-0.5 rounded bg-muted text-muted-foreground border border-border">
                    {a}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

export default function ContradictionBanner() {
  const [result, setResult]       = useState(null)
  const [loading, setLoading]     = useState(false)
  const [dismissed, setDismissed] = useState(false)
  const [expanded, setExpanded]   = useState(false)

  const check = useCallback(async () => {
    setLoading(true)
    // Step 1: get phase1 report to get current responses map
    const frpRes = await apiService.request('/v1/phase1/report')
    if (!frpRes.success || !frpRes.data) {
      setLoading(false)
      return
    }

    // Build a flat responses dict from the FRP data
    const frp = frpRes.data
    const responses = {}

    // Map known FRP fields to question-id-like keys
    if (frp.skills_experience_score      != null) responses.skills_experience_score      = frp.skills_experience_score
    if (frp.business_model_score         != null) responses.business_model_score         = frp.business_model_score
    if (frp.network_mentorship_score     != null) responses.network_mentorship_score     = frp.network_mentorship_score
    if (frp.personal_stability_score     != null) responses.personal_stability_score     = frp.personal_stability_score
    if (frp.motivation_quality_score     != null) responses.motivation_quality_score     = frp.motivation_quality_score
    if (frp.founder_market_fit_score     != null) responses.founder_market_fit_score     = frp.founder_market_fit_score
    if (frp.detected_scenario)        responses.detected_scenario   = frp.detected_scenario
    if (frp.recommended_route)        responses.recommended_route   = frp.recommended_route
    if (frp.risk_level)               responses.risk_level          = frp.risk_level

    // Also pull in phase3 market data if available
    const p3Res = await apiService.request('/v1/phase3/report')
    if (p3Res.success && p3Res.data?.report) {
      const r = p3Res.data.report
      if (r.validity_score  != null) responses.market_validity_score = r.validity_score
      if (r.evidence_count  != null) responses.market_evidence_count = r.evidence_count
      const marketVerdict = r.final_recommendation || r.verdict
      if (marketVerdict)             responses.market_verdict        = marketVerdict
    }

    // Step 2: call contradiction detector
    const contRes = await apiService.request('/v1/routing/contradictions', {
      method: 'POST',
      body: JSON.stringify({ responses }),
    })
    if (contRes.success && contRes.data) {
      setResult(contRes.data)
    }
    setLoading(false)
  }, [])

  useEffect(() => { check() }, [check])

  if (dismissed || loading)           return null
  if (!result)                        return null
  if (!result.contradictions?.length) return null

  const maxLevel = result.max_level || 1
  const isBlocking = result.has_blocking_contradiction
  const s = LEVEL_STYLE[Math.min(maxLevel, 5)] || LEVEL_STYLE[1]
  const visible = expanded ? result.contradictions : result.contradictions.slice(0, 2)
  const overflow = result.contradictions.length - 2

  return (
    <div className={`rounded-2xl border ${s.border} ${s.bg} p-5 relative`}>
      {/* Dismiss */}
      <button
        onClick={() => setDismissed(true)}
        className="absolute top-4 right-4 text-muted-foreground hover:text-muted-foreground transition-colors"
        aria-label="Dismiss"
      >
        <X className="h-4 w-4" />
      </button>

      {/* Header */}
      <div className="flex items-start gap-3 mb-4 pr-6">
        <div className={`p-1.5 rounded-lg bg-muted shrink-0`}>
          <AlertTriangle className={`h-4 w-4 ${s.icon}`} />
        </div>
        <div className="flex-1">
          <div className="flex items-center gap-2 flex-wrap">
            <p className="text-foreground font-semibold text-sm">
              {isBlocking ? 'Blocking Contradiction Detected' : 'Cross-Phase Contradictions'}
            </p>
            <span className={`text-xs font-bold px-2 py-0.5 rounded-full border ${s.badge}`}>
              {result.contradictions.length} issue{result.contradictions.length > 1 ? 's' : ''}
              {isBlocking ? ' · BLOCKING' : ''}
            </span>
          </div>
          <p className="text-muted-foreground text-xs mt-0.5 leading-snug">
            {result.summary || 'Conflicting signals detected across your phase responses.'}
          </p>
        </div>
      </div>

      {/* Contradiction cards */}
      <div className="space-y-2">
        {visible.map((c, i) => (
          <ContradictionCard key={i} c={c} />
        ))}
      </div>

      {/* Show more / less */}
      {result.contradictions.length > 2 && (
        <button
          onClick={() => setExpanded(e => !e)}
          className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground hover:text-foreground transition-colors"
        >
          {expanded
            ? <><ChevronUp className="h-3 w-3" /> Show less</>
            : <><ChevronDown className="h-3 w-3" /> +{overflow} more issue{overflow > 1 ? 's' : ''}</>
          }
        </button>
      )}

      {/* Re-run */}
      <button
        onClick={check}
        className="mt-3 flex items-center gap-1.5 text-xs text-muted-foreground hover:text-muted-foreground transition-colors"
      >
        <RefreshCw className="h-3 w-3" /> Re-analyse contradictions
      </button>
    </div>
  )
}
