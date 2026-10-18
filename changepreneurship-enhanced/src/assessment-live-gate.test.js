import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const appSource = readFileSync(new URL('./App.jsx', import.meta.url), 'utf8')

test('a live gate revocation replaces an already-open phase form', () => {
  assert.match(
    appSource,
    /const liveRevokedPhaseId = selectedPhase[\s\S]*!isPhaseAccessible\(phaseGates, selectedPhase, gatesLoaded\)/,
  )
  assert.match(
    appSource,
    /const activeBlockedPhaseId = blockedPhaseId \|\| liveRevokedPhaseId/,
  )
  assert.match(appSource, /if \(activeBlockedPhaseId\) \{/)
  assert.match(appSource, /phaseId=\{activeBlockedPhaseId\}/)
})

test('a delayed canonical unlock reopens only the current blocked route', () => {
  assert.match(appSource, /requestedPhaseId !== blockedPhaseId \|\| !gatesLoaded/)
  assert.match(appSource, /isPhaseAccessible\(phaseGates, blockedPhaseId, gatesLoaded\)[\s\S]*openPhase\(blockedPhaseId\)/)
  assert.match(appSource, /\[blockedPhaseId, requestedPhaseId, gatesLoaded, phaseGates\]/)
})
