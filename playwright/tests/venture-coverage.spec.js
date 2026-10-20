// @ts-check
import { test, expect } from '@playwright/test'

const api = process.env.ECONOMICS_API_BASE
test.skip(!api || !['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Requires an explicitly configured isolated local API')

for (const width of [1280, 390]) {
  test(`@coverage component arrangement survives reload and protects stale drafts at ${width}px`, async ({ page, request }, testInfo) => {
    await page.setViewportSize({ width, height: 900 })
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    const username = `coverage_${Date.now()}_${width}`
    const registration = await request.post(`${api}/auth/register`, { data: { username, email: `${username}@example.test`, password: 'Local-Coverage-Example9!' } })
    expect(registration.status()).toBe(201)
    const { session_token: token } = await registration.json()
    const headers = { Authorization: `Bearer ${token}` }
    expect((await request.post(`${api}/v1/onboarding/intake`, { headers, data: { starting_point: 'clear_idea', answers: { problem: 'Local service', target_user: 'Local founders' } } })).ok()).toBeTruthy()
    await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
    await page.goto('/venture-builder')
    const desired = page.getByLabel('What would good look like in the next stage?', { exact: false })
    await desired.fill('Keep my unsaved analysis answer')
    const panel = page.getByTestId('component-coverage')
    await panel.getByRole('button', { name: 'Manage component', exact: true }).click()
    await expect(desired).toBeDisabled()
    await expect(page.locator('#builder-domain')).toBeDisabled()
    const status = panel.getByLabel('How is this component covered?')
    await expect(status.locator('option')).toHaveCount(9)
    await status.selectOption('not_applicable')
    const explanation = panel.getByLabel('Current situation or reason')
    await explanation.fill('')
    await panel.getByRole('button', { name: 'Save component arrangement' }).click()
    await expect(explanation).toHaveAttribute('required', '')
    expect(await explanation.evaluate(element => element.checkValidity())).toBe(false)
    await status.selectOption('outsourced')
    await panel.getByLabel('Accountable owner').fill('Founder with delivery partner')
    await explanation.fill('A partner delivers the service; the founder remains accountable.')
    await panel.getByRole('button', { name: 'Save component arrangement' }).click()
    await expect(panel.getByRole('status')).toContainText('saved')
    await expect(panel).toContainText('Outsourced')
    await expect(desired).toHaveValue('Keep my unsaved analysis answer')
    await expect(desired).toBeEnabled()
    await expect(page.getByLabel('What is true about this area today?', { exact: false })).toHaveValue('A partner delivers the service; the founder remains accountable.')
    page.once('dialog', dialog => dialog.accept()) // Deliberate discard of the separately unsaved analysis.
    await page.reload()
    await expect(panel).toContainText('Founder with delivery partner')
    await panel.getByRole('button', { name: 'Manage component', exact: true }).click()
    await expect(status).toHaveValue('outsourced')
    await panel.getByLabel('Accountable owner').fill('My unsaved owner')
    await expect(panel.getByLabel('Accountable owner')).toHaveValue('My unsaved owner')
    const catalogue = await (await request.get(`${api}/v1/venture-builder/components`, { headers })).json()
    const current = catalogue.components.find(item => item.id === 'venture_identity')
    const remote = await request.put(`${api}/v1/venture-builder/components/venture_identity/coverage`, {
      headers, data: { base_version: current.state.version, applicability: 'planned', accountable_owner: 'Newer saved owner', current_state: 'A newer plan from another editor' },
    })
    expect(remote.status()).toBe(200)
    await panel.getByRole('button', { name: 'Save component arrangement' }).click()
    await expect(panel.getByRole('alert')).toContainText('Venture facts changed')
    await expect(panel.getByLabel('Accountable owner')).toHaveValue('My unsaved owner')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await panel.scrollIntoViewIfNeeded()
    await panel.screenshot({ path: testInfo.outputPath(`coverage-conflict-${width}.png`) })
    await panel.getByRole('button', { name: 'Reload saved version (replaces this draft)' }).click()
    await expect(panel.getByLabel('Accountable owner')).toHaveValue('Newer saved owner')
    await expect(status).toHaveValue('planned')
    await panel.getByRole('button', { name: 'Cancel', exact: true }).click()
    await expect(page.getByLabel('What is true about this area today?', { exact: false })).toHaveValue('A newer plan from another editor')
    // Management reload is not permission to silently rebase older analysis.
    await expect(page.getByRole('button', { name: 'Connect my answers' })).toBeDisabled()
    await page.getByRole('button', { name: 'Reload saved analysis (replaces this draft)' }).click()
    await expect(page.getByRole('button', { name: 'Connect my answers' })).toBeEnabled()
    expect(errors).toEqual([])
  })
}
