import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent, openFoundationTab } from './helpers/builder-navigation.js'

const API = '/api'
const disposable = process.env.CP_BUILDER_MODULE_QA_DISPOSABLE === 'true'
test.beforeEach(async ({ baseURL }) => {
  if (process.env.CI) expect(disposable, 'CI must explicitly enable the disposable Builder suite').toBe(true)
  test.skip(!disposable, 'Requires the explicitly enabled disposable E2E stack')
  expect(baseURL).toBeTruthy()
  const origin = new URL(baseURL)
  expect(['127.0.0.1', 'localhost', '[::1]', 'frontend-e2e']).toContain(origin.hostname)
  expect(origin.username + origin.password + origin.search + origin.hash).toBe('')
})
test.use({ storageState: { cookies: [], origins: [] } })
const currentAnswer = page => page.getByTestId('analysis-form').getByLabel('What is true about this area today?', { exact: false })
const save = page => page.getByTestId('analysis-form').getByRole('button', { name: 'Connect my answers', exact: true })
const feature = /\/([A-Za-z][A-Za-z0-9]*Kind|LegacyVentureDiscovery|VentureGoals|VentureFoundations)-[^/]+\.js(?:\?|$)/
const featureNames = requests => [...new Set(requests.flatMap(url => feature.exec(url)?.[1] || []))].sort()

async function prepare(page, request, width) {
  const username = 'chunks_' + randomUUID().slice(0, 10)
  const registration = await request.post(API + '/auth/register', { data: { username, email: username + '@example.test', password: 'Synthetic-' + randomUUID() + '!' } })
  expect(registration.status()).toBe(201)
  const { session_token: token } = await registration.json()
  const headers = { Authorization: 'Bearer ' + token }
  expect((await request.post(API + '/v1/onboarding/intake', { headers, data: { starting_point: 'clear_idea', answers: { problem: 'Synthetic resource-loading check', target_user: 'Volunteer coordinators' } } })).status()).toBe(201)
  const catalogue = async () => { const response = await request.get(API + '/v1/venture-builder/components', { headers }); expect(response.status()).toBe(200); return response.json() }
  const before = await catalogue()
  const requests = [], errors = [], writes = [], startupRefreshes = []
  page.on('request', request => {
    if (request.resourceType() === 'script') requests.push(request.url())
    if (/\/api\//.test(request.url()) && !['GET', 'HEAD'].includes(request.method())) {
      // The existing authenticated shell refreshes its venture snapshot once.
      if (new URL(request.url()).pathname === '/api/v1/venture/state/refresh' && request.method() === 'POST') startupRefreshes.push(request.url())
      else writes.push(request.url())
    }
  })
  page.on('pageerror', error => errors.push(error.message))
  await page.setViewportSize({ width, height: 1000 })
  await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
  return { catalogue, before, requests, errors, writes, startupRefreshes }
}

for (const width of [390, 1440]) {
  test(`@builder-modules exhausted recovery stays local and preserves drafts at ${width}px`, async ({ page, request }) => {
    const state = await prepare(page, request, width)
    let attempts = 0
    await page.route(/\/CustomerSuccessKind-[^/]+\.js/, route => { attempts++; return route.abort('failed') })
    await page.goto('/venture-builder')
    await chooseBuilderComponent(page, 'customer_success')
    await currentAnswer(page).fill('Keep this draft even if both code versions fail')
    await page.getByRole('button', { name: 'Retry loading section', exact: true }).click()
    await expect(page.getByText('The recovery version is also unavailable.', { exact: false })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Retry loading section', exact: true })).toHaveCount(0)
    await expect(save(page)).toBeDisabled()
    await page.getByTestId('analysis-form').evaluate(form => form.requestSubmit())
    await chooseBuilderComponent(page, 'venture_identity')
    await expect(save(page)).toBeEnabled()
    await chooseBuilderComponent(page, 'customer_success')
    await expect(currentAnswer(page)).toHaveValue('Keep this draft even if both code versions fail')
    await expect(page.getByText('The recovery version is also unavailable.', { exact: false })).toBeVisible()
    expect(attempts).toBe(2)
    expect(state.writes).toEqual([])
    expect(state.errors).toEqual([])
    expect(await state.catalogue()).toEqual(state.before)
  })

  for (const failedChunk of ['CustomerSuccessKind', 'DiscoveryRegisterShell']) test(`@builder-modules compiled ${failedChunk} retry preserves drafts and source version at ${width}px`, async ({ page, request }, info) => {
    const state = await prepare(page, request, width)
    let attempts = 0
    let unavailableShell
    await page.route(new RegExp('/' + failedChunk + '-[^/]+\\.js(?:\\?.*)?$'), route => {
      attempts++
      // The selected identity kind now shares this shell. Keep its primary URL
      // unavailable across component switches, while allowing the alternate URL.
      if (failedChunk === 'DiscoveryRegisterShell') {
        unavailableShell ||= route.request().url()
        return route.request().url() === unavailableShell ? route.abort('failed') : route.continue()
      }
      return attempts === 1 ? route.abort('failed') : route.continue()
    })
    await page.goto('/venture-builder')
    await expect(page).toHaveTitle(/Changepreneurship/)
    await expect(page.getByTestId('venture-builder-page')).toBeVisible()
    await expect.poll(() => featureNames(state.requests)).toEqual(['VentureIdentityKind'])
    const stages = { generic: [...state.requests] }
    await currentAnswer(page).fill('Generic concept retained while another feature fails')
    await chooseBuilderComponent(page, 'customer_success')
    await expect(page.getByRole('alert').filter({ hasText: 'This section could not be loaded' })).toBeVisible()
    await currentAnswer(page).fill('Customer-care common draft survives network retry')
    await expect(save(page)).toBeDisabled()
    await page.getByTestId('analysis-form').evaluate(form => form.requestSubmit())
    expect(state.writes).toEqual([])
    await page.screenshot({ path: info.outputPath(`module-failure-${failedChunk}-${width}.png`) })
    await chooseBuilderComponent(page, 'venture_identity')
    await expect(currentAnswer(page)).toHaveValue('Generic concept retained while another feature fails')
    await chooseBuilderComponent(page, 'customer_success')
    await page.getByRole('button', { name: 'Retry loading section', exact: true }).click()
    await expect(page.getByTestId('customer_success-register')).toBeVisible()
    await expect(currentAnswer(page)).toHaveValue('Customer-care common draft survives network retry')
    expect(attempts).toBeGreaterThanOrEqual(2)
    await expect(save(page)).toBeEnabled()
    stages.customerCare = [...state.requests]
    const panel = page.getByTestId('customer_success-register')
    await panel.getByRole('button', { name: 'Add customer-service record', exact: true }).click()
    await panel.locator('[id$="-title"]').fill('Unsaved care record survives kind switches')
    const careRequests = state.requests.filter(url => /\/CustomerSuccessKind-/.test(url)).length
    await chooseBuilderComponent(page, 'sales_operations')
    if (failedChunk === 'DiscoveryRegisterShell') {
      // Its primary graph shares the poisoned shell; its own explicit fallback
      // must recover without overwriting the previous component's draft.
      await page.getByRole('button', { name: 'Retry loading section', exact: true }).click()
    }
    await expect(page.getByTestId('sales-register')).toBeVisible()
    stages.sales = [...state.requests]
    await chooseBuilderComponent(page, 'customer_success')
    await expect(panel.locator('[id$="-title"]')).toHaveValue('Unsaved care record survives kind switches')
    expect(state.requests.filter(url => /\/CustomerSuccessKind-/.test(url))).toHaveLength(careRequests)
    expect(featureNames(state.requests)).toEqual(['CustomerSuccessKind', 'SalesKind', 'VentureIdentityKind'])
    expect(await state.catalogue()).toEqual(state.before)
    expect(state.writes).toEqual([])
    expect(state.errors).toEqual([])
    expect(state.startupRefreshes).toHaveLength(1)
    stages.revisit = [...state.requests]
    await info.attach('script-request-stages', { body: JSON.stringify(stages, null, 2), contentType: 'application/json' })
    await page.screenshot({ path: info.outputPath(`module-recovered-${failedChunk}-${width}.png`) })
  })

  test(`@builder-modules late module resolution does not replace the selected component at ${width}px`, async ({ page, request }, info) => {
    const state = await prepare(page, request, width)
    let release
    const delayed = new Promise(resolve => { release = resolve })
    let requested = false
    await page.route(/\/CustomerSuccessKind-[^/]+\.js/, async route => { requested = true; await delayed; await route.continue() })
    await page.goto('/venture-builder')
    await chooseBuilderComponent(page, 'customer_success')
    await expect.poll(() => requested).toBe(true)
    await currentAnswer(page).fill('Draft entered during a delayed module load')
    await expect(save(page)).toBeDisabled()
    await chooseBuilderComponent(page, 'sales_operations')
    await expect(page.getByTestId('sales-register')).toBeVisible()
    const arrival = page.waitForResponse(response => /\/CustomerSuccessKind-/.test(response.url()) && response.ok())
    release(); await arrival
    await expect(page.getByTestId('sales-register')).toBeVisible()
    await expect(page.getByTestId('customer_success-register')).toHaveCount(0)
    await chooseBuilderComponent(page, 'customer_success')
    await expect(page.getByTestId('customer_success-register')).toBeVisible()
    await expect(currentAnswer(page)).toHaveValue('Draft entered during a delayed module load')
    await openFoundationTab(page)
    expect(state.requests.filter(url => /\/VentureFoundations-/.test(url))).toHaveLength(1)
    await page.getByRole('button', { name: 'Review foundations' }).click()
    await page.getByRole('textbox', { name: 'Your current answer', exact: true }).fill('Foundation draft stays mounted across tabs')
    await page.getByRole('tab', { name: 'Components', exact: true }).click()
    await openFoundationTab(page)
    await expect(page.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('Foundation draft stays mounted across tabs')
    expect(state.requests.filter(url => /\/VentureFoundations-/.test(url))).toHaveLength(1)
    expect(state.writes).toEqual([])
    expect(state.errors).toEqual([])
    expect(state.startupRefreshes).toHaveLength(1)
    await page.screenshot({ path: info.outputPath(`foundation-draft-${width}.png`) })
    await test.info().attach('script-requests', { body: JSON.stringify(state.requests, null, 2), contentType: 'application/json' })
  })
}

test('@builder-modules render failure is contained and the alternate module restores the parent draft', async ({ page, request }, info) => {
  const state = await prepare(page, request, 1440)
  let first = true, release
  const delayed = new Promise(resolve => { release = resolve })
  await page.route(/\/CustomerSuccessKind-[^/]+\.js/, async route => {
    if (!first) return route.continue()
    first = false
    const response = await route.fetch()
    const original = await response.text()
    expect(original).toMatch(/\w+ as default/)
    const body = original.replace(/\w+ as default/, '__qaBroken as default') + '\nfunction __qaBroken(){throw new Error("Synthetic section render failure")}\n'
    await delayed
    await route.fulfill({ response, body })
  })
  await page.goto('/venture-builder')
  await chooseBuilderComponent(page, 'customer_success')
  await currentAnswer(page).fill('Parent draft survives a broken child renderer')
  release()
  await expect(page.getByRole('alert').filter({ hasText: 'This section could not be displayed' })).toBeVisible()
  await expect(page.getByTestId('venture-builder-page')).toBeVisible()
  await expect(save(page)).toBeDisabled()
  await page.getByRole('button', { name: 'Retry loading section', exact: true }).click()
  await expect(page.getByTestId('customer_success-register')).toBeVisible()
  await expect(currentAnswer(page)).toHaveValue('Parent draft survives a broken child renderer')
  expect(state.writes).toEqual([])
  expect(state.errors.filter(message => !message.includes('Synthetic section render failure'))).toEqual([])
  await page.screenshot({ path: info.outputPath('render-recovery-desktop.png') })
})

test('@builder-modules a foreign review cannot load an unrelated feature', async ({ page, request }) => {
  const state = await prepare(page, request, 1440)
  await page.route('**/api/v1/venture-builder/components', async route => {
    const response = await route.fetch(), body = await response.json()
    body.components.find(component => component.id === 'venture_identity').last_result = {
      status: 'needs_review', decision: 'Synthetic mismatched projection',
      discovery_review: { kind: 'customer_success', items: [] },
    }
    await route.fulfill({ response, json: body })
  })
  await page.goto('/venture-builder')
  await expect(page.getByRole('alert').filter({ hasText: 'This review does not match the selected section' })).toBeVisible()
  expect(featureNames(state.requests).filter(name => name !== 'VentureIdentityKind')).toEqual([])
  await currentAnswer(page).fill('Generic draft remains available')
  expect(state.writes).toEqual([])
  expect(state.errors).toEqual([])
})
