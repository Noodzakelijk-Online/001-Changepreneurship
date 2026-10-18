import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const source = readFileSync(new URL('./UnifiedDashboard.jsx', import.meta.url), 'utf8')

test('dashboard status styling covers the canonical deliverable lifecycle', () => {
  for (const status of [
    'SPECULATIVE', 'DRAFT', 'CURRENT', 'NEEDS_REVIEW', 'OUTDATED',
    'APPROVED', 'EXTERNAL_READY', 'BLOCKED', 'SUPERSEDED', 'ARCHIVED',
  ]) {
    assert.match(source, new RegExp(`${status}:`), `${status} needs an explicit style`)
    assert.match(source, new RegExp(`${status}: '`), `${status} needs a readable label`)
  }
})

test('dashboard displays the API effective status, not only the legacy persisted value', () => {
  assert.match(source, /d\?\.effective_status \|\| d\?\.status \|\| 'SPECULATIVE'/)
  assert.match(source, /status === 'APPROVED' \|\| status === 'EXTERNAL_READY'/)
})
