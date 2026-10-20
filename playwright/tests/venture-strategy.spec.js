import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.STRATEGY_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires an isolated loopback STRATEGY_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const common = { current_state: 'Synthetic rota alternatives', desired_state: 'Investigate differences without claiming superiority', accountable_owner: 'Synthetic founder', key_assumption: 'Reported comparisons are not verified outcomes' }
const legacy = { old_comparison: { claim: 'Unverified historical context', tags: ['retain'] }, old_list: ['notes', { unknown: true }], old_null: null, old_false: false }
const componentFor = (data, id) => data.components.find(row => row.id === id)
const schemaFor = (data, id, key) => componentFor(data, id).inputs.find(row => row.key === key)
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { await expect(control).toBeAttached(); for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator(':scope > summary').click() }
function answered(schema, title) {
  return { id: randomUUID(), ...Object.fromEntries(schema.sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind) && field.key !== 'selected_option_id').map(field => [field.key,
    field.key === 'title' ? title : field.kind === 'date' ? ['review_on', 'opportunity_closes_on'].includes(field.key) ? '2099-12-31' : '2026-09-01' : field.kind === 'select' ? ({ finding: 'supports', funding_model: 'commercial' }[field.key] ?? 'unknown') : `Synthetic ${field.key}; investigation required, not independently established.`])) }
}
async function seed(request) {
  const username = 'strategy_' + randomUUID().slice(0, 10), password = 'Synthetic-' + randomUUID() + '!'
  const account = await json(await request.post(API + '/auth/register', { data: { username, password, email: username + '@example.test' } }), 201)
  const headers = { Authorization: 'Bearer ' + account.session_token }
  await json(await request.post(API + '/v1/onboarding/intake', { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Mistaking a choice for execution', q_regulatory: 'no' } } }), 201)
  for (const description of ['Synthetic account observations', 'Synthetic option observations', 'Synthetic condition observations']) await json(await request.post(API + '/v1/evidence', { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description, collected_at: '2026-09-01' } }), 201)
  const sources = (await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))).evidence_options
  const source = sources.find(row => row.description === 'Synthetic account observations')
  const catalogue = () => request.get(API + '/v1/venture-builder/components', { headers }).then(json)
  for (const [id, key, title] of [['problem_opportunity', 'problem_register', 'Synthetic scheduling problem'], ['customer_system', 'customer_register', 'Synthetic coordinators'], ['market_demand', 'market_register', 'Synthetic local scheduling market']]) {
    const data = await catalogue(), schema = schemaFor(data, id, key)
    const item = { ...answered(schema, title), evidence_links: [{ id: source.id, basis: source.basis }] }
    if (id === 'customer_system') { const option = schema.problem_options[0]; item.problem_links = [{ id: option.id, basis: option.basis }] }
    if (id === 'market_demand') { const option = schema.customer_options[0]; item.customer_links = [{ id: option.id, basis: option.basis }] }
    await json(await request.post(API + '/v1/venture-builder/components/' + id + '/compose', { headers, data: { base_version: componentFor(data, id).state.version, inputs: { ...common, [key]: { items: [item] } } } }))
  }
  const before = componentFor(await catalogue(), 'strategic_choices')
  await json(await request.put(API + '/v1/venture-builder/components/strategic_choices', { headers, data: { base_version: before.state.version, inputs: { ...common, ...legacy } } }))
  const graph = await json(await request.get(API + '/v1/venture-builder/components/strategic_choices/connections', { headers }))
  const relation = { id: randomUUID(), type: 'depends_on', target_component_id: 'market_demand', rationale: 'Synthetic choice depends on the reported market context', review_on: '2099-12-31', reviewed_basis: graph.targets.find(row => row.component_id === 'market_demand').basis }
  await json(await request.put(API + '/v1/venture-builder/components/strategic_choices/connections', { headers, data: { base_version: graph.base_version, relations: [relation] } }))
  return { username, password, headers, catalogue, relation, conditionSource: sources.find(row => row.description === 'Synthetic condition observations') }
}

for (const width of [390, 1440]) test('strategy choices retain drafts, separate evidence and review dependencies at ' + width + 'px', async ({ page, request }, info) => {
  const { username, password, headers, catalogue, relation, conditionSource } = await seed(request)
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
  await chooseBuilderComponent(page, 'strategic_choices')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('strategy-register')
  await expect(panel).toBeVisible(); await page.screenshot({ path: info.outputPath('strategy-entry-' + width + '.png') })
  await panel.getByRole('button', { name: 'Add strategy account', exact: true }).click()
  const schema = schemaFor(await catalogue(), 'strategic_choices', 'strategy_register'), answers = answered(schema, 'Synthetic scheduling choice')
  const fields = schema.sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind) && field.key !== 'selected_option_id')
  for (const field of fields) {
    const control = panel.locator('[id$="-' + field.key + '"]'); await reveal(control)
    if (field.kind === 'select') await control.selectOption(answers[field.key]); else await control.fill(answers[field.key])
  }
  const options = panel.getByTestId('decision-options'); await reveal(options)
  const optionIds = []
  for (let index = 0; index < 2; index++) {
    await options.getByTestId('option-add').click()
    for (const field of ['title', 'approach', 'expected_outcome', 'trade_off', 'resources_required', 'dependencies', 'risks', 'reversibility', 'selection_criteria']) {
      const control = options.getByTestId('option-' + field); await reveal(control)
      await control.fill('Synthetic option ' + index + ' ' + field + '; not independently established')
    }
    optionIds.push(await options.getByTestId('option-select').inputValue())
    if (index === 0) {
      const sources = options.getByTestId('option-sources'); await reveal(sources)
      await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
      await sources.getByRole('checkbox', { name: /Synthetic option observations/ }).check()
    }
  }
  const selection = panel.getByTestId('strategy-selected-option'); await reveal(selection)
  await expect(selection).toHaveValue('')
  await selection.selectOption(optionIds[0])
  await options.getByTestId('option-select').selectOption(optionIds[0])
  await reveal(options.getByTestId('option-remove'))
  await expect(options.getByTestId('option-remove')).toBeDisabled()
  await options.getByTestId('option-select').selectOption(optionIds[1])
  await reveal(options.getByTestId('option-remove')); await expect(options.getByTestId('option-remove')).toBeEnabled()
  await expect(selection).toHaveValue(optionIds[0])

  const conditions = panel.getByTestId('decision-conditions'); await reveal(conditions)
  const declared = []
  for (const state of ['unknown', 'not_observed', 'observed', 'mixed']) {
    await conditions.getByTestId('condition-add').click()
    const data = { title: 'Synthetic ' + state + ' condition', condition: 'A reported change requiring human reconsideration', intended_decision: state === 'unknown' ? 'pivot' : 'abandon', reported_state: state, observation: state === 'unknown' ? '' : 'Synthetic dated observation', observed_on: state === 'unknown' ? '' : '2026-09-01', source: state === 'unknown' ? '' : 'Synthetic condition record', limitations: 'No real event or outcome verified', responsible_person: 'Synthetic founder', review_on: state === 'unknown' ? '2026-09-01' : '2099-12-31' }
    for (const [field, value] of Object.entries(data)) {
      const control = conditions.getByTestId('condition-' + field); await reveal(control)
      if (['reported_state', 'intended_decision'].includes(field)) await control.selectOption(value); else await control.fill(value)
    }
    if (state === 'not_observed' || state === 'mixed') {
      const sources = conditions.getByTestId('condition-sources'); await reveal(sources)
      await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
      await sources.getByRole('checkbox', { name: /Synthetic condition observations/ }).check()
    }
    declared.push(data)
  }
  const dependencies = panel.getByTestId('strategy-dependencies'); await reveal(dependencies)
  const dependency = dependencies.getByTestId('strategy-dependency-' + relation.id)
  await reveal(dependency.locator('input[type="checkbox"]')); await dependency.getByRole('checkbox').check()
  const accountSources = panel.getByRole('region', { name: 'Sources for this strategy account', exact: true })
  await reveal(accountSources)
  await accountSources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await accountSources.getByRole('checkbox', { name: /Synthetic account observations/ }).check()
  const save = async () => { await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved') }
  await save()
  let stored = componentFor(await catalogue(), 'strategic_choices'), account = stored.draft_inputs.strategy_register.items[0]
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  for (const field of fields) expect(account[field.key]).toBe(answers[field.key])
  expect(account.selected_option_id).toBe(optionIds[0]); expect(account.dependency_relation_ids).toEqual([relation.id])
  expect(account.decision_conditions.map(({ id, evidence_links, ...row }) => { expect(id).toBeTruthy(); expect(Array.isArray(evidence_links)).toBe(true); return row })).toEqual(declared)
  let review = stored.last_result.discovery_review.items[0]
  expect(review.option_review.items[0].evidence_status).toBe('current')
  expect(review.option_review.items[1].evidence_status).toBe('unlinked')
  expect(review.condition_review.items.map(row => row.reported_state)).toEqual(['unknown', 'not_observed', 'observed', 'mixed'])
  expect(review.condition_review.items[0].review_due).toBe(true); expect(review.condition_review.items[0].reported_state).toBe('unknown')
  expect(review.condition_review.items[1].evidence_status).toBe('current')
  expect(review.condition_review.items[2].evidence_status).toBe('unlinked')
  expect(review.dependency_review.items[0].id).toBe(relation.id)
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|opportunity_cost|automatic_winner|risk_score/)
  await options.getByTestId('option-select').selectOption(optionIds[0]); await options.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('strategy-options-' + width + '.png') })

  await options.getByTestId('option-add').click(); await options.getByTestId('option-title').fill('Unfinished option stays a draft')
  await conditions.getByTestId('condition-add').click(); await conditions.getByTestId('condition-title').fill('Unfinished condition stays a draft')
  await save()
  stored = componentFor(await catalogue(), 'strategic_choices'); account = stored.draft_inputs.strategy_register.items[0]
  const partialOption = account.decision_options.at(-1).id, partialCondition = account.decision_conditions.at(-1).id, observedId = account.decision_conditions[2].id
  await page.reload(); await chooseBuilderComponent(page, 'strategic_choices')
  await reveal(options); await options.getByTestId('option-select').selectOption(partialOption)
  await expect(options.getByTestId('option-title')).toHaveValue('Unfinished option stays a draft')
  await reveal(selection); await expect(selection).toHaveValue(optionIds[0])
  await reveal(conditions); await conditions.getByTestId('condition-select').selectOption(partialCondition)
  await expect(conditions.getByTestId('condition-title')).toHaveValue('Unfinished condition stays a draft')

  // A stale version acknowledged in the picker is rejected by the actual API.
  await conditions.getByTestId('condition-select').selectOption(observedId)
  const sources = conditions.getByTestId('condition-sources'); await reveal(sources)
  await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await sources.getByRole('checkbox', { name: /Synthetic condition observations/ }).check(); await save()
  await page.route('**/api/v1/venture-builder/foundations', async route => { const response = await route.fetch(), data = await response.json(); data.evidence_options.find(row => row.id === conditionSource.id).basis = '0'.repeat(64); await route.fulfill({ response, json: data }) })
  await sources.getByRole('button', { name: /^(Load|Refresh) source records$/ }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click()
  await conditions.getByTestId('condition-title').fill('Condition draft survives source conflict')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible()
  await expect(conditions.getByTestId('condition-title')).toHaveValue('Condition draft survives source conflict')
  await page.unroute('**/api/v1/venture-builder/foundations')
  await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click(); await save()

  // Refresh failure retains the canonical-reference selection and all answers.
  await reveal(dependencies)
  await reveal(dependency.locator('input[type="checkbox"]'))
  await page.route('**/api/v1/venture-builder/components', async route => { const response = await route.fetch(), data = await response.json(); schemaFor(data, 'strategic_choices', 'strategy_register').dependency_options = {}; await route.fulfill({ response, json: data }) })
  await dependencies.getByTestId('strategy-dependencies-refresh').click()
  await expect(dependencies.getByRole('alert')).toBeVisible()
  await expect(dependency.getByRole('checkbox')).toBeChecked(); await expect(dependency.getByRole('checkbox')).toBeDisabled()
  await page.unroute('**/api/v1/venture-builder/components')
  await dependencies.getByTestId('strategy-dependencies-refresh').click()
  await expect(dependencies.getByRole('alert')).toHaveCount(0)

  const title = panel.locator('[id$="-title"]').first(); await reveal(title); await title.fill('Unsaved choice survives connection review')
  const upstream = componentFor(await catalogue(), 'market_demand')
  await json(await request.post(API + '/v1/venture-builder/components/market_demand/compose', { headers, data: { base_version: upstream.state.version, inputs: { ...upstream.draft_inputs, current_state: 'Changed declared market context' } } }))
  stored = componentFor(await catalogue(), 'strategic_choices')
  expect(stored.last_result.discovery_review.items[0].dependency_review.items[0].status).toBe('needs_review')
  const connections = page.getByTestId('component-connections')
  await connections.getByTestId('connections-open').click()
  await expect(connections.getByTestId('connection-review')).toContainText('connected component changed')
  await connections.getByTestId('connection-acknowledge').click(); await connections.getByTestId('connections-save').click()
  await expect(connections.locator('.cp-connections-notice')).toContainText('Connections saved')
  await connections.getByTestId('connections-close').click()
  await expect(title).toHaveValue('Unsaved choice survives connection review')
  await reveal(dependencies); await dependencies.getByTestId('strategy-dependencies-refresh').click(); await save()
  const savedVersion = componentFor(await catalogue(), 'strategic_choices').state.version
  const problem = componentFor(await catalogue(), 'problem_opportunity')
  await json(await request.post(API + '/v1/venture-builder/components/problem_opportunity/compose', { headers, data: { base_version: problem.state.version, inputs: { ...problem.draft_inputs, current_state: 'Changed underlying problem context' } } }))
  stored = componentFor(await catalogue(), 'strategic_choices')
  expect(stored.state.version).toBe(savedVersion)
  expect(stored.last_result.discovery_review.items[0].dependency_review.items[0].status).toBe('needs_review')
  expect(stored.draft_inputs.strategy_register.items[0].selected_option_id).toBe(optionIds[0])
  await page.reload(); await chooseBuilderComponent(page, 'strategic_choices')
  await expect(page.getByTestId('strategy-dependency-review').first()).toContainText('Market, category and demand — Review needed')
  await reveal(conditions); await conditions.getByTestId('condition-select').selectOption(observedId)
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await reveal(conditions); await conditions.scrollIntoViewIfNeeded()
  await expect(conditions).toContainText('Voorwaarden voor herbeoordeling van je keuze')
  await expect(conditions.getByTestId('condition-title')).toHaveValue('Condition draft survives source conflict')
  await page.screenshot({ path: info.outputPath('strategy-conditions-nl-' + width + '.png') })
  const reviewPanel = page.getByTestId('strategy-review').first(); await reveal(reviewPanel); await reviewPanel.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('strategy-review-' + width + '.png') })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/strategic_choices/compose'))).toHaveLength(1)
})
