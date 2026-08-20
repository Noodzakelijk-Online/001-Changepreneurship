import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import { createAssessmentSaveCoordinator } from './assessmentSaveCoordinator.js'
import {
  captureAssessmentOwnerGeneration,
  runOwnerBoundCallback,
} from './assessmentOwnerGeneration.js'

const contextSource = readFileSync(
  new URL('./AssessmentContext.jsx', import.meta.url),
  'utf8',
)

test('account changes invalidate completion continuations and callbacks', () => {
  const coordinator = createAssessmentSaveCoordinator()
  coordinator.reset('owner-a')
  const ownerA = captureAssessmentOwnerGeneration(coordinator)
  let callbackCalls = 0
  const callbackEntry = {
    callback: () => { callbackCalls += 1 },
    stamp: ownerA.stamp,
  }

  coordinator.reset('owner-b')

  assert.equal(ownerA.isCurrent(), false)
  assert.equal(runOwnerBoundCallback(callbackEntry, coordinator), false)
  assert.equal(callbackCalls, 0)
})

test('a replacement token invalidates work before the provider owner effect runs', () => {
  const coordinator = createAssessmentSaveCoordinator()
  const ownerA = { token: 'owner-a', generation: 3 }
  const ownerB = { token: 'owner-b', generation: 4 }
  let currentSession = ownerA
  const isSessionCurrent = session => (
    session.token === currentSession.token
    && session.generation === currentSession.generation
  )
  coordinator.reset('owner-a:3')
  const ownerGuard = captureAssessmentOwnerGeneration(
    coordinator,
    ownerA,
    isSessionCurrent,
  )
  let callbackCalls = 0
  const callbackEntry = {
    callback: () => { callbackCalls += 1 },
    session: ownerGuard.session,
    stamp: ownerGuard.stamp,
  }

  currentSession = ownerB

  assert.equal(coordinator.isCurrent(ownerGuard.stamp), true)
  assert.equal(ownerGuard.isCurrent(), false)
  assert.equal(
    runOwnerBoundCallback(callbackEntry, coordinator, isSessionCurrent),
    false,
  )
  assert.equal(callbackCalls, 0)
})

test('completion and summary continuations use the owner-generation guard', () => {
  assert.match(
    contextSource,
    /const completionOwner = captureAssessmentOwnerGeneration\(/,
  )
  assert.match(
    contextSource,
    /await apiService\.updateAssessmentProgress[\s\S]*if \(!completionIsCurrent\(\)\)/,
  )
  assert.match(
    contextSource,
    /await Promise\.allSettled[\s\S]*if \(!completionIsCurrent\(\)\)/,
  )
  assert.match(
    contextSource,
    /phaseSummaryAfterRef\.current = null;\s*setPhaseSummary\(null\);/,
  )
  assert.match(
    contextSource,
    /runOwnerBoundCallback\(\s*after,\s*saveCoordinatorRef\.current,\s*session => apiService\.isSessionCurrent\(session\),\s*\)/,
  )
})

test('a newer phase edit invalidates completion and routing continuations', () => {
  assert.match(
    contextSource,
    /const completionRevision = markPhaseEdited\(phase\)/,
  )
  assert.match(
    contextSource,
    /const completionIsCurrent = \(\) => \([\s\S]*isPhaseEditRevisionCurrent\(/,
  )
  assert.match(
    contextSource,
    /flattenAssessmentResponses\(\s*assessmentDataRef\.current,\s*\)/,
  )
  assert.doesNotMatch(
    contextSource,
    /data: \{\s*\.\.\.state\.assessmentData\[phase\]/,
  )
})

test('assessment network work is bound to the session that rendered it', () => {
  assert.match(
    contextSource,
    /const activeSession = useMemo\(\(\) => \(\{\s*token: activeSessionToken,\s*generation: activeSessionGeneration,/,
  )
  assert.match(
    contextSource,
    /const hydrationIsCurrent = \(\) => \([\s\S]*apiService\.isSessionCurrent\(activeSession\)/,
  )
  assert.match(
    contextSource,
    /const requestIsCurrent = \(\) => \([\s\S]*apiService\.isSessionCurrent\(request\.session\)/,
  )
  assert.match(
    contextSource,
    /queueResponseSave\(\{[\s\S]*session: activeSession,/,
  )
  assert.match(
    contextSource,
    /captureAssessmentOwnerGeneration\(\s*saveCoordinatorRef\.current,\s*activeSession,\s*session => apiService\.isSessionCurrent\(session\),/,
  )
})
