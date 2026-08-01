import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./LandingPage.jsx', import.meta.url), 'utf8')

test('landing navigation keeps both authentication actions usable on narrow screens', () => {
  assert.match(source, /className="hidden text-xs text-slate-300 sm:block">Venture operating system/)
  assert.match(source, /aria-label="Start your readiness check"/)
  assert.match(source, /<span className="sr-only sm:not-sr-only">Start<\/span>/)
  assert.match(source, /className="flex shrink-0 items-center gap-1 sm:gap-3"/)
})
