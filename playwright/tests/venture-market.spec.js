import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.MARKET_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires MARKET_API_BASE for an isolated local backend')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const common = { current_state: 'Synthetic rota service market research', desired_state: 'Separate estimates and observed behaviour', accountable_owner: 'Synthetic founder', key_assumption: 'Estimated population is not confirmed demand' }
const estimate = { unit: 'organisations', currency: '', geography: 'Synthetic region', period: '2027', population: 'Synthetic volunteer-led groups; same population definition for each subset', source: 'Synthetic test source only', method: 'Declared comparable subset estimates', assumptions: 'Delivery and uptake assumptions remain unverified', tam: '1000', sam: '400', som: '40' }
const legacy = { market_size_note: 'Historical unverified note: 1 million, never import as a figure', legacy_market_notes: { text: 'Keep raw context', tags: ['old', 'unverified'] }, legacy_null: null, legacy_flag: false, legacy_list: ['original', { kind: 'unverified' }] }
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
const componentFor = (catalogue, id) => catalogue.components.find(row => row.id === id)
const schemaFor = (catalogue, id, key) => componentFor(catalogue, id).inputs.find(row => row.key === key)
async function reveal(control) { await expect(control).toBeAttached(); for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator('summary').first().click() }
function answered(schema, title) {
  return { id: randomUUID(), ...Object.fromEntries(schema.sections.flatMap(section => section.fields).filter(field => !['exchange_flows', 'market_estimate'].includes(field.kind)).map(field => [field.key,
    field.key === 'title' ? title : field.kind === 'date' ? ['review_on', 'opportunity_closes_on'].includes(field.key) ? '2099-12-31' : '2026-09-01' : field.kind === 'select' ? ({ finding: 'supports', funding_model: 'commercial' }[field.key] ?? 'unknown') : `Synthetic ${field.key}: declared research context, not proven demand.`])) }
}
async function seed(request) {
  const username = `market_${randomUUID().slice(0, 12)}`, password = `Synthetic-${randomUUID()}!`
  const account = await json(await request.post(`${API}/auth/register`, { data: { username, email: `${username}@example.test`, password } }), 201)
  const headers = { Authorization: `Bearer ${account.session_token}` }
  await json(await request.post(`${API}/v1/onboarding/intake`, { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Mistaking a market estimate for measured demand', q_regulatory: 'no' } } }), 201)
  await json(await request.post(`${API}/v1/evidence`, { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic market observations', collected_at: '2026-09-01' } }), 201)
  const source = (await json(await request.get(`${API}/v1/venture-builder/foundations`, { headers }))).evidence_options[0]
  const catalogue = () => request.get(`${API}/v1/venture-builder/components`, { headers }).then(json)
  let customer
  for (const [id, key, title] of [['problem_opportunity', 'problem_register', 'Synthetic unfilled shifts'], ['customer_system', 'customer_register', 'Synthetic volunteer coordinators']]) {
    const data = await catalogue(), schema = schemaFor(data, id, key)
    const item = { ...answered(schema, title), evidence_links: [{ id: source.id, basis: source.basis }] }
    if (id === 'customer_system') { const option = schema.problem_options[0]; item.problem_links = [{ id: option.id, basis: option.basis }]; customer = item }
    await json(await request.post(`${API}/v1/venture-builder/components/${id}/compose`, { headers, data: { base_version: componentFor(data, id).state.version, inputs: { ...common, [key]: { items: [item] } } } }))
  }
  const beforeMarket = componentFor(await catalogue(), 'market_demand')
  await json(await request.put(`${API}/v1/venture-builder/components/market_demand`, { headers, data: { base_version: beforeMarket.state.version, inputs: { ...common, ...legacy } } }))
  return { username, password, headers, catalogue, customer }
}

for (const width of [390, 1440]) test(`market estimates, source review and partial drafts at ${width}px`, async ({ page, request }, info) => {
  const { username, password, headers, catalogue, customer } = await seed(request)
  await page.setViewportSize({ width, height: 1000 })
  const errors = [], external = [], conflicts = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => { if (message.type() === 'error' && !message.text().includes('409')) errors.push(message.text()) })
  page.on('response', response => { if (response.status() === 409) conflicts.push(response.url()) })
  await page.route('**/*', route => { const url = new URL(route.request().url()); if ((url.protocol.startsWith('http') && url.hostname !== '127.0.0.1') || /checkout|\/execute|\/api\/ai\//.test(url.pathname)) { external.push(url.origin + url.pathname); return route.abort() } return route.continue() })
  await page.addInitScript(() => localStorage.setItem('cp_locale', 'en'))
  await page.goto('/login')
  await page.getByLabel('Username or Email', { exact: true }).fill(username)
  await page.getByLabel('Password', { exact: true }).fill(password)
  const initialPhases = page.waitForResponse(response => new URL(response.url()).pathname === '/api/assessment/phases' && response.status() === 200)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/dashboard$/)
  const phases = await (await initialPhases).json(); expect(Array.isArray((phases.data ?? phases).phases)).toBe(true)
  await page.goto('/venture-builder'); await expect(page).toHaveTitle(/Changepreneurship/)
  await chooseBuilderComponent(page, 'market_demand')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('market-register')
  await expect(panel).toBeVisible()
  await page.screenshot({ path: info.outputPath(`market-entry-${width}.png`) })
  for (const [key, label] of [['current_state', 'What is true about this area today?'], ['desired_state', 'What would good look like in the next stage?'], ['accountable_owner', 'Who is accountable for moving this forward?'], ['key_assumption', 'What must be tested or clarified before relying on this?']]) await form.getByLabel(label, { exact: false }).fill(common[key])
  await panel.getByRole('button', { name: 'Add market', exact: true }).click()
  const schema = schemaFor(await catalogue(), 'market_demand', 'market_register'), answers = answered(schema, 'Synthetic regional rota opportunity')
  for (const section of schema.sections) {
    const details = panel.locator('.cp-discovery-section').filter({ has: page.getByText(section.label, { exact: true }) })
    if (await details.getAttribute('open') === null) await details.locator(':scope > summary').click()
    for (const field of section.fields) {
      if (field.kind === 'market_estimate') continue
      const control = details.locator(`[id$="-${field.key}"]`); await reveal(control)
      if (field.kind === 'select') await control.selectOption(answers[field.key]); else await control.fill(answers[field.key])
    }
  }
  const editor = panel.getByTestId('market-estimate')
  await reveal(editor)
  await expect(editor.getByTestId('market-estimate-currency')).toHaveCount(0)
  await editor.getByTestId('market-estimate-unit').selectOption('currency')
  await editor.getByTestId('market-estimate-currency').fill('EUR')
  await editor.getByTestId('market-estimate-unit').selectOption('organisations')
  await expect(editor.getByTestId('market-estimate-currency')).toHaveValue('EUR')
  await editor.getByTestId('market-estimate-currency').fill('')
  await expect(editor.getByTestId('market-estimate-currency')).toHaveCount(0)
  for (const [key, value] of Object.entries(estimate)) { if (key === 'currency' && !value) continue; const control = editor.getByTestId(`market-estimate-${key}`); if (key === 'unit') await control.selectOption(value); else await control.fill(value) }
  const links = panel.getByTestId('customer-links')
  const acknowledge = async () => {
    await links.getByTestId('customer-refresh').click(); await links.getByTestId('market-customer-select').selectOption(customer.id)
    const preview = links.getByTestId(`customer-preview-${customer.id}`)
    if (await preview.getAttribute('open') === null) await preview.locator('summary').click()
    await expect(preview).toContainText(customer.customer_segments)
    await links.getByTestId(`customer-acknowledge-${customer.id}`).click()
  }
  await acknowledge()
  await panel.getByRole('button', { name: 'Load source records' }).click()
  await panel.getByRole('checkbox', { name: /Synthetic market observations/ }).check()
  const save = async () => { await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved') }
  await save()
  let stored = componentFor(await catalogue(), 'market_demand')
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  for (const field of schema.sections.flatMap(section => section.fields).filter(field => field.kind !== 'market_estimate')) expect(stored.draft_inputs.market_register.items[0][field.key]).toBe(answers[field.key])
  expect(stored.draft_inputs.market_register.items[0].market_estimate).toEqual(estimate)
  let review = stored.last_result.discovery_review.items[0]
  expect(review.customer_status).toBe('current')
  expect(review.market_estimate.ratios).toEqual({ sam_of_tam_percent: '40.00', som_of_sam_percent: '10.00', som_of_tam_percent: '4.00' })
  expect(review.market_estimate.is_estimate).toBe(true)
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|Total Addressable Market/)
  const result = page.getByTestId('market-estimate-review').first()
  await reveal(result); await expect(result).toContainText('40.00%'); await result.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`market-ratios-${width}.png`) })
  await editor.getByTestId('market-estimate-som').fill('500'); await save()
  review = componentFor(await catalogue(), 'market_demand').last_result.discovery_review.items[0]
  expect(Object.values(review.market_estimate.ratios)).toEqual([null, null, null])
  expect(review.market_estimate.issues).toContain('market_estimate_hierarchy_invalid')
  await editor.getByTestId('market-estimate-sam').fill('0'); await editor.getByTestId('market-estimate-som').fill('0'); await save()
  review = componentFor(await catalogue(), 'market_demand').last_result.discovery_review.items[0]
  expect(review.market_estimate.ratios.som_of_sam_percent).toBeNull()
  expect(review.market_estimate.ratios.sam_of_tam_percent).toBe('0.00')
  await editor.getByTestId('market-estimate-sam').fill('400'); await editor.getByTestId('market-estimate-som').fill('40'); await save()
  await panel.getByRole('button', { name: 'Add market', exact: true }).click()
  await panel.locator('[id$="-title"]').fill('Unfinished second market'); await reveal(editor)
  await editor.getByTestId('market-estimate-population').fill('Only the population description is known'); await save()
  stored = componentFor(await catalogue(), 'market_demand')
  expect(stored.draft_inputs.market_register.items[1].market_estimate.population).toBe('Only the population description is known')
  expect(stored.last_result.discovery_review.items[1].status).toBe('needs_input')
  await page.reload(); await chooseBuilderComponent(page, 'market_demand')
  await expect(panel.getByLabel('Case to work on').locator('option')).toHaveCount(2)
  await expect(panel.locator('[id$="-market_definition"]')).toHaveValue(answers.market_definition)
  await reveal(editor); await expect(editor.getByTestId('market-estimate-tam')).toHaveValue('1000')
  const customerState = componentFor(await catalogue(), 'customer_system')
  await json(await request.post(`${API}/v1/venture-builder/components/customer_system/compose`, { headers, data: { base_version: customerState.state.version, inputs: { ...customerState.draft_inputs, current_state: 'Changed customer context' } } }))
  await panel.locator('[id$="-title"]').fill('Market draft survives changed customer context')
  await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Market draft survives changed customer context')
  await acknowledge(); await save()
  stored = componentFor(await catalogue(), 'market_demand'); const savedVersion = stored.state.version
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  const problem = componentFor(await catalogue(), 'problem_opportunity')
  await json(await request.post(`${API}/v1/venture-builder/components/problem_opportunity/compose`, { headers, data: { base_version: problem.state.version, inputs: { ...problem.draft_inputs, current_state: 'Changed underlying problem context' } } }))
  stored = componentFor(await catalogue(), 'market_demand')
  expect(stored.state.version).toBe(savedVersion); expect(stored.last_result.discovery_review.items[0].customer_status).toBe('needs_review')
  await panel.locator('[id$="-title"]').fill('Unsaved market survives malformed customer response')
  await page.route('**/api/v1/venture-builder/components', async route => { const response = await route.fetch(), data = await response.json(); schemaFor(data, 'market_demand', 'market_register').customer_options = [{ id: customer.id, title: 'Incomplete snapshot' }]; await route.fulfill({ response, json: data }) })
  await links.getByTestId('customer-refresh').click(); await expect(links.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Unsaved market survives malformed customer response')
  await expect(links).toContainText(customer.title)
  await page.unroute('**/api/v1/venture-builder/components'); await links.getByTestId('customer-refresh').click(); await expect(links.getByRole('alert')).toHaveCount(0)
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await reveal(editor); await editor.scrollIntoViewIfNeeded()
  await expect(editor).toContainText('Vergelijkbare schattingen van marktomvang')
  await expect(editor.getByTestId('market-estimate-tam')).toHaveValue('1000')
  await page.screenshot({ path: info.outputPath(`market-estimates-nl-${width}.png`) })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/market_demand/compose'))).toHaveLength(1)
})
