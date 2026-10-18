// @ts-check
import { test, expect } from '@playwright/test'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const api = process.env.GOALS_API_BASE
test.skip(!api || !['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Requires an isolated local goals API')

async function openGoals(page, request) {
  const name = `goals_${Date.now()}_${Math.floor(Math.random() * 100000)}`
  const registration = await request.post(`${api}/auth/register`, { data: {
    username: name, email: `${name}@example.test`, password: 'Local-Goals-Review9!',
  } })
  expect(registration.status()).toBe(201)
  const { session_token: token } = await registration.json()
  const headers = { Authorization: `Bearer ${token}` }
  expect((await request.post(`${api}/v1/onboarding/intake`, { headers, data: {
    starting_point: 'clear_idea', answers: { problem: 'Repeat repairs', target_user: 'Local residents' },
  } })).ok()).toBeTruthy()
  expect((await request.post(`${api}/v1/evidence`, { headers, data: {
    evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic repair quality register',
    collected_at: new Date().toISOString().slice(0, 10),
  } })).status()).toBe(201)
  await page.route('**/api/**', async route => {
    const url = new URL(route.request().url())
    await route.fulfill({ response: await route.fetch({ url: `${api}${url.pathname.replace(/^\/api/, '')}${url.search}` }) })
  })
  await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
  await page.goto('/venture-builder')
  await chooseBuilderComponent(page, 'goals_outcomes')
  return headers
}

for (const width of [1280, 390]) {
  test(`@goals founder can save, reload and review a sourced target at ${width}px`, async ({ page, request }, testInfo) => {
    const errors = []
    const consoleErrors = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => { if (message.type() === 'error') consoleErrors.push(message.text()) })
    await page.setViewportSize({ width, height: 960 })
    const headers = await openGoals(page, request)
    await expect(page).toHaveURL(/\/venture-builder$/)
    await expect(page).toHaveTitle(/Changepreneurship/i)
    const form = page.getByTestId('analysis-form')
    for (const [label, answer] of [
      ['What is true about this area today?', 'Pilot running'],
      ['What would good look like in the next stage?', 'Reliable repairs'],
      ['Who is accountable for moving this forward?', 'Founder'],
      ['What must be tested or clarified before relying on this?', 'Quality holds at scale'],
    ]) await form.getByLabel(label, { exact: false }).fill(answer)
    await form.getByRole('button', { name: 'Add goal' }).click()
    await form.getByLabel('Goal title', { exact: true }).fill('Reliable repairs')
    await form.getByLabel('Goal owner', { exact: true }).fill('Workshop lead')
    await form.getByLabel('Target date', { exact: true }).fill('2099-12-31')
    await form.getByLabel('Review date', { exact: true }).fill('2099-12-01')
    await form.getByLabel('Measurement scope', { exact: true }).fill('Eligible repairs with complete follow-up')
    await form.getByLabel('Unit', { exact: true }).fill('percent')
    await form.getByLabel('Baseline', { exact: true }).fill('80')
    await form.getByLabel('Target', { exact: true }).fill('90')
    await form.getByLabel('Latest observation', { exact: true }).fill('85')
    await form.getByLabel('Observed on', { exact: true }).fill(new Date().toISOString().slice(0, 10))
    await form.getByLabel('Observation reference', { exact: true }).fill('Repair register')
    await form.getByText('Decision conditions and connections', { exact: true }).click()
    for (const [label, answer] of [
      ['Success criteria', 'Quality sustained'], ['Failure criteria', 'Unsafe repairs'],
      ['Continue when', 'Quality holds'], ['Pivot when', 'Training fails'], ['Stop when', 'Safety compromised'],
    ]) await form.getByLabel(label, { exact: true }).fill(answer)
    await form.getByLabel('When priorities conflict', { exact: true }).fill('Safety before growth')
    await form.getByRole('button', { name: 'Load source records' }).click()
    await form.getByRole('checkbox', { name: /Synthetic repair quality register/ }).check()
    await form.getByRole('button', { name: 'Connect my answers' }).click()
    const review = page.getByTestId('goal-review')
    await expect(review).toContainText('-5 percentage points')
    await expect(review).toContainText('In progress')
    const response = await request.get(`${api}/v1/venture-builder/components`, { headers })
    const component = (await response.json()).components.find(item => item.id === 'goals_outcomes')
    expect(component.draft_inputs.goal_register.goals[0].actual).toBe('85')
    expect(component.last_result.goal_review.launch_authorized).toBe(false)
    await page.reload()
    await chooseBuilderComponent(page, 'goals_outcomes')
    await expect(form.getByLabel('Latest observation', { exact: true })).toHaveValue('85')
    await expect(review).toContainText('-5 percentage points')
    await review.scrollIntoViewIfNeeded()
    await page.screenshot({ path: testInfo.outputPath(`goals-${width}.png`) })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    expect(errors).toEqual([])
    expect(consoleErrors).toEqual([])
    expect(await page.locator('vite-error-overlay').count()).toBe(0)
  })
}

async function seededGoals(page, request) {
  const headers = await openGoals(page, request)
  const catalogue = await (await request.get(`${api}/v1/venture-builder/components`, { headers })).json()
  const version = catalogue.components.find(item => item.id === 'goals_outcomes').state.version
  const sources = await (await request.get(`${api}/v1/venture-builder/foundations`, { headers })).json()
  const goal = { id: 'first', title: 'First goal', owner: 'Workshop lead', category: 'customer', horizon: 'next_stage',
    priority: 'high', kind: 'metric', direction: 'at_least', target_date: '2099-12-31', review_on: '2099-12-01',
    measurement_scope: 'Eligible repairs', unit: 'percent', baseline: '80', target: '90', actual: '95',
    observed_on: new Date().toISOString().slice(0, 10), source_reference: 'Repair register',
    success_criteria: 'Quality holds', failure_criteria: 'Unsafe repairs', continue_when: 'Quality holds',
    pivot_when: 'Training fails', stop_when: 'Safety compromised', decision_signal: 'none', signal_reason: '',
    components: ['quality_management'], dependencies: [], evidence_links: sources.evidence_options.map(({ id, basis }) => ({ id, basis })),
  }
  const response = await request.post(`${api}/v1/venture-builder/components/goals_outcomes/compose`, { headers, data: {
    base_version: version, inputs: { current_state: 'Pilot running', desired_state: 'Reliable repairs',
      accountable_owner: 'Founder', key_assumption: 'Quality holds', goal_register: {
        trade_off_rule: 'Safety before growth', goals: [goal, { ...goal, id: 'second', title: 'Second goal', dependencies: ['first'] }],
      } },
  } })
  expect(response.status()).toBe(200)
  await page.reload()
  await chooseBuilderComponent(page, 'goals_outcomes')
  return headers
}

test('@goals a reported stop condition takes priority and stays advisory', async ({ page, request }) => {
  const headers = await seededGoals(page, request)
  const form = page.getByTestId('analysis-form')
  await form.getByLabel('Goal to work on', { exact: true }).selectOption('second')
  await form.getByText('Decision conditions and connections', { exact: true }).click()
  await form.getByLabel('Condition reported now', { exact: true }).selectOption('stop')
  await form.getByLabel('Why this condition is triggered', { exact: true }).fill('Safety compromised')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(page.getByTestId('goal-review')).toContainText('Reported condition: stop. Safety compromised')
  const catalogue = await (await request.get(`${api}/v1/venture-builder/components`, { headers })).json()
  const component = catalogue.components.find(item => item.id === 'goals_outcomes')
  expect(component.last_result.goal_review.next_goal_id).toBe('second')
  expect(component.state.applicability).toBe('unknown')
  expect(catalogue.summary.next_focus).toBe('goals_outcomes')
})

test('@goals stale component version cannot overwrite saved goals or discard the draft', async ({ page, request }) => {
  const headers = await seededGoals(page, request)
  const form = page.getByTestId('analysis-form')
  await form.getByLabel('Goal owner', { exact: true }).fill('My unsaved owner change')
  await page.route('**/venture-builder/components/goals_outcomes/compose', async route => {
    const body = route.request().postDataJSON()
    body.base_version = 1
    await route.fulfill({ response: await route.fetch({ url: `${api}/v1/venture-builder/components/goals_outcomes/compose`, postData: JSON.stringify(body) }) })
  })
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toContainText('Venture facts changed')
  await expect(form.getByLabel('Goal owner', { exact: true })).toHaveValue('My unsaved owner change')
  const catalogue = await (await request.get(`${api}/v1/venture-builder/components`, { headers })).json()
  expect(catalogue.components.find(item => item.id === 'goals_outcomes').draft_inputs.goal_register.goals[0].owner).toBe('Workshop lead')
})

test('@goals unavailable source listing preserves previously selected source references', async ({ page, request }) => {
  await seededGoals(page, request)
  const form = page.getByTestId('analysis-form')
  // Controlled source-list failure only; persisted goal records use the real API.
  await page.route('**/v1/venture-builder/foundations', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Temporarily unavailable' }) }))
  await form.getByRole('button', { name: 'Load source records' }).click()
  await expect(form.getByRole('alert')).toContainText('Your selections are unchanged')
  await expect(form).toContainText('1 of 20 sources selected')
  await expect(form.getByLabel('Goal title', { exact: true })).toHaveValue('First goal')
})

test('@goals a fully loaded source list can be refreshed without silently accepting new content', async ({ page, request }) => {
  await seededGoals(page, request)
  const form = page.getByTestId('analysis-form')
  await form.getByRole('button', { name: 'Load source records' }).click()
  const source = form.getByRole('checkbox', { name: /Synthetic repair quality register/ })
  await expect(source).toBeChecked()
  // Controlled source-version change to exercise the editor's refresh state.
  await page.route('**/v1/venture-builder/foundations', async route => {
    const response = await route.fetch({ url: `${api}/v1/venture-builder/foundations` })
    const data = await response.json()
    data.evidence_options[0].basis = '0'.repeat(64)
    await route.fulfill({ json: data })
  })
  await form.getByRole('button', { name: 'Refresh source records' }).click()
  const acknowledge = form.getByRole('button', { name: 'I reviewed the changed source; use this version' })
  await expect(acknowledge).toBeVisible()
  await expect(source).toBeChecked()
  await acknowledge.click()
  await expect(acknowledge).toHaveCount(0)
})

test('@goals malformed historical nested details remain editable without a page crash', async ({ page, request }) => {
  await seededGoals(page, request)
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/v1/venture-builder/components', async route => {
    const response = await route.fetch({ url: `${api}/v1/venture-builder/components` })
    const data = await response.json()
    const goal = data.components.find(item => item.id === 'goals_outcomes').draft_inputs.goal_register.goals[0]
    Object.assign(goal, { evidence_links: 'invalid', dependencies: {}, components: 'invalid', title: {}, owner: {} })
    await route.fulfill({ json: data })
  })
  await page.reload()
  await chooseBuilderComponent(page, 'goals_outcomes')
  await expect(page.getByTestId('goal-register')).toContainText('Some saved goal details need repair')
  await page.getByTestId('analysis-form').getByLabel('Goal title', { exact: true }).fill('Repair this goal')
  await expect(page.getByTestId('goal-register')).toContainText('Some saved goal details need repair')
  const outgoing = page.waitForRequest(request => request.url().endsWith('/goals_outcomes/compose'))
  const rejected = page.waitForResponse(response => response.url().endsWith('/goals_outcomes/compose'))
  await page.getByRole('button', { name: 'Connect my answers' }).click()
  const draft = (await outgoing).postDataJSON().inputs.goal_register.goals[0]
  expect(draft.title).toBe('Repair this goal')
  expect(draft.owner).toEqual({})
  expect(draft.evidence_links).toBe('invalid')
  expect((await rejected).status()).toBe(400)
  await expect(page.getByRole('button', { name: 'Connect my answers' })).toBeEnabled()
  await expect(page.getByLabel('Goal title', { exact: true })).toHaveValue('Repair this goal')
  expect(errors).toEqual([])
})

test('@goals a failed source refresh retains the loaded list and selected versions', async ({ page, request }) => {
  await seededGoals(page, request)
  const form = page.getByTestId('analysis-form')
  await form.getByRole('button', { name: 'Load source records' }).click()
  const source = form.getByRole('checkbox', { name: /Synthetic repair quality register/ })
  await expect(source).toBeChecked()
  await page.route('**/v1/venture-builder/foundations', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Temporarily unavailable' }) }))
  await form.getByRole('button', { name: 'Refresh source records' }).click()
  await expect(form.getByRole('alert')).toContainText('Your selections are unchanged')
  await expect(source).toBeChecked()
  await expect(form).toContainText('1 of 20 sources selected')
})
