import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.BRAND_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires isolated loopback BRAND_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const TOPICS = ['brand_identity', 'brand_architecture', 'name_and_visual_identity', 'narrative', 'tone_of_voice', 'reputation', 'trust_signals', 'credibility', 'thought_leadership', 'social_proof', 'testimonials', 'case_studies', 'brand_assets', 'brand_guidelines', 'employer_brand', 'crisis_communications', 'brand_risk_monitoring']
const common = { current_state: 'Synthetic service identity', desired_state: 'Separate intended brand from actual observations', accountable_owner: 'Synthetic founder', key_assumption: 'Audience perceptions and permission remain uncertain' }
const legacy = { historical_assets: { origin: 'unverified', imported: true }, raw_notes: ['retain', null, false] }
const component = data => data.components.find(row => row.id === 'brand_narrative')
const schema = data => component(data).inputs.find(row => row.key === 'brand_register')
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { await expect(control).toBeAttached(); for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator(':scope > summary').click() }

async function seed(request) {
  const username = 'brand_' + randomUUID().slice(0, 10)
  const account = await json(await request.post(API + '/auth/register', { data: { username, password: 'Synthetic-' + randomUUID() + '!', email: username + '@example.test' } }), 201)
  const headers = { Authorization: 'Bearer ' + account.session_token }
  await json(await request.post(API + '/v1/onboarding/intake', { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Mistaking ambition for reputation', q_regulatory: 'no' } } }), 201)
  await json(await request.post(API + '/v1/evidence', { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic audience observation', collected_at: '2026-09-01' } }), 201)
  const sources = (await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))).evidence_options
  const source = sources.find(row => row.description === 'Synthetic audience observation')
  const catalogue = () => request.get(API + '/v1/venture-builder/components', { headers }).then(json)
  const before = component(await catalogue())
  await json(await request.put(API + '/v1/venture-builder/components/brand_narrative', { headers, data: { base_version: before.state.version, inputs: { ...common, ...legacy } } }))
  const graph = await json(await request.get(API + '/v1/venture-builder/components/brand_narrative/connections', { headers }))
  const relation = { id: randomUUID(), type: 'depends_on', target_component_id: 'offering_portfolio', rationale: 'Public claims depend on an actual offering, currently unverified', review_on: '2099-12-31', reviewed_basis: graph.targets.find(row => row.component_id === 'offering_portfolio').basis }
  await json(await request.put(API + '/v1/venture-builder/components/brand_narrative/connections', { headers, data: { base_version: graph.base_version, relations: [relation] } }))
  return { token: account.session_token, headers, catalogue, source, relation }
}

for (const width of [390, 1440]) test('brand records preserve scope, permission and drafts at ' + width + 'px', async ({ page, request }, info) => {
  const { token, headers, catalogue, source, relation } = await seed(request)
  await page.setViewportSize({ width, height: 1000 })
  const errors = [], prohibited = [], conflicts = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => { if (message.type() === 'error' && !message.text().includes('409')) errors.push(message.text()) })
  page.on('response', response => { if (response.status() === 409) conflicts.push(response.url()) })
  await page.route('**/*', route => { const url = new URL(route.request().url()); if ((url.protocol.startsWith('http') && url.hostname !== '127.0.0.1') || /checkout|refund|\/execute|\/publish|\/api\/ai\//.test(url.pathname)) { prohibited.push(url.origin + url.pathname); return route.abort() } return route.continue() })
  await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
  await page.goto('/venture-builder'); await expect(page).toHaveTitle(/Changepreneurship/)
  await chooseBuilderComponent(page, 'brand_narrative')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('brand-register')
  await expect(panel).toBeVisible(); await page.screenshot({ path: info.outputPath('brand-entry-' + width + '.png') })
  await panel.getByRole('button', { name: 'Add brand record', exact: true }).click()
  const fields = schema(await catalogue()).sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind))
  expect(TOPICS.every(key => fields.some(field => field.key === key))).toBe(true)
  const answers = {}
  for (const field of fields) {
    const control = panel.locator('[id$="-' + field.key + '"]'); await reveal(control)
    const value = field.key === 'title' ? 'Synthetic testimonial, limited internal use' : field.kind === 'date' ? ['review_on', 'permission_until'].includes(field.key) ? '2099-12-31' : '2026-09-01' : field.kind === 'select' ? ({ finding: 'supports', record_kind: 'testimonial', permission_status: 'reported_granted', watch_state: 'not_observed' }[field.key] ?? 'unknown') : `Synthetic ${field.key}; bounded observation, not approval or execution.`
    answers[field.key] = value
    if (field.kind === 'select') await control.selectOption(value); else await control.fill(value)
  }
  const dependencies = panel.getByTestId('brand-dependencies'); await reveal(dependencies)
  const dependency = dependencies.getByTestId('brand-dependency-' + relation.id)
  await reveal(dependency.locator('input[type="checkbox"]')); await dependency.getByRole('checkbox').check()
  const sources = panel.getByRole('region', { name: 'Sources for this brand record', exact: true }); await reveal(sources)
  await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await sources.getByRole('checkbox', { name: /Synthetic audience observation/ }).check()
  const save = async () => { await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved') }
  await save()
  let stored = component(await catalogue()), item = stored.draft_inputs.brand_register.items[0]
  const firstId = item.id
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  for (const [key, value] of Object.entries(answers)) expect(item[key]).toBe(value)
  expect(item.dependency_relation_ids).toEqual([relation.id])
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  const conditions = stored.last_result.discovery_review.items[0].brand_review
  expect(conditions.publication_authorized).toBe(false)
  expect(conditions.monitoring_active).toBe(false)
  expect(conditions.watch_state).toBe('not_observed')
  expect(conditions.permission_status).toBe('reported_granted')
  expect(conditions.permission_scope).toBe(answers.permission_scope)
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|marketing__brand_image/)
  await panel.getByRole('button', { name: 'Add brand record', exact: true }).click()
  const title = panel.locator('[id$="-title"]'); await reveal(title); await title.fill('Unfinished separate asset'); await save()
  stored = component(await catalogue()); const secondId = stored.draft_inputs.brand_register.items[1].id
  expect(stored.draft_inputs.brand_register.items[1].permission_status).not.toBe('reported_granted')
  expect(stored.draft_inputs.brand_register.items[1].evidence_links ?? []).toEqual([])
  await page.reload(); await chooseBuilderComponent(page, 'brand_narrative')
  const selection = panel.locator('#discovery-selection-brand'); await selection.selectOption(secondId)
  await expect(title).toHaveValue('Unfinished separate asset')
  await selection.selectOption(firstId)
  const until = panel.locator('[id$="-permission_until"]'); await reveal(until); await until.fill('2020-01-01'); await save()
  stored = component(await catalogue()); expect(stored.draft_inputs.brand_register.items[0].permission_until).toBe('2020-01-01')
  expect(stored.last_result.discovery_review.items.find(row => row.id === firstId).brand_review.permission_expired).toBe(true)
  const review = page.getByTestId('brand-review').first(); await reveal(review)
  await expect(review).toContainText('The reported permission end date has been reached.')
  const permission = panel.locator('[id$="-permission_status"]'); await reveal(permission); await permission.selectOption('withdrawn'); await save()
  stored = component(await catalogue()); expect(stored.draft_inputs.brand_register.items[0].permission_status).toBe('withdrawn')
  await reveal(sources); await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await page.route('**/api/v1/venture-builder/foundations', async route => { const response = await route.fetch(), data = await response.json(); data.evidence_options.find(row => row.id === source.id).basis = '0'.repeat(64); await route.fulfill({ response, json: data }) })
  await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click()
  await title.fill('Unsaved brand context survives a source conflict'); await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible(); await expect(title).toHaveValue('Unsaved brand context survives a source conflict')
  await page.unroute('**/api/v1/venture-builder/foundations')
  await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click(); await save()
  await reveal(dependencies); await reveal(dependency.locator('input[type="checkbox"]'))
  await page.route('**/api/v1/venture-builder/components', async route => { const response = await route.fetch(), data = await response.json(); schema(data).dependency_options = {}; await route.fulfill({ response, json: data }) })
  await dependencies.getByTestId('brand-dependencies-refresh').click()
  await expect(dependencies.getByRole('alert')).toBeVisible(); await expect(dependency.getByRole('checkbox')).toBeChecked(); await expect(dependency.getByRole('checkbox')).toBeDisabled()
  await page.unroute('**/api/v1/venture-builder/components')
  await dependencies.getByTestId('brand-dependencies-refresh').click(); await expect(dependencies.getByRole('alert')).toHaveCount(0)
  await save(); await reveal(review)
  const permissionReview = page.getByTestId('brand-permission-' + firstId).first()
  await reveal(permissionReview); await permissionReview.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('brand-review-' + width + '.png') })
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await title.scrollIntoViewIfNeeded(); await expect(panel).toContainText('Merkdossier toevoegen')
  await page.screenshot({ path: info.outputPath('brand-nl-' + width + '.png') })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]); expect(prohibited).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/brand_narrative/compose'))).toHaveLength(1)
  const foundation = await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))
  expect(foundation.launch_authorized).toBe(false)
})
