import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { needsProgressUpdate, sectionProgressFromResponses } from './assessmentProgress.js'

test('derived display progress preserves previous count and rounding behavior', () => {
  const sections = [{ id: 'first', questions: [{ id: 'a' }, { id: 'b' }, { id: 'c' }] }, { id: 'second', questions: [{ id: 'd' }] }, { id: 'results', questions: [] }]
  assert.deepEqual(sectionProgressFromResponses(sections), { first: 0, second: 0, results: 0 })
  assert.deepEqual(sectionProgressFromResponses(sections, { first: { a: 0, b: false }, second: { d: 'Answer' } }), { first: 67, second: 100, results: 0 })
})

test('new callback identities cannot repeatedly publish identical progress', () => {
  let stored = 0
  let updates = 0
  for (let render = 0; render < 100; render += 1) {
    const update = value => { stored = value; updates += 1 }
    if (needsProgressUpdate(stored, 40)) update(40)
  }
  assert.equal(updates, 1)
  assert.equal(needsProgressUpdate(stored, 60), true)
  assert.equal(needsProgressUpdate(100, 40), true, 'genuine lower progress still propagates')
})

test('phases two through four derive local progress and guard context synchronization', () => {
  for (const file of ['IdeaDiscoveryAssessment.jsx', 'MarketResearchTools.jsx', 'BusinessPillarsPlanning.jsx']) {
    const source = readFileSync(new URL(file, import.meta.url), 'utf8')
    assert.match(source, /useMemo\(\(\) => sectionProgressFromResponses\(sections, responses\)/)
    assert.match(source, /if \(needsProgressUpdate\(storedProgress, overallProgress\)\)/)
    assert.doesNotMatch(source, /setSectionProgress/)
    assert.match(source, /requireCompleteResponses/)
  }
})
