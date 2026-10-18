import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.BUSINESS_MODEL_API_BASE
// Synthetic accounts only; explicitly select the isolated local backend.
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires BUSINESS_MODEL_API_BASE for an isolated local backend')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const common = { current_state: 'Synthetic community rota arrangement', desired_state: 'Understand delivery and funding assumptions', accountable_owner: 'Synthetic founder', key_assumption: 'A description is not proof that the arrangement works' }
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
const componentFor = (catalogue, id) => catalogue.components.find(row => row.id === id)
const schemaFor = (catalogue, id, key) => componentFor(catalogue, id).inputs.find(row => row.key === key)
async function reveal(control) {
  await expect(control).toBeAttached()
  for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator('summary').first().click()
}
function answered(schema, title) {
  return { id: randomUUID(), ...Object.fromEntries(schema.sections.flatMap(section => section.fields).filter(field => field.kind !== 'exchange_flows').map(field => [field.key,
    field.key === 'title' ? title : field.kind === 'date' ? (field.key === 'retirement_on' ? '' : ['review_on', 'opportunity_closes_on'].includes(field.key) ? '2099-12-31' : '2026-09-01') : field.kind === 'select' ? ({ finding: 'supports', test_stage: 'observed', lifecycle_stage: 'active', funding_model: 'mixed' }[field.key] ?? 'unknown') : `Synthetic ${field.key}: proposed context, not independently validated.`])) }
}
async function seed(request) {
  const username = `model_${randomUUID().slice(0, 12)}`, password = `Synthetic-${randomUUID()}!`
  const account = await json(await request.post(`${API}/auth/register`, { data: { username, email: `${username}@example.test`, password } }), 201)
  const headers = { Authorization: `Bearer ${account.session_token}` }
  await json(await request.post(`${API}/v1/onboarding/intake`, { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Unsupported funding assumptions', q_regulatory: 'no' } } }), 201)
  await json(await request.post(`${API}/v1/evidence`, { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic model observations', collected_at: '2026-09-01' } }), 201)
  const source = (await json(await request.get(`${API}/v1/venture-builder/foundations`, { headers }))).evidence_options[0]
  const catalogue = () => request.get(`${API}/v1/venture-builder/components`, { headers }).then(json)
  const chain = [
    ['problem_opportunity', 'problem_register', null, 'Synthetic unfilled shifts'],
    ['customer_system', 'customer_register', 'problem', 'Synthetic volunteer coordinators'],
    ['value_proposition', 'value_register', 'customer', 'Synthetic dependable rota promise'],
    ['offering_portfolio', 'offering_register', 'value', 'Synthetic assisted rota offering'],
  ]
  let offering
  for (const [component, key, linkedKind, title] of chain) {
    const data = await catalogue(), schema = schemaFor(data, component, key)
    const item = { ...answered(schema, title), evidence_links: [{ id: source.id, basis: source.basis }] }
    // Existing customer rules intentionally flag mixed funding for review.
    // Use a single reported sales route for the initially current source chain.
    if (component === 'customer_system') item.funding_model = 'commercial'
    if (linkedKind) { const option = schema[`${linkedKind}_options`][0]; item[`${linkedKind}_links`] = [{ id: option.id, basis: option.basis }] }
    await json(await request.post(`${API}/v1/venture-builder/components/${component}/compose`, { headers, data: { base_version: componentFor(data, component).state.version, inputs: { ...common, [key]: { items: [item] } } } }))
    if (component === 'offering_portfolio') offering = item
  }
  return { username, password, headers, catalogue, offering }
}

for (const width of [390, 1440]) test(`business model saves its full arrangement, reviews dependencies and preserves drafts at ${width}px`, async ({ page, request }, info) => {
  const { username, password, headers, catalogue, offering } = await seed(request)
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
  const initialPhases = page.waitForResponse(response => new URL(response.url()).pathname === '/api/assessment/phases' && response.status() === 200)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/dashboard$/)
  const phases = await (await initialPhases).json()
  expect(Array.isArray((phases.data ?? phases).phases)).toBe(true)
  await page.goto('/venture-builder')
  await expect(page).toHaveTitle(/Changepreneurship/)
  await chooseBuilderComponent(page, 'business_model')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('business_model-register')
  await expect(panel).toContainText('Business model and value architecture')
  await page.screenshot({ path: info.outputPath(`business-model-entry-${width}.png`) })
  for (const [key, label] of [['current_state', 'What is true about this area today?'], ['desired_state', 'What would good look like in the next stage?'], ['accountable_owner', 'Who is accountable for moving this forward?'], ['key_assumption', 'What must be tested or clarified before relying on this?']]) await form.getByLabel(label, { exact: false }).fill(common[key])
  await panel.getByRole('button', { name: 'Add business model', exact: true }).click()
  const schema = schemaFor(await catalogue(), 'business_model', 'business_model_register'), answers = answered(schema, 'Synthetic assisted rota business model')
  for (const section of schema.sections) {
    const details = panel.locator('.cp-discovery-section').filter({ has: page.getByText(section.label, { exact: true }) })
    if (await details.getAttribute('open') === null) await details.locator(':scope > summary').click()
    for (const field of section.fields) {
      if (field.kind === 'exchange_flows') continue
      const control = details.locator(`[id$="-${field.key}"]`)
      await reveal(control)
      if (field.kind === 'select') await control.selectOption(answers[field.key])
      else await control.fill(answers[field.key])
    }
  }
  const flowPanel = panel.getByTestId('exchange-flows')
  const flows = ['resource', 'information', 'money'].map(kind => ({ kind, from_party: `${kind} sender`, to_party: `${kind} recipient`, description: `Synthetic ${kind} exchange`, condition: 'Only after a separate real agreement', risk_owner: 'Synthetic accountable coordinator' }))
  for (const flow of flows) {
    await flowPanel.getByTestId('exchange-flow-add').click()
    for (const [key, value] of Object.entries(flow)) {
      const control = flowPanel.getByTestId(`exchange-flow-${key}`)
      if (key === 'kind') await control.selectOption(value)
      else await control.fill(value)
    }
    await expect(flowPanel.getByTestId('exchange-flow-preview')).toContainText(flow.from_party)
    await expect(flowPanel.getByTestId('exchange-flow-preview')).toContainText(flow.to_party)
  }
  const links = panel.getByTestId('offering-links')
  await links.getByTestId('offering-refresh').click()
  await links.getByTestId('business-model-offering-select').selectOption(offering.id)
  const preview = links.getByTestId(`offering-preview-${offering.id}`)
  if (await preview.getAttribute('open') === null) await preview.locator('summary').click()
  await expect(preview).toContainText(offering.deliverables)
  await links.getByTestId(`offering-acknowledge-${offering.id}`).click()
  await panel.getByRole('button', { name: 'Load source records' }).click()
  await panel.getByRole('checkbox', { name: /Synthetic model observations/ }).check()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  let stored = componentFor(await catalogue(), 'business_model')
  for (const field of schema.sections.flatMap(section => section.fields).filter(field => field.kind !== 'exchange_flows')) expect(stored.draft_inputs.business_model_register.items[0][field.key]).toBe(answers[field.key])
  expect(stored.draft_inputs.business_model_register.items[0].exchange_flows).toHaveLength(3)
  for (const [index, flow] of flows.entries()) expect(stored.draft_inputs.business_model_register.items[0].exchange_flows[index]).toMatchObject(flow)
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  const upstreamReviews = (await catalogue()).components.filter(row => ['problem_opportunity', 'customer_system', 'value_proposition', 'offering_portfolio'].includes(row.id)).map(row => ({ id: row.id, review: row.last_result?.discovery_review }))
  expect(stored.last_result.discovery_review.items[0].offering_status, JSON.stringify(upstreamReviews)).toBe('current')
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|Business Model Canvas/)
  await panel.getByRole('button', { name: 'Add business model', exact: true }).click()
  await panel.locator('[id$="-title"]').fill('Unfinished second model')
  await reveal(flowPanel)
  await flowPanel.getByTestId('exchange-flow-add').click()
  await flowPanel.getByTestId('exchange-flow-from_party').fill('Only the sender is known')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  stored = componentFor(await catalogue(), 'business_model')
  expect(stored.draft_inputs.business_model_register.items[1].funding_model).toBe('unknown')
  expect(stored.draft_inputs.business_model_register.items[1].exchange_flows[0]).toMatchObject({ from_party: 'Only the sender is known', kind: 'unknown', to_party: '' })
  expect(stored.last_result.discovery_review.items[1].status).toBe('needs_input')
  await page.reload(); await chooseBuilderComponent(page, 'business_model')
  await expect(panel.getByLabel('Case to work on').locator('option')).toHaveCount(2)
  await expect(panel.locator('[id$="-value_creation_logic"]')).toHaveValue(answers.value_creation_logic)
  await expect(flowPanel.getByTestId('exchange-flow-select').locator('option')).toHaveCount(3)
  const currentOffering = componentFor(await catalogue(), 'offering_portfolio')
  await json(await request.post(`${API}/v1/venture-builder/components/offering_portfolio/compose`, { headers, data: { base_version: currentOffering.state.version, inputs: { ...currentOffering.draft_inputs, current_state: 'Changed offering working context' } } }))
  await panel.locator('[id$="-title"]').fill('Unsaved model survives source conflict')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Unsaved model survives source conflict')
  await links.getByTestId('offering-refresh').click()
  await links.getByTestId('business-model-offering-select').selectOption(offering.id)
  if (await preview.getAttribute('open') === null) await preview.locator('summary').click()
  await links.getByTestId(`offering-acknowledge-${offering.id}`).click()
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('status')).toContainText('Your answers are saved')
  stored = componentFor(await catalogue(), 'business_model')
  const savedVersion = stored.state.version
  const problem = componentFor(await catalogue(), 'problem_opportunity')
  await json(await request.post(`${API}/v1/venture-builder/components/problem_opportunity/compose`, { headers, data: { base_version: problem.state.version, inputs: { ...problem.draft_inputs, current_state: 'Changed problem context upstream of the customer, promise and offering' } } }))
  stored = componentFor(await catalogue(), 'business_model')
  expect(stored.state.version).toBe(savedVersion)
  expect(stored.last_result.discovery_review.items[0].offering_status).toBe('needs_review')
  const toRetire = componentFor(await catalogue(), 'offering_portfolio'), retiredInputs = structuredClone(toRetire.draft_inputs)
  retiredInputs.offering_register.items[0].lifecycle_stage = 'retired'
  retiredInputs.offering_register.items[0].retirement_on = '2026-09-01'
  await json(await request.post(`${API}/v1/venture-builder/components/offering_portfolio/compose`, { headers, data: { base_version: toRetire.state.version, inputs: retiredInputs } }))
  const retiredOption = schemaFor(await catalogue(), 'business_model', 'business_model_register').offering_options.find(option => option.id === offering.id)
  expect(retiredOption.status).toBe('needs_review')
  expect(retiredOption.preview.lifecycle_stage).toBe('retired')
  await links.getByTestId('offering-refresh').click()
  await panel.locator('[id$="-title"]').fill('Model draft survives malformed offering options')
  await page.route('**/api/v1/venture-builder/components', async route => {
    const response = await route.fetch(), data = await response.json()
    schemaFor(data, 'business_model', 'business_model_register').offering_options = [{ id: offering.id, title: 'Incomplete untrusted snapshot' }]
    await route.fulfill({ response, json: data })
  })
  await links.getByTestId('offering-refresh').click()
  await expect(links.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Model draft survives malformed offering options')
  await expect(links).toContainText(offering.title)
  await page.unroute('**/api/v1/venture-builder/components')
  await links.getByTestId('offering-refresh').click()
  await expect(links.getByRole('alert')).toHaveCount(0)
  await panel.locator('legend').first().scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`business-model-${width}.png`) })
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await expect(panel).toContainText('Bedrijfsmodel')
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Model draft survives malformed offering options')
  await reveal(flowPanel)
  await flowPanel.scrollIntoViewIfNeeded()
  await flowPanel.getByTestId('exchange-flow-preview').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`business-model-flows-nl-${width}.png`) })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/business_model/compose'))).toHaveLength(1)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
})
