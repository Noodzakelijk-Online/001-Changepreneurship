// @ts-check
import { test, expect } from '@playwright/test'
import { chooseBuilderComponent } from './helpers/builder-navigation.js'

const api = process.env.ECONOMICS_API_BASE
test.skip(!api || !['127.0.0.1', 'localhost'].includes(new URL(api).hostname), 'Requires an explicitly configured isolated local API')

for (const width of [1280, 390]) {
  test(`@experiments optional evidence review persists and respects sampling design at ${width}px`, async ({ page, request }, testInfo) => {
    await page.setViewportSize({ width, height: 900 })
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    const username = `experiment_${Date.now()}_${width}`
    const registration = await request.post(`${api}/auth/register`, { data: { username, email: `${username}@example.test`, password: 'Local-Evidence-Example9!' } })
    expect(registration.status()).toBe(201)
    const { session_token: token } = await registration.json()
    const intake = await request.post(`${api}/v1/onboarding/intake`, { headers: { Authorization: `Bearer ${token}` }, data: { starting_point: 'clear_idea', answers: { problem: 'Local service', target_user: 'Local founders' } } })
    expect(intake.ok()).toBeTruthy()
    await page.addInitScript(value => { sessionStorage.setItem('changepreneurship_session_token', value); localStorage.setItem('cp_locale', 'en') }, token)
    await page.goto('/venture-builder')

    await chooseBuilderComponent(page, 'assumptions_evidence')
    const form = page.getByTestId('analysis-form')
    await expect(form.getByLabel('Total observations', { exact: false })).not.toBeVisible()
    await form.getByText('Review a completed test (optional)', { exact: true }).click()
    const design = form.getByLabel('How was this test designed?')
    await expect(design).toHaveValue('')
    for (const [label, value] of [
      ['What is true about this area today?', 'Completed signup test'],
      ['What would good look like in the next stage?', 'Decide what to test next'],
      ['Who is accountable for moving this forward?', 'Founder'],
      ['What must be tested or clarified before relying on this?', 'At least half will sign up'],
      ['Total observations', '100'], ['Observations with the desired outcome', '80'],
      ['Minimum desired outcome', '50'], ['Where are these observations recorded?', 'Synthetic observation register'],
      ['Who was sampled, when', 'One completed signup per sampled adult in our service area this week'],
    ]) await form.getByLabel(label, { exact: false }).fill(value)
    await design.selectOption('exploratory')
    await form.getByRole('button', { name: 'Connect my answers' }).click()
    const result = page.getByTestId('venture-builder-result')
    await expect(result).toContainText('Review the sampling')
    await expect(result).toContainText('Not estimated for this sampling design')
    await expect(result).toContainText('Outcome rates in percent')
    await expect(result).not.toContainText('Amounts in')
    const sourceCaution = result.getByText('The source, observations and sampling design are founder-reported and not independently verified.', { exact: true })
    await expect(sourceCaution).not.toBeVisible()
    await result.getByText('How to read this scenario', { exact: true }).click()
    await expect(sourceCaution).toBeVisible()
    await result.getByText('How to read this scenario', { exact: true }).click()
    await page.reload()

    await chooseBuilderComponent(page, 'assumptions_evidence')
    await expect(form.getByLabel('Total observations', { exact: false })).toHaveValue('100')
    await expect(design).toHaveValue('exploratory')
    await design.selectOption('fixed_random_independent')
    await form.getByRole('button', { name: 'Connect my answers' }).click()
    await expect(result).toContainText('Review the encouraging result')
    await expect(result).not.toContainText('Wilson')
    await expect(result).not.toContainText('source_references')
    await form.getByLabel('Total observations', { exact: false }).fill('1')
    await form.getByLabel('Observations with the desired outcome', { exact: false }).fill('1')
    await form.getByRole('button', { name: 'Connect my answers' }).click()
    await expect(result).toContainText('This test does not resolve whether the target is met')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await result.scrollIntoViewIfNeeded()
    await result.screenshot({ path: testInfo.outputPath(`experiment-result-${width}.png`) })
    await form.getByLabel('Observations with the desired outcome', { exact: false }).fill('2')
    await form.getByRole('button', { name: 'Connect my answers' }).click()
    await expect(result).toContainText('Desired outcomes cannot exceed total observations')
    await expect(result).not.toContainText('Your decision metrics')
    expect(errors).toEqual([])
  })
}
