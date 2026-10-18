// @ts-check
import { test, expect } from '@playwright/test'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const api = process.env.ECONOMICS_API_BASE
test.skip(!api || !['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Requires an explicitly configured isolated local economics API')

async function openBuilder(page, request) {
  const username = `econ_${Date.now()}_${Math.floor(Math.random() * 10000)}`
  const registration = await request.post(`${api}/auth/register`, {
    data: { username, email: `${username}@example.test`, password: 'Local-Economics-Example9!' },
  })
  expect(registration.status()).toBe(201)
  const { session_token: token } = await registration.json()
  const intake = await request.post(`${api}/v1/onboarding/intake`, {
    headers: { Authorization: `Bearer ${token}` },
    data: { starting_point: 'clear_idea', answers: { problem: 'A local service idea', target_user: 'Local founders' } },
  })
  expect(intake.ok()).toBeTruthy()
  await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
  await page.goto('/venture-builder')
  await expect(page.getByTestId('venture-builder-page')).toBeVisible()

  await chooseBuilderComponent(page, 'economic_model')
}

async function fillScenario(page) {
  for (const [label, value] of [
    ['What is true about this area today?', 'One local service offering'],
    ['What would good look like in the next stage?', 'Cover the monthly costs'],
    ['Who is accountable for moving this forward?', 'Founder'],
    ['What must be tested or clarified before relying on this?', 'Customers will buy 100 sessions'],
    ['What is one unit of this offering', 'service session'],
    ['Which three-letter currency code', 'EUR'],
    ['Selling price per unit', '20'],
    ['Variable cost per unit', '8'],
    ['Total fixed costs', '1000'],
    ['Expected units sold', '100'],
  ]) await page.getByLabel(label, { exact: false }).fill(value)
}

for (const width of [1280, 390]) {
test(`@economics real scenario calculates, changes its recommendation, and resumes at ${width}px`, async ({ page, request }, testInfo) => {
  await page.setViewportSize({ width, height: 900 })
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await openBuilder(page, request)
  await fillScenario(page)
  await page.getByRole('button', { name: 'Connect my answers' }).click()
  const result = page.getByTestId('venture-builder-result')
  await expect(result).toContainText('monthly operating result is 200 EUR')
  await expect(result).toContainText('not verified demand')
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  const formBounds = await page.locator('form').boundingBox()
  const layout = await page.getByTestId('venture-builder-page').evaluate(root =>
    [root.parentElement, root, ...root.querySelectorAll('main, aside, .grid')].map(element => ({
      tag: element.tagName, classes: element.className,
      x: element.getBoundingClientRect().x, width: element.getBoundingClientRect().width,
      scrollWidth: element.scrollWidth, clientWidth: element.clientWidth, scrollLeft: element.scrollLeft,
    })))
  expect(formBounds.x, JSON.stringify(layout)).toBeGreaterThanOrEqual(0)
  expect(formBounds.x + formBounds.width).toBeLessThanOrEqual(width)
  await result.scrollIntoViewIfNeeded()
  await page.screenshot({ path: testInfo.outputPath(`economics-${width}.png`), fullPage: true })
  await page.reload()

  await chooseBuilderComponent(page, 'economic_model')
  await expect(page.getByLabel('Selling price per unit', { exact: false })).toHaveValue('20')
  await expect(result).toContainText('monthly operating result is 200 EUR')
  await page.getByLabel('Selling price per unit', { exact: false }).fill('7')
  await page.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(result).toContainText('Review price and variable costs')
  await expect(result).toContainText('A decision needs your attention')
  await expect(result).not.toContainText('Ready to review')
  await page.getByLabel('Selling price per unit', { exact: false }).fill('NaN')
  await page.getByRole('button', { name: 'Connect my answers' }).click()
  await expect(result).toContainText('Enter a nonnegative number')
  await expect(result).not.toContainText('Your decision metrics')
  expect(errors).toEqual([])
})
}
