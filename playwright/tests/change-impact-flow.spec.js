// @ts-check
import { test, expect } from '@playwright/test'
import { canonicalPhase1Payload } from './phase1-fixture.js'

const MATRIX_ROWS = {
  'passion-work-matrix': [
    'creative-work', 'analytical-work', 'technical-work', 'people-work',
    'operational-work',
  ],
  'current-skills': [
    'leadership', 'sales-marketing', 'financial-management', 'product-development',
    'operations', 'strategic-thinking', 'communication', 'problem-solving',
  ],
}

function matrixResponse(rows, columns) {
  return Object.fromEntries(rows.map(row => [
    row,
    Object.fromEntries(columns.map(column => [column, 3])),
  ]))
}

test('@critical Phase 2 reviews a strategic answer change before saving the phase', async ({ page }) => {
  const unique = `${Date.now()}`
  const username = `impact-flow-${unique}`
  const email = `${username}@changepreneurship.test`
  const password = 'E2E-ChangeImpact-Password123!'
  const registered = await page.request.post('/api/auth/register', {
    data: {
      username,
      email,
      password,
      password_confirmation: password,
    },
  })
  expect(registered.status()).toBe(201)
  const token = (await registered.json()).session_token
  expect(token).toBeTruthy()
  const auth = { Authorization: `Bearer ${token}` }

  const phase1 = await page.request.post('/api/v1/phase1/submit', {
    headers: { ...auth, 'Idempotency-Key': `phase1-impact-${unique}` },
    data: canonicalPhase1Payload(),
  })
  expect(phase1.status(), await phase1.text()).toBeLessThan(300)
  const ventureStateResponse = await page.request.get('/api/v1/venture/state', { headers: auth })
  expect(ventureStateResponse.status(), await ventureStateResponse.text()).toBe(200)
  const ventureState = await ventureStateResponse.json()
  const phase2Gate = ventureState.phase_gates?.idea_discovery
  expect(
    phase2Gate?.locked,
    `Phase 2 must be unlocked after a valid Phase 1 submission: ${JSON.stringify({ phase1: ventureState.phase_gates?.self_discovery, phase2: phase2Gate })}`,
  ).toBe(false)

  const started = await page.request.post('/api/assessment/start/idea_discovery', {
    headers: auth,
  })
  expect(started.status(), await started.text()).toBe(200)
  const assessmentId = (await started.json()).assessment.id

  const responses = [
    {
      section_id: 'core-alignment',
      question_id: 'passion-work-matrix',
      response_type: 'structured-object',
      response_value: matrixResponse(MATRIX_ROWS['passion-work-matrix'], ['passion', 'skill', 'potential']),
    },
    {
      section_id: 'core-alignment',
      question_id: 'cause-alignment',
      response_type: 'structured-list',
      response_value: [{ value: 'environmental', label: 'Environmental Sustainability', rank: 1 }],
    },
    {
      section_id: 'skills-assessment',
      question_id: 'current-skills',
      response_type: 'structured-object',
      response_value: matrixResponse(MATRIX_ROWS['current-skills'], ['current', 'importance', 'willingness']),
    },
    {
      section_id: 'problem-identification',
      question_id: 'problem-experiences',
      response_type: 'text',
      response_value: 'Independent shops lose time reconciling stock across disconnected tools.',
    },
    {
      section_id: 'problem-identification',
      question_id: 'problem-observation',
      response_type: 'text',
      response_value: 'Shop owners repeatedly discover stock problems after sales are missed.',
    },
    {
      section_id: 'market-promise',
      question_id: 'value-proposition',
      response_type: 'text',
      response_value: 'Reduce stock reconciliation time with a focused weekly workflow.',
    },
    {
      section_id: 'market-promise',
      question_id: 'target-customer',
      response_type: 'text',
      response_value: 'Independent shop owners with one to five locations',
    },
    {
      section_id: 'opportunity-scoring',
      question_id: 'opportunity-criteria',
      response_type: 'scale',
      response_value: 7,
    },
    {
      section_id: 'opportunity-scoring',
      question_id: 'sector_family',
      response_type: 'text',
      response_value: 'ecommerce_retail_consumer_products',
    },
  ]

  for (const response of responses) {
    const saved = await page.request.post(`/api/assessment/${assessmentId}/response`, {
      headers: auth,
      data: {
        ...response,
        question_text: `Phase 2 ${response.question_id}`,
      },
    })
    expect(saved.status(), `${response.question_id}: ${await saved.text()}`).toBe(200)
  }

  await page.addInitScript(sessionToken => {
    sessionStorage.setItem('changepreneurship_session_token', sessionToken)
  }, token)
  await page.goto('/assessment/idea-discovery')
  await page.getByRole('button', { name: 'Your customer promise' }).click()
  await expect(page.getByPlaceholder('What would make customers choose you over alternatives?')).toHaveValue(
    'Reduce stock reconciliation time with a focused weekly workflow.',
  )
  await page.getByRole('button', { name: /Next Question/i }).click()
  await expect(page.getByPlaceholder('Be specific about demographics, needs, and characteristics...')).toHaveValue(
    'Independent shop owners with one to five locations',
  )

  const targetCustomer = page.getByPlaceholder('Be specific about demographics, needs, and characteristics...')
  const saveChangedAnswer = page.waitForResponse(response => (
    response.url().includes(`/api/assessment/${assessmentId}/response`)
    && response.request().method() === 'POST'
  ))
  await targetCustomer.fill('Independent health clinics with one to five locations')
  expect((await saveChangedAnswer).status()).toBe(200)

  await page.getByRole('button', { name: 'What matters to you' }).click()
  await expect(page.getByText('Which sector family best fits your primary venture direction?')).toBeVisible()
  await page.getByRole('button', { name: /Next question/i }).click()
  await expect(page.getByText('Rate the importance of these factors for your ideal business opportunity')).toBeVisible()
  await page.getByRole('button', { name: /Next Section/i }).click()
  await expect(page.getByRole('heading', { name: 'Review your answers' })).toBeVisible()

  const impactAnalysis = page.waitForResponse(response => (
    response.url().includes('/api/v1/routing/change-impact')
    && response.request().method() === 'POST'
  ))
  await page.getByRole('button', { name: /Next Phase/i }).last().click()
  expect((await impactAnalysis).status()).toBe(200)

  const dialog = page.getByRole('dialog', { name: 'Review the impact of your changes' })
  await expect(dialog).toBeVisible()
  await expect(dialog.getByText('Potentially affected work')).toBeVisible()
  await expect(dialog.getByRole('button', { name: 'Keep editing' })).toBeVisible()

  const phase2Submit = page.waitForResponse(response => (
    response.url().includes('/api/v1/phase2/submit')
    && response.request().method() === 'POST'
  ))
  await dialog.getByRole('button', { name: 'Continue and save phase' }).click()
  const phase2Response = await phase2Submit
  expect(phase2Response.status()).toBe(200)
  await expect(dialog).toBeHidden()

  const profileResponse = await page.request.get('/api/v1/ventures/profile', { headers: auth })
  expect(profileResponse.status(), await profileResponse.text()).toBe(200)
  const profile = await profileResponse.json()
  const phase2 = profile.deliverables?.phase2
  expect(phase2, "Phase 2 submission must appear in the owner's venture profile").toBeTruthy()
  expect(phase2.problem_statement).toContain('Independent shops lose time reconciling stock')
  expect(phase2.target_user_hypothesis).toBe('Independent health clinics with one to five locations')
  expect(phase2.value_proposition).toBe('Reduce stock reconciliation time with a focused weekly workflow.')
  expect(phase2.assumptions.length).toBeGreaterThan(0)
  expect(phase2.open_questions.length).toBeGreaterThan(0)

  await page.goto('/venture-profile')
  await expect(page.getByText('Independent health clinics with one to five locations', { exact: true })).toBeVisible()
  await expect(page.getByText('Reduce stock reconciliation time with a focused weekly workflow.', { exact: true })).toBeVisible()
})
