import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const shell = readFileSync(new URL('./AssessmentShell.jsx', import.meta.url), 'utf8')
const phaseFiles = [
  './ProductConceptTesting.jsx',
  './BusinessDevelopmentDecisionMaking.jsx',
  './BusinessPrototypeTesting.jsx',
]

test('the results action exposes an accessible disabled and busy state', () => {
  assert.match(shell, /canAdvance = true/)
  assert.match(shell, /guidedAdvanceState\(\{/)
  assert.match(shell, /isResultsSection, isLastQuestion, isLastSection, canAdvance/)
  assert.match(shell, /if \(!canContinue \|\| isAdvancing\) return/)
  assert.match(shell, /disabled=\{!section \|\| !canContinue \|\| isAdvancing\}/)
  assert.match(shell, /aria-busy=\{isAdvancing\}/)
  assert.match(shell, /assessment\.shell\.resultRequired/)
})

for (const phaseFile of phaseFiles) {
  test(`${phaseFile} cannot complete before its dedicated deliverable is ready`, () => {
    const source = readFileSync(new URL(phaseFile, import.meta.url), 'utf8')

    assert.match(source, /canAdvance,/)
    assert.match(source, /if \(!canAdvance\) return/)
    assert.match(source, /canAdvance=\{canAdvance\}/)
    assert.match(source, /const result = await flushDedicatedSave\(\)/)
  })
}
