// @ts-check
import { test, expect } from '@playwright/test'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const api = process.env.ECONOMICS_API_BASE
test.skip(!api || !['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Requires an explicitly configured isolated local API')

for (const width of [1280, 390]) {
  test(`@cash cash plan persists and flags immediate shortfalls at ${width}px`, async ({ page, request }, testInfo) => {
    await page.setViewportSize({ width, height: 900 })
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    const username = `cash_${Date.now()}_${width}`
    const registration = await request.post(`${api}/auth/register`, { data: { username, email: `${username}@example.test`, password: 'Local-Cash-Example9!' } })
    expect(registration.status()).toBe(201)
    const { session_token: token } = await registration.json()
    const intake = await request.post(`${api}/v1/onboarding/intake`, { headers: { Authorization: `Bearer ${token}` }, data: { starting_point: 'clear_idea', answers: { problem: 'Local service', target_user: 'Local founders' } } })
    expect(intake.ok()).toBeTruthy()
    await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
    await page.goto('/venture-builder')

    await chooseBuilderComponent(page, 'finance_capital')
    for (const [label, value] of [
      ['What is true about this area today?', 'Planning a local service'],
      ['What would good look like in the next stage?', 'Keep a cash reserve'],
      ['Who is accountable for moving this forward?', 'Founder'],
      ['What must be tested or clarified before relying on this?', 'Receipts arrive on time'],
      ['Which three-letter currency code', 'EUR'], ['Unrestricted cash', '1000'],
      ['Cash expected to be received', '100'], ['Total cash to be paid', '300'],
      ['Additional one-off cash payment', '0'], ['Minimum cash reserve', '200'],
      ['Number of months to plan', '4'],
    ]) await page.getByLabel(label, { exact: false }).fill(value)
    await page.getByRole('button', { name: 'Connect my answers' }).click()
    const result = page.getByTestId('venture-builder-result')
    await expect(result).toContainText('Ending cash is 200 EUR')
    await expect(result).toContainText('No breach within the selected planning period')
    await expect(result).toContainText('4 months; initial payment at month 0')
    await expect(result).not.toContainText('one unit is')
    await page.reload()

    await chooseBuilderComponent(page, 'finance_capital')
    await expect(result).toContainText('Ending cash is 200 EUR')
    for (const [label, value] of [['Unrestricted cash', '150'], ['Additional one-off cash payment', '200'], ['Cash expected to be received', '200'], ['Total cash to be paid', '100'], ['Minimum cash reserve', '100'], ['Number of months to plan', '3']]) {
      await page.getByLabel(label, { exact: false }).fill(value)
    }
    await page.getByRole('button', { name: 'Connect my answers' }).click()
    await expect(result).toContainText('Resolve the immediate cash shortfall')
    await expect(result).toContainText('150 EUR, even if later balances recover')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    const bounds = await page.locator('form').boundingBox()
    expect(bounds.x).toBeGreaterThanOrEqual(0)
    expect(bounds.x + bounds.width).toBeLessThanOrEqual(width)
    await result.scrollIntoViewIfNeeded()
    await page.screenshot({ path: testInfo.outputPath(`cash-${width}.png`), fullPage: true })
    await result.screenshot({ path: testInfo.outputPath(`cash-result-${width}.png`) })
    await page.getByLabel('Cash expected to be received', { exact: false }).fill('NaN')
    await page.getByRole('button', { name: 'Connect my answers' }).click()
    await expect(result).toContainText('Enter a nonnegative number')
    await expect(result).not.toContainText('Your decision metrics')
    expect(errors).toEqual([])
  })
}
