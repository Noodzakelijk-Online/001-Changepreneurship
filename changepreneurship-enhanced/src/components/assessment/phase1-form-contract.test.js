import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import {
  buildPhase1Payload,
  buildPhase1RoutingResponses,
  computePhase1CashflowMonths,
  createPhase1IdempotencyKey,
  inferIdeaFeatureOnly,
  inferIdeaProblemDefined,
  inferTargetUserSpecific,
  isPhase1StepAnswered,
  markNoSignals,
  resolvePhase1SubmissionAttempt,
  updateSignalSelection,
} from './phase1FormContract.js'

const formSource = readFileSync(new URL('./Phase1Form.jsx', import.meta.url), 'utf8')

function answeredForm(overrides = {}) {
  return {
    idea_description: 'A focused service that reduces retailer waste',
    motivation_raw: 'I believe this recurring problem should be solved',
    target_user_description: 'Independent retail operators',
    primary_fear: 'Running out of time before demand is validated',
    weekly_available_hours: 20,
    financial_runway_months: 8,
    income_stable: true,
    has_spoken_to_users: 'yes_multiple',
    legal_restrictions: [],
    paying_customers_exist: false,
    stress_level: 0,
    burnout_signals: [],
    life_chaos_signals: [],
    energy_level: 0,
    domain_skill_level: 2,
    relevant_experience_years: 0,
    execution_history: false,
    has_relevant_mentor: false,
    has_technical_cofounder: false,
    using_nocode_tools: false,
    ...overrides,
  }
}

test('Phase 1 payload matches the strict backend field contract exactly', () => {
  const payload = buildPhase1Payload(answeredForm())
  assert.deepEqual(Object.keys(payload).sort(), [
    'burnout_signals',
    'domain_skill_level',
    'employer_ip_risk',
    'energy_level',
    'execution_history',
    'financial_runway_months',
    'has_non_compete',
    'has_relevant_mentor',
    'has_spoken_to_users',
    'has_technical_cofounder',
    'idea_description',
    'illegal_venture',
    'immigration_restriction',
    'income_stable',
    'life_chaos_signals',
    'motivation_raw',
    'motivation_type',
    'paying_customers_exist',
    'primary_fear',
    'problem_defined',
    'relevant_experience_years',
    'stress_level',
    'target_user_description',
    'target_user_specific',
    'using_nocode_tools',
    'weekly_available_hours',
  ])
  assert.equal(payload.paying_customers_exist, false)
  assert.equal(payload.stress_level, 0)
  assert.equal(payload.energy_level, 0)
  assert.equal(payload.domain_skill_level, 2)
  assert.equal(payload.relevant_experience_years, 0)
  assert.deepEqual(payload.burnout_signals, [])
  assert.deepEqual(payload.life_chaos_signals, [])
  assert.throws(
    () => buildPhase1Payload(answeredForm({ legal_restrictions: undefined })),
    /explicit answer/,
  )
})

test('deliberate false, zero, and empty-array safety answers are complete', () => {
  const data = answeredForm()
  assert.equal(
    isPhase1StepAnswered(
      { type: 'boolean-radio', field: 'paying_customers_exist' },
      data,
    ),
    true,
  )
  assert.equal(isPhase1StepAnswered({ type: 'wellbeing' }, data), true)
  assert.equal(isPhase1StepAnswered({ type: 'signal-groups' }, data), true)
  assert.equal(isPhase1StepAnswered({ type: 'skills-profile' }, data), true)
  assert.equal(isPhase1StepAnswered({ type: 'skills-support' }, data), true)
  assert.equal(
    isPhase1StepAnswered(
      {
        type: 'slider',
        field: 'financial_runway_months',
        min: 0,
        max: 36,
        additionalFields: [{ field: 'income_stable', type: 'boolean-radio' }],
      },
      data,
    ),
    true,
  )
  assert.equal(
    isPhase1StepAnswered(
      { type: 'checklist', field: 'legal_restrictions' },
      data,
    ),
    true,
  )

  assert.equal(
    isPhase1StepAnswered(
      { type: 'boolean-radio', field: 'paying_customers_exist' },
      { ...data, paying_customers_exist: undefined },
    ),
    false,
  )
  assert.equal(
    isPhase1StepAnswered({ type: 'wellbeing' }, { ...data, energy_level: undefined }),
    false,
  )
  assert.equal(
    isPhase1StepAnswered({ type: 'skills-profile' }, { ...data, execution_history: undefined }),
    false,
  )
  assert.equal(
    isPhase1StepAnswered({ type: 'skills-support' }, { ...data, has_relevant_mentor: undefined }),
    false,
  )
  assert.equal(
    isPhase1StepAnswered(
      { type: 'signal-groups' },
      { ...data, life_chaos_signals: undefined },
    ),
    false,
  )
  assert.equal(
    isPhase1StepAnswered(
      {
        type: 'slider',
        field: 'financial_runway_months',
        min: 0,
        max: 36,
        additionalFields: [{ field: 'income_stable', type: 'boolean-radio' }],
      },
      { ...data, income_stable: undefined },
    ),
    false,
  )
  assert.equal(
    isPhase1StepAnswered(
      { type: 'checklist', field: 'legal_restrictions' },
      { ...data, legal_restrictions: undefined },
    ),
    false,
  )
})

test('routing payload includes only explicitly answered or genuinely derived fields', () => {
  assert.deepEqual(
    buildPhase1RoutingResponses({
      idea_description: 'A specific problem description long enough to assess',
      financial_runway_months: 0,
      income_stable: false,
    }),
    {
      idea_description: 'A specific problem description long enough to assess',
      financial_runway_months: 0,
      income_stable: false,
      problem_defined: true,
    },
  )
})

test('signal selection distinguishes unanswered from explicit none', () => {
  assert.deepEqual(markNoSignals(true), [])
  assert.equal(markNoSignals(false), undefined)
  assert.deepEqual(
    updateSignalSelection(undefined, 'persistent-exhaustion', true),
    ['persistent-exhaustion'],
  )
  assert.equal(
    updateSignalSelection(['persistent-exhaustion'], 'persistent-exhaustion', false),
    undefined,
  )
})

test('unchanged retries reuse one key and changed payloads receive a new key', () => {
  const keys = ['phase1-attempt-one', 'phase1-attempt-two']
  let generated = 0
  const createKey = () => {
    generated += 1
    return keys.shift()
  }
  const payload = buildPhase1Payload(answeredForm())
  const first = resolvePhase1SubmissionAttempt(null, payload, createKey)
  const retry = resolvePhase1SubmissionAttempt(first, { ...payload }, createKey)
  const changed = resolvePhase1SubmissionAttempt(
    retry,
    { ...payload, stress_level: 1 },
    createKey,
  )

  assert.strictEqual(retry, first)
  assert.equal(retry.idempotencyKey, 'phase1-attempt-one')
  assert.equal(changed.idempotencyKey, 'phase1-attempt-two')
  assert.equal(generated, 2)
})

test('generated operation keys satisfy the backend header syntax', () => {
  const operationId = createPhase1IdempotencyKey({
    randomUUID: () => '123e4567-e89b-12d3-a456-426614174000',
  })
  assert.equal(operationId, 'phase1-123e4567-e89b-12d3-a456-426614174000')
  assert.throws(
    () => createPhase1IdempotencyKey({}),
    /Secure retry protection is unavailable/,
  )
})

test('the form uses explicit native safety controls and sends the retry header', () => {
  assert.match(formSource, /id: 'customers'[\s\S]*type: 'boolean-radio'/)
  assert.match(formSource, /id: 'wellbeing'[\s\S]*type: 'wellbeing'/)
  assert.match(formSource, /id: 'stability'[\s\S]*type: 'signal-groups'/)
  assert.match(formSource, /id: 'experience'[\s\S]*type: 'skills-profile'/)
  assert.match(formSource, /id: 'support'[\s\S]*type: 'skills-support'/)
  assert.match(formSource, /<fieldset/)
  assert.match(formSource, /<legend/)
  assert.match(formSource, /type="radio"/)
  assert.match(formSource, /type="checkbox"/)
  assert.match(formSource, /None apply/)
  assert.match(formSource, /headers: \{ 'Idempotency-Key': submissionAttempt\.idempotencyKey \}/)
  assert.doesNotMatch(formSource, /paying_customers_exist:\s*false,[\s\S]*stress_level:\s*2,[\s\S]*burnout_signals:\s*\[\]/)
  assert.match(formSource, /const \[formData, setFormData\] = useState\(\{\}\)/)
  assert.doesNotMatch(formSource, /await completePhase\('self_discovery'\)/)
})

test('optional cashflow and protection fields serialize within backend bounds without changing the 26-key baseline', () => {
  assert.equal(computePhase1CashflowMonths({ liquid_savings: '', monthly_essential_burn: 2000 }), null)
  assert.equal(computePhase1CashflowMonths({ liquid_savings: 18000, monthly_essential_burn: 2500, monthly_outside_income: 500 }), 9)
  assert.equal(computePhase1CashflowMonths({ liquid_savings: 50000, monthly_essential_burn: 1000, monthly_outside_income: 1500 }), 36)

  const payload = buildPhase1Payload(answeredForm({
    financial_runway_months: 48,
    liquid_savings: '18000',
    monthly_essential_burn: '2000',
    monthly_outside_income: '0',
    venture_experiment_budget: '1500',
    encumbered_runway_share_pct: '40',
    reemployment_months: '3.5',
    debt_pressure_level: '4.2',
    has_dependants: true,
    venture_capital_intensity: 'hardware',
  }))

  assert.equal(payload.financial_runway_months, 36)
  assert.equal(payload.liquid_savings, 18000)
  assert.equal(payload.monthly_essential_burn, 2000)
  assert.equal(payload.monthly_outside_income, 0)
  assert.equal(payload.venture_experiment_budget, 1500)
  assert.equal(payload.encumbered_runway_share, 0.4)
  assert.equal(payload.reemployment_months, 3.5)
  assert.equal(payload.debt_pressure_level, 4)
  assert.equal(payload.has_dependants, true)
  assert.equal(payload.venture_capital_intensity, 'HARDWARE')
  assert.match(formSource, /id="phase1-liquid-savings"/)
  assert.match(formSource, /id="phase1-reemployment-months"/)
  assert.match(formSource, /id="phase1-debt-pressure"/)
  assert.match(formSource, /id="phase1-has-dependants"/)
})

test('concept anatomy helpers and optional idea fields preserve the 26-key baseline when omitted', () => {
  const baseline = buildPhase1Payload(answeredForm())
  assert.equal(Object.keys(baseline).length, 26)

  assert.equal(inferTargetUserSpecific('Everyone who owns a phone'), false)
  assert.equal(inferTargetUserSpecific('General public and consumers in general'), false)
  assert.equal(inferTargetUserSpecific('Small businesses'), false)
  assert.equal(inferTargetUserSpecific('Independent physical therapy clinics with 3-10 clinicians'), true)

  assert.equal(inferIdeaFeatureOnly('An AI-powered platform with dashboard widgets and integrations'), true)
  assert.equal(
    inferIdeaFeatureOnly('An app to help freelancers manage invoices automatically, without needing an accountant'),
    false,
  )
  assert.equal(inferIdeaProblemDefined('Short note'), false)
  assert.equal(inferIdeaProblemDefined('Independent clinics lose 3 hours daily on manual billing'), true)

  const enriched = buildPhase1Payload(answeredForm({
    value_proposition: 'Cuts clinic billing reconciliation from 12h to 20m weekly',
    first_use_case: 'Friday invoice reconciliation for 5-therapist clinics',
    falsification_criteria: 'Stop if fewer than 3 of 10 clinics agree to a paid pilot',
    user_customer_payer_same: false,
  }))
  assert.equal(enriched.value_proposition, 'Cuts clinic billing reconciliation from 12h to 20m weekly')
  assert.equal(enriched.first_use_case, 'Friday invoice reconciliation for 5-therapist clinics')
  assert.equal(enriched.falsification_criteria, 'Stop if fewer than 3 of 10 clinics agree to a paid pilot')
  assert.equal(enriched.user_customer_payer_same, false)

  const routing = buildPhase1RoutingResponses(answeredForm({ user_customer_payer_same: true }))
  assert.equal(routing.user_customer_payer_same, true)

  assert.match(formSource, /id="phase1-value_proposition"/)
  assert.match(formSource, /id="phase1-first_use_case"/)
  assert.match(formSource, /id="phase1-falsification_criteria"/)
  assert.match(formSource, /Refine Concept Anatomy/)
})
