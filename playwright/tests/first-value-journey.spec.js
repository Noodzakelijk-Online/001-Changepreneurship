/**
 * Real first-value acceptance, using only unique synthetic founders.
 * Opt in with CP_FIRST_VALUE_QA_DISPOSABLE=true on an isolated loopback or
 * frontend-e2e stack. API traffic uses that frontend's configured /api proxy.
 * No seeded auth, injected tokens, mocked success, provider calls or cleanup
 * deletion: dispose of the dedicated stack after collecting the evidence.
 */
import { test, expect } from '@playwright/test'
import { randomUUID } from 'node:crypto'
import { chooseBuilderComponent, openFoundationTab } from './helpers/builder-navigation.js'

test.use({ storageState: { cookies: [], origins: [] } })
test.describe.configure({ mode: 'serial' })

const enabled = process.env.CP_FIRST_VALUE_QA_DISPOSABLE === 'true'
const allowedHosts = new Set(['127.0.0.1', 'localhost', '[::1]', 'frontend-e2e'])
const componentId = 'venture_identity'
const fields = [
  'What is true about this area today?',
  'What would good look like in the next stage?',
  'Who is accountable for moving this forward?',
  'What must be tested or clarified before relying on this?',
]
const answers = [
  'Synthetic QA: local repair support excludes gas appliances.',
  'Review three customer conversations before choosing a pilot.',
  'The synthetic founder owns the next scope review.',
  'Customer demand remains unvalidated; no commercial claim is made.',
]

async function readOwned(page, path) {
  // Observe the session created by the real UI. Never insert or replace it.
  const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  expect(token, 'Real UI authentication must supply a session').toBeTruthy()
  const response = await page.request.get(path, { headers: { Authorization: `Bearer ${token}` } })
  expect(response.ok(), `${path} returned ${response.status()}`).toBe(true)
  return response.json()
}

async function capture(page, testInfo, name, width) {
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  await expect(page.getByRole('heading', { level: 1 }).first()).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth), `${name}: no horizontal overflow`).toBeLessThanOrEqual(width)
  const path = testInfo.outputPath(`${name}-${width}.png`)
  await page.screenshot({ path, fullPage: false, animations: 'disabled' })
  await testInfo.attach(name, { path, contentType: 'image/png' })
}

async function reviewPanel(page) {
  await openFoundationTab(page)
  const panel = page.getByTestId('venture-foundations')
  await panel.getByRole('button', { name: 'Review foundations', exact: true }).click()
  await panel.getByLabel('Foundation to review', { exact: false }).selectOption('boundary')
  return panel
}

for (const width of [390, 768, 1440]) {
  test(`@first-value public registration, saved venture and evidence survive sign-out at ${width}px`, async ({ page, baseURL }, testInfo) => {
    if (process.env.CI) expect(enabled, 'CI must explicitly enable its isolated synthetic-account acceptance; missing opt-in is not a passing skip').toBe(true)
    test.skip(!enabled, 'Requires explicit CP_FIRST_VALUE_QA_DISPOSABLE=true; creates synthetic accounts.')
    test.setTimeout(120_000)
    expect(baseURL, 'Configure an isolated frontend baseURL').toBeTruthy()
    const origin = new URL(baseURL)
    expect(allowedHosts.has(origin.hostname), 'Synthetic accounts must never reach a remote deployment').toBe(true)
    expect(origin.username + origin.password + origin.search + origin.hash).toBe('')

    const username = `first_value_${randomUUID().replaceAll('-', '').slice(0, 16)}`
    const password = `QA-Only-${randomUUID()}!`
    const today = new Date().toISOString().slice(0, 10)
    const reviewDate = new Date()
    reviewDate.setUTCDate(reviewDate.getUTCDate() + 30)
    const description = `Synthetic scope record ${username}: repairs exclude gas appliances.`
    const foundationStatement = 'The synthetic repair service excludes gas appliances.'
    const pageErrors = []
    const consoleErrors = []
    const prohibited = []
    page.on('pageerror', error => pageErrors.push(error.message))
    page.on('console', message => { if (message.type() === 'error') consoleErrors.push(message.text()) })
    // Prevent accidental external or metered activity before it reaches a server.
    await page.route('**/*', async route => {
      const request = route.request()
      const url = new URL(request.url())
      const dangerous = /\/api\/(?:ai\/|.*(?:checkout|\/execute(?:\/|$)|\/insights(?:\/|$)))/i.test(url.pathname)
        || (request.method() !== 'GET' && /\/api\/v1\/consent\/grant$/.test(url.pathname))
      if (url.origin !== origin.origin || dangerous) {
        prohibited.push({ method: request.method(), path: url.pathname })
        await route.abort('blockedbyclient')
        return
      }
      await route.continue()
    })
    await page.addInitScript(() => localStorage.setItem('cp_locale', 'en'))
    await page.setViewportSize({ width, height: 1000 })

    await test.step('Read public privacy information before creating an account', async () => {
      await page.goto('/')
      await expect(page).toHaveTitle(/Changepreneurship/i)
      const noticeLink = page.locator('a[href="/privacy-notice"]').first()
      await expect(noticeLink).toBeVisible()
      await noticeLink.click()
      await expect(page).toHaveURL(/\/privacy-notice$/)
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Your data, your choices.')
      await expect(page.getByRole('heading', { level: 1 })).toBeInViewport()
      await expect(page.getByRole('heading', { level: 1 })).toBeFocused()
      await page.getByRole('button', { name: 'NL', exact: true }).click()
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Je gegevens, jouw keuzes.')
      await expect(page.getByRole('button', { name: 'NL', exact: true })).toBeFocused()
      await page.getByRole('button', { name: 'EN', exact: true }).click()
      await expect(page.getByRole('heading', { level: 1 })).toHaveText('Your data, your choices.')
      await expect(page.getByRole('button', { name: 'EN', exact: true })).toBeFocused()
      await expect(page.getByText('Privacy information', { exact: true })).toBeVisible()
      expect(await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))).toBeNull()
      await capture(page, testInfo, 'public-privacy', width)
    })

    await test.step('Register through the public form and enter real onboarding', async () => {
      await page.goto('/')
      await page.getByRole('button', { name: 'Start with your idea', exact: true }).first().click()
      const dialog = page.getByRole('dialog')
      await expect(dialog.locator('a[href="/privacy-notice"]')).toBeVisible()
      await dialog.locator('input[name="username"]').fill(username)
      await dialog.locator('input[name="email"]').fill(`${username}@example.test`)
      await dialog.locator('input[name="password"]').fill(password)
      await dialog.locator('input[name="confirmPassword"]').fill(password)
      await dialog.getByRole('checkbox', { name: 'I accept the Terms of Service and acknowledge the Privacy Notice.' }).check()
      const registered = page.waitForResponse(response => new URL(response.url()).pathname === '/api/auth/register' && response.request().method() === 'POST')
      await dialog.getByRole('button', { name: 'Create account', exact: true }).click()
      const registration = await registered
      expect(registration.status()).toBe(201)
      expect((await registration.json()).user.username).toBe(username)
      await expect(page).toHaveURL(/\/onboarding$/)
      expect((await readOwned(page, '/api/v1/onboarding/state')).completed).toBe(false)
    })

    await test.step('Review seven intake answers and persist them through the interface', async () => {
      await page.locator('.cp-onboarding-primary').click()
      await page.locator('input[name="starting-point"][value="vague_idea"]').check()
      await page.locator('.cp-onboarding-primary').click()
      const values = [
        ['fill', answers[0]],
        ['fill', 'Local residents who need a clearly bounded appliance repair service.'],
        ['selectOption', 'customerConversations'],
        ['selectOption', 'sixPlusMonths'],
        ['selectOption', 'fifteenPlusHours'],
        ['fill', 'Investing time before validating customer demand.'],
        ['selectOption', 'no'],
      ]
      for (const [operation, value] of values) {
        await page.locator('.cp-onboarding-input')[operation](value)
        await page.locator('.cp-onboarding-primary').click()
      }
      await expect(page.locator('.cp-onboarding-review')).toContainText(answers[0])
      await expect(page.locator('.cp-onboarding-review dl > div')).toHaveCount(7)
      await capture(page, testInfo, 'intake-review', width)
      const saved = page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/onboarding/intake' && response.request().method() === 'POST')
      await page.locator('.cp-onboarding-primary').click()
      expect((await saved).status()).toBe(201)
      await expect(page).not.toHaveURL(/\/onboarding$/)
      const state = await readOwned(page, '/api/v1/onboarding/state')
      expect(state.completed).toBe(true)
      expect(state.snapshot.problem_statement).toBe(answers[0])
    })

    await test.step('Save a real component, then create an evidence record through the interface', async () => {
      await page.goto('/venture-builder')
      await chooseBuilderComponent(page, componentId)
      const form = page.getByTestId('analysis-form')
      for (let index = 0; index < fields.length; index++) await form.getByLabel(fields[index], { exact: false }).fill(answers[index])
      const saved = page.waitForResponse(response => new URL(response.url()).pathname.endsWith(`/components/${componentId}/compose`) && response.request().method() === 'POST')
      await form.getByRole('button', { name: 'Connect my answers', exact: true }).click()
      expect((await saved).status()).toBe(200)
      await expect(page.getByTestId('venture-builder-result')).toBeVisible()
      const components = await readOwned(page, '/api/v1/venture-builder/components')
      expect(components.components.find(item => item.id === componentId).draft_inputs.current_state).toBe(answers[0])
      await capture(page, testInfo, 'saved-component', width)

      await page.goto('/evidence-ledger')
      await page.getByRole('button', { name: 'Add Evidence', exact: true }).click()
      await page.locator('#evidence-type').selectOption('document_upload')
      await page.locator('#evidence-strength').selectOption('DIRECT')
      await page.locator('#evidence-description').fill(description)
      await page.locator('#evidence-collected-at').fill(today)
      const recorded = page.waitForResponse(response => new URL(response.url()).pathname === '/api/v1/evidence' && response.request().method() === 'POST')
      await page.locator('form').filter({ has: page.locator('#evidence-description') }).getByRole('button', { name: 'Add Evidence', exact: true }).click()
      const response = await recorded
      expect(response.status()).toBe(201)
      const source = await response.json()
      expect(source.id).toBeTruthy()
      await expect(page.locator('#evidence-description')).toHaveCount(0)
      await expect(page.getByText(description, { exact: true })).toBeVisible()

      await page.goto('/venture-builder')
      const panel = await reviewPanel(page)
      await panel.getByRole('textbox', { name: 'Your current answer', exact: true }).fill(foundationStatement)
      await panel.getByLabel('Supporting observations').fill('The synthetic scope record documents one boundary; customer demand remains unvalidated.')
      await panel.getByLabel('Source or record reference').fill(`Synthetic QA scope ${username}`)
      await panel.getByLabel('Observed on').fill(today)
      await panel.getByLabel('Review again on').fill(reviewDate.toISOString().slice(0, 10))
      await panel.getByLabel('What does the evidence say?').selectOption('supporting')
      await panel.getByText('Choose source records', { exact: true }).click()
      await panel.getByRole('checkbox', { name: new RegExp(description.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')) }).check()
      await panel.getByRole('button', { name: 'Save foundation review', exact: true }).click()
      await expect(panel.locator('#foundation-draft-status')).toHaveText('No unsaved foundation changes.')
      const foundations = await readOwned(page, '/api/v1/venture-builder/foundations')
      const boundary = foundations.criteria.find(item => item.id === 'boundary')
      expect(boundary.claim.statement).toBe(foundationStatement)
      expect(boundary.claim.evidence_links.some(link => link.id === source.id)).toBe(true)
      expect(foundations.launch_authorized).toBe(false)
      await capture(page, testInfo, 'saved-evidence-review', width)
    })

    await test.step('Sign out and sign back in without injected authentication or reconstructed drafts', async () => {
      const toggle = page.getByRole('button', { name: 'Open navigation', exact: true })
      if (await toggle.isVisible()) await toggle.click()
      const navigation = page.getByRole('navigation', { name: 'Main navigation', exact: true }).filter({ visible: true })
      await navigation.locator('.cp-account-menu summary').click()
      const signedOut = page.waitForResponse(response => new URL(response.url()).pathname === '/api/auth/logout' && response.request().method() === 'POST')
      await navigation.getByRole('button', { name: 'Sign out', exact: true }).click()
      expect((await signedOut).ok()).toBe(true)
      await expect.poll(() => page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))).toBeNull()
      await page.goto('/login')
      await page.getByLabel('Username or Email', { exact: true }).fill(username)
      await page.getByLabel('Password', { exact: true }).fill(password)
      const signedIn = page.waitForResponse(response => new URL(response.url()).pathname === '/api/auth/login' && response.request().method() === 'POST')
      await page.getByRole('button', { name: 'Sign In', exact: true }).click()
      expect((await signedIn).ok()).toBe(true)
      await expect(page).toHaveURL(/\/dashboard$/)
      await expect(page.locator('.cp-next-step a')).toBeVisible()
      await expect(page.locator('#dashboard-next-title')).not.toHaveText('We are checking your progress')
      await capture(page, testInfo, 'recovered-next-step', width)
      await page.goto('/venture-builder')
      await chooseBuilderComponent(page, componentId)
      const form = page.getByTestId('analysis-form')
      for (let index = 0; index < fields.length; index++) await expect(form.getByLabel(fields[index], { exact: false })).toHaveValue(answers[index])
      await expect(page.getByTestId('venture-builder-result')).toBeVisible()
      const panel = await reviewPanel(page)
      await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue(foundationStatement)
      await panel.getByText('Choose source records', { exact: true }).click()
      await expect(panel.getByRole('checkbox', { name: new RegExp(description.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')) })).toBeChecked()
      await capture(page, testInfo, 'recovered-component-review', width)
    })

    expect(prohibited, 'No external, metered, consent-grant or action-execution traffic').toEqual([])
    expect(pageErrors).toEqual([])
    expect(consoleErrors).toEqual([])
  })
}
