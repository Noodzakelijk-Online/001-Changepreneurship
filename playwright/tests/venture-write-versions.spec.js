// @ts-check
import { test, expect } from '@playwright/test'

const api = process.env.ECONOMICS_API_BASE
test.skip(!api || !['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Requires isolated local API')

for (const width of [1280, 390]) {
  test(`@writeversions stale analysis keeps its draft and reloads deliberately at ${width}px`, async ({ page, request }, testInfo) => {
    await page.setViewportSize({ width, height: 900 })
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    const username = `versions_${Date.now()}_${width}`
    const registered = await request.post(`${api}/auth/register`, { data: { username, email: `${username}@example.test`, password: 'Local-Versions-Example9!' } })
    expect(registered.status()).toBe(201)
    const { session_token: token } = await registered.json()
    const headers = { Authorization: `Bearer ${token}` }
    expect((await request.post(`${api}/v1/onboarding/intake`, { headers, data: { starting_point: 'clear_idea', answers: { problem: 'Local service', target_user: 'Founders' } } })).ok()).toBeTruthy()
    await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
    await page.goto('/venture-builder')
    const fields = [
      ['What is true about this area today?', 'My unsaved scope'],
      ['What would good look like in the next stage?', 'A small test'],
      ['Who is accountable for moving this forward?', 'Founder'],
      ['What must be tested or clarified before relying on this?', 'Demand'],
    ]
    for (const [label, value] of fields) await page.getByLabel(label, { exact: false }).fill(value)
    const catalogue = await (await request.get(`${api}/v1/venture-builder/components`, { headers })).json()
    const version = catalogue.components.find(row => row.id === 'venture_identity').state.version
    expect((await request.put(`${api}/v1/venture-builder/components/venture_identity`, { headers, data: { base_version: version, current_state: 'Newer saved scope', accountable_owner: 'Newer owner' } })).status()).toBe(200)
    const form = page.getByTestId('analysis-form')
    await page.getByRole('button', { name: 'Connect my answers' }).click()
    await expect(form.getByRole('alert')).toContainText('Venture facts changed')
    await expect(page.getByLabel(fields[0][0], { exact: false })).toHaveValue('My unsaved scope')
    await expect(page.getByTestId('venture-builder-result')).toHaveCount(0)
    await page.route('**/v1/venture-builder/components', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Reload temporarily unavailable' }) }))
    await form.getByRole('button', { name: 'Reload saved analysis (replaces this draft)' }).click()
    await expect(form.getByRole('alert')).toContainText('Reload temporarily unavailable')
    await expect(page.getByLabel(fields[0][0], { exact: false })).toHaveValue('My unsaved scope')
    await page.unroute('**/v1/venture-builder/components')
    await form.scrollIntoViewIfNeeded()
    await form.screenshot({ path: testInfo.outputPath(`analysis-conflict-${width}.png`) })
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await form.getByRole('button', { name: 'Reload saved analysis (replaces this draft)' }).click()
    await expect(page.getByLabel(fields[0][0], { exact: false })).toHaveValue('Newer saved scope')
    for (const [label, value] of fields.slice(1)) await page.getByLabel(label, { exact: false }).fill(value)
    await page.getByRole('button', { name: 'Connect my answers' }).click()
    // Common answers are saved, but an empty identity register is not ready.
    await expect(page.getByTestId('venture-builder-result')).toContainText('A few inputs are still needed')
    await page.getByLabel(fields[1][0], { exact: false }).fill('A second test')
    await page.getByRole('button', { name: 'Connect my answers' }).click()
    await expect(page.getByTestId('venture-builder-result')).toContainText('A few inputs are still needed')
    await page.reload()
    await expect(page.getByLabel(fields[1][0], { exact: false })).toHaveValue('A second test')
    expect(errors).toEqual([])
  })
}
