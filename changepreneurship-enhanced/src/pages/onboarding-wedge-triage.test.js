import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { messages } from '../i18n.js'

const onboardingSource = readFileSync(new URL('./OnboardingPage.jsx', import.meta.url), 'utf8')
const dashboardSource = readFileSync(new URL('../components/dashboard/UnifiedDashboard.jsx', import.meta.url), 'utf8')
const actionCenterSource = readFileSync(new URL('./ActionCenterPage.jsx', import.meta.url), 'utf8')
const taxonomyPy = readFileSync(
  new URL('../../../changepreneurship-backend/src/services/sector_taxonomy.py', import.meta.url),
  'utf8',
)

function extractBackendSectors() {
  const matches = [...taxonomyPy.matchAll(/\{'id':\s*'([^']+)'/g)].map(m => m[1])
  const tierMatches = [...taxonomyPy.matchAll(/'([a-z0-9_]+)':\s*(\d+),/g)]
  const tiers = Object.fromEntries(tierMatches.map(([, id, tier]) => [id, Number(tier)]))
  return { ids: matches, tiers }
}

function extractFrontendSectors() {
  const start = onboardingSource.indexOf('const SECTOR_FAMILIES = Object.freeze([')
  const end = onboardingSource.indexOf(']);', start)
  assert.ok(start >= 0 && end > start)
  const block = onboardingSource.slice(start, end)
  const items = [...block.matchAll(/id:\s*'([^']+)',\s*baseTier:\s*(\d+)/g)]
  return items.map(([, id, tier]) => ({ id, baseTier: Number(tier) }))
}

function loadPreviewHelpers() {
  const sectorStart = onboardingSource.indexOf('const SECTOR_FAMILIES = Object.freeze([')
  const sectorEnd = onboardingSource.indexOf(']);', sectorStart) + 3
  const riskStart = onboardingSource.indexOf('function resolveSectorRiskPreview(')
  const pacingEnd = onboardingSource.indexOf('\nconst STARTING_POINTS', riskStart)
  const code = [
    onboardingSource.slice(sectorStart, sectorEnd),
    onboardingSource.slice(
      onboardingSource.indexOf('const PERSONA_CONSTRAINTS'),
      onboardingSource.indexOf('function resolveSectorRiskPreview'),
    ),
    onboardingSource.slice(riskStart, pacingEnd),
  ].join('\n')
  return Function(`${code}; return { SECTOR_FAMILIES, resolveSectorRiskPreview, buildPersonaPacingPreview };`)()
}

test('frontend SECTOR_FAMILIES matches backend 25-sector taxonomy 1:1', () => {
  const backend = extractBackendSectors()
  const frontend = extractFrontendSectors()
  assert.equal(backend.ids.length, 25)
  assert.equal(frontend.length, 25)
  assert.deepEqual(
    frontend.map(item => item.id),
    backend.ids,
  )
  for (const item of frontend) {
    assert.equal(item.baseTier, backend.tiers[item.id], `baseTier mismatch for ${item.id}`)
  }
})

test('resolveSectorRiskPreview and buildPersonaPacingPreview handle regulated, tight-runway, and stichting tracks in EN & NL', () => {
  const { resolveSectorRiskPreview, buildPersonaPacingPreview } = loadPreviewHelpers()
  const health = resolveSectorRiskPreview('health_wellness_care', false)
  assert.equal(health.resolvedTier, 3)
  assert.equal(health.riskLevel, 'HIGH')
  assert.equal(health.requiresProfessionalReview, true)

  const saasRegulated = resolveSectorRiskPreview('software_saas_ai_automation', true)
  assert.equal(saasRegulated.resolvedTier, 3)
  assert.equal(saasRegulated.requiresProfessionalReview, true)

  for (const specialistSector of ['legal_compliance_governance', 'government_public_institutional']) {
    const preview = resolveSectorRiskPreview(specialistSector, false)
    assert.equal(preview.resolvedTier, 4, `${specialistSector} must preview as Tier 4`)
    assert.equal(preview.riskLevel, 'SPECIALIST')
    assert.equal(preview.requiresProfessionalReview, true)
  }

  const rationaleStichtingNl = buildPersonaPacingPreview({
    startingPoint: 'impact',
    answers: { q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours' },
    entityTrack: 'STICHTING',
    constraints: [],
    sectorPreview: resolveSectorRiskPreview('social_impact_nonprofit_civic', false),
    nl: true,
  })
  assert.match(rationaleStichtingNl, /Stichtingstraject actief/)

  const rationaleRunwayEn = buildPersonaPacingPreview({
    startingPoint: 'clear_idea',
    answers: { q_runway: 'underThreeMonths', q_time: 'fifteenPlusHours' },
    entityTrack: 'COMMERCIAL',
    constraints: ['low_resource'],
    sectorPreview: resolveSectorRiskPreview('local_services_trades', false),
    nl: false,
  })
  assert.match(rationaleRunwayEn, /zero-cost validation email/i)
})

test('OnboardingPage sends M1-5 fields top-level without polluting string-only answers', () => {
  assert.match(onboardingSource, /entity_track:\s*entityTrack/)
  assert.match(onboardingSource, /sector_family:\s*sectorFamily/)
  assert.match(onboardingSource, /time_to_credible_route_seconds:\s*elapsedSeconds/)
  assert.match(onboardingSource, /payload\.first_value_clarity = firstValueClarity/)
  assert.match(onboardingSource, /navigate\('\/action-center\?wedge=1'/)
  assert.match(onboardingSource, /data-testid="onboarding-wedge-email-cta"/)
  assert.match(onboardingSource, /name="entity-track" value="STICHTING"/)
  assert.match(onboardingSource, /id="onboarding-sector-select"/)
})

test('UnifiedDashboard renders 3-step First 15-Minute Action Wedge banner and preview toggle', () => {
  assert.match(dashboardSource, /function First15MinuteWedgeBanner/)
  assert.match(dashboardSource, /data-testid="first-15-minute-wedge-banner"/)
  assert.match(dashboardSource, /apiService\.request\('\/v1\/onboarding\/state'\)/)
  assert.match(dashboardSource, /apiService\.request\('\/v1\/onboarding\/wedge-preview'/)
  assert.match(dashboardSource, /to="\/action-center\?wedge=1"/)
})

test('ActionCenterPage accepts pre-populated wedge email draft while preserving R2 payload-hash approval lock', () => {
  assert.match(actionCenterSource, /function First15MinuteWedgeDraftPanel/)
  assert.match(actionCenterSource, /data-testid="wedge-outreach-draft-panel"/)
  assert.match(actionCenterSource, /apiService\.request\('\/v1\/onboarding\/wedge-outreach'/)
  assert.match(actionCenterSource, /acknowledged_content_hash:\s*emailReview\.contentHash/)
  assert.match(actionCenterSource, /checked=\{emailPayloadAcknowledged\}/)
})

test('i18n preserves strict EN/NL key parity for all M1-5 keys', () => {
  assert.deepEqual(Object.keys(messages.en), Object.keys(messages.nl))
  for (const key of [
    'onboarding.entityTrack.stichting.label',
    'onboarding.sector.label',
    'onboarding.triage.title',
    'onboarding.wedge.ctaEmail',
    'dashboard.wedge.title',
    'action.wedge.title',
  ]) {
    assert.ok(messages.en[key], `Missing EN key: ${key}`)
    assert.ok(messages.nl[key], `Missing NL key: ${key}`)
  }
})
