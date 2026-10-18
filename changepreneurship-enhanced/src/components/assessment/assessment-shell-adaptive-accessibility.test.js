import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const shellSource = readFileSync(
  new URL('./AssessmentShell.jsx', import.meta.url),
  'utf8',
)
const sliderSource = readFileSync(
  new URL('../ui/slider.jsx', import.meta.url),
  'utf8',
)

test('a fully skipped adaptive section remains explicit and navigable', () => {
  assert.match(shellSource, /const isSkippedSection =/)
  assert.match(shellSource, /assessment\.shell\.skippedSectionTitle/)
  assert.match(shellSource, /!isSkippedSection && !isLastQuestion/)
  assert.match(shellSource, /adjacentSectionPosition\(effectiveSections, currentSection, 1, skippedQuestions\)/)
  assert.match(shellSource, /onSectionChange\(next\.sectionId\)/)
  assert.match(shellSource, /: isSkippedSection \? <>/)
})

test('assessment sliders and matrix ratings expose useful accessible names', () => {
  assert.match(sliderSource, /aria-label=\{Array\.isArray\(ariaLabel\)/)
  assert.match(shellSource, /aria-label=\{`\$\{question\.question\} \(\$\{min\} to \$\{max\}\)`\}/)
  assert.match(shellSource, /aria-label=\{`\$\{row\.label\}, \$\{col\.label\}: \$\{n\} of 5`\}/)
  assert.match(shellSource, /aria-pressed=\{current === n\}/)
  assert.match(shellSource, /<fieldset key=\{row\.id\} className="cp-guided-matrix-row"/)
  assert.match(shellSource, /<legend>\{row\.label\}<\/legend>/)
  assert.match(shellSource, /role="group" aria-label=\{col\.label\}/)
})
