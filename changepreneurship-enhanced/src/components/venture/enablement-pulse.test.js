import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import {
  ENABLEMENT_STATUS_BADGE_STYLES,
  buildPulseSubmissionPayload,
  computeCashflowRunwayPreview,
  normalizePulseForm,
  summarizeEnablementTiles,
  summarizeIdeaClarityStrip,
} from './enablementPulseState.js'

const cardSource = readFileSync(new URL('./EnablementPulseCard.jsx', import.meta.url), 'utf8')
const ventureProfilePageSource = readFileSync(new URL('../../pages/VentureProfilePage.jsx', import.meta.url), 'utf8')
const readinessStatusSource = readFileSync(new URL('../../lib/readinessStatus.js', import.meta.url), 'utf8')

test('normalizePulseForm and buildPulseSubmissionPayload clamp numeric bounds and convert share percentages', () => {
  const form = normalizePulseForm({
    financial_runway_months: 200,
    encumbered_runway_share: 0.5,
    income_stable: true,
    weekly_available_hours: 150,
    stress_level: 7,
    energy_level: -1,
    concurrent_life_disruptions: 25,
    cofounder_count: 3,
    vesting_cliff_agreed: false,
    ip_assigned_all_contributors: false,
    deadlock_mechanism_defined: true,
  })

  assert.equal(form.financial_runway_months, 120)
  assert.equal(form.encumbered_runway_share_pct, 50)
  assert.equal(form.income_stable, true)
  assert.equal(form.weekly_available_hours, 112)
  assert.equal(form.stress_level, 5)
  assert.equal(form.energy_level, 0)
  assert.equal(form.concurrent_life_disruptions, 10)
  assert.equal(form.cofounder_count, 3)
  assert.equal(form.vesting_cliff_agreed, false)
  assert.equal(form.ip_assigned_all_contributors, false)
  assert.equal(form.deadlock_mechanism_defined, true)

  const payload = buildPulseSubmissionPayload({
    ...form,
    financial_runway_months: 6.5,
    encumbered_runway_share_pct: 99,
  })
  assert.equal(payload.financial_runway_months, 6.5)
  assert.equal(payload.encumbered_runway_share, 0.95)
  assert.equal(payload.cofounder_count, 3)
  assert.equal(payload.vesting_cliff_agreed, false)
})

test('summarizeEnablementTiles renders status-first summaries across healthy and blocked longitudinal states', () => {
  const unknownTiles = summarizeEnablementTiles(null)
  assert.equal(unknownTiles.length, 4)
  assert.ok(unknownTiles.every(tile => tile.statusLabel === 'Unknown'))

  const blockedTiles = summarizeEnablementTiles({
    runway: {
      status_label: 'Hard Block',
      band_label: 'Critical (below 1 month effective buffer)',
      effective_months: 0.4,
      days_elapsed: 45,
      income_stable: false,
      needs_28d_pulse: true,
    },
    legal_safeguards: {
      status_label: 'Hard Stop',
      active_visa_work_bar: true,
      kyc_or_disqualification_bar: false,
      university_or_grant_ip_risk: true,
      non_solicitation_risk: false,
    },
    economic_safeguards: {
      status_label: 'Soft Block',
      benefit_cliff_risk: true,
      healthcare_continuity_risk: false,
    },
    governance: {
      status_label: 'Hard Block',
      is_multi_founder: true,
      cofounder_count: 2,
      workspace_collaborator_count: 2,
      ip_assigned_all_contributors: false,
      vesting_cliff_agreed: false,
      deadlock_mechanism_defined: true,
      caregiving_without_backup: true,
    },
    evidence_provenance: {
      status_label: 'Soft Block',
      total_count: 6,
      fresh_count: 6,
      stale_count: 0,
      counterparty_backed_count: 1,
      burst_stuffing_detected: true,
      duplicate_signal_detected: false,
      confirmation_bias_warning: false,
    },
    sustainment: {
      solo_continuity_runbook_ready: true,
    },
  })

  const byId = Object.fromEntries(blockedTiles.map(t => [t.id, t]))
  assert.equal(byId.runway.statusLabel, 'Hard Block')
  assert.match(byId.runway.summary, /0\.4 effective months/)
  assert.match(byId.runway.detail, /28d pulse due/)

  assert.equal(byId.safeguards.statusLabel, 'Hard Stop')
  assert.match(byId.safeguards.summary, /3 active civic or economic safeguards/)
  assert.match(byId.safeguards.detail, /Visa work bar/)
  assert.match(byId.safeguards.detail, /Benefit cliff/)

  assert.equal(byId.governance.statusLabel, 'Hard Block')
  assert.match(byId.governance.summary, /contributor IP assignment/)
  assert.match(byId.governance.summary, /4y\/1y vesting cliff/)
  assert.match(byId.governance.detail, /Caregiving backup gap flagged/)

  assert.equal(byId.provenance.statusLabel, 'Soft Block')
  assert.match(byId.provenance.summary, /rapid burst pattern/)
  assert.equal(typeof ENABLEMENT_STATUS_BADGE_STYLES['Hard Stop'], 'string')
})

test('EnablementPulseCard has accessible controls, status-first UI, GDPR safe-harbor notice, and API wiring', () => {
  assert.match(cardSource, /export default function EnablementPulseCard/)
  assert.match(cardSource, /apiService\.get\('\/v1\/ventures\/enablement-health'/)
  assert.match(cardSource, /apiService\.post\('\/v1\/ventures\/enablement-pulse'/)
  assert.match(cardSource, /Run 60s Capability Pulse/)
  assert.match(cardSource, /htmlFor="pulse-runway-months"/)
  assert.match(cardSource, /htmlFor="pulse-cofounder-count"/)
  assert.match(cardSource, /never enter medical diagnoses or clinical details/i)
})

test('VentureProfilePage mounts EnablementPulseCard and refreshes profile and venture state on pulse save', () => {
  assert.match(ventureProfilePageSource, /import EnablementPulseCard from '\.\.\/components\/venture\/EnablementPulseCard\.jsx'/)
  assert.match(ventureProfilePageSource, /<EnablementPulseCard\b/)
  assert.match(ventureProfilePageSource, /onPulseSaved=/)
  assert.match(ventureProfilePageSource, /health_energy:\s*\{\s*label:\s*'Health & Energy'/)
  assert.match(ventureProfilePageSource, /'Hard Stop':\s*'[^']*text-red-900/)
  assert.match(readinessStatusSource, /text-red-900/)
  assert.doesNotMatch(readinessStatusSource, /text-(?:emerald|sky|yellow|orange|red)-(?:200|300)/)
})

test('cashflow preview, optional financial fields, provenance_label, and safe window serialize cleanly', () => {
  assert.deepEqual(computeCashflowRunwayPreview({ liquid_savings: '' }), {
    hasCashflow: false,
    netBurn: null,
    derivedMonths: null,
    unringfencedBudget: false,
  })

  const preview = computeCashflowRunwayPreview({
    liquid_savings: '18000',
    monthly_essential_burn: '2500',
    monthly_outside_income: '500',
    venture_experiment_budget: '10000',
  })
  assert.deepEqual(preview, {
    hasCashflow: true,
    netBurn: 2000,
    derivedMonths: 9,
    unringfencedBudget: true,
  })

  const clearedPayload = buildPulseSubmissionPayload(normalizePulseForm())
  assert.equal(clearedPayload.liquid_savings, null)
  assert.equal(clearedPayload.monthly_essential_burn, null)
  assert.equal(clearedPayload.reemployment_months, 3)
  assert.equal(clearedPayload.debt_pressure_level, 0)
  assert.equal(clearedPayload.has_dependants, false)
  assert.equal(clearedPayload.venture_capital_intensity, 'LOW')

  const populatedPayload = buildPulseSubmissionPayload(normalizePulseForm({
    liquid_savings: 18000,
    monthly_essential_burn: 2000,
    monthly_outside_income: 0,
    venture_experiment_budget: 2500,
    reemployment_months: 3,
    debt_pressure_level: 4,
    has_dependants: true,
    venture_capital_intensity: 'hardware',
  }))
  assert.equal(populatedPayload.liquid_savings, 18000)
  assert.equal(populatedPayload.monthly_essential_burn, 2000)
  assert.equal(populatedPayload.debt_pressure_level, 4)
  assert.equal(populatedPayload.high_debt, true)
  assert.equal(populatedPayload.has_dependants, true)
  assert.equal(populatedPayload.venture_capital_intensity, 'HARDWARE')

  const tiles = summarizeEnablementTiles({
    runway: {
      status_label: 'Adequate',
      band_label: 'Adequate',
      effective_months: 9,
      safe_experiment_window_months: 6,
      provenance_label: 'Ledger-backed (V3)',
      days_elapsed: 0,
      income_stable: false,
      needs_28d_pulse: false,
    },
  })
  const runwayTile = tiles.find(t => t.id === 'runway')
  assert.match(runwayTile.detail, /Ledger-backed \(V3\)/)
  assert.match(runwayTile.detail, /Safe window: 6m/)
  assert.match(cardSource, /htmlFor="pulse-liquid-savings"/)
  assert.match(cardSource, /to="\/financial-records"/)
})

test('idea clarity strip summarizes V0-V3 provenance and optional pulse flags omit null defaults', () => {
  const unsetPayload = buildPulseSubmissionPayload(normalizePulseForm())
  assert.equal('user_customer_payer_same' in unsetPayload, false)
  assert.equal('falsification_criteria_defined' in unsetPayload, false)

  const explicitPayload = buildPulseSubmissionPayload(normalizePulseForm({
    user_customer_payer_same: false,
    falsification_criteria_defined: true,
  }))
  assert.equal(explicitPayload.user_customer_payer_same, false)
  assert.equal(explicitPayload.falsification_criteria_defined, true)

  const hidden = summarizeIdeaClarityStrip({})
  assert.equal(hidden.visible, false)

  const churnStrip = summarizeIdeaClarityStrip({
    idea_clarity: {
      has_live_signal: true,
      status_level: 2,
      status_label: 'Watch',
      provenance: 'V2_DISCOVERY_CONTACTED',
      provenance_label: 'Discovery-contacted (V2)',
      direct_evidence_count: 1,
      interview_count: 2,
      pivot_count: 3,
      falsifiable_assumption_count: 1,
      churn_warning: true,
    },
  })
  assert.equal(churnStrip.visible, true)
  assert.equal(churnStrip.statusLabel, 'Watch')
  assert.equal(churnStrip.churnWarning, true)
  assert.match(churnStrip.summaryText, /3 concept pivots with 2 interviews/)

  const strongStrip = summarizeIdeaClarityStrip({
    idea_clarity: {
      has_live_signal: true,
      status_level: 0,
      status_label: 'Strong',
      provenance: 'V3_CUSTOMER_EVIDENCED',
      provenance_label: 'Customer-evidenced (V3)',
      direct_evidence_count: 2,
      interview_count: 4,
      pivot_count: 0,
      falsifiable_assumption_count: 1,
      churn_warning: false,
    },
  })
  assert.equal(strongStrip.visible, true)
  assert.equal(strongStrip.statusLabel, 'Strong')
  assert.match(strongStrip.summaryText, /Customer-evidenced \(V3\)/)
  assert.match(cardSource, /Concept &amp; Idea Clarity/)
  assert.match(cardSource, /to="\/assessment\/idea-discovery"/)
  assert.match(cardSource, /id="pulse-payer-same"/)
  assert.match(cardSource, /id="pulse-falsification-criteria"/)
})
