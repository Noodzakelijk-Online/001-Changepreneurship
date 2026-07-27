import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./UnifiedDashboard.jsx', import.meta.url), 'utf8')
const widget = source.slice(
  source.indexOf('function AssumptionStatsWidget'),
  source.indexOf('function DeliverableHealthRow'),
)

test('assumption dashboard stats use API-wide summary counts', () => {
  assert.match(widget, /total:\s*data\.count/)
  assert.match(widget, /tested:\s*data\.tested_count/)
  assert.match(widget, /aiCount:\s*data\.ai_count/)
  assert.doesNotMatch(widget, /data\.assumptions\.length/)
  assert.doesNotMatch(widget, /data\.assumptions\.filter/)
  assert.match(widget, /flex flex-col gap-3 sm:flex-row/)
  assert.match(widget, /flex w-full items-center justify-between gap-3 sm:w-auto/)
  assert.match(widget, /focus-visible:ring-2/)
})
