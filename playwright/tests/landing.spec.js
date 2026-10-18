// @ts-check
import { test, expect } from '@playwright/test'

async function useDutchLocale(page) {
  await page.addInitScript(() => localStorage.setItem('cp_locale', 'nl'))
}

for (const width of [1440, 390]) {
  test(`@landing @public-overhaul four components and honest FAQs work at ${width}px`, async ({ page }, testInfo) => {
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
    await useDutchLocale(page)
    await page.setViewportSize({ width, height: width === 390 ? 844 : 1000 })
    await page.goto('/')
    await expect(page).toHaveTitle(/Changepreneurship/i)
    await expect(page.getByRole('heading', { level: 1 })).toContainText('Venture-building')
    await page.screenshot({ path: testInfo.outputPath(`landing-${width}.png`) })
    for (const [name, question] of [
      ['Klant', 'Voor wie los je een probleem op?'],
      ['Aanbod', 'Wat maakt jouw oplossing waardevol?'],
      ['Verdienmodel', 'Hoe wordt jouw venture financieel houdbaar?'],
      ['Volgende stap', 'Welke aanname ga je als eerste onderzoeken?'],
    ]) {
      const node = page.getByRole('button', { name, exact: true })
      await node.click()
      await expect(node).toHaveAttribute('aria-pressed', 'true')
      await expect(page.locator('#venture-explanation')).toContainText(question)
    }
    const faq = page.locator('details').filter({ has: page.locator('summary', { hasText: 'Wat kost het gebruik?' }) })
    await faq.locator('summary').click()
    await expect(faq).toHaveAttribute('open', '')
    await expect(faq).toContainText('prepaid credits')
    await expect(faq).toContainText('toestemming')
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    await expect(page.locator('vite-error-overlay')).toHaveCount(0)
    expect(errors).toEqual([])
    await page.screenshot({ path: testInfo.outputPath(`landing-faq-${width}.png`) })
  })
}

test('@smoke @visual @landing visitors can explore connected venture choices without an account', async ({ page }) => {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  await useDutchLocale(page)
  await page.goto('/')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('Venture-building')
  await expect(page.getByRole('heading', { level: 1 })).toContainText('simplified.')
  const offer = page.getByRole('button', { name: 'Aanbod', exact: true })
  await offer.click()
  await expect(offer).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('#venture-explanation')).toContainText('Wat maakt jouw oplossing waardevol?')
  await page.getByRole('button', { name: 'Verdienmodel', exact: true }).click()
  await expect(page.locator('#venture-explanation')).toContainText('Hoe wordt jouw venture financieel houdbaar?')
  await page.getByRole('link', { name: 'Ontdek hoe het werkt' }).click()
  await expect(page).toHaveURL(/#zo-werkt-het$/)
  await expect(page.getByRole('heading', { name: 'Vertel waar je staat.' })).toBeVisible()
  expect(errors).toEqual([])
})

test('@smoke @landing start and login use existing authentication, and Escape closes the dialog', async ({ page }) => {
  await useDutchLocale(page)
  await page.goto('/')
  await page.getByRole('button', { name: 'Begin met jouw idee', exact: true }).first().click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(page.getByRole('dialog').getByRole('heading')).toHaveCSS('font-size', '30px')
  await expect(page.locator('input[name="confirmPassword"]')).toBeVisible()
  await page.keyboard.press('Escape')
  await expect(page.getByRole('dialog')).toHaveCount(0)
  await page.getByRole('button', { name: 'Inloggen', exact: true }).click()
  await expect(page.getByRole('dialog')).toBeVisible()
  await expect(page.locator('input[name="confirmPassword"]')).toHaveCount(0)
})

test('@smoke @landing questions reveal honest cost and readiness boundaries', async ({ page }) => {
  await useDutchLocale(page)
  await page.goto('/')
  await page.getByText('Wat kost het gebruik?', { exact: true }).click()
  await expect(page.getByText(/Optionele AI-inzichten gebruiken prepaid credits/)).toBeVisible()
  await page.getByText('Wat als mijn idee nog niet klaar is?', { exact: true }).click()
  await expect(page.getByText(/Verdergaan is niet altijd de beste volgende stap/)).toBeVisible()
})

test('@smoke @landing public language switch persists and carries into authentication', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/')

  const english = page.getByRole('button', { name: 'English' })
  const dutch = page.getByRole('button', { name: 'Nederlands' })
  await expect(english).toHaveAttribute('aria-pressed', 'true')
  await dutch.click()
  await expect(dutch).toHaveAttribute('aria-pressed', 'true')
  await expect(page.locator('html')).toHaveAttribute('lang', 'nl')
  await expect(page.locator('.cp-lead')).toContainText('Van een idee naar een onderbouwde volgende stap.')
  await expect.poll(() => page.evaluate(() => localStorage.getItem('cp_locale'))).toBe('nl')

  await page.reload()
  await expect(page.locator('.cp-lead')).toContainText('Van een idee naar een onderbouwde volgende stap.')
  await page.getByRole('button', { name: 'Begin met jouw idee', exact: true }).first().click()
  const dialog = page.getByRole('dialog')
  await expect(dialog).toBeVisible()
  await expect(dialog.getByRole('heading', { name: 'Begin met jouw idee.' })).toBeVisible()
  await expect(page.locator('.auth-overlay')).toHaveAttribute('lang', 'nl')
  await expect(page.locator('input[name="confirmPassword"]')).toBeVisible()

  // The same visible language control remains available in the modal and
  // updates the page and auth copy without closing or resetting the form.
  await dialog.locator('#auth-language').selectOption('en')
  await expect(page.locator('.cp-lead')).toContainText('From idea to an evidence-informed next step.')
  await expect(page.locator('.auth-overlay')).toHaveAttribute('lang', 'en')
  await expect(dialog.getByRole('heading', { name: 'Start with your idea.' })).toBeVisible()
  await dialog.locator('#auth-language').selectOption('nl')
  await expect(dialog.getByRole('heading', { name: 'Begin met jouw idee.' })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('@smoke @landing public privacy notice stays bilingual and explicit while owner facts are unconfirmed', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await useDutchLocale(page)
  await page.goto('/privacy-notice')

  await expect(page.locator('html')).toHaveAttribute('lang', 'nl')
  await expect(page.getByRole('heading', { level: 1, name: 'Je gegevens, jouw keuzes.' })).toBeVisible()
  await expect(page.getByText(/Dit is nog geen afgeronde privacyverklaring voor productie/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Verantwoordelijke en contact' })).toBeVisible()
  await expect(page.getByText('Nog niet bevestigd door de beheerder.', { exact: true })).toHaveCount(2)

  await page.getByRole('button', { name: 'EN', exact: true }).click()
  await expect(page.locator('html')).toHaveAttribute('lang', 'en')
  await expect(page.getByRole('heading', { level: 1, name: 'Your data, your choices.' })).toBeVisible()
  await expect(page.getByText(/This is not yet a completed production privacy notice/)).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Controller and contact' })).toBeVisible()
  await expect(page.getByText('Not yet confirmed by the operator.', { exact: true })).toHaveCount(2)
  await expect(page.locator('a[href^="mailto:"]')).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390)
})

test('@smoke @landing mobile menu leads keyboard users into its links', async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 })
  await useDutchLocale(page)
  await page.goto('/')
  const menu = page.getByRole('button', { name: 'Menu openen' })
  await menu.focus()
  await page.keyboard.press('Enter')
  await page.keyboard.press('Tab')
  await expect(page.getByRole('navigation', { name: 'Hoofdnavigatie' }).getByRole('link', { name: 'Zo werkt het' })).toBeFocused()
})

for (const width of [320, 390, 768, 1536]) {
  test(`@smoke @visual @landing usable navigation and no horizontal overflow at ${width}px`, async ({ page }) => {
    await useDutchLocale(page)
    await page.setViewportSize({ width, height: 1024 })
    await page.goto('/')
    await expect(page.getByRole('heading', { level: 1 })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Begin met jouw idee', exact: true }).first()).toBeVisible()
    if (width < 1000) {
      const toggle = page.getByRole('button', { name: 'Menu openen' })
      await toggle.click()
      await expect(page.getByRole('button', { name: 'Menu sluiten' })).toHaveAttribute('aria-expanded', 'true')
      await page.getByRole('navigation', { name: 'Hoofdnavigatie' }).getByRole('link', { name: 'Jouw overzicht' }).click()
      await expect(page.getByRole('button', { name: 'Menu openen' })).toHaveAttribute('aria-expanded', 'false')
    }
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
  })
}

for (const width of [390, 1280]) {
  test(`@landing authentication contains keyboard focus and restores it at ${width}px`, async ({ page }, testInfo) => {
    const errors = []
    page.on('pageerror', error => errors.push(error.message))
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()) })
    await useDutchLocale(page)
    await page.setViewportSize({ width, height: 700 })
    await page.goto('/')
    await expect(page).toHaveTitle(/Changepreneurship/i)
    const trigger = page.getByRole('button', { name: 'Begin met jouw idee', exact: true }).first()
    await trigger.click()
    const dialog = page.getByRole('dialog')
    const close = dialog.getByRole('button', { name: /Close authentication dialog|Inlogvenster sluiten/ })
    await expect(close).toBeFocused()
    await expect(page.locator('.cp-website')).toHaveJSProperty('inert', true)
    await page.keyboard.press('Shift+Tab')
    expect(await dialog.evaluate(element => element.contains(document.activeElement))).toBe(true)
    await page.keyboard.press('Tab')
    await expect(close).toBeFocused()
    await page.screenshot({ path: testInfo.outputPath(`auth-${width}.png`) })
    await page.keyboard.press('Escape')
    await expect(dialog).toHaveCount(0)
    await expect(trigger).toBeFocused()
    await expect(page.locator('.cp-website')).toHaveJSProperty('inert', false)
    expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(width)
    expect(await page.locator('vite-error-overlay').count()).toBe(0)
    expect(errors).toEqual([])
  })
}
