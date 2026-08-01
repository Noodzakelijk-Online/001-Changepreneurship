import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./AccountSettingsPage.jsx', import.meta.url), 'utf8')

test('password change fields expose the correct browser and assistive-tech purpose', () => {
  assert.match(source, /<label htmlFor="account-username"/)
  assert.match(source, /id="account-username"/)
  assert.match(source, /name="username"/)
  assert.match(source, /autoComplete="username"/)
  assert.match(source, /id: 'current-password'[\s\S]*autoComplete: 'current-password'/)
  assert.match(source, /id: 'new-password'[\s\S]*autoComplete: 'new-password'/)
  assert.match(source, /id: 'confirm-password'[\s\S]*autoComplete: 'new-password'/)
  assert.match(source, /<label htmlFor=\{id\}/)
  assert.match(source, /<input id=\{id\} name=\{name\} autoComplete=\{autoComplete\} type="password"/)
})
