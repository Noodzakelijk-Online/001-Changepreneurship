// @ts-check
import { test, expect } from '@playwright/test'

test('@visual @landing landing page sells the ecosystem, not the old assessment form', async ({ page }) => {
  await page.goto('/')
  await page.waitForLoadState('networkidle')

  await expect(page.getByRole('heading', { name: 'Changepreneurship' })).toBeVisible()
  await expect(page.getByText(/Venture operating system/i).first()).toBeVisible()
  await expect(page.getByText(/Unlike most tools, Changepreneurship will tell you to pause if your idea is not ready\./i)).toBeVisible()

  await expect(page.getByText('Evidence Ledger').first()).toBeVisible()
  await expect(page.getByText('Venture State').first()).toBeVisible()
  await expect(page.getByText('Action Center').first()).toBeVisible()
  await expect(page.getByText('Phase Gates').first()).toBeVisible()

  await page.getByText('One venture loop, many connected surfaces.').scrollIntoViewIfNeeded()
  await expect(page.getByRole('heading', { name: 'Founder Input' })).toBeVisible()
  await expect(page.getByText('Mind Map').first()).toBeVisible()
  await expect(page.getByText('Value Zone').first()).toBeVisible()
  await expect(page.getByText('Operating Outputs')).toBeVisible()

  await page.getByText('A preview of the cockpit users expect to enter.').scrollIntoViewIfNeeded()
  await expect(page.getByText('Venture ecosystem preview')).toBeVisible()
  await expect(page.getByText(/A guided look at how venture state, evidence, blockers, and next actions work together/i)).toBeVisible()

  await page.getByText('When the founder changes one input, the system shows the ripple.').scrollIntoViewIfNeeded()
  await expect(page.getByText(/Dependent assumptions and gate rules recalculate/i)).toBeVisible()
})

test('@visual @landing landing page remains readable on mobile', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')
  await page.waitForLoadState('networkidle')

  await expect(page.getByRole('heading', { name: 'Changepreneurship' })).toBeVisible()
  await expect(page.getByText(/Living ecosystem for evidence-led ventures/i)).toBeVisible()

  await page.getByText('A preview of the cockpit users expect to enter.').scrollIntoViewIfNeeded()
  await expect(page.getByText('Venture ecosystem preview')).toBeVisible()

  const bodyWidth = await page.evaluate(() => document.documentElement.scrollWidth)
  expect(bodyWidth).toBeLessThanOrEqual(430)
})
