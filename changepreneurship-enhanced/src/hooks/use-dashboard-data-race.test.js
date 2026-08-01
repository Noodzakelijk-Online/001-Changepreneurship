import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./useDashboardData.js', import.meta.url), 'utf8')

test('dashboard hook invalidates old requests and guards every completion path', () => {
  assert.match(source, /const renderedSession = apiService\.captureSession\(\)/)
  assert.match(source, /dashboardOwnerKey\(\{/)
  assert.match(source, /useLayoutEffect\(\(\) => \{\s*activeUserIdRef\.current = activeUserId\s*activeOwnerKeyRef\.current = activeOwnerKey\s*requestGenerationRef\.current \+= 1/)
  assert.match(source, /requestGenerationRef\.current \+= 1/)
  assert.match(source, /const requestSession = \{\s*token: sessionToken,\s*generation: sessionGeneration,\s*\}/)
  assert.match(source, /apiBaseUrl: apiService\.getApiBaseUrl\(\)/)
  assert.match(source, /apiService\.isSessionCurrent\(requestSession\)/)
  assert.match(source, /result\.hasUnauthorizedFailure[\s\S]*apiService\.invalidateSession\(/)
  assert.match(source, /if \(!requestIsCurrent\(\)\) return/)
  assert.match(source, /dataOwnerKey: request\.ownerKey/)
  assert.match(source, /maskDashboardStateForOwner\(dashboardState, activeOwnerKey\)/)
  assert.match(source, /return \(\) => \{\s*requestGenerationRef\.current \+= 1/)
})
