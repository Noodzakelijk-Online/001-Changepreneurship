// @ts-check
import { test, expect } from '@playwright/test'

// Real routed UI and API client, deterministic HTTP responses. No real account,
// purchase, provider call, or backend readiness is established by this suite.
const snapshot = () => ({
  billing_model: 'attributable_usage',
  account: { balance: '49.975', monthly_spend: '0.025' },
  pricing: { actual_cost_markup: 2.5, credit_value_eur: 0.1 },
  replenishment: { available: false, minimum_credits: 10, maximum_credits: 10000, currency: 'EUR' },
  usage: [{ id: 91, description: 'Recorded test usage', category: 'AI_REASONING', actual_cost_eur_exact: '0.001', actual_cost_eur: 0.001, billed_credits: '0.025', status: 'CHARGED', created_at: '2026-09-06T09:00:00Z' }],
})

async function openBilling(page, respond) {
  await page.addInitScript(() => {
    sessionStorage.setItem('changepreneurship_session_token', 'billing-ui-fixture-only')
  })
  await page.route('**/api/**', async route => {
    const path = new URL(route.request().url()).pathname
    if (path === '/api/auth/verify') return route.fulfill({ json: { user: { id: 991, username: 'billing-fixture', email: 'billing@changepreneurship.test' } } })
    if (path === '/api/v1/onboarding/state') return route.fulfill({ json: { completed: true } })
    if (path === '/api/v1/billing/usage') return respond(route)
    // Fail closed: no shell request or mutation can reach a live backend.
    return route.fulfill({ status: 503, json: { error: 'Unrelated service unavailable in this isolated billing fixture' } })
  })
  await page.goto('/billing?checkout=success')
}

for (const width of [1280, 390]) {
  test(`@phase116 billing failure is not empty usage or inferred pricing at ${width}px`, async ({ page }, testInfo) => {
    await page.setViewportSize({ width, height: 960 })
    await openBilling(page, route => route.fulfill({ status: 500, json: { error: 'Failed to load usage information' } }))
    await expect(page.getByRole('alert').filter({ hasText: 'Unable to load usage information' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Retry usage information' })).toBeEnabled()
    await expect(page.getByText('Pricing rule', { exact: true })).toHaveCount(0)
    await expect(page.getByRole('heading', { name: 'Recent receipts' })).toHaveCount(0)
    await expect(page.getByText('No attributable usage has been charged yet.', { exact: true })).toHaveCount(0)
    await expect(page.getByText(/not configured yet/)).toHaveCount(0)
    await expect(page.getByText(/This link does not confirm payment/)).toBeVisible()
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await page.screenshot({ path: testInfo.outputPath(`billing-unavailable-${width}.png`), fullPage: true })
  })
}

test('@phase116 billing retry clears the error and uses the newly returned exact snapshot', async ({ page }) => {
  let available = false
  await openBilling(page, route => route.fulfill(available ? { json: snapshot() } : { status: 503, json: { error: 'Unavailable' } }))
  const retry = page.getByRole('button', { name: 'Retry usage information' })
  await expect(retry).toBeEnabled()
  available = true
  await retry.click()
  await expect(page.getByText('Recorded test usage', { exact: true })).toBeVisible()
  await expect(page.getByText('49.975 credits', { exact: true })).toBeVisible()
  await expect(page.getByText('Provider cost: €0.001', { exact: true })).toBeVisible()
  await expect(retry).toHaveCount(0)
  await expect(page.getByRole('alert').filter({ hasText: 'Unable to load usage information' })).toHaveCount(0)
})

for (const [name, body] of [
  ['missing payload', null],
  ['missing usage', { ...snapshot(), usage: undefined }],
  ['invalid usage', { ...snapshot(), usage: {} }],
  ['missing pricing', { ...snapshot(), pricing: {} }],
  ['missing account', { ...snapshot(), account: {} }],
  ['invalid checkout availability', { ...snapshot(), replenishment: { available: 'false' } }],
  ['invalid receipt category', { ...snapshot(), usage: [{ ...snapshot().usage[0], category: null }] }],
  ['invalid refund amount', { ...snapshot(), usage: [{ ...snapshot().usage[0], category: 'CREDIT_PURCHASE', reversal_status: 'REVERSED', reversed_credits: {} }] }],
  ['invalid net purchase amount', { ...snapshot(), usage: [{ ...snapshot().usage[0], category: 'CREDIT_PURCHASE', reversal_status: 'REVERSED', net_credited_credits: {} }] }],
]) {
  test(`@phase116 billing rejects a successful HTTP response with ${name}`, async ({ page }) => {
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    await openBilling(page, route => route.fulfill({ json: body }))
    await expect(page.getByRole('button', { name: 'Retry usage information' })).toBeVisible()
    await expect(page.getByText('Pricing rule', { exact: true })).toHaveCount(0)
    await expect(page.getByRole('heading', { name: 'Recent receipts' })).toHaveCount(0)
    expect(errors).toEqual([])
  })
}

test('@phase116 only a valid empty receipt list produces an empty state and zero is retained', async ({ page }) => {
  await openBilling(page, route => route.fulfill({ json: { ...snapshot(), usage: [], account: { balance: 0, monthly_spend: 0 } } }))
  await expect(page.getByText('No receipts to show.', { exact: true })).toBeVisible()
  await expect(page.getByText('0 credits', { exact: true })).toBeVisible()
  await expect(page.getByText('0 credits used', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Retry usage information' })).toHaveCount(0)
})

test('@phase116 a checkout error retains the loaded usage snapshot', async ({ page }) => {
  await openBilling(page, route => route.fulfill({ json: { ...snapshot(), replenishment: { ...snapshot().replenishment, available: true } } }))
  await page.getByRole('button', { name: /Add credits/ }).click()
  await expect(page.getByRole('alert').filter({ hasText: /checkout/i })).toBeVisible()
  await expect(page.getByText('Recorded test usage', { exact: true })).toBeVisible()
  await expect(page.getByText('49.975 credits', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Retry usage information' })).toHaveCount(0)
})
