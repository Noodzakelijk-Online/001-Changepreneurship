import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
const API = process.env.CONNECTIONS_API_BASE
// Synthetic accounts only: this suite requires an explicitly selected isolated local API.
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires CONNECTIONS_API_BASE for an isolated local backend')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const A = 'venture_identity', B = 'purpose_mission_vision', C = 'stakeholder_system'
async function body(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function seed(request) {
  const username = `connections_${randomUUID().slice(0, 10)}`, password = `Synthetic-${randomUUID()}!`
  const account = await body(await request.post(`${API}/auth/register`, { data: { username, email: `${username}@example.test`, password } }), 201)
  const headers = { Authorization: `Bearer ${account.session_token}` }
  await body(await request.post(`${API}/v1/onboarding/intake`, { headers, data: { starting_point: 'vague_idea', answers: { q_problem: 'Synthetic dependency review', q_who: 'Synthetic founders', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Insufficient evidence', q_regulatory: 'no' } } }), 201)
  const catalogue = await body(await request.get(`${API}/v1/venture-builder/components`, { headers }))
  const today = new Date().toISOString().slice(0, 10)
  const sourceDescription = 'Synthetic scoped graph fixture, not independent venture verification'
  await body(await request.post(`${API}/v1/evidence`, { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: sourceDescription, collected_at: today } }), 201)
  const foundation = await body(await request.get(`${API}/v1/venture-builder/foundations`, { headers }))
  const source = foundation.evidence_options.find(row => row.description === sourceDescription)
  expect(source).toBeTruthy()
  const registers = {
    [A]: ['venture_identity_register', { id: 'fixture-identity', title: 'Synthetic venture', venture_description: 'Synthetic repair venture', included_scope: 'Explore repair needs', excluded_scope: 'No regulated work', geographic_scope: 'Synthetic locality' }],
    [B]: ['purpose_direction_register', { id: 'fixture-direction', title: 'Synthetic direction', purpose_statement: 'Help local repair groups', intended_change: 'More repair options', intended_beneficiaries: 'Local repair groups', future_direction: 'A clearer repair route', guiding_principles: 'Review evidence first', trade_offs: 'Do not assume uptake' }],
    [C]: ['stakeholder_register', { id: 'fixture-stakeholders', title: 'Synthetic affected group', stakeholder_group: 'Local repair groups', venture_relationship: 'Potential users', possible_effect: 'Possible change to repair access' }],
  }
  for (const id of [A, B, C]) {
    const inputs = { current_state: `Synthetic ${id} business facts`, desired_state: 'Review before operational use', accountable_owner: 'Synthetic founder', key_assumption: 'These owner-reported facts still require independent evidence' }
    const saved = await body(await request.put(`${API}/v1/venture-builder/components/${id}`, { headers, data: {
      base_version: catalogue.components.find(x => x.id === id).state.version,
      current_state: inputs.current_state, desired_state: inputs.desired_state, accountable_owner: inputs.accountable_owner, maturity_level: 'defined', applicability: 'active_internally',
    } }))
    const [key, item] = registers[id]
    // Real typed inputs and a scoped synthetic source create a current recorded
    // basis. "Current" is not independent verification or permission to launch.
    const composed = await body(await request.post(`${API}/v1/venture-builder/components/${id}/compose`, { headers, data: {
      base_version: saved.component.state.version,
      inputs: { ...inputs, [key]: { items: [{ ...item, finding: 'supports', finding_reason: 'Synthetic fixture records only owner-reported context, not independent proof.', observed_on: today, review_on: '2099-12-31', evidence_links: [{ id: source.id, basis: source.basis }] }] } },
    } }))
    expect(composed.component.last_result.discovery_review.launch_authorized).toBe(false)
    expect(composed.component.last_result.discovery_review.items[0].field_errors).toEqual({})
    expect(composed.component.last_result.discovery_review.items[0].issues).toEqual([])
  }
  // Founder-facing labels come from this account's actual catalogue. Stable
  // component IDs remain authoritative when plain-language presentation changes.
  const targetTitle = catalogue.components.find(component => component.id === B).title
  expect(targetTitle).toBeTruthy()
  return { headers, username, password, targetTitle }
}
async function review(request, headers, id) { return body(await request.get(`${API}/v1/venture-builder/components/${id}/connections`, { headers })) }
async function connect(request, headers, id, target, type = 'depends_on') {
  const current = await review(request, headers, id)
  const entry = { id: randomUUID(), type, target_component_id: target, rationale: 'Synthetic reported relationship', review_on: '2099-12-31', reviewed_basis: current.targets.find(x => x.component_id === target).basis }
  return body(await request.put(`${API}/v1/venture-builder/components/${id}/connections`, { headers, data: { base_version: current.base_version, relations: [entry] } }))
}
const writable = row => Object.fromEntries(['id', 'type', 'target_component_id', 'rationale', 'review_on', 'reviewed_basis'].map(key => [key, row[key]]))

for (const width of [390, 1440]) test(`connection review preserves analysis drafts and recovers safely at ${width}px`, async ({ page, request }, info) => {
  const { headers, username, password, targetTitle } = await seed(request)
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
  // This test deliberately starts a new document below. Finish the real login
  // hydration body first, so navigation does not abort its pending phase read.
  const initialPhases = page.waitForResponse(response => new URL(response.url()).pathname === '/api/assessment/phases' && response.status() === 200)
  await page.getByRole('button', { name: 'Sign In', exact: true }).click()
  await expect(page).toHaveURL(/\/dashboard$/)
  const phases = await (await initialPhases).json()
  expect(Array.isArray((phases.data ?? phases).phases)).toBe(true)
  await page.goto('/venture-builder')
  await expect(page).toHaveTitle(/Changepreneurship/)
  await expect(page.getByRole('heading', { name: 'Build your venture.', exact: true })).toBeVisible()
  const form = page.getByTestId('analysis-form')
  const current = form.getByLabel('What is true about this area today?', { exact: false })
  await current.fill('My unsaved analysis must stay intact')
  const panel = page.getByTestId('component-connections')
  await panel.getByTestId('connections-open').click()
  await expect(current).toBeDisabled()
  await panel.getByTestId('connections-add').click()
  await panel.getByTestId('connection-target').selectOption(B)
  await panel.getByTestId('connection-rationale').fill('Scope relies on a reviewed purpose')
  await panel.getByTestId('connection-review-date').fill('2099-12-31')
  await panel.getByText(`Inspect current saved information: ${targetTitle}`, { exact: true }).click()
  await expect(panel).toContainText(`Synthetic ${B} business facts`)
  await panel.getByTestId('connection-acknowledge').click()
  await panel.getByTestId('connections-save').click()
  await expect(panel.locator('.cp-connections-notice')).toContainText('Connections saved')
  await expect(current).toHaveValue('My unsaved analysis must stay intact')
  let a = await review(request, headers, A)
  expect(a.relations).toHaveLength(1)
  await panel.getByTestId('connections-close').click()
  await expect(current).toBeEnabled()
  await panel.getByTestId('connections-open').click()
  await expect(panel.getByTestId('connection-rationale')).toHaveValue('Scope relies on a reviewed purpose')
  const b = await review(request, headers, B)
  await body(await request.put(`${API}/v1/venture-builder/components/${B}`, { headers, data: { base_version: b.base_version, current_state: 'Changed purpose after explicit stakeholder review' } }))
  await panel.getByTestId('connection-rationale').fill('My revised dependency rationale')
  await panel.getByTestId('connections-save').click()
  await expect(panel.getByRole('alert')).toBeVisible()
  await expect(panel.getByTestId('connection-rationale')).toHaveValue('My revised dependency rationale')
  await panel.getByTestId('connections-refresh').click()
  await expect(panel.getByTestId('connection-review')).toContainText('connected component changed')
  await panel.getByTestId('connection-acknowledge').click()
  await panel.getByTestId('connections-save').click()
  await expect(panel.locator('.cp-connections-notice')).toContainText('Connections saved')
  await expect(current).toHaveValue('My unsaved analysis must stay intact')
  await panel.locator('h3').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`connections-${width}.png`) })
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await expect(panel).toContainText('Verbanden & gevolgen')
  await expect(panel.getByTestId('connection-rationale')).toHaveValue('My revised dependency rationale')
  await panel.locator('h3').scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath(`connections-nl-${width}.png`) })
  await page.getByRole('combobox', { name: 'Taal', exact: true }).selectOption('en')
  a = await review(request, headers, A)
  await body(await request.put(`${API}/v1/venture-builder/components/${A}`, { headers, data: { base_version: a.base_version, current_state: 'Concurrent source record update' } }))
  await panel.getByTestId('connection-rationale').fill('Retain my conflicting draft')
  await panel.getByTestId('connections-save').click()
  await expect(panel.getByTestId('connections-save')).toBeDisabled()
  await expect(panel.getByTestId('connection-rationale')).toHaveValue('Retain my conflicting draft')
  await panel.getByTestId('connections-reload').click()
  await expect(panel.getByTestId('connection-rationale')).toHaveValue('My revised dependency rationale')
  await expect(current).toHaveValue('My unsaved analysis must stay intact')
  await panel.getByTestId('connections-close').click()
  await expect(form.getByRole('button', { name: 'Connect my answers', exact: true })).toBeDisabled()
  const path = '**/api/v1/venture-builder/components/venture_identity/connections'
  await page.route(path, route => route.fulfill({ status: 200, json: { component_id: A, relations: {} } }))
  await panel.getByTestId('connections-open').click()
  await expect(panel.getByRole('alert')).toContainText('could not be loaded safely')
  await expect(current).toHaveValue('My unsaved analysis must stay intact')
  await page.unroute(path)
  await panel.getByRole('button', { name: 'Retry loading', exact: true }).click()
  await expect(panel.getByTestId('connection-rationale')).toHaveValue('My revised dependency rationale')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  expect(errors).toEqual([]); expect(external).toEqual([])
  expect(conflicts).toHaveLength(2)
  expect(conflicts.every(url => url.endsWith('/venture_identity/connections'))).toBe(true)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
})

test('real scoped graph propagates changed facts, preserves history on reads and avoids acknowledgment loops', async ({ request }) => {
  const { headers } = await seed(request)
  const inventory = await body(await request.get(`${API}/v1/venture-builder/components`, { headers }))
  expect(inventory.components).toHaveLength(44)
  for (const component of inventory.components) {
    const response = await request.get(`${API}/v1/venture-builder/components/${component.id}/connections`, { headers })
    const graph = await body(response)
    expect(response.headers()['cache-control']).toContain('no-store')
    expect(graph.targets).toHaveLength(43)
    expect(graph.targets.some(target => target.component_id === component.id)).toBe(false)
    expect(graph.launch_authorized).toBe(false)
    expect(JSON.stringify(graph)).not.toMatch(/brain_context|applied_concepts|framework_stack/)
  }
  await connect(request, headers, B, C, 'informed_by')
  await connect(request, headers, A, B)
  const beforeA = await review(request, headers, A)
  expect(beforeA.relations[0].status).toBe('current')
  const sourceC = await review(request, headers, C)
  await body(await request.put(`${API}/v1/venture-builder/components/${C}`, { headers, data: { base_version: sourceC.base_version, current_state: 'Synthetic change to stakeholder requirements' } }))
  const changedB = await review(request, headers, B)
  expect(changedB.relations[0].issues).toContain('target_changed')
  const changedA = await review(request, headers, A)
  expect(changedA.relations[0].issues).toContain('upstream_needs_review')
  expect(changedA.base_version).toBe(beforeA.base_version)
  const historyBefore = await body(await request.get(`${API}/v1/venture-builder/components/${A}/history`, { headers }))
  await review(request, headers, A)
  expect(await body(await request.get(`${API}/v1/venture-builder/components/${A}/history`, { headers }))).toEqual(historyBefore)
  const corrected = changedB.relations.map(row => ({ ...writable(row), reviewed_basis: row.current_basis }))
  await body(await request.put(`${API}/v1/venture-builder/components/${B}/connections`, { headers, data: { base_version: changedB.base_version, relations: corrected } }))
  const resolved = await review(request, headers, A)
  expect(resolved.relations[0].status).toBe('current')
  expect(resolved.relations[0].current_basis).toBe(beforeA.relations[0].current_basis)
  expect(resolved.launch_authorized).toBe(false)
  const declared = await connect(request, headers, C, A, 'conflicts_with')
  expect(declared.relations[0].issues).toContain('reported_conflict')
  const acknowledged = declared.relations.map(row => ({ ...writable(row), reviewed_basis: row.current_basis }))
  const stillConflict = await body(await request.put(`${API}/v1/venture-builder/components/${C}/connections`, { headers, data: { base_version: declared.base_version, relations: acknowledged } }))
  expect(stillConflict.relations[0].issues).toContain('reported_conflict')
  const catalogue = await body(await request.get(`${API}/v1/venture-builder/components`, { headers }))
  expect([A, B, C]).toContain(catalogue.summary.next_focus)
  const stranger = await seed(request)
  expect((await review(request, stranger.headers, A)).relations).toEqual([])
  expect((await review(request, stranger.headers, A)).targets.find(x => x.component_id === B).basis).not.toBe(resolved.relations[0].current_basis)
})
