import { test, expect } from '@playwright/test'

for (const initialLocale of ['en', 'nl']) {
  const alternateLocale = initialLocale === 'en' ? 'nl' : 'en'
  const copy = {
    en: {
      language: 'Website language', lead: 'From idea to an evidence-informed next step.', login: 'Sign in', heading: 'Welcome back.',
      nav: 'How it works', step: 'Connect what you know.', benefit: 'One venture profile', question: 'Do I need a fully developed idea?',
      closing: 'You do not need to know everything.', footer: 'Support for venture-building. No guarantee of success.',
    },
    nl: {
      language: 'Websitettaal', lead: 'Van een idee naar een onderbouwde volgende stap.', login: 'Inloggen', heading: 'Welkom terug.',
      nav: 'Zo werkt het', step: 'Verbind wat je weet.', benefit: 'Eén ventureprofiel', question: 'Moet ik al een uitgewerkt idee hebben?',
      closing: 'Je hoeft niet alles te weten.', footer: 'Ondersteuning bij ondernemen. Geen garantie op succes.',
    },
  }

  const expectPageCopy = async (page, locale) => {
    const expected = copy[locale]
    await expect(page.getByRole('navigation', { name: expected.language === 'Websitettaal' ? 'Hoofdnavigatie' : 'Main navigation' })).toContainText(expected.nav)
    await expect(page.locator('.cp-how')).toContainText(expected.step)
    await expect(page.locator('.cp-overview')).toContainText(expected.benefit)
    await expect(page.locator('.cp-faq')).toContainText(expected.question)
    await expect(page.locator('.cp-closing')).toContainText(expected.closing)
    await expect(page.locator('.cp-disclaimer')).toHaveText(expected.footer)
  }

  test(`public website and account modal keep the selected language (${initialLocale})`, async ({ page }) => {
    await page.addInitScript(locale => localStorage.setItem('cp_locale', locale), initialLocale)
    await page.goto('/')

    await expect(page.locator('.cp-website')).toHaveAttribute('lang', initialLocale)
    await expect(page.locator('.cp-lead')).toContainText(copy[initialLocale].lead)
    await expectPageCopy(page, initialLocale)

    const languageSwitch = page.getByRole('group', { name: copy[initialLocale].language })
    await languageSwitch.getByRole('button', { name: alternateLocale === 'nl' ? 'Nederlands' : 'English' }).click()
    await expect(page.locator('.cp-website')).toHaveAttribute('lang', alternateLocale)
    await expect(page.locator('.cp-lead')).toContainText(copy[alternateLocale].lead)
    await expectPageCopy(page, alternateLocale)
    await expect.poll(() => page.evaluate(() => localStorage.getItem('cp_locale'))).toBe(alternateLocale)

    await page.setViewportSize({ width: 390, height: 844 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
    await page.setViewportSize({ width: 1440, height: 900 })

    await page.getByRole('button', { name: copy[alternateLocale].login, exact: true }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    await expect(dialog.getByRole('heading', { name: copy[alternateLocale].heading })).toBeVisible()
    await dialog.locator('#auth-language').selectOption(initialLocale)
    await expect(page.locator('.auth-overlay')).toHaveAttribute('lang', initialLocale)
    await expect(dialog.getByRole('heading', { name: copy[initialLocale].heading })).toBeVisible()
    await expect.poll(() => page.evaluate(() => localStorage.getItem('cp_locale'))).toBe(initialLocale)

    await dialog.getByRole('button', { name: initialLocale === 'nl' ? 'Inlogvenster sluiten' : 'Close authentication dialog' }).click()
    await page.reload()
    await expect(page.locator('.cp-website')).toHaveAttribute('lang', initialLocale)
    await expect(page.locator('.cp-lead')).toContainText(copy[initialLocale].lead)
  })
}
