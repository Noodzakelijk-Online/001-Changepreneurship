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
