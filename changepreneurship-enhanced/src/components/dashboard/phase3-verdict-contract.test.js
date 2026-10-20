import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

const banner = readFileSync(new URL('./ContradictionBanner.jsx', import.meta.url), 'utf8')
const profile = readFileSync(new URL('../../pages/VentureProfilePage.jsx', import.meta.url), 'utf8')

test('Phase 3 consumers prefer the canonical final recommendation and keep legacy verdict fallback', () => {
  assert.match(banner, /r\.final_recommendation \|\| r\.verdict/)
  assert.match(profile, /data\.verdict/)
})
