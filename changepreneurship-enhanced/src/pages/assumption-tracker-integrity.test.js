import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

const source = readFileSync(new URL('./AssumptionTrackerPage.jsx', import.meta.url), 'utf8')

const between = (start, end) => source.slice(source.indexOf(start), source.indexOf(end))

test('founder-created assumptions stay low-confidence and starter copy is truthful', () => {
  assert.match(source, /const FOUNDER_ASSUMPTION_TYPES = new Set\(\['HYPOTHESIS', 'USER_BELIEF'\]\)/)
  assert.match(source, /TIERS\.filter\(t => FOUNDER_ASSUMPTION_TYPES\.has\(t\.key\)\)/)
  assert.match(source, /Template and system-generated starter items remain hypotheses until supported by evidence\./)
  assert.match(source, /Phase 2 may also create template hypotheses from your answers\./)
  assert.doesNotMatch(source, /AI-generated assumptions|auto-generate AI assumptions/i)
})

test('validation is offered only when evidence is linked', () => {
  assert.match(source, /const hasLinkedEvidence = evidenceCount > 0/)
  assert.match(source, /\{hasLinkedEvidence && \([\s\S]*?onStatusChange\(assumption\.id, 'VALIDATED'\)/)
})

test('mutations confirm destructive work and announce every failure path', () => {
  const updateHandler = between('const handleStatusChange', 'const handleDelete')
  const deleteHandler = between('const handleDelete', 'const handleAdd')
  const addHandler = between('const handleAdd', '// Group by tier')

  assert.match(updateHandler, /if \(!res\.success\)[\s\S]*setActionError/)
  assert.match(updateHandler, /catch \{[\s\S]*setActionError/)
  assert.match(deleteHandler, /window\.confirm\('Delete this assumption permanently\? This action cannot be undone\.'\)/)
  assert.ok(deleteHandler.indexOf('window.confirm') < deleteHandler.indexOf("method: 'DELETE'"))
  assert.match(deleteHandler, /if \(!res\.success\)[\s\S]*setActionError/)
  assert.match(deleteHandler, /catch \{[\s\S]*setActionError/)
  assert.match(addHandler, /else \{[\s\S]*setActionError/)
  assert.match(addHandler, /catch \{[\s\S]*setActionError/)
  assert.match(source, /\{actionError && \([\s\S]*?role="alert"/)
  assert.doesNotMatch(source, /catch(?:\s*\([^)]*\))?\s*\{\s*\}/)
})

test('interactive controls expose accessible names and states', () => {
  for (const name of [
    'Back to dashboard',
    'Refresh assumptions',
    'Search assumptions',
    'Filter assumptions by status',
    'Filter assumptions by confidence tier',
    'Sort assumptions',
    'Assumption type',
    'Mark assumption as tested',
    'Mark assumption as validated',
    'Mark assumption as invalidated',
    'Delete assumption',
  ]) {
    assert.match(source, new RegExp(`aria-label="${name}"`))
  }
  assert.match(source, /<label htmlFor="new-assumption-text"/)
  assert.match(source, /role="progressbar"[\s\S]*aria-valuenow=\{pctTested\}/)
  assert.match(source, /aria-expanded=\{isOpen\}/)
})
