import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.COMPETITION_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires an isolated loopback COMPETITION_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const common = { current_state: 'Synthetic rota alternatives', desired_state: 'Investigate differences without claiming superiority', accountable_owner: 'Synthetic founder', key_assumption: 'Reported comparisons are not verified outcomes' }
const legacy = { old_comparison: { claim: 'Unverified historical context', tags: ['retain'] }, old_list: ['notes', { unknown: true }], old_null: null, old_false: false }
const componentFor = (data, id) => data.components.find(row => row.id === id)
const schemaFor = (data, id, key) => componentFor(data, id).inputs.find(row => row.key === key)
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { await expect(control).toBeAttached(); for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator(':scope > summary').click() }
function answered(schema, title) {
  return { id: randomUUID(), ...Object.fromEntries(schema.sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind)).map(field => [field.key,
    field.key === 'title' ? title : field.kind === 'date' ? ['review_on', 'opportunity_closes_on'].includes(field.key) ? '2099-12-31' : '2026-09-01' : field.kind === 'select' ? ({ finding: 'supports', funding_model: 'commercial' }[field.key] ?? 'unknown') : `Synthetic ${field.key}; investigation required, not independently established.`])) }
}
async function seed(request) {
  const username = `competition_${randomUUID().slice(0, 10)}`, password = `Synthetic-${randomUUID()}!`
  const account = await json(await request.post(`${API}/auth/register`, { data: { username, password, email: `${username}@example.test` } }), 201)
  const headers = { Authorization: `Bearer ${account.session_token}` }
  await json(await request.post(`${API}/v1/onboarding/intake`, { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Inventing competitive advantage', q_regulatory: 'no' } } }), 201)
  await json(await request.post(`${API}/v1/evidence`, { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic comparison observations', collected_at: '2026-09-01' } }), 201)
  const source = (await json(await request.get(`${API}/v1/venture-builder/foundations`, { headers }))).evidence_options[0]
  const catalogue = () => request.get(`${API}/v1/venture-builder/components`, { headers }).then(json)
  let market
  for (const [id, key, title] of [['problem_opportunity', 'problem_register', 'Synthetic scheduling problem'], ['customer_system', 'customer_register', 'Synthetic coordinators'], ['market_demand', 'market_register', 'Synthetic local scheduling market']]) {
    const data = await catalogue(), schema = schemaFor(data, id, key)
    const item = { ...answered(schema, title), evidence_links: [{ id: source.id, basis: source.basis }] }
    if (id === 'customer_system') { const option = schema.problem_options[0]; item.problem_links = [{ id: option.id, basis: option.basis }] }
    if (id === 'market_demand') { const option = schema.customer_options[0]; item.customer_links = [{ id: option.id, basis: option.basis }]; market = item }
    await json(await request.post(`${API}/v1/venture-builder/components/${id}/compose`, { headers, data: { base_version: componentFor(data, id).state.version, inputs: { ...common, [key]: { items: [item] } } } }))
  }
  const before = componentFor(await catalogue(), 'competition_ecosystem')
  await json(await request.put(`${API}/v1/venture-builder/components/competition_ecosystem`, { headers, data: { base_version: before.state.version, inputs: { ...common, ...legacy } } }))
  return { username, password, headers, catalogue, market }
}

for (const width of [390, 1440]) test(`competition alternatives, reviewed market and preserved drafts at ${width}px`, async ({ page, request }, info) => {
  const { username, password, headers, catalogue, market } = await seed(request)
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
  await chooseBuilderComponent(page, 'competition_ecosystem')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('competition-register')
  await expect(panel).toBeVisible(); await page.screenshot({ path: info.outputPath(`competition-entry-${width}.png`) })
  await panel.getByRole('button', { name: 'Add comparison context', exact: true }).click()
  const schema = schemaFor(await catalogue(), 'competition_ecosystem', 'competition_register'), answers = answered(schema, 'Synthetic scheduling alternatives')
  for (const section of schema.sections) {
    const details = panel.locator('.cp-discovery-section').filter({ has: page.getByText(section.label, { exact: true }) })
    if (await details.getAttribute('open') === null) await details.locator(':scope > summary').click()
    for (const field of section.fields.filter(field => ['text', 'date', 'select'].includes(field.kind))) {
      const control = details.locator(`[id$="-${field.key}"]`); await reveal(control)
      if (field.kind === 'select') await control.selectOption(answers[field.key]); else await control.fill(answers[field.key])
    }
  }
  const editor = panel.getByTestId('alternative-comparisons'); await reveal(editor)
  const comparisons = []
  for (const kind of ['direct', 'internal', 'do_nothing', 'complementor']) {
    await editor.getByTestId('comparison-add').click()
    const row = editor.locator('[data-testid^="comparison-row-"]').last()
    const data = { name: `Synthetic ${kind} alternative`, kind, criterion: 'Coordinator effort within the declared scope', own_offer: 'Proposed assisted planning; outcome not measured', alternative_offer: `${kind} arrangement; outcome requires investigation`, comparison: kind === 'complementor' ? 'not_comparable' : 'different', source: 'Synthetic dated observation account, not a verified competitor source', observed_on: '2026-09-01', limitations: 'Small synthetic sample, not an empirical conclusion' }
    for (const [field, value] of Object.entries(data)) { const control = row.getByTestId(`comparison-${field}`); if (['kind', 'comparison'].includes(field)) await control.selectOption(value); else await control.fill(value) }
    comparisons.push(data)
  }
  const links = panel.getByTestId('market-links')
  const acknowledge = async () => {
    await links.getByTestId('market-refresh').click(); await links.getByTestId('competition-market-select').selectOption(market.id)
    const preview = links.getByTestId(`market-preview-${market.id}`)
    if (await preview.getAttribute('open') === null) await preview.locator(':scope > summary').click()
    await expect(preview).toContainText(market.market_boundaries)
    await links.getByTestId(`market-acknowledge-${market.id}`).click()
  }
  await acknowledge()
  await panel.getByRole('button', { name: 'Load source records' }).click()
  await panel.getByRole('checkbox', { name: /Synthetic comparison observations/ }).check()
  const save = async () => { await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved') }
  await save()
  let stored = componentFor(await catalogue(), 'competition_ecosystem')
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  for (const field of schema.sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind))) expect(stored.draft_inputs.competition_register.items[0][field.key]).toBe(answers[field.key])
  expect(stored.draft_inputs.competition_register.items[0].alternative_comparisons.map(({ id, ...row }) => { expect(id).toBeTruthy(); return row })).toEqual(comparisons)
  expect(stored.last_result.discovery_review.items[0].market_status).toBe('current')
  expect(stored.last_result.discovery_review.items[0].comparison_review.items).toHaveLength(4)
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|Porter|winner|ranking_score/)
  await editor.scrollIntoViewIfNeeded(); await page.screenshot({ path: info.outputPath(`competition-comparisons-${width}.png`) })
  await editor.getByTestId('comparison-add').click()
  await editor.locator('[data-testid^="comparison-row-"]').last().getByTestId('comparison-name').fill('Unfinished alternative remains a draft')
  await save()
  stored = componentFor(await catalogue(), 'competition_ecosystem')
  expect(stored.last_result.discovery_review.items[0].comparison_review.status).toBe('needs_input')
  const partialId = stored.draft_inputs.competition_register.items[0].alternative_comparisons.at(-1).id
  await page.reload(); await chooseBuilderComponent(page, 'competition_ecosystem'); await reveal(editor)
  await editor.getByTestId('comparison-select').selectOption(partialId)
  await expect(editor.locator('[data-testid^="comparison-row-"]')).toHaveCount(1)
  await expect(editor.locator('[data-testid^="comparison-row-"]').last().getByTestId('comparison-name')).toHaveValue('Unfinished alternative remains a draft')
  const upstream = componentFor(await catalogue(), 'market_demand')
  await json(await request.post(`${API}/v1/venture-builder/components/market_demand/compose`, { headers, data: { base_version: upstream.state.version, inputs: { ...upstream.draft_inputs, current_state: 'Changed declared market context' } } }))
  await panel.locator('[id$="-title"]').fill('Unsaved competition draft survives source conflict')
  await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Unsaved competition draft survives source conflict')
  await acknowledge(); await save()
  const savedVersion = componentFor(await catalogue(), 'competition_ecosystem').state.version
  const problem = componentFor(await catalogue(), 'problem_opportunity')
  await json(await request.post(`${API}/v1/venture-builder/components/problem_opportunity/compose`, { headers, data: { base_version: problem.state.version, inputs: { ...problem.draft_inputs, current_state: 'Changed underlying problem context' } } }))
  stored = componentFor(await catalogue(), 'competition_ecosystem')
  expect(stored.state.version).toBe(savedVersion); expect(stored.last_result.discovery_review.items[0].market_status).toBe('needs_review')
  await panel.locator('[id$="-title"]').fill('Unsaved draft survives malformed market snapshot')
  await page.route('**/api/v1/venture-builder/components', async route => { const response = await route.fetch(), data = await response.json(); schemaFor(data, 'competition_ecosystem', 'competition_register').market_options = [{ id: market.id, title: 'Incomplete snapshot' }]; await route.fulfill({ response, json: data }) })
  await links.getByTestId('market-refresh').click(); await expect(links.getByRole('alert')).toBeVisible()
  await expect(panel.locator('[id$="-title"]')).toHaveValue('Unsaved draft survives malformed market snapshot'); await expect(links).toContainText(market.title)
  await page.unroute('**/api/v1/venture-builder/components'); await links.getByTestId('market-refresh').click(); await expect(links.getByRole('alert')).toHaveCount(0)
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await reveal(editor); await editor.scrollIntoViewIfNeeded()
  await editor.getByTestId('comparison-select').selectOption(stored.draft_inputs.competition_register.items[0].alternative_comparisons[0].id)
  await expect(editor.getByTestId('comparison-name').first()).toHaveValue('Synthetic direct alternative')
  await expect(editor).toContainText('Afzonderlijke alternatieven (optioneel)')
  await page.screenshot({ path: info.outputPath(`competition-comparisons-nl-${width}.png`) })
  await editor.getByTestId('comparison-preview').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`competition-comparison-preview-${width}.png`) })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/competition_ecosystem/compose'))).toHaveLength(1)
})
