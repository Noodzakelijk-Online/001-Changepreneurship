import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'
const API = process.env.VALUE_API_BASE
// This creates synthetic accounts; explicitly select an isolated local backend.
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires VALUE_API_BASE for an isolated local backend')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const common = { current_state: 'Synthetic shared rota pilot', desired_state: 'Understand value before relying on a promise', accountable_owner: 'Synthetic founder', key_assumption: 'A recorded promise does not establish fit' }
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
const schemaFor = (catalogue, component, key) => catalogue.components.find(row => row.id === component).inputs.find(row => row.key === key)
const componentFor = (catalogue, component) => catalogue.components.find(row => row.id === component)
function answered(schema, title) {
  return { id: randomUUID(), ...Object.fromEntries(schema.sections.flatMap(section => section.fields).map(field => [field.key,
    field.key === 'title' ? title : field.kind === 'date' ? (field.key === 'review_on' || field.key === 'opportunity_closes_on' ? '2099-12-31' : '2026-09-01') : field.kind === 'select' ? (field.key === 'finding' ? 'supports' : field.key === 'test_stage' ? 'observed' : 'commercial') : `Synthetic ${field.key}: reported context, not independently validated.`])) }
}
async function seed(request) {
  const username = `value_${randomUUID().slice(0, 12)}`, password = `Synthetic-${randomUUID()}!`
  const account = await json(await request.post(`${API}/auth/register`, { data: { username, email: `${username}@example.test`, password } }), 201)
  const headers = { Authorization: `Bearer ${account.session_token}` }
  await json(await request.post(`${API}/v1/onboarding/intake`, { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Unsupported promises', q_regulatory: 'no' } } }), 201)
  await json(await request.post(`${API}/v1/evidence`, { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic value observations', collected_at: '2026-09-01' } }), 201)
  const source = (await json(await request.get(`${API}/v1/venture-builder/foundations`, { headers }))).evidence_options[0]
  const catalogue = () => request.get(`${API}/v1/venture-builder/components`, { headers }).then(json)
  let data = await catalogue()
  const problem = { ...answered(schemaFor(data, 'problem_opportunity', 'problem_register'), 'Synthetic unfilled shifts'), evidence_links: [{ id: source.id, basis: source.basis }] }
  await json(await request.post(`${API}/v1/venture-builder/components/problem_opportunity/compose`, { headers, data: { base_version: componentFor(data, 'problem_opportunity').state.version, inputs: { ...common, problem_register: { items: [problem] } } } }))
  data = await catalogue()
  const customerSchema = schemaFor(data, 'customer_system', 'customer_register')
  const problemOption = customerSchema.problem_options[0]
  const customer = { ...answered(customerSchema, 'Synthetic volunteer coordinators'), evidence_links: [{ id: source.id, basis: source.basis }], problem_links: [{ id: problemOption.id, basis: problemOption.basis }] }
  await json(await request.post(`${API}/v1/venture-builder/components/customer_system/compose`, { headers, data: { base_version: componentFor(data, 'customer_system').state.version, inputs: { ...common, customer_register: { items: [customer] } } } }))
  return { username, password, headers, catalogue, customer, problem, source }
}

for (const width of [390, 1440]) test(`value promise covers all topics, reviews changed people and preserves drafts at ${width}px`, async ({ page, request }, info) => {
  const { username, password, headers, catalogue, customer, source } = await seed(request)
  await page.setViewportSize({ width, height: 1000 })
  const errors = [], external = [], conflicts = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => { if (message.type() === 'error' && !message.text().includes('409')) errors.push(message.text()) })
  page.on('response', response => { if (response.status() === 409) conflicts.push(response.url()) })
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
  await expect(page).toHaveTitle(/Changepreneurship/)
  await chooseBuilderComponent(page, 'value_proposition')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('value-register')
  for (const [key, label] of [['current_state', 'What is true about this area today?'], ['desired_state', 'What would good look like in the next stage?'], ['accountable_owner', 'Who is accountable for moving this forward?'], ['key_assumption', 'What must be tested or clarified before relying on this?']]) await form.getByLabel(label, { exact: false }).fill(common[key])
  await panel.getByRole('button', { name: 'Add value promise', exact: true }).click()
  const schema = schemaFor(await catalogue(), 'value_proposition', 'value_register'), answers = answered(schema, 'Synthetic dependable rota promise')
  for (const section of schema.sections) {
    const details = panel.locator('.cp-discovery-section').filter({ has: page.getByText(section.label, { exact: true }) })
    if (await details.getAttribute('open') === null) await details.locator('summary').click()
    for (const field of section.fields) {
      const control = details.locator(`[id$="-${field.key}"]`)
      if (field.kind === 'select') await control.selectOption(answers[field.key])
      else await control.fill(answers[field.key])
    }
  }
  const links = panel.getByTestId('customer-links')
  await links.getByTestId('customer-refresh').click()
  await links.getByTestId('value-customer-select').selectOption(customer.id)
  const preview = links.getByTestId(`customer-preview-${customer.id}`)
  if (await preview.getAttribute('open') === null) await preview.locator('summary').click()
  await expect(preview).toContainText(customer.pains)
  await links.getByTestId(`customer-acknowledge-${customer.id}`).click()
  await panel.getByRole('button', { name: 'Load source records' }).click()
  await panel.getByRole('checkbox', { name: /Synthetic value observations/ }).check()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  let stored = componentFor(await catalogue(), 'value_proposition')
  for (const field of schema.sections.flatMap(section => section.fields)) expect(stored.draft_inputs.value_register.items[0][field.key]).toBe(answers[field.key])
  expect(stored.draft_inputs.value_register.items[0].customer_links).toHaveLength(1)
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(stored.last_result.discovery_review.items[0].customer_status).toBe('current')
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|Value Proposition Canvas/)
  await panel.getByRole('button', { name: 'Add value promise', exact: true }).click()
  await panel.locator('[id$="-title"]').fill('Unfinished second promise')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  stored = componentFor(await catalogue(), 'value_proposition')
  expect(stored.draft_inputs.value_register.items[1].test_stage).toBe('unknown')
  await page.reload(); await chooseBuilderComponent(page, 'value_proposition')
  await expect(panel.getByLabel('Case to work on').locator('option')).toHaveCount(2)
  await expect(panel.locator('[id$="-value_promise"]')).toHaveValue(answers.value_promise)
  let currentCustomer = componentFor(await catalogue(), 'customer_system')
  await json(await request.post(`${API}/v1/venture-builder/components/customer_system/compose`, { headers, data: { base_version: currentCustomer.state.version, inputs: { ...currentCustomer.draft_inputs, current_state: 'Changed customer working context' } } }))
  await panel.locator('[id$="-title"]').fill('Unsaved value edit survives conflict')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Unsaved value edit survives conflict')
  await links.getByTestId('customer-refresh').click()
  await links.getByTestId('value-customer-select').selectOption(customer.id)
  if (await preview.getAttribute('open') === null) await preview.locator('summary').click()
  await links.getByTestId(`customer-acknowledge-${customer.id}`).click()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  stored = componentFor(await catalogue(), 'value_proposition')
  const savedVersion = stored.state.version
  const problem = componentFor(await catalogue(), 'problem_opportunity')
  const changed = structuredClone(problem.draft_inputs)
  changed.current_state = 'Changed upstream problem context, not acknowledged by customer'
  await json(await request.post(`${API}/v1/venture-builder/components/problem_opportunity/compose`, { headers, data: { base_version: problem.state.version, inputs: changed } }))
  stored = componentFor(await catalogue(), 'value_proposition')
  expect(stored.state.version).toBe(savedVersion)
  expect(stored.last_result.discovery_review.items[0].customer_status).toBe('needs_review')
  await links.getByTestId('customer-refresh').click()
  // Malformed successful fetch must not replace loaded people or the unsaved draft.
  await panel.locator('[id$="-title"]').fill('Draft survives malformed customer options')
  await page.route('**/api/v1/venture-builder/components', async route => {
    const response = await route.fetch(), data = await response.json()
    schemaFor(data, 'value_proposition', 'value_register').customer_options = [{ id: customer.id, title: 'Untrusted incomplete snapshot' }]
    await route.fulfill({ response, json: data })
  })
  await links.getByTestId('customer-refresh').click()
  await expect(links.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Draft survives malformed customer options')
  await expect(links).toContainText(customer.title)
  await page.unroute('**/api/v1/venture-builder/components')
  await links.getByTestId('customer-refresh').click()
  await expect(links.getByRole('alert')).toHaveCount(0)
  await panel.locator('legend').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`value-${width}.png`) })
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await expect(panel).toContainText('Waardebeloften en positionering')
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Draft survives malformed customer options')
  await panel.locator('legend').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`value-nl-${width}.png`) })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/value_proposition/compose'))).toHaveLength(1)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(source.id).toBeGreaterThan(0)
})
