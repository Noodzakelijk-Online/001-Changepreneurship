import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./NotificationInboxPage.jsx', import.meta.url), 'utf8')

test('notification inbox keeps state actions accessible and owner-scoped', () => {
  assert.match(source, /apiService\.get\('\/v1\/notifications'\)/)
  assert.match(source, /apiService\.post\(`\/v1\/notifications\/\$\{notification\.id\}\/\$\{action\}`/)
  assert.match(source, /aria-live="polite"/)
  assert.match(source, /<ul aria-label="Notifications"/)
  assert.match(source, /<button type="button"/)
  assert.match(source, /function safeInternalPath/)
  assert.match(source, /pb-8 pt-16 sm:px-6 md:py-8/)
})
