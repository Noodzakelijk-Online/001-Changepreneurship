import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { buildPhase2Submission, flattenPhase2Responses, getPhase2StrategicChanges } from './phase2Submission.js'
import { SECTOR_FAMILIES } from './sectorTaxonomy.js'

const assessmentSource = readFileSync(new URL('./IdeaDiscoveryAssessment.jsx', import.meta.url), 'utf8')
const impactModalSource = readFileSync(new URL('./ChangeImpactModal.jsx', import.meta.url), 'utf8')

test('Phase 2 submits question IDs from all saved sections as one response object', () => {
  const responses = {
    'problem-identification': {
      'problem-experiences': 'Independent shops lose time reconciling stock.',
      'problem-observation': ['manual-counts', 'spreadsheet-errors'],
    },
    'market-promise': {
      'target-customer': 'Independent shop owners',
      'value-proposition': 'Reduce stock reconciliation time.',
    },
  }

  assert.deepEqual(flattenPhase2Responses(responses), {
    'problem-experiences': 'Independent shops lose time reconciling stock.',
    'problem-observation': ['manual-counts', 'spreadsheet-errors'],
    'target-customer': 'Independent shop owners',
    'value-proposition': 'Reduce stock reconciliation time.',
  })
  assert.deepEqual(buildPhase2Submission(responses), {
    responses: flattenPhase2Responses(responses),
  })
})

test('Phase 2 submission ignores malformed non-object sections without losing valid answers', () => {
  assert.deepEqual(flattenPhase2Responses({
    ignored: null,
    valid: { 'problem-experiences': 'A real customer problem' },
  }), { 'problem-experiences': 'A real customer problem' })
})

test('Idea Discovery saves the canonical Phase 2 artifact before advancing the phase', () => {
  assert.match(assessmentSource, /apiService\.request\('\/v1\/phase2\/submit'/)
  assert.match(assessmentSource, /JSON\.stringify\(buildPhase2Submission\(responses\)\)/)
  assert.match(assessmentSource, /if \(!result\.success\)[\s\S]*?Your phase was not advanced/)
  assert.match(assessmentSource, /completePhase\('idea_discovery',[\s\S]*?updatePhase\('market_research'\)/)
})

test('sector selection is required in the venture opportunity flow and taxonomy has 25 families', () => {
  assert.equal(SECTOR_FAMILIES.length, 25)
  assert.match(assessmentSource, /id: 'sector_family',[\s\S]*?required: true,[\s\S]*?options: SECTOR_FAMILIES/)
  assert.match(assessmentSource, /buildPhase2Submission\(responses\)/)
})

test('Phase 2 impact detection only sends changed strategic answers that existed before this edit', () => {
  const before = {
    'problem-identification': { 'problem-experiences': 'Shops lose stock time.' },
    'market-promise': { 'target-customer': 'Independent shop owners', 'value-proposition': 'Save time.' },
  }
  const after = {
    'problem-identification': { 'problem-experiences': 'Clinics lose appointment time.' },
    'market-promise': { 'target-customer': 'Clinic administrators', 'value-proposition': 'Reduce no-shows.' },
    'opportunity-scoring': { sector_family: 'health_wellness_care' },
  }

  assert.deepEqual(getPhase2StrategicChanges(before, after), [
    { field: 'problem_defined', old_value: 'Shops lose stock time.', new_value: 'Clinics lose appointment time.' },
    { field: 'target_user_description', old_value: 'Independent shop owners', new_value: 'Clinic administrators' },
    { field: 'value_prop_clear', old_value: 'Save time.', new_value: 'Reduce no-shows.' },
  ])
  assert.deepEqual(getPhase2StrategicChanges({}, after), [])
})

test('strategic impact review is shown before Phase 2 submission and offers explicit continue or edit choices', () => {
  assert.match(assessmentSource, /await analyzeChanges\(changes\)/)
  assert.match(assessmentSource, /if \(!analysis\.success\)[\s\S]*?retry before submitting this phase/)
  assert.match(assessmentSource, /ChangeImpactModal[\s\S]*?onContinue=\{continueAfterImpactReview\}/)
  assert.match(impactModalSource, /Keep editing/)
  assert.match(impactModalSource, /Continue and save phase/)
  assert.match(impactModalSource, /downstream_impact/)
})
