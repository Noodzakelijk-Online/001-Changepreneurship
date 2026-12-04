import assert from 'node:assert/strict'
import test from 'node:test'
import { accountNavigation, actionNavigation, displayText, experienceRoute, navigationIsActive, pathMatches, primaryNavigation, supportNavigation, toolNavigation } from './experienceNavigation.js'
import { journeyStages, nextJourneyStage, presentJourneyStage, validatedJourneyCount } from './journeyPresentation.js'
import { PHASES, phaseIdToAssessmentPath } from './assessmentPhases.js'

test('four core tasks keep specialist and account routes reachable', () => {
  assert.equal(primaryNavigation.length, 4)
  const all = [...primaryNavigation, ...actionNavigation, ...accountNavigation, ...toolNavigation, ...supportNavigation]
  for (const path of ['/assessment', '/venture-builder', '/evidence-ledger', '/financial-records', '/privacy', '/billing', '/resources', '/workspaces', '/connected-accounts', '/get-professional-help']) {
    assert.ok(all.some(item => item.path === path), path)
  }
  assert.equal(navigationIsActive(primaryNavigation[3], '/evidence-ledger'), true)
  assert.equal(navigationIsActive(supportNavigation[1], '/consent-settings'), true)
})

test('route boundaries and translated labels do not change destinations', () => {
  assert.equal(pathMatches('/assessment/idea-discovery', '/assessment'), true)
  assert.equal(pathMatches('/assessment-history', '/assessment'), false)
  assert.equal(pathMatches('/login', '/'), false)
  assert.equal(experienceRoute('/venture-builder', 'nl'), 'Componenteditor')
  assert.equal(displayText('nl', 'Nederlands', 'English'), 'Nederlands')
})

test('journey presentation keeps unknown later stages locked and drafts separate from validation', () => {
  assert.equal(presentJourneyStage(journeyStages[1], {}).state, 'locked')
  const gates = { self_discovery: { status: 'VALIDATED_COMPLETE' }, idea_discovery: { status: 'DRAFT_COMPLETE', locked: false }, market_research: { status: 'BLOCKED', locked: true } }
  assert.equal(validatedJourneyCount(gates), 1)
  assert.equal(nextJourneyStage(gates).id, 'idea_discovery')
  assert.equal(presentJourneyStage(journeyStages[1], gates).state, 'draft')
  assert.equal(presentJourneyStage(journeyStages[2], gates).accessible, false)
  const changedGates = { ...gates, self_discovery: { status: 'STALE', locked: false } }
  assert.equal(presentJourneyStage(journeyStages[0], changedGates).statusLabel, 'Needs review')
  assert.equal(nextJourneyStage(changedGates).id, 'self_discovery')
  assert.equal(validatedJourneyCount(changedGates), 0)
})

test('all seven assessment destinations identify the actual assessment in the workspace and journey', () => {
  assert.equal(journeyStages.length, 7)
  assert.deepEqual(journeyStages.map(stage => stage.id), PHASES.map(phase => phase.id))
  for (const phase of PHASES) {
    const path = phaseIdToAssessmentPath(phase.id)
    assert.equal(experienceRoute(path, 'en'), phase.title)
    assert.equal(experienceRoute(path, 'nl'), phase.titleNl)
    assert.equal(presentJourneyStage(journeyStages.find(stage => stage.id === phase.id), {}).title, phase.title)
  }
  assert.equal(experienceRoute('/assessment/self-discovery', 'en'), PHASES[0].title)
  assert.equal(experienceRoute('/assessment/business-pillars', 'nl'), PHASES[3].titleNl)
  assert.equal(experienceRoute('/assessment/unknown'), 'My journey')
})
