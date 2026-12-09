/**
 * StrategyEnginePage — S4-1 Decision Cockpit
 * Route: /strategy-engine
 *
 * CEO requirement: Strategy Engine must be a decision cockpit, not a report viewer.
 * Answers: mode, why, evidence, blockers, options, CTA, sensitivity.
 */
import React, { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router'
import apiService from '../services/api'
import {
  BarChart3, Loader2, RefreshCw, ArrowRight, AlertTriangle,
  CheckCircle2, XCircle, Zap, GitCompare, ChevronDown, ChevronRight, Scale,
} from 'lucide-react'
import RealityCheckDrawer from '../components/venture/RealityCheckDrawer.jsx'

// ── Status/mode style maps ─────────────────────────────────────────────────
const DIAGNOSIS_STATUS_STYLE = {
  ACTIVE:      { color: 'text-emerald-700', bg: 'bg-emerald-500/10 border-emerald-500/25' },
  IN_PROGRESS: { color: 'text-primary',  bg: 'bg-primary/10  border-primary/25'  },
  BLOCKED:     { color: 'text-red-700',     bg: 'bg-red-500/10     border-red-500/25'     },
}

// ── Diagnosis panel ────────────────────────────────────────────────────────
function DiagnosisPanel({ diagnosis }) {
  const [whyOpen, setWhyOpen] = useState(false)
  const style = DIAGNOSIS_STATUS_STYLE[diagnosis?.status] || DIAGNOSIS_STATUS_STYLE.IN_PROGRESS
  return (
    <div className={`rounded-xl border p-5 ${style.bg}`} data-testid="strategic-mode-card" data-strategy-diagnosis="strategy-diagnosis">
      <div className="flex items-start gap-3">
        <BarChart3 className={`h-5 w-5 mt-0.5 shrink-0 ${style.color}`} />
        <div className="flex-1">
          <p className={`text-xs font-bold uppercase tracking-wider mb-1 ${style.color}`}>
            Strategic Mode
          </p>
          <h2 className="text-xl font-bold text-foreground">{diagnosis?.mode_label || 'Computing…'}</h2>
          <p className="text-xs text-muted-foreground mt-0.5">{diagnosis?.phase_label}</p>

          {/* "Why this mode?" accordion */}
          {diagnosis?.why_mode && (
            <div className="mt-3">
              <button
                onClick={() => setWhyOpen(v => !v)}
                className={`flex items-center gap-1.5 text-xs font-medium ${style.color} hover:opacity-80 transition-opacity`}
              >
                {whyOpen ? <ChevronDown className="h-3.5 w-3.5" /> : <ChevronRight className="h-3.5 w-3.5" />}
                Why this mode?
              </button>
              {whyOpen && (
                <p className="text-sm text-foreground mt-2 leading-relaxed border-t border-border pt-2">
                  {diagnosis.why_mode}
                </p>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

// ── Option card ────────────────────────────────────────────────────────────
function OptionCard({ option }) {
  const [open, setOpen] = useState(false)
  return (
    <div
      className={`rounded-xl border transition-colors ${
        option.recommended
          ? 'border-primary/30 bg-primary/8'
          : 'border-border bg-muted'
      }`}
      data-testid={`strategy-option-${option.id}`}
    >
      <div className="px-5 py-4">
        <div className="flex items-start justify-between gap-2">
          <div>
            <div className="flex items-center gap-2 mb-1">
              {option.recommended && (
                <span className="text-xs font-bold uppercase px-1.5 py-0.5 rounded bg-primary/20 text-primary border border-primary/30">
                  Recommended
                </span>
              )}
              <span className="text-sm font-semibold text-foreground">{option.title}</span>
            </div>
            <p className="text-xs text-muted-foreground leading-relaxed">{option.description}</p>
          </div>
          <button
            type="button" aria-expanded={open} aria-label={`${open ? 'Hide' : 'Review'} ${option.title}`}
            onClick={() => setOpen(v => !v)}
            className="cp-icon-button"
          >
            {open ? <ChevronDown className="h-4 w-4" /> : <ChevronRight className="h-4 w-4" />}
          </button>
        </div>

        {open && (
          <div className="mt-4 space-y-3 border-t border-border pt-4">
            {option.evidence_for?.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-emerald-700 uppercase tracking-wide mb-1.5">Evidence for this option</p>
                {option.evidence_for.map((e, i) => (
                  <div key={i} className="flex items-start gap-1.5 mb-1">
                    <CheckCircle2 className="h-3 w-3 text-emerald-700 mt-0.5 shrink-0" />
                    <span className="text-xs text-foreground">{e}</span>
                  </div>
                ))}
              </div>
            )}
            {option.risks?.length > 0 && (
              <div>
                <p className="text-xs font-semibold text-amber-800 uppercase tracking-wide mb-1.5">Risks</p>
                {option.risks.map((r, i) => (
                  <div key={i} className="flex items-start gap-1.5 mb-1">
                    <AlertTriangle className="h-3 w-3 text-amber-800 mt-0.5 shrink-0" />
                    <span className="text-xs text-foreground">{r}</span>
                  </div>
                ))}
              </div>
            )}
            {option.tradeoffs && (
              <div className="rounded-lg bg-muted border border-border px-3 py-2">
                <p className="text-xs text-muted-foreground uppercase tracking-wide mb-0.5">Tradeoff</p>
                <p className="text-xs text-foreground">{option.tradeoffs}</p>
              </div>
            )}
          </div>
        )}

        <p className="text-xs text-muted-foreground mt-2 leading-snug italic">{option.tradeoffs}</p>
      </div>
    </div>
  )
}

// ── Evidence sentences panel (with claim-level items) ─────────────────────
function EvidencePanel({ sentences, withClaims }) {
  const claims = withClaims || []
  if (!sentences?.length && !claims.length) return (
    <div className="rounded-xl border border-border bg-muted p-5">
      <p className="text-xs font-bold text-muted-foreground uppercase tracking-wider mb-2">Evidence basis</p>
      <p className="text-xs text-muted-foreground">No evidence recorded yet. Add evidence to strengthen your strategy.</p>
    </div>
  )
  return (
    <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 p-5" data-testid="strategy-evidence">
      <p className="text-xs font-bold text-emerald-700 uppercase tracking-wider mb-3">Evidence supporting this strategy</p>
      {/* Claim-level evidence items FIRST */}
      {claims.length > 0 && (
        <div className="space-y-2 mb-3">
          <p className="text-xs text-muted-foreground uppercase tracking-wide mb-2">Claim-level evidence</p>
          {claims.slice(0, 4).map((item, i) => {
            const impact = item.impact || {}
            const isHigh = impact.strength_level === 'HIGH'
            return (
              <div key={item.id || i} className={`rounded-lg px-3 py-2 border text-xs ${
                isHigh ? 'border-emerald-500/20 bg-emerald-500/5' : 'border-border bg-muted'
              }`} data-testid="claim-evidence-item">
                <p className={`font-semibold mb-0.5 ${isHigh ? 'text-emerald-700' : 'text-muted-foreground'}`}>
                  {impact.claim_label || 'Evidence'}
                </p>
                <p className="text-muted-foreground leading-relaxed line-clamp-2">{item.description}</p>
                {impact.impact_sentence && (
                  <p className="text-muted-foreground mt-1 italic">{impact.impact_sentence}</p>
                )}
                {impact.what_still_needed && !isHigh && (
                  <p className="text-amber-800 mt-1">{impact.what_still_needed}</p>
                )}
              </div>
            )
          })}
        </div>
      )}
      {/* Sentence summary BELOW claims */}
      {(sentences || []).length > 0 && (
        <div className={`space-y-2 ${claims.length > 0 ? 'border-t border-border pt-3' : ''}`}>
          {(sentences || []).map((s, i) => (
            <div key={i} className="flex items-start gap-2">
              <CheckCircle2 className="h-3.5 w-3.5 text-emerald-700 mt-0.5 shrink-0" />
              <span className="text-xs text-foreground leading-relaxed">{s}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

// ── Blockers panel ─────────────────────────────────────────────────────────
function BlockersPanel({ blockers }) {
  if (!blockers?.length) return (
    <div className="rounded-xl border border-emerald-500/20 bg-emerald-500/5 px-4 py-3 flex items-center gap-2">
      <CheckCircle2 className="h-4 w-4 text-emerald-700" />
      <span className="text-xs text-emerald-700">No active blockers</span>
    </div>
  )
  return (
    <div className="rounded-xl border border-red-500/20 bg-red-500/5 p-5" data-testid="strategy-blockers">
      <p className="text-xs font-bold text-red-700 uppercase tracking-wider mb-3">Blockers ({blockers.length})</p>
      <div className="space-y-2">
        {blockers.map((b, i) => (
          <div key={i} className="flex items-start gap-2">
            <XCircle className="h-3.5 w-3.5 text-red-700 mt-0.5 shrink-0" />
            <div>
              <p className="text-xs font-semibold text-foreground">{b.title}</p>
              {b.reason && b.reason !== b.title && (
                <p className="text-xs text-muted-foreground mt-0.5">{b.reason}</p>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

// ── Next action panel ──────────────────────────────────────────────────────
function NextActionPanel({ nextAction }) {
  if (!nextAction?.title) return null
  return (
    <div className="rounded-xl border border-primary/25 bg-primary/5 p-5" data-testid="strategy-next-action">
      <p className="text-xs font-bold text-primary uppercase tracking-wider mb-2">Required next action</p>
      <p className="text-base font-semibold text-foreground">{nextAction.title}</p>
      {nextAction.why_now && (
        <p className="text-sm text-foreground mt-2 leading-relaxed">{nextAction.why_now}</p>
      )}
      {nextAction.expected_effect && (
        <div className="mt-3 rounded-lg border border-emerald-500/15 bg-emerald-500/5 px-3 py-2">
          <p className="text-xs uppercase tracking-wider text-emerald-700 mb-1">Expected effect</p>
          <p className="text-xs text-foreground">{nextAction.expected_effect}</p>
        </div>
      )}
      <div className="mt-4 flex flex-wrap gap-2">
        <Link
          to={nextAction.url || '/action-center'}
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-primary/15 border border-primary/30 text-xs text-primary hover:bg-primary/25 transition-colors"
        >
          Go to Action Center <ArrowRight className="h-3.5 w-3.5" />
        </Link>
        <Link
          to="/post-journey"
          className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg bg-muted border border-border text-xs text-foreground hover:bg-muted transition-colors"
        >
          See full operating plan <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>
    </div>
  )
}

// ── Sensitivity panel ──────────────────────────────────────────────────────
function SensitivityPanel({ sensitivity }) {
  const items = sensitivity?.what_changes_if || []
  if (!items.length) return null
  return (
    <div className="space-y-2" data-testid="strategy-sensitivity">
      {items.map((item, i) => (
        <div key={i} className="flex items-start gap-2">
          <Zap className="h-3.5 w-3.5 text-primary mt-0.5 shrink-0" />
          <span className="text-xs text-foreground leading-relaxed">{item}</span>
        </div>
      ))}
    </div>
  )
}

// ── Main component ─────────────────────────────────────────────────────────
export default function StrategyEnginePage() {
  const initialCache = apiService.peekCache?.('/v1/venture/strategy')
  const initialData = initialCache?.success ? initialCache.data : null

  const [data, setData]       = useState(() => initialData)
  const [loading, setLoading] = useState(() => !initialData)
  const [error, setError]     = useState(null)
  const [realityDrawerOpen, setRealityDrawerOpen] = useState(false)
  const hasLoadedRef          = useRef(Boolean(initialData))

  const load = async () => {
    if (!hasLoadedRef.current) setLoading(true)
    setError(null)
    try {
      const res = await apiService.request('/v1/venture/strategy')
      if (res.success) {
        hasLoadedRef.current = true
        setData(res.data)
      } else {
        setError('Could not load strategy data.')
      }
    } catch {
      setError('Could not load strategy data.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { load() }, [])

  return (
    <div className="min-h-screen bg-background text-foreground">
      <div className="w-full max-w-[1400px] mx-auto px-4 sm:px-6 xl:px-8 py-8">

        {/* Header */}
        <div className="flex items-center justify-between mb-8">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-primary/10 border border-primary/20 p-2.5">
              <BarChart3 className="h-5 w-5 text-primary" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-foreground">Strategy Engine</h1>
              <p className="text-sm text-muted-foreground">Decision cockpit — mode, evidence, options, action</p>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setRealityDrawerOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-primary/30 bg-primary/10 px-3 py-1.5 text-xs font-semibold text-primary hover:bg-primary/20 transition-colors"
              data-testid="strategy-open-reality-check"
            >
              <Scale className="h-3.5 w-3.5" />
              Math Reality-Check
            </button>
            <button
              type="button" aria-label="Refresh direction and decisions" disabled={loading}
              onClick={load}
              className="cp-icon-button"
            >
              <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
            </button>
          </div>
        </div>

        {loading && (
          <div className="flex items-center gap-2 text-muted-foreground py-20 justify-center">
            <Loader2 className="h-5 w-5 animate-spin" />
            <span className="text-sm">Loading strategy…</span>
          </div>
        )}

        {!loading && error && (
          <div className="bg-red-500/10 border border-red-500/25 rounded-xl p-4 text-red-700 text-sm">{error}</div>
        )}

        {!loading && !error && data && (
          <div className="space-y-6">
            {/* Row 1: Strategic Mode card (full width) */}
            <DiagnosisPanel diagnosis={data.diagnosis} />

            {/* Row 2: Next required action — immediately after mode card */}
            <NextActionPanel nextAction={data.next_action} />

            {/* Row 3: 2-column layout — left: evidence+blockers, right: options */}
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">

              {/* Left column — evidence + blockers */}
              <div className="space-y-4">
                <EvidencePanel sentences={data.evidence_sentences} withClaims={data.evidence_with_claims} />
                <BlockersPanel blockers={data.blockers} />
              </div>

              {/* Right column — option comparison */}
              <div className="space-y-3">
                <div className="flex items-center gap-2 mb-1">
                  <GitCompare className="h-4 w-4 text-muted-foreground" />
                  <p className="text-xs font-bold text-muted-foreground uppercase tracking-wider">Strategic Options</p>
                </div>
                {(data.options || []).map(opt => (
                  <OptionCard key={opt.id} option={opt} />
                ))}
              </div>
            </div>

            {/* Row 4: Live Math & Assumption Reality-Check + Sensitivity */}
            <RealityCheckDrawer
              embedded
              realityChecks={data.reality_checks || null}
            />

            {data.sensitivity && (
              <details className="group rounded-xl border border-primary/20 bg-primary/5 overflow-hidden">
                <summary className="flex items-center justify-between px-5 py-3 cursor-pointer list-none hover:bg-muted transition-colors">
                  <div className="flex items-center gap-2">
                    <Zap className="h-4 w-4 text-primary" />
                    <span className="text-xs font-bold text-primary uppercase tracking-wider">Sensitivity analysis</span>
                  </div>
                  <ChevronDown className="h-3.5 w-3.5 text-primary group-open:rotate-180 transition-transform" />
                </summary>
                <div className="px-5 pb-4 pt-1">
                  <SensitivityPanel sensitivity={data.sensitivity} />
                </div>
              </details>
            )}
          </div>
        )}

        <RealityCheckDrawer
          open={realityDrawerOpen}
          onClose={() => setRealityDrawerOpen(false)}
          realityChecks={data?.reality_checks || null}
        />
      </div>
    </div>
  )
}
