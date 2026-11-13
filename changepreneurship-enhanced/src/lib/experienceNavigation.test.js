import assert from 'node:assert/strict'
import test from 'node:test'
import { accountNavigation, actionNavigation, displayText, experienceRoute, navigationIsActive, pathMatches, primaryNavigation, supportNavigation, toolNavigation, visibleToolNavigation } from './experienceNavigation.js'
import { journeyStages, nextJourneyStage, presentJourneyStage, validatedJourneyCount } from './journeyPresentation.js'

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
  assert.equal(experienceRoute('/venture-builder', 'nl'), 'Componenten')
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

test('visibleToolNavigation hides operator tools from standard founders and gates late-stage tools', () => {
  const defaultFounderTools = visibleToolNavigation()
  assert.equal(defaultFounderTools.some(item => item.path === '/va-dashboard'), false)
  assert.equal(defaultFounderTools.some(item => item.path === '/resources'), false)
  assert.equal(defaultFounderTools.some(item => item.path === '/graduation'), false)
  assert.equal(defaultFounderTools.some(item => item.path === '/startup-toolkit'), true)

  const lateStageTools = visibleToolNavigation(toolNavigation, { isOperator: false, showLateStage: true })
  assert.equal(lateStageTools.some(item => item.path === '/graduation'), true)
  assert.equal(lateStageTools.some(item => item.path === '/va-dashboard'), false)

  const operatorTools = visibleToolNavigation(toolNavigation, { isOperator: true, showLateStage: false })
  assert.equal(operatorTools.some(item => item.path === '/va-dashboard'), true)
  assert.equal(operatorTools.some(item => item.path === '/resources'), true)
})
