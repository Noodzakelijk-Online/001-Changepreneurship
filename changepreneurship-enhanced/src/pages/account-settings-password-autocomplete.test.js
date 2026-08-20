import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./AccountSettingsPage.jsx', import.meta.url), 'utf8')
const loginSource = readFileSync(new URL('./LoginPage.jsx', import.meta.url), 'utf8')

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

test('password rotation clears local auth and explains reauthentication', () => {
  assert.match(source, /res\.data\?\.reauthentication_required/)
  assert.match(source, /await logout\(\)/)
  assert.match(source, /navigate\('\/login'/)
  assert.match(source, /state: \{ notice: t\('settings\.passwordChangedReauth'\) \}/)
  assert.match(source, /newPw\.length < 12/)
  assert.match(loginSource, /className="login-notice" role="status"/)
})
