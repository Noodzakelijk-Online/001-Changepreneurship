import React, { useState, useEffect, useCallback } from 'react'
import { Link } from 'react-router'
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Loader2,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react'
import apiService from '../../services/api'
import {
  ENABLEMENT_STATUS_BADGE_STYLES,
  buildPulseSubmissionPayload,
  computeCashflowRunwayPreview,
  normalizePulseForm,
  summarizeEnablementTiles,
  summarizeIdeaClarityStrip,
} from './enablementPulseState.js'
import { STATUS_ACCENT_HEX } from './telemetryMatrixState.js'
import RunwayBurndownChart from './RunwayBurndownChart.jsx'

const PROVENANCE_TIERS = [
  { key: 'V0_RAW_THESIS', short: 'V0' },
  { key: 'V1_STRUCTURED_CONCEPT', short: 'V1' },
  { key: 'V2_DISCOVERY_CONTACTED', short: 'V2' },
  { key: 'V3_CUSTOMER_EVIDENCED', short: 'V3' },
]

export default function EnablementPulseCard({ onPulseSaved, onHealthLoaded }) {
  const [health, setHealth] = useState(null)
  const [form, setForm] = useState(() => normalizePulseForm())
  const [loading, setLoading] = useState(true)
  const [refreshing, setRefreshing] = useState(false)
  const [pulseOpen, setPulseOpen] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [savedBanner, setSavedBanner] = useState('')
  const cashflowPreview = computeCashflowRunwayPreview(form)

  const loadHealth = useCallback(async (refresh = false) => {
    if (refresh) setRefreshing(true)
    else setLoading(true)
    setError('')
    try {
      const res = await apiService.get('/v1/ventures/enablement-health', { skipCache: refresh })
      if (res.success && res.data?.enablement_health) {
        const nextHealth = res.data.enablement_health
        setHealth(nextHealth)
        setForm(normalizePulseForm(nextHealth.pulse_defaults))
        onHealthLoaded?.(nextHealth)
      } else {
        setError(res.error || 'Could not load enablement safeguards.')
      }
    } catch {
      setError('Could not load enablement safeguards.')
    } finally {
      setLoading(false)
      setRefreshing(false)
    }
  }, [onHealthLoaded])

  useEffect(() => {
    loadHealth(false)
  }, [loadHealth])

  function updateField(field, value) {
    setForm(prev => {
      const next = { ...prev, [field]: value }
      if (
        field === 'liquid_savings'
        || field === 'monthly_essential_burn'
        || field === 'monthly_outside_income'
      ) {
        const preview = computeCashflowRunwayPreview(next)
        if (preview.hasCashflow) {
          next.financial_runway_months = preview.derivedMonths
        }
      }
      return next
    })
  }

  async function handleSubmitPulse(event) {
    event.preventDefault()
    setSaving(true)
    setError('')
    setSavedBanner('')
    try {
      const payload = buildPulseSubmissionPayload(form)
      const res = await apiService.post('/v1/ventures/enablement-pulse', payload)
      if (res.success && res.data?.enablement_health) {
        const updated = res.data.enablement_health
        setHealth(updated)
        setForm(normalizePulseForm(updated.pulse_defaults))
        setPulseOpen(false)
        setSavedBanner('60-second Capability Pulse recorded. Longitudinal readiness and gate safeguards refreshed.')
        onHealthLoaded?.(updated)
        onPulseSaved?.()
      } else {
        setError(res.error || 'Could not save capability pulse.')
      }
    } catch {
      setError('Could not save capability pulse.')
    } finally {
      setSaving(false)
    }
  }

  const overallStatus = health?.overall_status_label || 'Unknown'
  const statusBadgeClass = ENABLEMENT_STATUS_BADGE_STYLES[overallStatus] || ENABLEMENT_STATUS_BADGE_STYLES.Unknown
  const freshness = health?.readiness_freshness || {}
  const tiles = summarizeEnablementTiles(health)
  const ideaStrip = summarizeIdeaClarityStrip(health)
  const blockers = Array.isArray(health?.dynamic_blockers) ? health.dynamic_blockers : []

  return (
    <section
      id="enablement-pulse"
      aria-label="Human capability and sustainment safeguards"
      className="cp-telemetry-card mb-8 rounded-xl p-5 space-y-4"
    >
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Activity className="h-4 w-4 text-primary" />
            <h2 className="text-sm font-semibold text-foreground">
              Human Capability &amp; Sustainment Safeguards
            </h2>
            <span className={`text-xs font-semibold px-2 py-0.5 rounded-full border ${statusBadgeClass}`}>
              {overallStatus}
            </span>
            {freshness.state && (
              <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded-full border border-border bg-muted text-muted-foreground">
                <Clock className="h-3 w-3" />
                {freshness.state} · {freshness.age_days ?? 0}d / {freshness.ttl_days ?? 90}d TTL
              </span>
            )}
          </div>
          <p className="text-xs text-muted-foreground mt-1">
            Monitors longitudinal enablement (T0 → Tn): unencumbered burn-down, 90-day readiness expiry, civic/economic safeguards, co-founder governance, and evidence provenance.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => loadHealth(true)}
            disabled={refreshing || loading}
            aria-label="Refresh enablement health"
            className="inline-flex items-center gap-1.5 rounded-lg border border-border bg-muted px-2.5 py-1.5 text-xs font-medium text-foreground hover:bg-muted/80 disabled:opacity-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${refreshing ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            type="button"
            aria-expanded={pulseOpen}
            onClick={() => {
              setPulseOpen(open => !open)
              setSavedBanner('')
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-primary/30 bg-primary/10 px-3 py-1.5 text-xs font-semibold text-primary hover:bg-primary/15"
          >
            Run 60s Capability Pulse
          </button>
        </div>
      </div>

      {error && (
        <div role="alert" className="rounded-lg border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-700">
          {error}
        </div>
      )}

      {savedBanner && (
        <div className="flex items-center gap-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-700">
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
          <span>{savedBanner}</span>
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 text-xs text-muted-foreground py-2">
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
          Evaluating human capability safeguards…
        </div>
      ) : (
        <>
          {/* Status-first headline */}
          {health?.status_headline && (
            <div className={`rounded-lg border px-3 py-2.5 text-xs ${statusBadgeClass}`}>
              <p className="font-medium leading-relaxed">{health.status_headline}</p>
              {(health.spend_and_commitment_blocked || health.gate_progression_blocked) && (
                <p className="mt-1 flex items-center gap-1.5 font-semibold">
                  <ShieldAlert className="h-3.5 w-3.5 shrink-0" />
                  <span>
                    {health.gate_progression_blocked
                      ? 'Phase 4–7 progression and high-risk commitments are paused until listed safeguards are cleared.'
                      : 'High-risk paid commitments are paused until listed safeguards are cleared.'}
                  </span>
                </p>
              )}
            </div>
          )}

          {/* 4 Diagnostic Tiles */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {tiles.map(tile => {
              const tileStyle = ENABLEMENT_STATUS_BADGE_STYLES[tile.statusLabel] || ENABLEMENT_STATUS_BADGE_STYLES.Unknown
              const tileAccent = STATUS_ACCENT_HEX[tile.statusLabel] || STATUS_ACCENT_HEX.Unknown
              return (
                <div key={tile.id} className="cp-telemetry-subcard cp-kpi-tile rounded-xl p-3.5 space-y-1.5">
                  <div className="cp-kpi-accent" style={{ backgroundColor: tileAccent }} />
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-foreground">{tile.title}</span>
                    <span className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${tileStyle}`}>
                      {tile.statusLabel}
                    </span>
                  </div>
                  <p className="text-xs text-foreground leading-snug">{tile.summary}</p>
                  <p className="text-[11px] text-muted-foreground leading-snug">{tile.detail}</p>
                </div>
              )
            })}
          </div>

          {health?.runway?.effective_months != null && (
            <details className="cp-telemetry-subcard rounded-xl p-3">
              <summary className="cursor-pointer text-xs font-semibold text-primary select-none">
                Simulate Runway Burn-Down &amp; Parachute Floor ({health.runway.effective_months}m eff.)
              </summary>
              <div className="mt-3">
                <RunwayBurndownChart runway={health.runway} compact />
              </div>
            </details>
          )}

          {ideaStrip.visible && (() => {
            const activeTierIdx = Math.max(
              0,
              PROVENANCE_TIERS.findIndex(t => t.key === ideaStrip.provenance),
            )
            return (
              <div className="cp-telemetry-subcard rounded-xl px-3.5 py-3 flex flex-wrap items-center justify-between gap-3 text-xs">
                <div className="space-y-1.5 min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-semibold text-foreground">Concept &amp; Idea Clarity</span>
                    <span
                      className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${
                        ENABLEMENT_STATUS_BADGE_STYLES[ideaStrip.statusLabel] || ENABLEMENT_STATUS_BADGE_STYLES.Unknown
                      }`}
                    >
                      {ideaStrip.statusLabel}
                    </span>
                    <span className="text-[11px] font-medium text-muted-foreground">
                      {ideaStrip.provenanceLabel}
                    </span>
                    {ideaStrip.churnWarning && (
                      <span className="text-[11px] font-medium px-2 py-0.5 rounded-full border border-amber-300 bg-amber-50 text-amber-800">
                        Pivot Churn Watch
                      </span>
                    )}
                    <div className="flex items-center gap-1 ml-0 sm:ml-2" aria-label="Concept provenance ladder">
                      {PROVENANCE_TIERS.map((tier, idx) => (
                        <span
                          key={tier.key}
                          className={`text-[10px] font-mono font-semibold px-1.5 py-0.5 rounded border ${
                            idx <= activeTierIdx
                              ? 'border-primary/45 bg-primary/15 text-primary'
                              : 'border-border text-muted-foreground opacity-60'
                          }`}
                        >
                          {tier.short}
                        </span>
                      ))}
                    </div>
                  </div>
                  <p className="text-muted-foreground leading-snug">{ideaStrip.summaryText}</p>
                </div>
                <Link
                  to="/assessment/idea-discovery"
                  className="shrink-0 font-medium text-primary hover:underline"
                >
                  Refine in Idea Discovery →
                </Link>
              </div>
            )
          })()}

          {/* Active Dynamic Blockers / Readiness Alarm Matrix */}
          {blockers.length > 0 && (
            <div className="space-y-2.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <p className="text-xs font-semibold text-muted-foreground flex items-center gap-1.5">
                  <AlertTriangle className="h-3.5 w-3.5 text-amber-700" />
                  Active Longitudinal Safeguards ({blockers.length})
                </p>
                <span className="text-[11px] font-mono text-muted-foreground">
                  Readiness Alarm Matrix
                </span>
              </div>

              {/* Desktop structured alarm table */}
              <div className="hidden md:block overflow-x-auto rounded-xl border border-border">
                <table className="cp-alarm-table w-full text-left text-xs border-collapse">
                  <thead className="bg-muted/50 text-muted-foreground font-mono text-[11px]">
                    <tr className="border-b border-border">
                      <th className="py-2 px-3">Code</th>
                      <th className="py-2 px-3">Severity</th>
                      <th className="py-2 px-3">Safeguard &amp; Paused Actions</th>
                      <th className="py-2 px-3">Unlock Condition</th>
                    </tr>
                  </thead>
                  <tbody>
                    {blockers.map(blocker => {
                      const blockerStyle = ENABLEMENT_STATUS_BADGE_STYLES[blocker.status_label] || ENABLEMENT_STATUS_BADGE_STYLES.Unknown
                      return (
                        <tr key={blocker.code} className="border-b border-border last:border-b-0 bg-muted/20">
                          <td className="py-2.5 px-3 font-mono font-semibold text-foreground whitespace-nowrap">
                            {blocker.code}
                          </td>
                          <td className="py-2.5 px-3 whitespace-nowrap">
                            <span className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${blockerStyle}`}>
                              {blocker.status_label}
                            </span>
                          </td>
                          <td className="py-2.5 px-3">
                            <p className="font-semibold text-foreground">{blocker.reason}</p>
                            {Array.isArray(blocker.what_is_blocked) && blocker.what_is_blocked.length > 0 && (
                              <p className="text-[11px] text-muted-foreground mt-0.5">
                                Paused: {blocker.what_is_blocked.map(item => item.replace(/_/g, ' ')).join(', ')}
                              </p>
                            )}
                          </td>
                          <td className="py-2.5 px-3 text-primary">
                            {blocker.unlock_condition || '—'}
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>

              {/* Mobile stacked cards */}
              <div className="space-y-2 md:hidden">
                {blockers.map(blocker => {
                  const blockerStyle = ENABLEMENT_STATUS_BADGE_STYLES[blocker.status_label] || ENABLEMENT_STATUS_BADGE_STYLES.Unknown
                  return (
                    <div key={blocker.code} className="cp-telemetry-subcard rounded-lg px-3 py-2 text-xs space-y-1">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="font-semibold text-foreground">{blocker.reason}</span>
                        <span className={`text-[11px] font-medium px-2 py-0.5 rounded-full border ${blockerStyle}`}>
                          {blocker.status_label}
                        </span>
                      </div>
                      {Array.isArray(blocker.what_is_blocked) && blocker.what_is_blocked.length > 0 && (
                        <p className="text-[11px] text-muted-foreground">
                          Paused: {blocker.what_is_blocked.map(item => item.replace(/_/g, ' ')).join(', ')}
                        </p>
                      )}
                      {blocker.unlock_condition && (
                        <p className="text-[11px] text-primary">
                          Unlock: {blocker.unlock_condition}
                        </p>
                      )}
                    </div>
                  )
                })}
              </div>
            </div>
          )}
        </>
      )}

      {/* Collapsible 60-Second Capability Pulse Form */}
      {pulseOpen && (
        <form onSubmit={handleSubmitPulse} className="rounded-xl border border-primary/20 bg-muted/40 p-4 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-xs font-semibold text-foreground">60-Second Longitudinal Capability Pulse</h3>
              <p className="text-[11px] text-muted-foreground">
                Updates runway burn-down clock, resets your 90-day readiness window, and checks active civic/team safeguards.
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs">
            <div>
              <label htmlFor="pulse-runway-months" className="block font-medium text-foreground mb-1">
                Liquid runway (months)
              </label>
              <input
                id="pulse-runway-months"
                type="number"
                min="0"
                max="120"
                step="0.5"
                value={form.financial_runway_months}
                onChange={e => updateField('financial_runway_months', e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
              />
            </div>

            <div>
              <label htmlFor="pulse-encumbered-pct" className="block font-medium text-foreground mb-1">
                Encumbered share (%)
              </label>
              <input
                id="pulse-encumbered-pct"
                type="number"
                min="0"
                max="95"
                step="5"
                value={form.encumbered_runway_share_pct}
                onChange={e => updateField('encumbered_runway_share_pct', e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
              />
            </div>

            <div>
              <label htmlFor="pulse-weekly-hours" className="block font-medium text-foreground mb-1">
                Weekly hours available
              </label>
              <input
                id="pulse-weekly-hours"
                type="number"
                min="0"
                max="112"
                step="1"
                value={form.weekly_available_hours}
                onChange={e => updateField('weekly_available_hours', e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
              />
            </div>

            <div>
              <label htmlFor="pulse-stress-level" className="block font-medium text-foreground mb-1">
                Current workload strain (0–5)
              </label>
              <input
                id="pulse-stress-level"
                type="number"
                min="0"
                max="5"
                step="1"
                value={form.stress_level}
                onChange={e => updateField('stress_level', e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
              />
            </div>

            <div>
              <label htmlFor="pulse-energy-level" className="block font-medium text-foreground mb-1">
                Energy / focus reserve (0–5)
              </label>
              <input
                id="pulse-energy-level"
                type="number"
                min="0"
                max="5"
                step="1"
                value={form.energy_level}
                onChange={e => updateField('energy_level', e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
              />
            </div>

            <div>
              <label htmlFor="pulse-disruptions" className="block font-medium text-foreground mb-1">
                Concurrent life disruptions (0–10)
              </label>
              <input
                id="pulse-disruptions"
                type="number"
                min="0"
                max="10"
                step="1"
                value={form.concurrent_life_disruptions}
                onChange={e => updateField('concurrent_life_disruptions', e.target.value)}
                className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-xs">
            <label htmlFor="pulse-income-stable" className="flex items-center gap-2 text-foreground">
              <input
                id="pulse-income-stable"
                type="checkbox"
                checked={form.income_stable}
                onChange={e => updateField('income_stable', e.target.checked)}
              />
              Outside income or household cashflow currently covers living costs
            </label>

            <label htmlFor="pulse-paying-customers" className="flex items-center gap-2 text-foreground">
              <input
                id="pulse-paying-customers"
                type="checkbox"
                checked={form.paying_customers_exist}
                onChange={e => updateField('paying_customers_exist', e.target.checked)}
              />
              Venture already has paying customers
            </label>

            <label htmlFor="pulse-benefit-cliff" className="flex items-center gap-2 text-foreground">
              <input
                id="pulse-benefit-cliff"
                type="checkbox"
                checked={form.benefit_cliff_risk}
                onChange={e => updateField('benefit_cliff_risk', e.target.checked)}
              />
              Incorporating or invoicing could trigger a statutory benefit cliff
            </label>

            <label htmlFor="pulse-healthcare-gap" className="flex items-center gap-2 text-foreground">
              <input
                id="pulse-healthcare-gap"
                type="checkbox"
                checked={form.healthcare_continuity_risk}
                onChange={e => updateField('healthcare_continuity_risk', e.target.checked)}
              />
              Leaving employment creates a healthcare or household coverage gap
            </label>

            <label htmlFor="pulse-caregiving-gap" className="flex items-center gap-2 text-foreground">
              <input
                id="pulse-caregiving-gap"
                type="checkbox"
                checked={form.caregiving_without_backup}
                onChange={e => updateField('caregiving_without_backup', e.target.checked)}
              />
              Primary caregiving responsibilities lack a reliable backup plan
            </label>

            <label htmlFor="pulse-visa-bar" className="flex items-center gap-2 text-foreground">
              <input
                id="pulse-visa-bar"
                type="checkbox"
                checked={form.active_visa_work_bar}
                onChange={e => updateField('active_visa_work_bar', e.target.checked)}
              />
              Current visa or residency restricts active self-employment
            </label>

            <label htmlFor="pulse-kyc-bar" className="flex items-center gap-2 text-foreground">
              <input
                id="pulse-kyc-bar"
                type="checkbox"
                checked={form.kyc_or_disqualification_bar}
                onChange={e => updateField('kyc_or_disqualification_bar', e.target.checked)}
              />
              Unresolved banking KYB or director-disqualification restriction
            </label>

            <label htmlFor="pulse-non-solicitation" className="flex items-center gap-2 text-foreground">
              <input
                id="pulse-non-solicitation"
                type="checkbox"
                checked={form.non_solicitation_risk}
                onChange={e => updateField('non_solicitation_risk', e.target.checked)}
              />
              Active non-solicitation covenant limits outreach to prior contacts
            </label>

            <label htmlFor="pulse-university-ip" className="flex items-center gap-2 text-foreground sm:col-span-2">
              <input
                id="pulse-university-ip"
                type="checkbox"
                checked={form.university_or_grant_ip_risk}
                onChange={e => updateField('university_or_grant_ip_risk', e.target.checked)}
              />
              Potential university, grant, or employer background IP claim remains unresolved
            </label>
            <label htmlFor="pulse-payer-same" className="flex items-center gap-2 text-foreground sm:col-span-2">
              <input
                id="pulse-payer-same"
                type="checkbox"
                checked={Boolean(form.user_customer_payer_same)}
                onChange={e => updateField('user_customer_payer_same', e.target.checked)}
              />
              End user is also the paying customer (single clear buyer decision path)
            </label>
            <label htmlFor="pulse-falsification-criteria" className="flex items-center gap-2 text-foreground sm:col-span-2">
              <input
                id="pulse-falsification-criteria"
                type="checkbox"
                checked={Boolean(form.falsification_criteria_defined)}
                onChange={e => updateField('falsification_criteria_defined', e.target.checked)}
              />
              Explicit falsification / kill criterion is defined for the current concept
            </label>
          </div>

          <div className="border-t border-border pt-3 space-y-3 text-xs">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <p className="font-semibold text-foreground">
                Zero-Risk Cashflow &amp; Parachute Calculator (Optional — upgrades to V1; log actuals in Financial Records for V3)
              </p>
              <Link to="/financial-records" className="text-primary underline hover:opacity-80 font-medium">
                Verify actuals in Financial Records
              </Link>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <div>
                <label htmlFor="pulse-liquid-savings" className="block font-medium text-foreground mb-1">
                  Liquid savings
                </label>
                <input
                  id="pulse-liquid-savings"
                  type="number"
                  min="0"
                  step="100"
                  placeholder="e.g. 18000"
                  value={form.liquid_savings}
                  onChange={e => updateField('liquid_savings', e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                />
              </div>

              <div>
                <label htmlFor="pulse-monthly-burn" className="block font-medium text-foreground mb-1">
                  Monthly essential burn
                </label>
                <input
                  id="pulse-monthly-burn"
                  type="number"
                  min="0"
                  step="50"
                  placeholder="e.g. 2000"
                  value={form.monthly_essential_burn}
                  onChange={e => updateField('monthly_essential_burn', e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                />
              </div>

              <div>
                <label htmlFor="pulse-outside-income" className="block font-medium text-foreground mb-1">
                  Monthly outside income
                </label>
                <input
                  id="pulse-outside-income"
                  type="number"
                  min="0"
                  step="50"
                  placeholder="e.g. 0"
                  value={form.monthly_outside_income}
                  onChange={e => updateField('monthly_outside_income', e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                />
              </div>

              <div>
                <label htmlFor="pulse-experiment-budget" className="block font-medium text-foreground mb-1">
                  Ringfenced experiment budget
                </label>
                <input
                  id="pulse-experiment-budget"
                  type="number"
                  min="0"
                  step="50"
                  placeholder="e.g. 2500"
                  value={form.venture_experiment_budget}
                  onChange={e => updateField('venture_experiment_budget', e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                />
              </div>

              <div>
                <label htmlFor="pulse-reemployment-months" className="block font-medium text-foreground mb-1">
                  Re-employment parachute (months)
                </label>
                <input
                  id="pulse-reemployment-months"
                  type="number"
                  min="0"
                  max="60"
                  step="0.5"
                  value={form.reemployment_months}
                  onChange={e => updateField('reemployment_months', e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                />
              </div>

              <div>
                <label htmlFor="pulse-debt-pressure" className="block font-medium text-foreground mb-1">
                  Household debt pressure (0–5)
                </label>
                <input
                  id="pulse-debt-pressure"
                  type="number"
                  min="0"
                  max="5"
                  step="1"
                  value={form.debt_pressure_level}
                  onChange={e => updateField('debt_pressure_level', e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                />
              </div>

              <div>
                <label htmlFor="pulse-capital-intensity" className="block font-medium text-foreground mb-1">
                  Venture capital intensity
                </label>
                <select
                  id="pulse-capital-intensity"
                  value={form.venture_capital_intensity}
                  onChange={e => updateField('venture_capital_intensity', e.target.value)}
                  className="w-full rounded-lg border border-border bg-background px-2.5 py-1.5 text-xs text-foreground"
                >
                  <option value="LOW">Low (software / service)</option>
                  <option value="MEDIUM">Medium</option>
                  <option value="HIGH">High</option>
                  <option value="HARDWARE">Hardware / physical build</option>
                  <option value="REGULATED">Regulated sector</option>
                  <option value="INVENTORY">Inventory / working capital</option>
                </select>
              </div>

              <label htmlFor="pulse-has-dependants" className="flex items-center gap-2 text-foreground sm:col-span-2 self-end pb-1">
                <input
                  id="pulse-has-dependants"
                  type="checkbox"
                  checked={form.has_dependants}
                  onChange={e => updateField('has_dependants', e.target.checked)}
                />
                Dependants rely on my personal solvency
              </label>
            </div>

            {cashflowPreview.hasCashflow && (
              <p className="text-[11px] text-muted-foreground">
                Live cashflow preview: Net burn {cashflowPreview.netBurn}/mo · Derived runway {cashflowPreview.derivedMonths}m
                {cashflowPreview.unringfencedBudget ? ' · Warning: experiment budget exceeds 50% of liquid savings.' : ''}
              </p>
            )}
          </div>

          <div className="border-t border-border pt-3 space-y-2 text-xs">
            <div className="flex flex-wrap items-center gap-3">
              <label htmlFor="pulse-cofounder-count" className="font-medium text-foreground">
                Active founders / equity contributors:
              </label>
              <input
                id="pulse-cofounder-count"
                type="number"
                min="1"
                max="20"
                step="1"
                value={form.cofounder_count}
                onChange={e => updateField('cofounder_count', Number(e.target.value || 1))}
                className="w-20 rounded-lg border border-border bg-background px-2.5 py-1 text-xs text-foreground"
              />
            </div>

            {Number(form.cofounder_count) > 1 ? (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 pt-1">
                <label htmlFor="pulse-vesting-agreed" className="flex items-center gap-2 text-foreground">
                  <input
                    id="pulse-vesting-agreed"
                    type="checkbox"
                    checked={form.vesting_cliff_agreed}
                    onChange={e => updateField('vesting_cliff_agreed', e.target.checked)}
                  />
                  4-year vesting + 1-year cliff agreed
                </label>

                <label htmlFor="pulse-ip-assigned" className="flex items-center gap-2 text-foreground">
                  <input
                    id="pulse-ip-assigned"
                    type="checkbox"
                    checked={form.ip_assigned_all_contributors}
                    onChange={e => updateField('ip_assigned_all_contributors', e.target.checked)}
                  />
                  IP assigned by all contributors
                </label>

                <label htmlFor="pulse-deadlock-defined" className="flex items-center gap-2 text-foreground">
                  <input
                    id="pulse-deadlock-defined"
                    type="checkbox"
                    checked={form.deadlock_mechanism_defined}
                    onChange={e => updateField('deadlock_mechanism_defined', e.target.checked)}
                  />
                  Deadlock tie-breaker defined
                </label>
              </div>
            ) : (
              <label htmlFor="pulse-solo-runbook" className="flex items-center gap-2 text-foreground pt-1">
                <input
                  id="pulse-solo-runbook"
                  type="checkbox"
                  checked={form.solo_continuity_runbook_ready}
                  onChange={e => updateField('solo_continuity_runbook_ready', e.target.checked)}
                />
                14-day solo continuity &amp; customer-handoff note is ready
              </label>
            )}
          </div>

          <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
            <p className="text-[11px] text-muted-foreground">
              Self-attested operational &amp; capacity signals only — never enter medical diagnoses or clinical details.
            </p>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setPulseOpen(false)}
                className="rounded-lg border border-border bg-background px-3 py-1.5 text-xs font-medium text-foreground hover:bg-muted"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={saving}
                className="inline-flex items-center gap-1.5 rounded-lg bg-primary px-3.5 py-1.5 text-xs font-semibold text-primary-foreground hover:opacity-90 disabled:opacity-50"
              >
                {saving && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                Save Capability Pulse
              </button>
            </div>
          </div>
        </form>
      )}
    </section>
  )
}
