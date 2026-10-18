import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.ENVIRONMENT_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires an isolated loopback ENVIRONMENT_API_BASE')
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
  const username = `environment_${randomUUID().slice(0, 10)}`, password = `Synthetic-${randomUUID()}!`
  const account = await json(await request.post(`${API}/auth/register`, { data: { username, password, email: `${username}@example.test` } }), 201)
  const headers = { Authorization: `Bearer ${account.session_token}` }
  await json(await request.post(`${API}/v1/onboarding/intake`, { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Inventing competitive advantage', q_regulatory: 'no' } } }), 201)
  await json(await request.post(`${API}/v1/evidence`, { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic general context observations', collected_at: '2026-09-01' } }), 201)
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
  const before = componentFor(await catalogue(), 'external_environment')
  await json(await request.put(`${API}/v1/venture-builder/components/external_environment`, { headers, data: { base_version: before.state.version, inputs: { ...common, ...legacy } } }))
  await json(await request.post(`${API}/v1/evidence`, { headers, data: { evidence_type: 'document_upload', strength: 'DESK_RESEARCH', description: 'Synthetic signal observation source', collected_at: '2026-09-01' } }), 201)
  const signalSource = (await json(await request.get(`${API}/v1/venture-builder/foundations`, { headers }))).evidence_options.find(row => row.description === 'Synthetic signal observation source')
  return { username, password, headers, catalogue, market, signalSource }
}

for (const width of [390, 1440]) test('environment plans, separate sources and safe recovery at ' + width + 'px', async ({ page, request }, info) => {
  const { username, password, headers, catalogue, market, signalSource } = await seed(request)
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
  await chooseBuilderComponent(page, 'external_environment')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('environment-register')
  await expect(panel).toBeVisible(); await page.screenshot({ path: info.outputPath('environment-entry-' + width + '.png') })
  await panel.getByRole('button', { name: 'Add environment account', exact: true }).click()
  const schema = schemaFor(await catalogue(), 'external_environment', 'environment_register'), answers = answered(schema, 'Synthetic external scheduling context')
  for (const section of schema.sections) {
    const details = panel.locator('.cp-discovery-section').filter({ has: page.getByText(section.label, { exact: true }) })
    if (await details.getAttribute('open') === null) await details.locator(':scope > summary').click()
    for (const field of section.fields.filter(field => ['text', 'date', 'select'].includes(field.kind))) {
      const control = details.locator('[id$="-' + field.key + '"]'); await reveal(control)
      if (field.kind === 'select') await control.selectOption(answers[field.key]); else await control.fill(answers[field.key])
    }
  }
  const editor = panel.getByTestId('early-warning-signals'); await reveal(editor)
  const signals = []
  for (const state of ['unknown', 'not_observed', 'observed', 'mixed']) {
    await editor.getByTestId('signal-add').click()
    const row = editor.locator('[data-testid^="signal-row-"]')
    const data = { title: 'Synthetic ' + state + ' signal', driver: 'Possible supplier capacity change', indicator: 'Published delivery lead time', watch_condition: 'A change beyond the declared review threshold', limitations: 'Synthetic demonstration, no actual external observation verified', possible_consequence: 'Review delivery assumptions', planned_response: 'Discuss alternatives before making a decision', responsible_person: 'Synthetic founder', review_on: state === 'unknown' ? '2026-09-01' : '2099-12-31', reported_state: state,
      latest_observation: state === 'unknown' ? '' : 'Synthetic dated observation; reported state remains a claim',
      observed_on: state === 'unknown' ? '' : '2026-09-01', source: state === 'unknown' ? '' : 'Synthetic desk-research record' }
    for (const [field, value] of Object.entries(data)) {
      const control = row.getByTestId('signal-' + field); await reveal(control)
      if (field === 'reported_state') await control.selectOption(value); else await control.fill(value)
    }
    if (state !== 'unknown' && state !== 'observed') {
      const sources = row.getByTestId('signal-sources')
      await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
      await sources.getByRole('checkbox', { name: /Synthetic signal observation source/ }).check()
    }
    signals.push(data)
  }
  const links = panel.getByTestId('market-links')
  const acknowledge = async () => {
    await links.getByTestId('market-refresh').click(); await links.getByTestId('environment-market-select').selectOption(market.id)
    const preview = links.getByTestId('market-preview-' + market.id)
    if (await preview.getAttribute('open') === null) await preview.locator(':scope > summary').click()
    await expect(preview).toContainText(market.market_boundaries)
    await links.getByTestId('market-acknowledge-' + market.id).click()
  }
  await acknowledge()
  const accountSources = panel.getByRole('region', { name: 'Sources for this environment account', exact: true })
  await accountSources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await accountSources.getByRole('checkbox', { name: /Synthetic general context observations/ }).check()
  const save = async () => { await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved') }
  await save()
  let stored = componentFor(await catalogue(), 'external_environment')
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  for (const field of schema.sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind))) expect(stored.draft_inputs.environment_register.items[0][field.key]).toBe(answers[field.key])
  let savedSignals = stored.draft_inputs.environment_register.items[0].early_warning_signals
  expect(savedSignals.map(({ id, evidence_links, ...row }) => { expect(id).toBeTruthy(); expect(Array.isArray(evidence_links)).toBe(true); return row })).toEqual(signals)
  let reviews = stored.last_result.discovery_review.items[0].signal_review.items
  expect(reviews.map(row => row.reported_state)).toEqual(['unknown', 'not_observed', 'observed', 'mixed'])
  expect(reviews[0].review_due).toBe(true); expect(reviews[0].reported_state).toBe('unknown')
  expect(reviews[1].evidence_status).toBe('current')
  expect(reviews[2].evidence_status).toBe('unlinked'); expect(reviews[2].status).toBe('needs_input')
  expect(reviews[3].evidence_status).toBe('current')
  expect(stored.last_result.discovery_review.items[0].market_status).toBe('current')
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|PESTEL|COSO|risk_score|prediction_probability/)
  const observedId = savedSignals[2].id
  await editor.getByTestId('signal-select').selectOption(observedId)
  const signalSources = editor.getByTestId('signal-sources'); await reveal(signalSources)
  await signalSources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await signalSources.getByRole('checkbox', { name: /Synthetic signal observation source/ }).check()
  await save()
  await editor.scrollIntoViewIfNeeded(); await page.screenshot({ path: info.outputPath('environment-signals-' + width + '.png') })
  await editor.getByTestId('signal-add').click()
  await editor.getByTestId('signal-title').fill('Unfinished watch plan is retained')
  await save()
  stored = componentFor(await catalogue(), 'external_environment')
  expect(stored.last_result.discovery_review.items[0].signal_review.status).toBe('needs_input')
  const partialId = stored.draft_inputs.environment_register.items[0].early_warning_signals.at(-1).id
  await page.reload(); await chooseBuilderComponent(page, 'external_environment'); await reveal(editor)
  await editor.getByTestId('signal-select').selectOption(partialId)
  await expect(editor.locator('[data-testid^="signal-row-"]')).toHaveCount(1)
  await expect(editor.getByTestId('signal-title')).toHaveValue('Unfinished watch plan is retained')
  // Controlled stale source snapshot; real API rejects the acknowledged invalid version.
  await editor.getByTestId('signal-select').selectOption(observedId); await reveal(signalSources)
  await page.route('**/api/v1/venture-builder/foundations', async route => {
    const response = await route.fetch(), data = await response.json()
    data.evidence_options.find(row => row.id === signalSource.id).basis = '0'.repeat(64)
    await route.fulfill({ response, json: data })
  })
  await signalSources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await signalSources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click()
  await editor.getByTestId('signal-title').fill('Signal draft survives source version conflict')
  await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible()
  await expect(editor.getByTestId('signal-title')).toHaveValue('Signal draft survives source version conflict')
  await page.unroute('**/api/v1/venture-builder/foundations')
  await signalSources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await signalSources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click()
  await save()
  // Malformed successful source response must preserve draft/list and disable selection.
  await editor.getByTestId('signal-title').fill('Signal draft survives malformed source page')
  await page.route('**/api/v1/venture-builder/foundations', async route => {
    const response = await route.fetch(), data = await response.json()
    data.evidence_options.find(row => row.id === signalSource.id).collected_at = '2026-02-30'
    await route.fulfill({ response, json: data })
  })
  await signalSources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await expect(signalSources.getByRole('alert')).toBeVisible()
  await expect(signalSources.getByRole('checkbox', { name: /Synthetic signal observation source/ })).toBeChecked()
  await expect(signalSources.getByRole('checkbox', { name: /Synthetic signal observation source/ })).toBeDisabled()
  await expect(editor.getByTestId('signal-title')).toHaveValue('Signal draft survives malformed source page')
  await page.unroute('**/api/v1/venture-builder/foundations')
  await signalSources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await expect(signalSources.getByRole('alert')).toHaveCount(0)
  await expect(signalSources.getByRole('checkbox', { name: /Synthetic signal observation source/ })).toBeEnabled()
  const upstream = componentFor(await catalogue(), 'market_demand')
  await json(await request.post(API + '/v1/venture-builder/components/market_demand/compose', { headers, data: { base_version: upstream.state.version, inputs: { ...upstream.draft_inputs, current_state: 'Changed declared market context' } } }))
  await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('alert')).toBeVisible()
  await expect(editor.getByTestId('signal-title')).toHaveValue('Signal draft survives malformed source page')
  await acknowledge(); await save()
  const savedVersion = componentFor(await catalogue(), 'external_environment').state.version
  const problem = componentFor(await catalogue(), 'problem_opportunity')
  await json(await request.post(API + '/v1/venture-builder/components/problem_opportunity/compose', { headers, data: { base_version: problem.state.version, inputs: { ...problem.draft_inputs, current_state: 'Changed underlying problem context' } } }))
  stored = componentFor(await catalogue(), 'external_environment')
  expect(stored.state.version).toBe(savedVersion); expect(stored.last_result.discovery_review.items[0].market_status).toBe('needs_review')
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await reveal(editor); await editor.scrollIntoViewIfNeeded()
  await expect(editor).toContainText('Signaleringen om te beoordelen (optioneel)')
  await expect(editor.getByTestId('signal-title')).toHaveValue('Signal draft survives malformed source page')
  await page.screenshot({ path: info.outputPath('environment-signals-nl-' + width + '.png') })
  const review = page.getByTestId('signal-review').first()
  await reveal(review); await review.scrollIntoViewIfNeeded()
  const due = review.locator(':scope > details').first()
  if (await due.getAttribute('open') === null) await due.locator(':scope > summary').click()
  await expect(due).toContainText('Herbeoordelingsdatum bereikt')
  await expect(due).toContainText('nog geen waarneming vastgesteld')
  await page.screenshot({ path: info.outputPath('environment-review-' + width + '.png') })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/external_environment/compose'))).toHaveLength(2)
})
