import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./HelpCenterPage.jsx', import.meta.url), 'utf8')

test('help center uses a labelled native search field and accessible disclosure', () => {
  assert.match(source, /<form role="search"/)
  assert.match(source, /<label htmlFor="help-search"/)
  assert.match(source, /id="help-search"/)
  assert.match(source, /type="search"/)
  assert.match(source, /aria-live="polite"/)
  assert.match(source, /<Accordion type="single" collapsible/)
  assert.match(source, /pb-8 pt-16 sm:px-6 md:py-8/)
})
