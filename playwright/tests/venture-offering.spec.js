import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'
const API = process.env.OFFERING_API_BASE
// This creates synthetic accounts; explicitly select an isolated local backend.
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires OFFERING_API_BASE for an isolated local backend')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const common = { current_state: 'Synthetic shared rota pilot', desired_state: 'Understand value before relying on a promise', accountable_owner: 'Synthetic founder', key_assumption: 'A recorded promise does not establish fit' }
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
const schemaFor = (catalogue, component, key) => catalogue.components.find(row => row.id === component).inputs.find(row => row.key === key)
const componentFor = (catalogue, component) => catalogue.components.find(row => row.id === component)
function answered(schema, title) {
  return { id: randomUUID(), ...Object.fromEntries(schema.sections.flatMap(section => section.fields).map(field => [field.key,
    field.key === 'title' ? title : field.kind === 'date' ? (field.key === 'retirement_on' ? '' : field.key === 'review_on' || field.key === 'opportunity_closes_on' ? '2099-12-31' : '2026-09-01') : field.kind === 'select' ? (field.key === 'finding' ? 'supports' : field.key === 'test_stage' ? 'observed' : field.key === 'lifecycle_stage' ? 'active' : 'commercial') : `Synthetic ${field.key}: reported context, not independently validated.`])) }
}
async function seed(request) {
  const username = `offering_${randomUUID().slice(0, 12)}`, password = `Synthetic-${randomUUID()}!`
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
  data = await catalogue()
  const valueSchema = schemaFor(data, 'value_proposition', 'value_register')
  const customerOption = valueSchema.customer_options[0]
  const promise = { ...answered(valueSchema, 'Synthetic dependable rota promise'), evidence_links: [{ id: source.id, basis: source.basis }], customer_links: [{ id: customerOption.id, basis: customerOption.basis }] }
  await json(await request.post(`${API}/v1/venture-builder/components/value_proposition/compose`, { headers, data: { base_version: componentFor(data, 'value_proposition').state.version, inputs: { ...common, value_register: { items: [promise] } } } }))
  return { username, password, headers, catalogue, promise, problem, source }
}

for (const width of [390, 1440]) test(`offering saves all topics, reviews changed promises and preserves drafts at ${width}px`, async ({ page, request }, info) => {
  const { username, password, headers, catalogue, promise, source } = await seed(request)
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
  await chooseBuilderComponent(page, 'offering_portfolio')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('offering-register')
  for (const [key, label] of [['current_state', 'What is true about this area today?'], ['desired_state', 'What would good look like in the next stage?'], ['accountable_owner', 'Who is accountable for moving this forward?'], ['key_assumption', 'What must be tested or clarified before relying on this?']]) await form.getByLabel(label, { exact: false }).fill(common[key])
  await panel.getByRole('button', { name: 'Add offering', exact: true }).click()
  const schema = schemaFor(await catalogue(), 'offering_portfolio', 'offering_register'), answers = answered(schema, 'Synthetic assisted rota offering')
  for (const section of schema.sections) {
    const details = panel.locator('.cp-discovery-section').filter({ has: page.getByText(section.label, { exact: true }) })
    if (await details.getAttribute('open') === null) await details.locator('summary').click()
    for (const field of section.fields) {
      const control = details.locator(`[id$="-${field.key}"]`)
      await expect(control).toBeAttached()
      for (const group of await control.locator('xpath=ancestor::details').all()) {
        if (await group.getAttribute('open') === null) await group.locator('summary').first().click()
      }
      if (field.kind === 'select') await control.selectOption(answers[field.key])
      else await control.fill(answers[field.key])
    }
  }
  const links = panel.getByTestId('value-links')
  await links.getByTestId('value-refresh').click()
  await links.getByTestId('offering-value-select').selectOption(promise.id)
  const preview = links.getByTestId(`value-preview-${promise.id}`)
  if (await preview.getAttribute('open') === null) await preview.locator('summary').click()
  await expect(preview).toContainText(promise.value_promise)
  await links.getByTestId(`value-acknowledge-${promise.id}`).click()
  await panel.getByRole('button', { name: 'Load source records' }).click()
  await panel.getByRole('checkbox', { name: /Synthetic value observations/ }).check()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  let stored = componentFor(await catalogue(), 'offering_portfolio')
  for (const field of schema.sections.flatMap(section => section.fields)) expect(stored.draft_inputs.offering_register.items[0][field.key]).toBe(answers[field.key])
  expect(stored.draft_inputs.offering_register.items[0].value_links).toHaveLength(1)
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(stored.last_result.discovery_review.items[0].value_status).toBe('current')
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|Product portfolio|Value Proposition Canvas/)
  await panel.getByRole('button', { name: 'Add offering', exact: true }).click()
  await panel.locator('[id$="-title"]').fill('Unfinished second offering')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  stored = componentFor(await catalogue(), 'offering_portfolio')
  expect(stored.draft_inputs.offering_register.items[1].lifecycle_stage).toBe('unknown')
  const secondOfferingId = stored.draft_inputs.offering_register.items[1].id
  await expect(panel.locator('.cp-discovery-section').first()).toBeAttached()
  for (const section of await panel.locator('.cp-discovery-section').all()) {
    if (await section.getAttribute('open') === null) await section.locator('summary').click()
  }
  await panel.locator('[id$="-lifecycle_stage"]').selectOption('retired')
  await panel.locator('[id$="-retirement_on"]').fill('2026-09-01')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  stored = componentFor(await catalogue(), 'offering_portfolio')
  expect(stored.draft_inputs.offering_register.items).toHaveLength(2)
  expect(stored.draft_inputs.offering_register.items.find(item => item.id === secondOfferingId).lifecycle_stage).toBe('retired')
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(stored.last_result.discovery_review.items.find(item => item.id === secondOfferingId).status).toBe('needs_input')
  await page.reload(); await chooseBuilderComponent(page, 'offering_portfolio')
  await expect(panel.getByLabel('Case to work on').locator('option')).toHaveCount(2)
  await expect(panel.locator('[id$="-deliverables"]')).toHaveValue(answers.deliverables)
  let currentPromise = componentFor(await catalogue(), 'value_proposition')
  await json(await request.post(`${API}/v1/venture-builder/components/value_proposition/compose`, { headers, data: { base_version: currentPromise.state.version, inputs: { ...currentPromise.draft_inputs, current_state: 'Changed promise working context' } } }))
  await panel.locator('[id$="-title"]').fill('Unsaved offering edit survives conflict')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Unsaved offering edit survives conflict')
  await links.getByTestId('value-refresh').click()
  await links.getByTestId('offering-value-select').selectOption(promise.id)
  if (await preview.getAttribute('open') === null) await preview.locator('summary').click()
  await links.getByTestId(`value-acknowledge-${promise.id}`).click()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  stored = componentFor(await catalogue(), 'offering_portfolio')
  const savedVersion = stored.state.version
  const problem = componentFor(await catalogue(), 'problem_opportunity')
  const changed = structuredClone(problem.draft_inputs)
  changed.current_state = 'Changed upstream problem context, not acknowledged by customer'
  await json(await request.post(`${API}/v1/venture-builder/components/problem_opportunity/compose`, { headers, data: { base_version: problem.state.version, inputs: changed } }))
  stored = componentFor(await catalogue(), 'offering_portfolio')
  expect(stored.state.version).toBe(savedVersion)
  expect(stored.last_result.discovery_review.items[0].value_status).toBe('needs_review')
  await links.getByTestId('value-refresh').click()
  // Malformed successful fetch must not replace loaded promises or the unsaved draft.
  await panel.locator('[id$="-title"]').fill('Offering draft survives malformed promise options')
  await page.route('**/api/v1/venture-builder/components', async route => {
    const response = await route.fetch(), data = await response.json()
    schemaFor(data, 'offering_portfolio', 'offering_register').value_options = [{ id: promise.id, title: 'Untrusted incomplete snapshot' }]
    await route.fulfill({ response, json: data })
  })
  await links.getByTestId('value-refresh').click()
  await expect(links.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Offering draft survives malformed promise options')
  await expect(links).toContainText(promise.title)
  await page.unroute('**/api/v1/venture-builder/components')
  await links.getByTestId('value-refresh').click()
  await expect(links.getByRole('alert')).toHaveCount(0)
  await panel.locator('legend').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`offering-${width}.png`) })
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await expect(panel).toContainText('Aanbod en portfolio')
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Offering draft survives malformed promise options')
  await panel.locator('legend').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`offering-nl-${width}.png`) })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/offering_portfolio/compose'))).toHaveLength(1)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(source.id).toBeGreaterThan(0)
})
