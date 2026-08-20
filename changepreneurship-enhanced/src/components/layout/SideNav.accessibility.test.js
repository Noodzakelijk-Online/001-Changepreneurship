import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./SideNav.jsx', import.meta.url), 'utf8')

test('navigation icon controls have accessible labels', () => {
  assert.match(source, /aria-label=\{collapsed \? t\('nav\.expand'\) : t\('nav\.collapse'\)\}/)
  assert.match(source, /aria-label=\{t\('nav\.open'\)\}/)
  assert.match(source, /aria-label=\{t\('nav\.close'\)\}/)
  assert.match(source, /from ['"]\.\.\/\.\.\/contexts\/I18nContext\.jsx['"]/)
})

test('mobile navigation is a modal dialog with complete keyboard behavior', () => {
  assert.match(source, /role="dialog"/)
  assert.match(source, /aria-modal="true"/)
  assert.match(source, /aria-controls="mobile-navigation-dialog"/)
  assert.match(source, /aria-label=\{t\('nav\.title'\)\}/)
  assert.match(source, /event\.key === 'Escape'/)
  assert.match(source, /event\.key !== 'Tab'/)
  assert.match(source, /mobileCloseRef\.current\?\.focus\(\)/)
  assert.match(source, /previouslyFocused\?\.isConnected/)
})

test('mobile navigation isolates and restores its background safely', () => {
  assert.match(source, /document\.body\.style\.overflow = 'hidden'/)
  assert.match(source, /main\.inert = true/)
  assert.match(source, /main\.setAttribute\('aria-hidden', 'true'\)/)
  assert.match(source, /document\.body\.style\.overflow = previousOverflow/)
  assert.match(source, /main\.inert = previousMainInert/)
  assert.match(source, /onMouseDown=\{closeMobileNavigation\}/)
  assert.match(source, /matchMedia\('\(min-width: 768px\)'\)/)
})
