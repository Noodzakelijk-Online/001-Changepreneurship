// @ts-check
import { test, expect } from '@playwright/test'
import { openFoundationTab } from './helpers/builder-navigation.js'

const api = process.env.FOUNDATIONS_API_BASE
test.skip(!api || !['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Requires an isolated local foundations API')

async function openReview(page, request, collectedAt = new Date().toISOString().slice(0, 10)) {
  const name = `sources_${Date.now()}_${Math.floor(Math.random() * 100000)}`
  const registration = await request.post(`${api}/auth/register`, {
    data: { username: name, email: `${name}@example.test`, password: 'Local-Foundation-Evidence9!' },
  })
  expect(registration.status()).toBe(201)
  const { session_token: token } = await registration.json()
  const headers = { Authorization: `Bearer ${token}` }
  const intake = await request.post(`${api}/v1/onboarding/intake`, {
    headers, data: { starting_point: 'clear_idea', answers: { problem: 'Appliance repairs', target_user: 'Local residents' } },
  })
  expect(intake.ok()).toBeTruthy()
  const source = await request.post(`${api}/v1/evidence`, { headers, data: {
    evidence_type: 'document_upload', strength: 'DIRECT',
    description: 'Written operating scope excludes gas appliances', collected_at: collectedAt,
  } })
  expect(source.status()).toBe(201)
  const sourceId = (await source.json()).id
  // Only explicitly isolated loopback API traffic; no production backend.
  await page.route('**/api/**', async route => {
    const url = new URL(route.request().url())
    const response = await route.fetch({ url: `${api}${url.pathname.replace(/^\/api/, '')}${url.search}` })
    await route.fulfill({ response })
  })
  await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
  await page.goto('/venture-builder')
  await openFoundationTab(page)
  const panel = page.getByTestId('venture-foundations')
  await panel.getByRole('button', { name: 'Review foundations' }).click()
  await panel.getByRole('textbox', { name: 'Your current answer', exact: true }).fill('We repair household appliances except gas appliances.')
  await panel.getByLabel('Supporting observations').fill('The scope decision records the boundary and exclusion.')
  await panel.getByLabel('Source or record reference').fill('Scope decision')
  await panel.getByLabel('Observed on').fill(new Date().toISOString().slice(0, 10))
  const review = new Date()
  review.setUTCDate(review.getUTCDate() + 30)
  await panel.getByLabel('Review again on').fill(review.toISOString().slice(0, 10))
  await panel.getByLabel('What does the evidence say?').selectOption('supporting')
  await panel.getByText('Choose source records', { exact: true }).click()
  return { panel, headers, sourceId }
}

for (const width of [1280, 390]) {
  test(`@foundations current evidence selection persists through the real API at ${width}px`, async ({ page, request }, testInfo) => {
    await page.setViewportSize({ width, height: 960 })
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    const { panel, headers, sourceId } = await openReview(page, request)
    await panel.getByRole('checkbox', { name: /Written operating scope excludes gas appliances/ }).check()
    await panel.getByRole('button', { name: 'Save foundation review' }).click()
    await expect(panel).toContainText('1 with current linked sources')
    const saved = await (await request.get(`${api}/v1/venture-builder/foundations`, { headers })).json()
    expect(saved.criteria.find(row => row.id === 'boundary').claim.evidence_links[0].id).toBe(sourceId)
    expect(saved.launch_authorized).toBe(false)
    await page.reload()
    await openFoundationTab(page)
    await panel.getByRole('button', { name: 'Review foundations' }).click()
    await panel.getByLabel('Foundation to review').selectOption('boundary')
    await panel.getByText('Choose source records', { exact: true }).click()
    await expect(panel.getByRole('checkbox', { name: /Written operating scope excludes gas appliances/ })).toBeChecked()
    await expect(panel).toContainText('Their relevance and sufficiency still need your review')
    await panel.screenshot({ path: testInfo.outputPath(`foundation-sources-${width}.png`) })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    expect(errors).toEqual([])
    await panel.getByRole('checkbox', { name: /Written operating scope excludes gas appliances/ }).uncheck()
    await panel.getByRole('button', { name: 'Save foundation review' }).click()
    await expect(panel).toContainText('0 with current linked sources')
    await expect(panel).toContainText('1 of 13 documented')
  })
}

test('@foundations rejected source version retains the report draft and selected reference', async ({ page, request }) => {
  const { panel, headers } = await openReview(page, request)
  const checkbox = panel.getByRole('checkbox', { name: /Written operating scope excludes gas appliances/ })
  await checkbox.check()
  // Alter only the outgoing source version to exercise the real API conflict.
  await page.route('**/v1/venture-builder/foundations/boundary', async route => {
    const body = route.request().postDataJSON()
    body.claim.evidence_links[0].basis = '0'.repeat(64)
    const response = await route.fetch({ url: `${api}/v1/venture-builder/foundations/boundary`, postData: JSON.stringify(body) })
    await route.fulfill({ response })
  })
  await panel.getByRole('button', { name: 'Save foundation review' }).click()
  await expect(panel.getByRole('alert')).toContainText('Selected evidence changed')
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('We repair household appliances except gas appliances.')
  await expect(checkbox).toBeChecked()
  const saved = await (await request.get(`${api}/v1/venture-builder/foundations`, { headers })).json()
  expect(saved.criteria.find(row => row.id === 'boundary').claim).toBeNull()
})

test('@foundations a malformed saved source reference does not crash the review editor', async ({ page, request }) => {
  const { panel } = await openReview(page, request)
  await panel.getByRole('button', { name: 'Save foundation review' }).click()
  await expect(panel).toContainText('1 of 13 documented')
  await page.route('**/v1/venture-builder/foundations', async route => {
    const response = await route.fetch({ url: `${api}/v1/venture-builder/foundations` })
    const body = await response.json()
    const report = body.criteria.find(row => row.id === 'boundary')
    report.claim.evidence_links = [null]
    report.evidence_status = 'unavailable'
    await route.fulfill({ json: body })
  })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await page.reload()
  await openFoundationTab(page)
  await panel.getByRole('button', { name: 'Review foundations' }).click()
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('We repair household appliances except gas appliances.')
  await expect(panel).toContainText('A linked source is no longer available')
  expect(errors).toEqual([])
})

test('@foundations an older source remains selectable and persisted beyond the first page', async ({ page, request }) => {
  test.setTimeout(60000)
  const { panel, headers, sourceId } = await openReview(page, request)
  await panel.getByRole('button', { name: 'Save foundation review' }).click()
  await expect(panel).toContainText('1 of 13 documented')
  for (let number = 0; number < 50; number++) {
    const response = await request.post(`${api}/v1/evidence`, { headers, data: {
      evidence_type: 'document_upload', strength: 'DIRECT', description: `Later scope record ${number}`,
      collected_at: new Date().toISOString().slice(0, 10),
    } })
    expect(response.status()).toBe(201)
  }
  await page.reload()
  await openFoundationTab(page)
  await panel.getByRole('button', { name: 'Review foundations' }).click()
  await panel.getByText('Choose source records', { exact: true }).click()
  const original = panel.getByRole('checkbox', { name: /Written operating scope excludes gas appliances/ })
  await expect(original).toHaveCount(0)
  await panel.getByRole('button', { name: 'Load more source records' }).click()
  await original.check()
  await panel.getByRole('button', { name: 'Save foundation review' }).click()
  await expect(panel).toContainText('1 with current linked sources')
  await expect(original).toBeChecked()
  const result = await (await request.get(`${api}/v1/venture-builder/foundations`, { headers })).json()
  expect(result.criteria.find(row => row.id === 'boundary').claim.evidence_links[0].id).toBe(sourceId)
})

test('@foundations an expired source makes the saved assessment visibly require review', async ({ page, request }) => {
  const { panel } = await openReview(page, request, '2020-01-01')
  await panel.getByRole('checkbox', { name: /Written operating scope excludes gas appliances/ }).check()
  await panel.getByRole('button', { name: 'Save foundation review' }).click()
  await expect(panel).toContainText('0 of 13 documented')
  await expect(panel).toContainText('1 needs review')
  await expect(panel).toContainText('0 with current linked sources')
  await expect(panel).toContainText('A linked source has expired')
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('We repair household appliances except gas appliances.')
})
