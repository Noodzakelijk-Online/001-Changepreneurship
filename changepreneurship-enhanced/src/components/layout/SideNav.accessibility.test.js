import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./SideNav.jsx', import.meta.url), 'utf8')

test('navigation icon controls have accessible labels', () => {
  assert.match(source, /aria-label=\{collapsed \? 'Expand navigation' : 'Collapse navigation'\}/)
  assert.match(source, /aria-label="Open navigation"/)
  assert.match(source, /aria-label="Close navigation"/)
})
