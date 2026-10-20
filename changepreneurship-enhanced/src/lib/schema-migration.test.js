import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { QuestionnaireSchema, validateQuestionnaire } from './schema.js'
import { exportJson, importJson } from './importExport.js'

const questionnaire = () => ({
  version: 1,
  phases: [{ id: 'phase-1', title: 'Founder context', version: 2, tabs: [{
    id: 'tab-1', title: 'Starting point', sections: [{
      id: 'section-1', title: 'Context', questions: [
        { id: 'text', prompt: 'A short answer', type: 'text', required: true },
        { id: 'textarea', prompt: 'A longer answer', type: 'textarea' },
        { id: 'select', prompt: 'Choose an answer', type: 'select', required: false },
      ],
    }],
  }] }],
})

test('questionnaire validation accepts the actual shipped legacy questionnaire', async () => {
  const shipped = JSON.parse(await readFile(new URL('../../public/questionnaire.json', import.meta.url), 'utf8'))
  assert.deepEqual(validateQuestionnaire(shipped), shipped)
})

test('questionnaire validation preserves all supported question types and optional fields', () => {
  const input = questionnaire()
  assert.deepEqual(validateQuestionnaire(input), input)
  assert.deepEqual(validateQuestionnaire({ version: 1, phases: [] }), { version: 1, phases: [] })
  assert.deepEqual(validateQuestionnaire({ version: 1, phases: [{ id: 'phase', title: 'Empty phase' }] }), {
    version: 1, phases: [{ id: 'phase', title: 'Empty phase' }],
  })
  assert.deepEqual(validateQuestionnaire({ version: 1, phases: [{ id: 'phase', title: 'Empty tab', tabs: [{ id: 'tab', title: 'Tab' }] }] }), {
    version: 1, phases: [{ id: 'phase', title: 'Empty tab', tabs: [{ id: 'tab', title: 'Tab' }] }],
  })
})

test('questionnaire validation never coerces malformed JSON structures or field types', () => {
  const invalid = [null, {}, [], { version: '1', phases: [] }, { version: 1, phases: {} },
    { version: Number.NaN, phases: [] }, { version: 1, phases: [null] }]
  const change = mutate => { const value = questionnaire(); mutate(value); return value }
  invalid.push(
    change(value => { value.phases[0].id = {} }),
    change(value => { value.phases[0].version = '2' }),
    change(value => { value.phases[0].tabs[0].sections = {} }),
    change(value => { value.phases[0].tabs[0].sections[0].questions = null }),
    change(value => { delete value.phases[0].tabs[0].sections[0].questions[0].prompt }),
    change(value => { value.phases[0].tabs[0].sections[0].questions[0].required = 'false' }),
    change(value => { value.phases[0].tabs[0].sections[0].questions[0].type = 'unsupported' }),
  )
  for (const value of invalid) assert.equal(QuestionnaireSchema.safeParse(value).success, false)
})

test('questionnaire validation retains structured issue paths for nested invalid input', () => {
  const input = questionnaire()
  input.phases[0].tabs[0].sections[0].questions[0].required = 'false'
  assert.throws(() => validateQuestionnaire(input), error => {
    assert.ok(Array.isArray(error.issues))
    assert.deepEqual(error.issues[0].path, ['phases', 0, 'tabs', 0, 'sections', 0, 'questions', 0, 'required'])
    return true
  })
})

test('questionnaire validation strips unknown properties without mutating input', () => {
  const input = questionnaire()
  input.unexpected = { private: 'not part of the questionnaire' }
  input.phases[0].unexpected = true
  const output = validateQuestionnaire(input)
  assert.equal(Object.hasOwn(output, 'unexpected'), false)
  assert.equal(Object.hasOwn(output.phases[0], 'unexpected'), false)
  assert.equal(input.unexpected.private, 'not part of the questionnaire')
  assert.equal(input.phases[0].unexpected, true)
})

test('questionnaire JSON export and import round-trip validated content', async () => {
  const input = questionnaire()
  const file = exportJson(input)
  assert.equal(file.type, 'application/json')
  assert.deepEqual(await importJson(file), input)
})

test('questionnaire JSON import rejects syntax errors and invalid nested data', async () => {
  await assert.rejects(importJson(new Blob(['{broken'])), SyntaxError)
  const invalid = questionnaire()
  invalid.phases[0].tabs[0].sections[0].questions[0].type = 'unsupported'
  await assert.rejects(importJson(exportJson(invalid)), error => Array.isArray(error.issues))
})
