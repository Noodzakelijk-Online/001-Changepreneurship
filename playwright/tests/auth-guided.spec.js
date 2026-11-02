// @ts-check
import { test, expect } from '@playwright/test'

// Public validation never posts credentials. Real sign-in reuses only the
// canonical disposable E2E founder; no UI registration or provider action.
test.use({ storageState: { cookies: [], origins: [] } })

const credentials = { username: 'demo_full', password: 'DemoFull2024!' }

function trackPageHealth(page) {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => {
    if (message.type() === 'error') errors.push(message.text())
  })
  return errors
}

async function setLocale(page, locale) {
  await page.addInitScript(value => localStorage.setItem('cp_locale', value), locale)
}

for (const locale of ['en', 'nl']) {
  for (const width of [390, 1440]) {
    test(`@auth-overhaul sign-in is clear, keyboard usable and localized at ${width}px (${locale})`, async ({ page }, testInfo) => {
      const errors = trackPageHealth(page)
      await setLocale(page, locale)
      await page.setViewportSize({ width, height: 1000 })
      await page.goto('/login')
      await expect(page).toHaveURL(/\/login$/)
      await expect(page).toHaveTitle(/Changepreneurship/i)
      await expect(page.getByRole('heading', { name: locale === 'nl' ? 'Welkom terug.' : 'Welcome back.' })).toBeVisible()
      await expect(page.locator('.login-page')).toHaveCSS('background-color', 'rgb(245, 247, 249)')
      await expect(page.locator('.login-card')).toHaveCSS('background-color', 'rgb(255, 255, 255)')

      const username = page.getByLabel(locale === 'nl' ? 'Gebruikersnaam of e-mailadres' : 'Username or Email')
      const password = page.getByLabel(locale === 'nl' ? 'Wachtwoord' : 'Password', { exact: true })
      const submit = page.getByRole('button', { name: locale === 'nl' ? 'Inloggen' : 'Sign In', exact: true })
      await submit.click()
      await expect(page.getByRole('alert')).toContainText(locale === 'nl' ? 'Vul je' : 'Enter your')
      await expect(username).toHaveAttribute('aria-invalid', 'true')
      await expect(password).toHaveAttribute('aria-describedby', 'login-error')
      await password.fill('Only-a-local-input-123!')
      const eye = page.locator('.login-eye')
      await expect(eye).toHaveAccessibleName(locale === 'nl' ? 'Wachtwoord tonen' : 'Show password')
      await eye.focus()
      await page.keyboard.press('Enter')
      await expect(password).toHaveAttribute('type', 'text')
      await expect(eye).toHaveAttribute('aria-pressed', 'true')
      await page.keyboard.press('Enter')
      await expect(password).toHaveAttribute('type', 'password')
      for (const control of [username, password, submit, eye]) {
        const box = await control.boundingBox()
        expect(box?.height).toBeGreaterThanOrEqual(44)
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
      await expect(page.locator('vite-error-overlay')).toHaveCount(0)
      expect(errors).toEqual([])
      await page.screenshot({ path: testInfo.outputPath(`login-${locale}-${width}.png`) })
      await page.getByRole('link', { name: locale === 'nl' ? 'Terug naar de website' : 'Back to the website', exact: true }).click()
      await expect(page).toHaveURL(/\/$/)
    })
  }

  test(`@auth-overhaul registration explains existing constraints without submitting invalid data (${locale})`, async ({ page }, testInfo) => {
    const errors = trackPageHealth(page)
    let registrationPosts = 0
    await page.route('**/api/auth/register', async route => {
      registrationPosts += 1
      await route.abort()
    })
    await setLocale(page, locale)
    await page.setViewportSize({ width: 390, height: 844 })
    await page.goto('/')
    await page.getByRole('button', { name: locale === 'nl' ? 'Begin met jouw idee' : 'Start with your idea', exact: true }).first().click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toHaveAttribute('aria-describedby', 'register-dialog-description')
    await expect(dialog.locator('#register-dialog-description')).toBeVisible()
    await expect(page.locator('.auth-overlay')).toHaveCSS('position', 'fixed')
    await expect(dialog).toHaveCSS('background-color', 'rgb(255, 255, 255)')
    const privacy = dialog.getByRole('link', { name: locale === 'nl' ? 'Privacyinformatie' : 'Privacy information', exact: true })
    expect((await privacy.boundingBox())?.height).toBeGreaterThanOrEqual(44)
    const privacyContrast = await privacy.evaluate(element => {
      const luminance = value => {
        const channels = value.match(/[\d.]+/g).slice(0, 3).map(Number).map(channel => {
          const normalized = channel / 255
          return normalized <= 0.04045 ? normalized / 12.92 : ((normalized + 0.055) / 1.055) ** 2.4
        })
        return channels[0] * 0.2126 + channels[1] * 0.7152 + channels[2] * 0.0722
      }
      const foreground = luminance(getComputedStyle(element).color)
      const background = luminance(getComputedStyle(element.closest('[role="dialog"]')).backgroundColor)
      return { ratio: (Math.max(foreground, background) + 0.05) / (Math.min(foreground, background) + 0.05), color: getComputedStyle(element).color, background: getComputedStyle(element.closest('[role="dialog"]')).backgroundColor }
    })
    expect(privacyContrast.ratio, 'privacy information remains readable on the white authentication surface').toBeGreaterThanOrEqual(4.5)
    await testInfo.attach('privacy-contrast.json', { body: JSON.stringify(privacyContrast), contentType: 'application/json' })
    expect((await dialog.getByRole('button', { name: locale === 'nl' ? 'Dialoogvenster sluiten' : 'Close dialog', exact: true }).boundingBox())?.height).toBeGreaterThanOrEqual(44)
    await expect(dialog.getByRole('heading')).toHaveText(locale === 'nl' ? 'Account aanmaken' : 'Create your account')
    await dialog.getByRole('button', { name: locale === 'nl' ? 'Account aanmaken' : 'Create account', exact: true }).click()
    await expect(dialog.locator('input[aria-invalid="true"]')).toHaveCount(4)
    await expect(dialog.locator('input[name="username"]')).toBeFocused()
    await expect(dialog.locator('#register-password-hint')).toContainText('8')
    await dialog.locator('input[name="username"]').fill('ab')
    await dialog.locator('input[name="email"]').fill('not-an-email')
    await dialog.locator('input[name="password"]').fill('abcdefgh')
    await dialog.locator('input[name="confirmPassword"]').fill('different')
    await dialog.getByRole('button', { name: locale === 'nl' ? 'Account aanmaken' : 'Create account', exact: true }).click()
    await expect(dialog.locator('input[aria-invalid="true"]')).toHaveCount(4)
    await expect(dialog.locator('input[name="username"]')).toBeFocused()
    expect(registrationPosts).toBe(0)
    await page.screenshot({ path: testInfo.outputPath(`register-errors-${locale}-390.png`) })
    await dialog.getByRole('button', { name: locale === 'nl' ? 'Inloggen' : 'Sign in', exact: true }).click()
    await expect(dialog.locator('input[name="confirmPassword"]')).toHaveCount(0)
    await expect(dialog.getByRole('button', { name: locale === 'nl' ? 'Dialoogvenster sluiten' : 'Close dialog', exact: true })).toBeFocused()
    await page.keyboard.press('Escape')
    await expect(dialog).toHaveCount(0)
    await expect(page.locator('main')).toHaveJSProperty('inert', false)
    expect(errors).toEqual([])
  })

  test(`@auth-overhaul registration validates the normalized username before any request (${locale})`, async ({ page }) => {
    let registrationPosts = 0
    await page.route('**/api/auth/register', async route => { registrationPosts += 1; await route.abort() })
    await setLocale(page, locale)
    await page.goto('/')
    await page.getByRole('button', { name: locale === 'nl' ? 'Begin met jouw idee' : 'Start with your idea', exact: true }).first().click()
    const dialog = page.getByRole('dialog')
    await dialog.locator('input[name="username"]').fill(' a ')
    await dialog.locator('input[name="email"]').fill('normalized-fixture@changepreneurship.test')
    await dialog.locator('input[name="password"]').fill('InputOnly2026!')
    await dialog.locator('input[name="confirmPassword"]').fill('InputOnly2026!')
    await dialog.getByRole('button', { name: locale === 'nl' ? 'Account aanmaken' : 'Create account', exact: true }).click()
    await expect(dialog.locator('input[name="username"]')).toHaveAttribute('aria-invalid', 'true')
    await expect(dialog.locator('input[name="username"]')).toBeFocused()
    expect(registrationPosts).toBe(0)
  })
}

test('@auth-overhaul successful modal login enters the real guarded app; visiting the website stays public', async ({ page, baseURL }, testInfo) => {
  // These fixture credentials must never be sent to a remote deployment.
  expect(['127.0.0.1', 'localhost', 'frontend-e2e']).toContain(new URL(baseURL).hostname)
  const errors = trackPageHealth(page)
  const requestFailures = []
  page.on('requestfailed', request => requestFailures.push({ path: new URL(request.url()).pathname, error: request.failure()?.errorText }))
  page.on('response', response => {
    if (response.status() >= 400) requestFailures.push({ path: new URL(response.url()).pathname, status: response.status() })
  })
  await setLocale(page, 'en')
  await page.goto('/')
  await page.getByRole('button', { name: 'Sign in', exact: true }).click()
  const dialog = page.getByRole('dialog')
  await dialog.getByLabel('Username or Email').fill(credentials.username)
  await dialog.getByLabel('Password', { exact: true }).fill(credentials.password)
  const responsePromise = page.waitForResponse(response => response.url().endsWith('/api/auth/login') && response.request().method() === 'POST')
  await dialog.getByRole('button', { name: 'Sign In', exact: true }).click()
  expect((await responsePromise).status()).toBe(200)
  await expect(page).toHaveURL(/\/dashboard$/)
  await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await expect(page.locator('vite-error-overlay')).toHaveCount(0)
  // A hard browser navigation aborts in-flight assessment reads. Capture the
  // finished initial app state before checking a fresh public-page visit.
  await page.waitForLoadState('networkidle')
  await page.screenshot({ path: testInfo.outputPath('modal-login-dashboard.png') })
  await page.goto('/')
  await expect(page).toHaveURL(/\/$/)
  await expect(page.getByRole('navigation').getByRole('link', { name: 'Dashboard', exact: true })).toBeVisible()
  expect(errors, JSON.stringify(requestFailures)).toEqual([])
})

for (const entry of ['page', 'modal']) {
  test(`@auth-overhaul ${entry} sign-in preserves inputs and allows retry after a service outage`, async ({ page }, testInfo) => {
    let loginPosts = 0
    await setLocale(page, 'en')
    await page.setViewportSize({ width: 390, height: 844 })
    await page.route('**/api/auth/login', async route => {
      loginPosts += 1
      await route.fulfill({
        status: 503,
        contentType: 'application/json',
        body: JSON.stringify({ error: 'QA sign-in is temporarily unavailable.' }),
      })
    })
    await page.goto(entry === 'page' ? '/login' : '/')
    if (entry === 'modal') {
      await page.getByRole('button', { name: 'Start with your idea', exact: true }).first().click()
      await page.getByRole('dialog').getByRole('button', { name: 'Sign In', exact: true }).click()
    }
    const surface = entry === 'page' ? page.locator('.login-card') : page.getByRole('dialog')
    const username = surface.getByLabel('Username or Email')
    const password = surface.getByLabel('Password', { exact: true })
    const submit = surface.getByRole('button', { name: 'Sign In', exact: true })
    await username.fill('local_service_outage_probe')
    await password.fill('Input-only-password-2026!')
    await submit.click()
    await expect(surface.getByRole('alert')).toContainText('QA sign-in is temporarily unavailable.')
    await expect(username).toHaveValue('local_service_outage_probe')
    await expect(password).toHaveValue('Input-only-password-2026!')
    await expect(submit).toBeEnabled()
    expect(loginPosts).toBe(1)
    await expect(page).toHaveURL(entry === 'page' ? /\/login$/ : /\/$/)
    await page.screenshot({ path: testInfo.outputPath(`login-outage-${entry}-390.png`) })
  })
}
