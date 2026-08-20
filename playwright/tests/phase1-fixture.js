import { randomUUID } from 'node:crypto'

export function canonicalPhase1Payload(overrides = {}) {
  return {
    idea_description: 'A focused service that helps independent retailers reduce waste',
    motivation_raw: 'I believe this recurring problem should be solved',
    target_user_description: 'Independent retail operators',
    primary_fear: 'Running out of time before validating real demand',
    weekly_available_hours: 20,
    financial_runway_months: 8,
    income_stable: true,
    has_spoken_to_users: 'yes_multiple',
    has_non_compete: false,
    employer_ip_risk: false,
    immigration_restriction: false,
    illegal_venture: false,
    motivation_type: 'MISSION',
    target_user_specific: true,
    problem_defined: true,
    paying_customers_exist: false,
    stress_level: 2,
    burnout_signals: [],
    life_chaos_signals: [],
    energy_level: 4,
    ...overrides,
  }
}

export function phase1IdempotencyHeaders(
  headers,
  idempotencyKey = `phase1-${randomUUID()}`,
) {
  return {
    ...headers,
    'Idempotency-Key': idempotencyKey,
  }
}

export function phase1SubmissionOptions(
  headers,
  overrides = {},
  idempotencyKey = `phase1-${randomUUID()}`,
) {
  return {
    headers: phase1IdempotencyHeaders(headers, idempotencyKey),
    data: canonicalPhase1Payload(overrides),
  }
}
