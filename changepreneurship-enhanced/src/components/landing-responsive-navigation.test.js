import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./LandingPage.jsx', import.meta.url), 'utf8')

test('landing navigation keeps both authentication actions usable on narrow screens', () => {
  assert.match(source, /className="hidden text-xs text-slate-300 sm:block">\{copy\.brandSubtitle\}/)
  assert.match(source, /aria-label=\{copy\.readiness\}/)
  assert.match(source, /<span className="sr-only sm:not-sr-only">\{copy\.start\}<\/span>/)
  assert.match(source, /className="flex shrink-0 items-center gap-1 sm:gap-3"/)
  assert.match(source, /aria-pressed=\{locale === language\}/)
  assert.match(source, /onClick=\{\(\) => setLocale\(language\)\}/)
  assert.match(source, /import \{ landingCopy \} from '\.\/landingCopy\.js'/)
})

test('public website and registration expose the anonymous privacy notice, not the protected account page', () => {
  assert.match(source, /<Link to="\/privacy-notice"[^>]*>\{copy\.privacy\}<\/Link>/)
  assert.doesNotMatch(source, /<Link to="\/privacy"/)
  const registration = readFileSync(new URL('./auth/RegisterForm.jsx', import.meta.url), 'utf8')
  assert.match(registration, /<Link to="\/privacy-notice"[^>]*>\{copy\.privacy\}<\/Link>/)
  assert.ok(registration.indexOf('to="/privacy-notice"') < registration.indexOf('type="submit"'))
})
