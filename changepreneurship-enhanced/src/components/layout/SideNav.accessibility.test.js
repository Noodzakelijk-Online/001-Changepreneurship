import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./SideNav.jsx', import.meta.url), 'utf8')

test('navigation icon controls have accessible labels', () => {
  assert.match(source, /aria-label=\{displayText\(locale, 'Menu openen', 'Open navigation'\)\}/)
  assert.match(source, /aria-label=\{displayText\(locale, 'Menu sluiten', 'Close navigation'\)\}/)
  assert.match(source, /aria-expanded=\{moreOpen\}/)
  assert.match(source, /from ['"]\.\.\/\.\.\/contexts\/I18nContext\.jsx['"]/)
})

test('rendered navigation consumes the four-task registry rather than a divergent legacy catalogue', () => {
  assert.match(source, /import \{[^}]*primaryNavigation[^}]*toolNavigation[^}]*\} from '\.\.\/\.\.\/lib\/experienceNavigation\.js'/)
  assert.match(source, /primaryNavigation\.map\(renderItem\)/)
  assert.match(source, /toolNavigation\.map\(renderItem\)/)
  assert.match(source, /supportNavigation\.map\(renderItem\)/)
  assert.match(source, /accountNavigation\.map\(item => <Link/)
  assert.match(source, /navigationIsActive\(item, pathname\)/)
  assert.doesNotMatch(source, /NAV_GROUPS|const primaryNavigation|item\.labelKey/)
})

test('mobile navigation is a modal dialog with complete keyboard behavior', () => {
  assert.match(source, /role="dialog"/)
  assert.match(source, /aria-modal="true"/)
  assert.match(source, /aria-controls="mobile-navigation-dialog"/)
  assert.match(source, /aria-label=\{displayText\(locale, 'Navigatie', 'Navigation'\)\}/)
  assert.match(source, /event\.key === 'Escape'/)
  assert.match(source, /event\.key !== 'Tab'/)
  assert.match(source, /closeRef\.current\?\.focus\(\)/)
  assert.match(source, /originalFocus\?\.isConnected/)
})

test('mobile navigation isolates and restores its background safely', () => {
  assert.match(source, /document\.body\.style\.overflow = 'hidden'/)
  assert.match(source, /main\.inert = true/)
  assert.match(source, /main\.setAttribute\('aria-hidden', 'true'\)/)
  assert.match(source, /document\.body\.style\.overflow = originalOverflow/)
  assert.match(source, /main\.inert = originalInert/)
  assert.match(source, /onMouseDown=\{closeMobile\}/)
  assert.match(source, /matchMedia\('\(min-width: 900px\)'\)/)
})
