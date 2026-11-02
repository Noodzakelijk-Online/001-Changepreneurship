import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.ECONOMICS_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires isolated loopback ECONOMICS_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const TOPICS = ['pricing_basis', 'charging_unit', 'usage_unit', 'metering_method', 'cost_aggregation', 'markup', 'margin', 'price_floors_and_ceilings', 'minimum_charge', 'free_allowances', 'discounts', 'commissions', 'rebates', 'refunds', 'prepayment', 'wallet_or_credit_balance', 'payment_methods', 'payment_timing', 'billing_frequency', 'invoicing', 'payment_terms', 'credit_risk', 'tax_and_vat', 'currency', 'partner_economics', 'revenue_recognition', 'unit_economics', 'contribution_margin', 'break_even_point', 'customer_acquisition_payback', 'subsidies_donations_or_grants', 'economic_sustainability']
const common = { current_state: 'Synthetic service economics', desired_state: 'Separate estimates from payment commitments', accountable_owner: 'Synthetic founder', key_assumption: 'Actual demand and costs remain uncertain' }
const scenario = { unit_label: 'session', currency: 'EUR', price_per_unit: '20', variable_cost_per_unit: '8', monthly_fixed_cost: '1000', monthly_sales_units: '100' }
const legacy = { historical_policy: { currency: 'USD', unverified: true }, raw_notes: ['retain', null, false] }
const component = data => data.components.find(row => row.id === 'economic_model')
const schema = data => component(data).inputs.find(row => row.key === 'economic_register')
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { await expect(control).toBeAttached(); for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator(':scope > summary').click() }

async function seed(request) {
  const username = 'econ_policy_' + randomUUID().slice(0, 10)
  const account = await json(await request.post(API + '/auth/register', { data: { username, password: 'Synthetic-' + randomUUID() + '!', email: username + '@example.test' } }), 201)
  const headers = { Authorization: 'Bearer ' + account.session_token }
  await json(await request.post(API + '/v1/onboarding/intake', { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Mistaking forecasts for cash', q_regulatory: 'no' } } }), 201)
  await json(await request.post(API + '/v1/evidence', { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic pricing observations', collected_at: '2026-09-01' } }), 201)
  const sources = (await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))).evidence_options
  const source = sources.find(row => row.description === 'Synthetic pricing observations')
  const catalogue = () => request.get(API + '/v1/venture-builder/components', { headers }).then(json)
  const before = component(await catalogue())
  await json(await request.put(API + '/v1/venture-builder/components/economic_model', { headers, data: { base_version: before.state.version, inputs: { ...common, ...scenario, ...legacy } } }))
  const graph = await json(await request.get(API + '/v1/venture-builder/components/economic_model/connections', { headers }))
  const relation = { id: randomUUID(), type: 'depends_on', target_component_id: 'offering_portfolio', rationale: 'Terms depend on a defined offering; currently unverified', review_on: '2099-12-31', reviewed_basis: graph.targets.find(row => row.component_id === 'offering_portfolio').basis }
  await json(await request.put(API + '/v1/venture-builder/components/economic_model/connections', { headers, data: { base_version: graph.base_version, relations: [relation] } }))
  return { token: account.session_token, headers, catalogue, source, relation }
}

for (const width of [390, 1440]) test('economic arrangements retain exact scenario, partial drafts and sources at ' + width + 'px', async ({ page, request }, info) => {
  const { token, headers, catalogue, source, relation } = await seed(request)
  await page.setViewportSize({ width, height: 1000 })
  const errors = [], prohibited = [], conflicts = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => { if (message.type() === 'error' && !message.text().includes('409')) errors.push(message.text()) })
  page.on('response', response => { if (response.status() === 409) conflicts.push(response.url()) })
  await page.route('**/*', route => { const url = new URL(route.request().url()); if ((url.protocol.startsWith('http') && url.hostname !== '127.0.0.1') || /checkout|refund|\/execute|\/api\/ai\//.test(url.pathname)) { prohibited.push(url.origin + url.pathname); return route.abort() } return route.continue() })
  await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
  await page.goto('/venture-builder'); await expect(page).toHaveTitle(/Changepreneurship/)
  await chooseBuilderComponent(page, 'economic_model')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('economic-register')
  await expect(panel).toBeVisible(); await page.screenshot({ path: info.outputPath('economic-entry-' + width + '.png') })
  await panel.getByRole('button', { name: 'Add economic arrangement', exact: true }).click()
  const fields = schema(await catalogue()).sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind))
  expect(TOPICS.every(key => fields.some(field => field.key === key))).toBe(true)
  const answers = {}
  for (const field of fields) {
    const control = panel.locator('[id$="-' + field.key + '"]'); await reveal(control)
    const value = field.key === 'title' ? 'Synthetic session terms' : field.kind === 'date' ? field.key === 'review_on' ? '2099-12-31' : '2026-09-01' : field.kind === 'select' ? ({ finding: 'supports', pricing_mode: 'mixed', funding_model: 'commercial' }[field.key] ?? 'unknown') : field.key === 'currency' ? 'USD arrangement, deliberately separate from EUR scenario' : `Synthetic ${field.key}; uncertain, not verified or executed.`
    answers[field.key] = value
    if (field.kind === 'select') await control.selectOption(value); else await control.fill(value)
  }
  const dependencies = panel.getByTestId('economic-dependencies'); await reveal(dependencies)
  const dependency = dependencies.getByTestId('economic-dependency-' + relation.id)
  await reveal(dependency.locator('input[type="checkbox"]')); await dependency.getByRole('checkbox').check()
  const sources = panel.getByRole('region', { name: 'Sources for this economic arrangement', exact: true }); await reveal(sources)
  await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await sources.getByRole('checkbox', { name: /Synthetic pricing observations/ }).check()
  const save = async () => { await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved') }
  await save()
  let stored = component(await catalogue()), item = stored.draft_inputs.economic_register.items[0]
  const firstId = item.id
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  for (const [key, value] of Object.entries(answers)) expect(item[key]).toBe(value)
  expect(item.dependency_relation_ids).toEqual([relation.id])
  expect(stored.last_result.calculated_metrics.monthly_operating_result).toBe('200')
  expect(stored.last_result.calculated_metrics.minimum_whole_units_to_cover_costs).toBe('84')
  expect(stored.last_result.scenario_currency).toBe('EUR')
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|usage_based_pricing|cost_plus_pricing/)
  await panel.getByRole('button', { name: 'Add economic arrangement', exact: true }).click()
  const title = panel.locator('[id$="-title"]'); await reveal(title); await title.fill('Unfinished grant arrangement'); await save()
  stored = component(await catalogue()); const secondId = stored.draft_inputs.economic_register.items[1].id
  expect(stored.last_result.calculated_metrics.monthly_operating_result).toBe('200')
  await page.reload(); await chooseBuilderComponent(page, 'economic_model')
  const selection = panel.locator('#discovery-selection-economic'); await selection.selectOption(secondId)
  await expect(title).toHaveValue('Unfinished grant arrangement')
  await selection.selectOption(firstId); await reveal(sources)
  await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await page.route('**/api/v1/venture-builder/foundations', async route => { const response = await route.fetch(), data = await response.json(); data.evidence_options.find(row => row.id === source.id).basis = '0'.repeat(64); await route.fulfill({ response, json: data }) })
  await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click()
  await title.fill('Unsaved terms survive a source conflict'); await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible(); await expect(title).toHaveValue('Unsaved terms survive a source conflict')
  await page.unroute('**/api/v1/venture-builder/foundations')
  await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click(); await save()
  await reveal(dependencies); await reveal(dependency.locator('input[type="checkbox"]'))
  await page.route('**/api/v1/venture-builder/components', async route => { const response = await route.fetch(), data = await response.json(); schema(data).dependency_options = {}; await route.fulfill({ response, json: data }) })
  await dependencies.getByTestId('economic-dependencies-refresh').click()
  await expect(dependencies.getByRole('alert')).toBeVisible(); await expect(dependency.getByRole('checkbox')).toBeChecked(); await expect(dependency.getByRole('checkbox')).toBeDisabled()
  await page.unroute('**/api/v1/venture-builder/components')
  await dependencies.getByTestId('economic-dependencies-refresh').click(); await expect(dependencies.getByRole('alert')).toHaveCount(0)
  const finding = panel.locator('[id$="-finding"]'); await reveal(finding); await finding.selectOption('mixed'); await save()
  stored = component(await catalogue())
  expect(stored.last_result.calculated_metrics.monthly_operating_result).toBe('200')
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  const review = page.getByTestId('economic-review').first(); await reveal(review); await review.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('economic-review-' + width + '.png') })
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await title.scrollIntoViewIfNeeded(); await expect(panel).toContainText('Economische afspraak toevoegen')
  await page.screenshot({ path: info.outputPath('economic-nl-' + width + '.png') })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]); expect(prohibited).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/economic_model/compose'))).toHaveLength(1)
  const foundation = await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))
  expect(foundation.launch_authorized).toBe(false)
})
