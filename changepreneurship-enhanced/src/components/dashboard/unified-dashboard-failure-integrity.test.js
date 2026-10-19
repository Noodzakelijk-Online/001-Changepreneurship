import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./UnifiedDashboard.jsx', import.meta.url), 'utf8')

test('dashboard renders distinct full and partial failure notices with retry', () => {
  assert.match(source, /hasFailedSources &&[\s\S]*fullFailure=\{!hasData\}/)
  assert.match(source, /data-testid=\{fullFailure \? 'dashboard-load-failure' : 'dashboard-partial-data'\}/)
  assert.match(source, /role="alert"/)
  assert.match(source, /No empty results are shown/)
  assert.match(source, /Available sections remain visible/)
  assert.match(source, /onRetry=\{refreshDashboard\}/)
  assert.match(source, /refresh\(\);?\s*refreshVentureState\(\);?/)
})

test('dashboard export fails closed until every source succeeds', () => {
  assert.match(source, /if \(!canExport\) return/)
  assert.match(source, /disabled=\{!canExport\}/)
  assert.match(source, /Export remains disabled until every source loads successfully/)
  assert.match(source, /aria-describedby=\{hasFailedSources \? 'dashboard-data-integrity-notice' : undefined\}/)
})
