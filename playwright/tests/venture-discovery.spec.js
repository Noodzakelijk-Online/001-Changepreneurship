import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.DISCOVERY_API_BASE
// Run only against a deliberately isolated local API; this creates synthetic accounts.
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires DISCOVERY_API_BASE for an isolated local backend')
test.use({ storageState: { cookies: [], origins: [] } })
const common = { current_state: 'Synthetic local repair pilot', desired_state: 'Understand the problem before a pilot', accountable_owner: 'Synthetic founder', key_assumption: 'Reported need may not lead to adoption' }
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function commonFields(form) {
  for (const [label, value] of [
    ['What is true about this area today?', common.current_state],
    ['What would good look like in the next stage?', common.desired_state],
    ['Who is accountable for moving this forward?', common.accountable_owner],
    ['What must be tested or clarified before relying on this?', common.key_assumption],
  ]) await form.getByLabel(label, { exact: false }).fill(value)
}
async function fillCase(panel, schema, title) {
  for (const section of schema.sections) {
    const details = panel.locator('.cp-discovery-section').filter({ has: panel.page().getByText(section.label, { exact: true }) })
    if (!(await details.getAttribute('open') !== null)) await details.locator('summary').click()
    for (const field of section.fields) {
      const control = details.locator(`[id$="-${field.key}"]`)
      if (field.kind === 'select') {
        await expect(control.locator('option[value=""]')).toHaveJSProperty('disabled', true)
        await control.selectOption(field.key === 'finding' ? 'supports' : 'commercial')
      } else if (field.kind === 'date') {
        await control.fill(field.key === 'review_on' || field.key === 'opportunity_closes_on' ? '2099-12-31' : '2026-09-01')
      } else await control.fill(field.key === 'title' ? title : `Synthetic ${field.key}: distinct reported context, not independently validated.`)
    }
  }
}

for (const width of [390, 1440]) test(`real discovery save, source linkage, stale review and draft preservation at ${width}px`, async ({ page, request }, info) => {
  await page.setViewportSize({ width, height: 1000 })
  const username = `discovery_${randomUUID().slice(0, 12)}`, password = `Synthetic-${randomUUID()}!`
  const account = await json(await request.post(`${API}/auth/register`, { data: { username, email: `${username}@example.test`, password } }), 201)
  const headers = { Authorization: `Bearer ${account.session_token}` }
  await json(await request.post(`${API}/v1/onboarding/intake`, { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Local shop owners', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Insufficient evidence', q_regulatory: 'no' } } }), 201)
  await json(await request.post(`${API}/v1/evidence`, { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic discovery observations', collected_at: new Date().toISOString().slice(0, 10) } }), 201)
  const catalogue = async () => json(await request.get(`${API}/v1/venture-builder/components`, { headers }))
  const initial = await catalogue()
  const errors = [], external = []
  page.on('pageerror', error => errors.push(error.message))
  await page.route('**/*', route => {
    const url = new URL(route.request().url())
    if (url.protocol.startsWith('http') && url.hostname !== '127.0.0.1') { external.push(url.origin); return route.abort() }
    if (/checkout|\/execute|\/api\/ai\//.test(url.pathname)) { external.push(url.pathname); return route.abort() }
    return route.continue()
  })
  await page.addInitScript(() => localStorage.setItem('cp_locale', 'en'))
  await page.goto('/login')
  await page.getByLabel('Username or Email', { exact: true }).fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/dashboard$/)
  await page.goto('/venture-builder')
  await chooseBuilderComponent(page, 'problem_opportunity')
  const form = page.getByTestId('analysis-form'), problem = page.getByTestId('problem-register')
  await commonFields(form)
  await problem.getByRole('button', { name: 'Add problem or opportunity', exact: true }).click()
  const problemSchema = initial.components.find(x => x.id === 'problem_opportunity').inputs.find(x => x.key === 'problem_register')
  await fillCase(problem, problemSchema, 'Synthetic repair delays')
  await problem.getByRole('button', { name: 'Load source records' }).click()
  await problem.getByRole('checkbox', { name: /Synthetic discovery observations/ }).check()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  let stored = (await catalogue()).components.find(x => x.id === 'problem_opportunity')
  expect(stored.draft_inputs.problem_register.items[0].evidence_links).toHaveLength(1)
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  await problem.getByRole('button', { name: 'Add problem or opportunity', exact: true }).click()
  await problem.locator('[id$="-title"]').fill('Unfinished second problem')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  await page.reload()
  await chooseBuilderComponent(page, 'problem_opportunity')
  await expect(problem.getByLabel('Case to work on')).toHaveCount(1)
  await expect(problem.getByLabel('Case to work on').locator('option')).toHaveCount(2)
  await chooseBuilderComponent(page, 'customer_system')
  const customer = page.getByTestId('customer-register')
  await commonFields(form)
  await customer.getByRole('button', { name: 'Add customer group' }).click()
  const customerSchema = initial.components.find(x => x.id === 'customer_system').inputs.find(x => x.key === 'customer_register')
  await fillCase(customer, customerSchema, 'Synthetic households')
  await customer.getByRole('button', { name: 'Refresh saved problems' }).click()
  const linkedProblem = stored.draft_inputs.problem_register.items.find(item => item.title === 'Synthetic repair delays')
  const problemPreview = customer.getByTestId(`problem-preview-${linkedProblem.id}`)
  await problemPreview.locator('summary').click()
  await expect(problemPreview).toContainText(common.current_state)
  await customer.getByRole('checkbox', { name: 'Synthetic repair delays', exact: true }).check()
  await customer.getByRole('button', { name: 'Load source records' }).click()
  await customer.getByRole('checkbox', { name: /Synthetic discovery observations/ }).check()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  let savedCustomer = (await catalogue()).components.find(x => x.id === 'customer_system')
  const item = savedCustomer.draft_inputs.customer_register.items[0]
  expect(item.users).not.toBe(item.payers)
  expect(item.willingness_to_pay).not.toBe(item.ability_to_pay)
  expect(item.problem_links).toHaveLength(1)
  await customer.getByRole('button', { name: 'Add customer group' }).click()
  await customer.locator('[id$="-title"]').fill('Unfinished customer group')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  savedCustomer = (await catalogue()).components.find(x => x.id === 'customer_system')
  expect(savedCustomer.draft_inputs.customer_register.items[1].funding_model).toBe('unknown')
  expect(savedCustomer.draft_inputs.customer_register.items[1].finding).toBe('unknown')
  await page.reload()
  await chooseBuilderComponent(page, 'customer_system')
  await expect(customer.locator('[id$="-users"]')).toHaveValue(item.users)
  const oldCustomerVersion = savedCustomer.state.version
  stored = (await catalogue()).components.find(x => x.id === 'problem_opportunity')
  const changed = structuredClone(stored.draft_inputs)
  changed.problem_register.items[0].problem_statement = 'Changed synthetic problem scope'
  await json(await request.post(`${API}/v1/venture-builder/components/problem_opportunity/compose`, { headers, data: { base_version: stored.state.version, inputs: changed } }))
  savedCustomer = (await catalogue()).components.find(x => x.id === 'customer_system')
  expect(savedCustomer.state.version).toBe(oldCustomerVersion)
  expect(savedCustomer.last_result.discovery_review.items[0].problem_status).toBe('changed')
  await customer.locator('[id$="-title"]').fill('Unsaved customer edit')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible()
  await expect(customer.locator('[id$="-title"]')).toHaveValue('Unsaved customer edit')
  await customer.getByRole('button', { name: 'Refresh saved problems' }).click()
  if (await problemPreview.getAttribute('open') === null) await problemPreview.locator('summary').click()
  await expect(problemPreview).toContainText('Changed synthetic problem scope')
  await customer.getByRole('button', { name: 'I reviewed this changed problem; use this version' }).click()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  await customer.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`discovery-${width}.png`) })
  const review = page.getByTestId('discovery-review')
  await review.locator('summary').first().click()
  await expect(review).toContainText('Current linked sources')
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await expect(customer).toContainText('Klanten, gebruikers en begunstigden')
  await expect(customer.locator('[id$="-users"]')).toHaveValue(item.users)
  await customer.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`discovery-nl-${width}.png`) })
  await page.getByRole('combobox', { name: 'Taal', exact: true }).selectOption('en')
  // Controlled malformed-read lane: no malformed record is written to the API.
  await page.route('**/api/v1/venture-builder/components', async route => {
    const response = await route.fetch()
    const body = await response.json()
    const row = body.components.find(x => x.id === 'customer_system')
    const original = row.draft_inputs.customer_register.items[0]
    row.draft_inputs.customer_register.items = [original, { ...original, title: 'Hidden duplicate' }, { ...original, id: 'legacy-null', title: 'Legacy links', evidence_links: null }]
    await route.fulfill({ response, json: body })
  })
  await page.reload()
  await chooseBuilderComponent(page, 'customer_system')
  await expect(customer.getByRole('alert')).toContainText('need repair')
  await expect(customer.locator('[id$="-title"]')).toBeDisabled()
  await customer.getByLabel('Case to work on').selectOption('legacy-null')
  await expect(customer.locator('[id$="-title"]')).toBeEnabled()
  await expect(customer.getByRole('button', { name: 'Load source records' })).toBeDisabled()
  await expect(customer.getByRole('button', { name: 'Add customer group' })).toBeDisabled()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  expect(errors).toEqual([]); expect(external).toEqual([])
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
})
