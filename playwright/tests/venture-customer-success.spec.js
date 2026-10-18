import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const API = process.env.CUSTOMER_SUCCESS_API_BASE
test.skip(!API || !['127.0.0.1', 'localhost'].includes(new URL(API).hostname), 'Requires isolated loopback CUSTOMER_SUCCESS_API_BASE')
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request }) => { await expect.poll(async () => (await request.get(`${API}/health`)).status(), { timeout: 30000 }).toBe(200) })
const TOPICS = ['customer_acceptance', 'onboarding', 'implementation', 'configuration', 'training', 'activation', 'adoption', 'customer_education', 'support', 'service_desk', 'service_levels', 'complaint_management', 'incident_communication', 'service_recovery', 'customer_success_plans', 'health_scores', 'retention', 'renewal', 'churn_prevention', 'upselling_and_cross_selling', 'feedback', 'customer_advocacy', 'reference_customers', 'offboarding', 'data_export_and_deletion']
const FALSE_FLAGS = ['onboarding_executed', 'notification_sent', 'service_recovery_executed', 'privacy_export_executed', 'privacy_deletion_executed', 'offboarding_executed', 'monitoring_active']
const common = { current_state: 'Synthetic customer-care practice', desired_state: 'Separate service plans from reported customer outcomes', accountable_owner: 'Synthetic founder', key_assumption: 'A customer report is not a platform account operation' }
const legacy = { historical_customer_care: { imported: true, zero: 0 }, historical_service: ['retain', null, false] }
const component = data => data.components.find(row => row.id === 'customer_success')
const schema = data => component(data).inputs.find(row => row.key === 'customer_success_register')
async function json(response, status = 200) { expect(response.status(), await response.text()).toBe(status); return response.json() }
async function reveal(control) { await expect(control).toBeAttached(); for (const group of await control.locator('xpath=ancestor::details').all()) if (await group.getAttribute('open') === null) await group.locator(':scope > summary').click() }

async function seed(request) {
  const username = 'care_' + randomUUID().slice(0, 10)
  const account = await json(await request.post(API + '/auth/register', { data: { username, password: 'Synthetic-' + randomUUID() + '!', email: username + '@example.test' } }), 201)
  const headers = { Authorization: 'Bearer ' + account.session_token }
  await json(await request.post(API + '/v1/onboarding/intake', { headers, data: { starting_point: 'vague_idea', answers: { q_problem: common.current_state, q_who: 'Volunteer coordinators', q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours', q_fear: 'Mistaking service plans for outcomes', q_regulatory: 'no' } } }), 201)
  await json(await request.post(API + '/v1/evidence', { headers, data: { evidence_type: 'document_upload', strength: 'DIRECT', description: 'Synthetic customer-care observation', collected_at: '2026-09-01' } }), 201)
  const source = (await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))).evidence_options.find(row => row.description === 'Synthetic customer-care observation')
  const catalogue = () => request.get(API + '/v1/venture-builder/components', { headers }).then(json)
  const before = component(await catalogue())
  await json(await request.put(API + '/v1/venture-builder/components/customer_success', { headers, data: { base_version: before.state.version, inputs: { ...common, ...legacy } } }))
  const graph = await json(await request.get(API + '/v1/venture-builder/components/customer_success/connections', { headers }))
  const relation = { id: randomUUID(), type: 'depends_on', target_component_id: 'sales_operations', rationale: 'A commercial agreement does not establish adoption or service success', review_on: '2099-12-31', reviewed_basis: graph.targets.find(row => row.component_id === 'sales_operations').basis }
  await json(await request.put(API + '/v1/venture-builder/components/customer_success/connections', { headers, data: { base_version: graph.base_version, relations: [relation] } }))
  const platformState = async () => ({
    onboarding: await json(await request.get(API + '/v1/onboarding/snapshot', { headers })),
    notifications: await json(await request.get(API + '/v1/notifications', { headers })),
    reminders: await json(await request.get(API + '/v1/notifications/reminders', { headers })),
  })
  return { token: account.session_token, headers, catalogue, source, relation, platformState }
}

for (const width of [390, 1440]) test('customer care preserves independent outcomes and platform privacy at ' + width + 'px', async ({ page, request }, info) => {
  const { token, headers, catalogue, source, relation, platformState } = await seed(request)
  const platformBefore = await platformState()
  await page.setViewportSize({ width, height: 1000 })
  const errors = [], prohibited = [], conflicts = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => { if (message.type() === 'error' && !message.text().includes('409')) errors.push(message.text()) })
  page.on('response', response => { if (response.status() === 409) conflicts.push(response.url()) })
  await page.route('**/*', route => {
    const request = route.request(), url = new URL(request.url())
    const platformMutation = /\/api\/v1\/(?:privacy|onboarding\/intake|notifications\/.*)/.test(url.pathname) && request.method() !== 'GET'
    const privacyRead = /\/api\/v1\/(?:privacy\/(?:export|delete-account)|onboarding\/export)/.test(url.pathname)
    if ((url.protocol.startsWith('http') && url.hostname !== '127.0.0.1') || platformMutation || privacyRead || /checkout|refund|\/execute|\/publish|\/api\/ai\//.test(url.pathname)) {
      prohibited.push(request.method() + ' ' + url.origin + url.pathname); return route.abort()
    }
    return route.continue()
  })
  await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
  await page.goto('/venture-builder'); await expect(page).toHaveTitle(/Changepreneurship/)
  await chooseBuilderComponent(page, 'customer_success')
  const form = page.getByTestId('analysis-form'), panel = page.getByTestId('customer_success-register')
  await expect(panel).toBeVisible(); await page.screenshot({ path: info.outputPath('customer-care-entry-' + width + '.png') })
  await panel.getByRole('button', { name: 'Add customer-service record', exact: true }).click()
  const acceptanceDetails = panel.getByTestId('customer-success-record_and_scope-details')
  await expect(acceptanceDetails).not.toHaveAttribute('open', '')
  await expect(panel.locator('[id$="-process_state"]')).toBeHidden()
  await panel.scrollIntoViewIfNeeded()
  await page.screenshot({ path: info.outputPath('customer-care-start-' + width + '.png') })
  const fields = schema(await catalogue()).sections.flatMap(section => section.fields).filter(field => ['text', 'date', 'select'].includes(field.kind))
  expect(TOPICS.every(key => fields.filter(field => field.key === key).length === 1)).toBe(true)
  const answers = {}, states = { finding: 'supports', record_type: 'customer_account', process_state: 'in_use', acceptance_state: 'reported_accepted', activation_state: 'reported_active', adoption_state: 'limited', issue_state: 'reported_resolved', renewal_state: 'reported_requested', offboarding_state: 'reported_completed', privacy_state: 'reported_completed', privacy_request_kind: 'both' }
  for (const field of fields) {
    const control = panel.locator('[id$="-' + field.key + '"]'); await reveal(control)
    const value = field.key === 'title' ? 'Synthetic customer relationship, not a platform account' : field.kind === 'date' ? ['review_on', 'target_on', 'acceptance_until'].includes(field.key) ? '2099-12-31' : '2026-09-01' : field.kind === 'select' ? (states[field.key] ?? 'unknown') : ({ privacy_observation: 'Reported external export and deletion; no platform operation performed', offboarding_observation: 'Reported customer exit; founder platform account remains active', service_target: 'Respond within two business days, proposed target only', service_observation: 'One reported response took three days; no breach inferred', health_scores: 'Use declared criteria; no computed score', customer_scope: 'Synthetic workshop group A; no personal contact details' }[field.key] ?? `Synthetic ${field.key}; bounded report, not permission or execution.`)
    answers[field.key] = value
    if (field.kind === 'select') await control.selectOption(value); else await control.fill(value)
  }
  const dependencies = panel.getByTestId('customer_success-dependencies'); await reveal(dependencies)
  const dependency = dependencies.getByTestId('customer_success-dependency-' + relation.id)
  await reveal(dependency.locator('input[type="checkbox"]')); await dependency.getByRole('checkbox').check()
  const sources = panel.getByRole('region', { name: 'Sources for this customer-service record', exact: true }); await reveal(sources)
  await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await sources.getByRole('checkbox', { name: /Synthetic customer-care observation/ }).check()
  const save = async () => { await form.getByRole('button', { name: 'Connect my answers' }).click(); await expect(form.getByRole('status')).toContainText('Your answers are saved') }
  await save()
  let stored = component(await catalogue()), item = stored.draft_inputs.customer_success_register.items[0]
  const firstId = item.id
  for (const [key, value] of Object.entries(legacy)) expect(stored.draft_inputs[key]).toEqual(value)
  for (const [key, value] of Object.entries(answers)) expect(item[key]).toBe(value)
  expect(item.dependency_relation_ids).toEqual([relation.id])
  let reviewData = stored.last_result.discovery_review.items.find(row => row.id === firstId).customer_success_review
  for (const key of ['acceptance_state', 'activation_state', 'adoption_state', 'issue_state', 'renewal_state', 'offboarding_state', 'privacy_state', 'privacy_request_kind']) expect(reviewData[key]).toBe(states[key])
  for (const flag of FALSE_FLAGS) expect(reviewData[flag]).toBe(false)
  expect(stored.last_result.calculated_metrics).toEqual({})
  expect(stored.last_result.discovery_review.launch_authorized).toBe(false)
  expect(JSON.stringify(stored.last_result)).not.toMatch(/applied_knowledge|applied_concepts|source_index_ids/)
  expect(await platformState()).toEqual(platformBefore)

  // A target date is not evidence of activation, a renewal or a service breach.
  const target = panel.locator('[id$="-target_on"]'); await reveal(target); await target.fill('2020-01-01'); await save()
  reviewData = component(await catalogue()).last_result.discovery_review.items.find(row => row.id === firstId).customer_success_review
  expect(reviewData.adoption_state).toBe('limited'); expect(reviewData.renewal_state).toBe('reported_requested')
  await target.fill(answers.target_on); await save()

  // A separate partial process has no inherited customer outcomes or sources.
  await panel.getByRole('button', { name: 'Add customer-service record', exact: true }).click()
  const title = panel.locator('[id$="-title"]'), recordType = panel.locator('[id$="-record_type"]')
  await reveal(title); await title.fill('Independent customer-care process')
  await reveal(recordType); await recordType.selectOption('process')
  const support = panel.locator('[id$="-support"]'); await reveal(support); await support.fill('Proposed self-service help and escalation'); await save()
  stored = component(await catalogue()); const second = stored.draft_inputs.customer_success_register.items[1], secondId = second.id
  expect(second.privacy_state).not.toBe('reported_completed'); expect(second.acceptance_state).not.toBe('reported_accepted'); expect(second.evidence_links ?? []).toEqual([])
  await panel.getByRole('button', { name: 'Add customer-service record', exact: true }).click()
  await reveal(title); await title.fill('Independent proposed service response')
  await reveal(recordType); await recordType.selectOption('service_case')
  const responsePlan = panel.locator('[id$="-response_plan"]'); await reveal(responsePlan); await responsePlan.fill('Proposed clarification; no issue has been observed'); await save()
  stored = component(await catalogue()); const third = stored.draft_inputs.customer_success_register.items[2], thirdId = third.id
  const caseReview = stored.last_result.discovery_review.items.find(row => row.id === thirdId).customer_success_review
  expect(caseReview.issue_state).toBe('unknown'); expect(caseReview.privacy_state).toBe('unknown'); expect(third.evidence_links ?? []).toEqual([])
  await page.reload(); await chooseBuilderComponent(page, 'customer_success')
  const selection = panel.locator('#discovery-selection-customer_success'); await selection.selectOption(secondId)
  await expect(title).toHaveValue('Independent customer-care process'); await expect(recordType).toHaveValue('process')
  await selection.selectOption(thirdId); await expect(recordType).toHaveValue('service_case'); await expect(title).toHaveValue('Independent proposed service response')
  await selection.selectOption(firstId)

  // Expiry and withdrawal ask for review without rewriting other declarations.
  const acceptanceUntil = panel.locator('[id$="-acceptance_until"]'); await reveal(acceptanceUntil); await acceptanceUntil.fill('2020-01-01')
  const acceptanceOn = panel.locator('[id$="-acceptance_on"]'); await reveal(acceptanceOn); await acceptanceOn.fill('2019-01-01'); await save()
  reviewData = component(await catalogue()).last_result.discovery_review.items.find(row => row.id === firstId).customer_success_review
  expect(reviewData.acceptance_expired).toBe(true); expect(reviewData.acceptance_state).toBe('reported_accepted')
  expect(reviewData.activation_state).toBe('reported_active'); expect(reviewData.privacy_state).toBe('reported_completed')
  const acceptance = panel.locator('[id$="-acceptance_state"]'); await reveal(acceptance); await acceptance.selectOption('withdrawn'); await save()
  reviewData = component(await catalogue()).last_result.discovery_review.items.find(row => row.id === firstId).customer_success_review
  expect(reviewData.acceptance_state).toBe('withdrawn'); expect(reviewData.adoption_state).toBe('limited'); expect(reviewData.renewal_state).toBe('reported_requested')

  // Stale reviewed evidence produces an actual atomic 409 and retains the draft.
  await reveal(sources); await sources.getByRole('button', { name: 'Load source records', exact: true }).click()
  await page.route('**/api/v1/venture-builder/foundations', async route => { const response = await route.fetch(), data = await response.json(); data.evidence_options.find(row => row.id === source.id).basis = '0'.repeat(64); await route.fulfill({ response, json: data }) })
  await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click()
  const beforeConflict = component(await catalogue()), historyBefore = await json(await request.get(API + '/v1/venture-builder/components/customer_success/history', { headers }))
  await reveal(title); await title.fill('Unsaved care context survives source conflict'); await form.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(form.getByRole('alert')).toBeVisible(); await expect(title).toHaveValue('Unsaved care context survives source conflict')
  const afterConflict = component(await catalogue())
  expect(afterConflict.draft_inputs).toEqual(beforeConflict.draft_inputs); expect(afterConflict.state.version).toBe(beforeConflict.state.version); expect(afterConflict.last_result).toEqual(beforeConflict.last_result)
  expect(await json(await request.get(API + '/v1/venture-builder/components/customer_success/history', { headers }))).toEqual(historyBefore)
  await page.unroute('**/api/v1/venture-builder/foundations'); await sources.getByRole('button', { name: 'Refresh source records', exact: true }).click()
  await sources.getByRole('button', { name: 'I reviewed the changed source; use this version', exact: true }).click(); await save()
  await reveal(dependencies); await reveal(dependency.locator('input[type="checkbox"]'))
  await page.route('**/api/v1/venture-builder/components', async route => { const response = await route.fetch(), data = await response.json(); schema(data).dependency_options = {}; await route.fulfill({ response, json: data }) })
  await dependencies.getByTestId('customer_success-dependencies-refresh').click()
  await expect(dependencies.getByRole('alert')).toBeVisible(); await expect(dependency.getByRole('checkbox')).toBeChecked(); await expect(dependency.getByRole('checkbox')).toBeDisabled()
  await page.unroute('**/api/v1/venture-builder/components'); await dependencies.getByTestId('customer_success-dependencies-refresh').click(); await expect(dependencies.getByRole('alert')).toHaveCount(0); await save()
  const review = page.getByTestId('customer-success-review').first(); await reveal(review)
  reviewData = component(await catalogue()).last_result.discovery_review.items.find(row => row.id === firstId).customer_success_review
  for (const flag of FALSE_FLAGS) expect(reviewData[flag]).toBe(false)
  for (const hidden of ['customer_onboarding', 'customer_support', 'applied_knowledge', 'source_index_ids']) await expect(review).not.toContainText(hidden)
  const privacyReview = page.getByTestId('customer-success-privacy-' + firstId).first(); await reveal(privacyReview); await privacyReview.scrollIntoViewIfNeeded()
  await expect(privacyReview).toContainText(answers.privacy_observation); await page.screenshot({ path: info.outputPath('customer-care-privacy-' + width + '.png') })
  const issuesReview = page.getByTestId('customer-success-issues-' + firstId).first(); await reveal(issuesReview); await issuesReview.scrollIntoViewIfNeeded()
  await expect(issuesReview).toContainText(answers.service_target); await expect(issuesReview).toContainText(answers.service_observation)
  await page.screenshot({ path: info.outputPath('customer-care-service-' + width + '.png') })
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl')
  await title.scrollIntoViewIfNeeded(); await expect(panel).toContainText('Klantservicedossier toevoegen')
  await page.screenshot({ path: info.outputPath('customer-care-nl-' + width + '.png') })
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  expect(errors).toEqual([]); expect(prohibited).toEqual([])
  expect(conflicts.filter(url => url.endsWith('/customer_success/compose'))).toHaveLength(1)
  expect(await platformState()).toEqual(platformBefore)
  expect((await json(await request.get(API + '/v1/venture-builder/foundations', { headers }))).launch_authorized).toBe(false)
})
