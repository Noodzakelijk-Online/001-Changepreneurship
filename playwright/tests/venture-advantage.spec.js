import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.ADVANTAGE_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires an isolated loopback ADVANTAGE_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const common = { current_state: 'Synthetic capability comparison', desired_state: 'Examine a claim without assuming superiority', accountable_owner: 'Synthetic founder', key_assumption: 'A declared difference may not benefit anyone' }
const legacy = { old_claim: { text: 'Unverified historical context', tags: ['retain'] }, old_list: ['notes', { unknown: true }], old_null: null, old_false: false }
const TOPICS = ['differentiating_capabilities', 'proprietary_assets', 'intellectual_property', 'data_advantage', 'cost_advantage', 'scale_advantage', 'brand_advantage', 'trust_advantage', 'distribution_advantage', 'location_advantage', 'learning_curves', 'switching_costs', 'network_effects', 'community', 'ecosystem_position', 'regulatory_advantage', 'capital_advantage', 'talent_advantage', 'speed_advantage', 'replication_difficulty', 'advantage_durability', 'threats_to_the_advantage', 'moat_strengthening_actions']
const componentFor = (data, id) => data.components.find(row => row.id === id)
const schemaFor = (data, id, key) => componentFor(data, id).inputs.find(row => row.key === key)
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { await expect(control).toBeAttached(); for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator(':scope > summary').click() }
function answered(schema, title) {
  return { id: randomUUID(), ...Object.fromEntries(schema.sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind)).map(field => [field.key,
    field.key === 'title' ? title : field.kind === 'date' ? ['review_on', 'opportunity_closes_on'].includes(field.key) ? '2099-12-31' : '2026-09-01' : field.kind === 'select' ? ({ finding: 'supports', funding_model: 'commercial' }[field.key] ?? 'unknown') : `Synthetic ${field.key}; investigation required, not independently established.`])) }
}
async function seed(request) {
  const username = 'advantage_' + randomUUID().slice(0, 10), password = 'Synthetic-' + randomUUID() + '!'
  const account = await json(await request.post(API + '/auth/register', { data: { username, password, email: username + '@example.test' } }), 201)
  const headers = { Authorization: 'Bearer ' + account.session_token }
  await json(await request.post(API + '/v1/onboarding/intake', { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Mistaking a claim for proof', q_regulatory: 'no' } } }), 201)
  await json(await request.post(API + '/v1/evidence', { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic capability observations', collected_at: '2026-09-01' } }), 201)
  const sources = (await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))).evidence_options
  const source = sources.find(row => row.description === 'Synthetic capability observations')
  const catalogue = () => request.get(API + '/v1/venture-builder/components', { headers }).then(json)
  for (const [id, key, title] of [['problem_opportunity', 'problem_register', 'Synthetic scheduling problem'], ['customer_system', 'customer_register', 'Synthetic coordinators'], ['market_demand', 'market_register', 'Synthetic local scheduling market']]) {
    const data = await catalogue(), schema = schemaFor(data, id, key)
    const item = { ...answered(schema, title), evidence_links: [{ id: source.id, basis: source.basis }] }
    if (id === 'customer_system') { const option = schema.problem_options[0]; item.problem_links = [{ id: option.id, basis: option.basis }] }
    if (id === 'market_demand') { const option = schema.customer_options[0]; item.customer_links = [{ id: option.id, basis: option.basis }] }
    await json(await request.post(API + '/v1/venture-builder/components/' + id + '/compose', { headers, data: { base_version: componentFor(data, id).state.version, inputs: { ...common, [key]: { items: [item] } } } }))
  }
  const before = componentFor(await catalogue(), 'competitive_advantage')
  await json(await request.put(API + '/v1/venture-builder/components/competitive_advantage', { headers, data: { base_version: before.state.version, inputs: { ...common, ...legacy } } }))
  const graph = await json(await request.get(API + '/v1/venture-builder/components/competitive_advantage/connections', { headers }))
  const relation = { id: randomUUID(), type: 'depends_on', target_component_id: 'market_demand', rationale: 'Synthetic claim depends on the reported market context', review_on: '2099-12-31', reviewed_basis: graph.targets.find(row => row.component_id === 'market_demand').basis }
  await json(await request.put(API + '/v1/venture-builder/components/competitive_advantage/connections', { headers, data: { base_version: graph.base_version, relations: [relation] } }))
  return { username, password, headers, catalogue, relation, source }
}

for (const width of [390, 1440]) test('advantage claims preserve all topics, sources and reviewed connections at ' + width + 'px', async ({ page, request }, info) => {
  const { username, password, headers, catalogue, relation, source } = await seed(request)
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
  await chooseBuilderComponent(page, 'competitive_advantage')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('advantage-register')
  await expect(panel).toBeVisible(); await page.screenshot({ path: info.outputPath('advantage-entry-' + width + '.png') })
  await panel.getByRole('button', { name: 'Add advantage claim', exact: true }).click()
  const schema = schemaFor(await catalogue(), 'competitive_advantage', 'advantage_register'), answers = answered(schema, 'Synthetic scheduling capability')
  const fields = schema.sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind))
  expect(TOPICS.every(key => fields.some(field => field.key === key))).toBe(true)
  for (const field of fields) {
    const control = panel.locator('[id$="-' + field.key + '"]'); await reveal(control)
    if (field.kind === 'select') await control.selectOption(answers[field.key]); else await control.fill(answers[field.key])
  }
  const dependencies = panel.getByTestId('advantage-dependencies'); await reveal(dependencies)
  const dependency = dependencies.getByTestId('advantage-dependency-' + relation.id)
  await reveal(dependency.locator('input[type="checkbox"]')); await dependency.getByRole('checkbox').check()
  const sources = panel.getByRole('region', { name: 'Sources for this advantage claim', exact: true })
  await reveal(sources)
  await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await sources.getByRole('checkbox', { name: /Synthetic capability observations/ }).check()
  const save = async () => { await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved') }
  await save()
  let stored = componentFor(await catalogue(), 'competitive_advantage'), claim = stored.draft_inputs.advantage_register.items[0]
  const firstId = claim.id
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  for (const field of fields) expect(claim[field.key]).toBe(answers[field.key])
  expect(claim.dependency_relation_ids).toEqual([relation.id])
  expect(stored.last_result.discovery_review.items[0].dependency_review.items[0].id).toBe(relation.id)
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|resource_based_view|vrio_framework|moat_score/)
  await panel.getByRole('button', { name: 'Add advantage claim', exact: true }).click()
  const title = panel.locator('[id$="-title"]'); await reveal(title); await title.fill('Unfinished advantage stays a draft'); await save()
  stored = componentFor(await catalogue(), 'competitive_advantage')
  const partialId = stored.draft_inputs.advantage_register.items[1].id
  await page.reload(); await chooseBuilderComponent(page, 'competitive_advantage')
  const selection = panel.locator('#discovery-selection-advantage')
  await selection.selectOption(partialId); await expect(title).toHaveValue('Unfinished advantage stays a draft')
  await selection.selectOption(firstId)
  await reveal(sources)
  await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await page.route('**/api/v1/venture-builder/foundations', async route => { const response = await route.fetch(), data = await response.json(); data.evidence_options.find(row => row.id === source.id).basis = '0'.repeat(64); await route.fulfill({ response, json: data }) })
  await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click()
  await title.fill('Advantage draft survives source conflict')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible(); await expect(title).toHaveValue('Advantage draft survives source conflict')
  await page.unroute('**/api/v1/venture-builder/foundations')
  await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click(); await save()
  await reveal(dependencies); await reveal(dependency.locator('input[type="checkbox"]'))
  await page.route('**/api/v1/venture-builder/components', async route => { const response = await route.fetch(), data = await response.json(); schemaFor(data, 'competitive_advantage', 'advantage_register').dependency_options = {}; await route.fulfill({ response, json: data }) })
  await dependencies.getByTestId('advantage-dependencies-refresh').click()
  await expect(dependencies.getByRole('alert')).toBeVisible()
  await expect(dependency.getByRole('checkbox')).toBeChecked(); await expect(dependency.getByRole('checkbox')).toBeDisabled()
  await page.unroute('**/api/v1/venture-builder/components')
  await dependencies.getByTestId('advantage-dependencies-refresh').click(); await expect(dependencies.getByRole('alert')).toHaveCount(0)
  await title.fill('Unsaved claim survives connection review')
  const upstream = componentFor(await catalogue(), 'market_demand')
  await json(await request.post(API + '/v1/venture-builder/components/market_demand/compose', { headers, data: { base_version: upstream.state.version, inputs: { ...upstream.draft_inputs, current_state: 'Changed declared comparison context' } } }))
  stored = componentFor(await catalogue(), 'competitive_advantage')
  expect(stored.last_result.discovery_review.items[0].dependency_review.items[0].status).toBe('needs_review')
  const connections = page.getByTestId('component-connections')
  await connections.getByTestId('connections-open').click(); await expect(connections.getByTestId('connection-review')).toContainText('connected component changed')
  await connections.getByTestId('connection-acknowledge').click(); await connections.getByTestId('connections-save').click()
  await expect(connections.locator('.cp-connections-notice')).toContainText('Connections saved'); await connections.getByTestId('connections-close').click()
  await expect(title).toHaveValue('Unsaved claim survives connection review')
  await reveal(dependencies); await dependencies.getByTestId('advantage-dependencies-refresh').click(); await save()
  const savedVersion = componentFor(await catalogue(), 'competitive_advantage').state.version
  const problem = componentFor(await catalogue(), 'problem_opportunity')
  await json(await request.post(API + '/v1/venture-builder/components/problem_opportunity/compose', { headers, data: { base_version: problem.state.version, inputs: { ...problem.draft_inputs, current_state: 'Changed underlying problem context' } } }))
  stored = componentFor(await catalogue(), 'competitive_advantage')
  expect(stored.state.version).toBe(savedVersion); expect(stored.draft_inputs.advantage_register.items[0].title).toBe('Unsaved claim survives connection review')
  await page.reload(); await chooseBuilderComponent(page, 'competitive_advantage')
  await expect(page.getByTestId('advantage-dependency-review').first()).toContainText('Market, category and demand — Review needed')
  await selection.selectOption(firstId)
  const finding = panel.locator('[id$="-finding"]'); await reveal(finding); await finding.selectOption('mixed'); await save()
  stored = componentFor(await catalogue(), 'competitive_advantage')
  expect(stored.draft_inputs.advantage_register.items[0].finding).toBe('mixed')
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  const review = page.getByTestId('advantage-review').first(); await reveal(review)
  const claimReview = review.getByTestId('advantage-review-' + firstId)
  if (await claimReview.getAttribute('open') === null) await claimReview.locator(':scope > summary').click()
  await claimReview.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('advantage-review-' + width + '.png') })
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await title.scrollIntoViewIfNeeded(); await expect(panel).toContainText('Voordeelclaim toevoegen')
  await expect(title).toHaveValue('Unsaved claim survives connection review')
  await page.screenshot({ path: info.outputPath('advantage-claim-nl-' + width + '.png') })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/competitive_advantage/compose'))).toHaveLength(1)
})
