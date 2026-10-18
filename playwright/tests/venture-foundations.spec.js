// @ts-check
import { test, expect } from '@playwright/test'
import { openFoundationTab } from './helpers/builder-navigation.js'

const api = process.env.FOUNDATIONS_API_BASE
test.skip(!api || !['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Requires an isolated local foundations API')

async function openVenture(page, request) {
  const username = `foundation_${Date.now()}_${Math.floor(Math.random() * 10000)}`
  const registration = await request.post(`${api}/auth/register`, {
    data: { username, email: `${username}@example.test`, password: 'Local-Foundation-Example9!' },
  })
  expect(registration.status()).toBe(201)
  const { session_token: token } = await registration.json()
  const intake = await request.post(`${api}/v1/onboarding/intake`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { starting_point: 'clear_idea', answers: { problem: 'A repair service', target_user: 'Local residents' } },
  })
  expect(intake.ok()).toBeTruthy()
  await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
  await page.goto('/venture-builder')
  await openFoundationTab(page)
  return token
}

async function fillReport(panel) {
  await panel.getByRole('textbox', { name: 'Your current answer', exact: true }).fill('A local appliance repair service, excluding gas appliances.')
  await panel.getByLabel('Supporting observations').fill('The founder reviewed the written scope and exclusion decision.')
  await panel.getByLabel('Source or record reference').fill('Scope decision in the venture folder')
  await panel.getByLabel('Observed on').fill(new Date().toISOString().slice(0, 10))
  const review = new Date()
  review.setUTCDate(review.getUTCDate() + 30)
  await panel.getByLabel('Review again on').fill(review.toISOString().slice(0, 10))
  await panel.getByLabel('What does the evidence say?').selectOption('supporting')
}

for (const width of [1280, 390]) {
  test(`@foundations founder reports persist, remain reviewable and fit at ${width}px`, async ({ page, request }, testInfo) => {
    await page.setViewportSize({ width, height: 900 })
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    await openVenture(page, request)
    const panel = page.getByTestId('venture-foundations')
    await expect(panel).toContainText('0 of 13 documented')
    await panel.getByRole('button', { name: 'Review foundations' }).click()
    await fillReport(panel)
    await panel.getByRole('button', { name: 'Save foundation review' }).click()
    await expect(panel).toContainText('1 of 13 documented')
    await expect(panel).toContainText('not independent validation')
    await page.reload()
    await openFoundationTab(page)
    await panel.getByRole('button', { name: 'Review foundations' }).click()
    await panel.getByLabel('Foundation to review').selectOption('boundary')
    await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue(/excluding gas appliances/)
    await panel.getByLabel('What does the evidence say?').selectOption('contradicting')
    await panel.getByRole('button', { name: 'Save foundation review' }).click()
    await expect(panel).toContainText('0 of 13 documented')
    await expect(panel).toContainText('1 needs review')
    const bounds = await panel.locator('form').boundingBox()
    expect(bounds.x).toBeGreaterThanOrEqual(0)
    expect(bounds.x + bounds.width).toBeLessThanOrEqual(width)
    await panel.scrollIntoViewIfNeeded()
    await page.screenshot({ path: testInfo.outputPath(`foundations-${width}.png`), fullPage: true })
    await panel.screenshot({ path: testInfo.outputPath(`foundations-panel-${width}.png`) })
    expect(errors).toEqual([])
  })
}

test('@foundations changed facts reject an old editor without losing its draft', async ({ page, request }) => {
  const token = await openVenture(page, request)
  const panel = page.getByTestId('venture-foundations')
  await panel.getByRole('button', { name: 'Review foundations' }).click()
  await fillReport(panel)
  const components = await (await request.get(`${api}/v1/venture-builder/components`, { headers: { Authorization: `Bearer ${token}` } })).json()
  const version = components.components.find(item => item.id === 'venture_identity').state.version
  const changed = await request.put(`${api}/v1/venture-builder/components/venture_identity`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { base_version: version, current_state: 'The venture now also repairs gas appliances.' },
  })
  expect(changed.ok()).toBeTruthy()
  await panel.getByRole('button', { name: 'Save foundation review' }).click()
  await expect(panel.getByRole('alert')).toContainText('Venture facts changed')
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue(/excluding gas appliances/)
  await panel.getByRole('button', { name: 'Reload latest review' }).click()
  await panel.getByText('Connected component facts', { exact: true }).click()
  await expect(panel).toContainText('The venture now also repairs gas appliances.')
})

test('@foundations a pending save blocks editor switching and refresh exposes concurrent facts', async ({ page, request }) => {
  const token = await openVenture(page, request)
  const headers = { Authorization: `Bearer ${token}` }
  const panel = page.getByTestId('venture-foundations')
  await panel.getByRole('button', { name: 'Review foundations' }).click()
  await fillReport(panel)
  let release
  let saved
  const held = new Promise(resolve => { release = resolve })
  const persisted = new Promise(resolve => { saved = resolve })
  await page.route('**/v1/venture-builder/foundations/boundary', async route => {
    const response = await route.fetch()
    saved()
    await held
    await route.fulfill({ response })
  })
  try {
    await panel.getByRole('button', { name: 'Save foundation review' }).click()
    await persisted
    // The focused workflow prevents changing editors while a save is pending.
    await expect(page.getByRole('tab', { name: 'Components', exact: true })).toBeDisabled()
    await expect(panel.getByLabel('Foundation to review')).toBeDisabled()
    await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toBeDisabled()
    // A real concurrent writer can still change facts on this isolated account.
    const catalogue = await (await request.get(`${api}/v1/venture-builder/components`, { headers })).json()
    const component = catalogue.components.find(item => item.id === 'venture_identity')
    const changed = await request.put(`${api}/v1/venture-builder/components/venture_identity`, {
      headers, data: { base_version: component.state.version, current_state: 'The scope now includes gas appliances' },
    })
    expect(changed.status()).toBe(200)
    release()
    await expect(panel.locator('form .animate-spin')).toHaveCount(0)
    await page.getByRole('button', { name: 'Refresh', exact: true }).click()
    await expect(panel).toContainText('0 of 13 documented')
    await expect(panel).toContainText('1 needs review')
    await expect(panel).toContainText('Newer facts are available')
    await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue(/excluding gas appliances/)
    await expect(panel.getByRole('button', { name: 'Save foundation review' })).toBeDisabled()
  } finally { release() }
})
