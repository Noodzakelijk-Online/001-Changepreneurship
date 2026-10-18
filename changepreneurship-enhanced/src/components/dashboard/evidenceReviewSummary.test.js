import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { getEvidenceReviewSummary } from './evidenceReviewSummary.js'

const dashboard = readFileSync(new URL('./UnifiedDashboard.jsx', import.meta.url), 'utf8')
const translations = readFileSync(new URL('../../i18n.js', import.meta.url), 'utf8')

test('summarizes missing and stale evidence separately', () => {
  assert.deepEqual(
    getEvidenceReviewSummary([{ id: 'missing-1' }, { id: 'missing-2' }], [{ id: 'stale-1' }]),
    { missingCount: 2, staleCount: 1, total: 3 },
  )
})

test('treats absent or non-array evidence as no loaded items', () => {
  assert.deepEqual(getEvidenceReviewSummary(undefined, null), {
    missingCount: 0,
    staleCount: 0,
    total: 0,
  })
  assert.deepEqual(getEvidenceReviewSummary({ count: 2 }, 'stale'), {
    missingCount: 0,
    staleCount: 0,
    total: 0,
  })
})

test('dashboard shows evidence review counts instead of heuristic success probability', () => {
  assert.match(dashboard, /getEvidenceReviewSummary\(missingEvidence, staleEvidence\)/)
  assert.match(dashboard, /data-testid="evidence-review-count"/)
  assert.doesNotMatch(dashboard, /aiScore|success_probability|overall_score/)
  assert.match(translations, /'dashboard\.evidenceReview\.title': 'Evidence to review'/)
  assert.match(translations, /'dashboard\.evidenceReview\.title': 'Bewijs om te beoordelen'/)
})
