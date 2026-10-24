import { test, expect } from '@playwright/test'

for (const initialLocale of ['en', 'nl']) {
  const alternateLocale = initialLocale === 'en' ? 'nl' : 'en'
  const copy = {
    en: {
      language: 'Switch language', lead: 'Changepreneurship helps you turn an idea into a venture.', login: 'Log in', heading: 'Welcome back',
      nav: 'Project documents', step: 'Build it one considered step at a time.', benefit: 'A clearer picture of your venture.', question: 'Do I need a fully developed idea?',
      closing: 'You do not need to know everything.', footer: 'Support for venture-building. No guarantee of success.',
    },
    nl: {
      language: 'Taal wijzigen', lead: 'Changepreneurship helpt je een idee om te zetten in een venture.', login: 'Inloggen', heading: 'Welkom terug',
      nav: 'Projectdocumenten', step: 'Bouw stap voor stap aan je venture.', benefit: 'Een helder beeld van je venture.', question: 'Moet ik al een uitgewerkt idee hebben?',
      closing: 'Je hoeft niet alles te weten.', footer: 'Ondersteuning bij ondernemen. Geen garantie op succes.',
    },
  }

  const expectPageCopy = async (page, locale) => {
    const expected = copy[locale]
    await expect(page.getByRole('navigation')).toContainText(expected.nav)
    await expect(page.getByRole('heading', { name: expected.step, exact: true })).toBeVisible()
    await expect(page.getByRole('heading', { name: expected.benefit, exact: true })).toBeVisible()
    await expect(page.locator('.cp-faq')).toContainText(expected.question)
    await expect(page.locator('.cp-closing')).toContainText(expected.closing)
    await expect(page.getByRole('contentinfo')).toContainText(expected.footer)
  }

  test(`public website and account modal keep the selected language (${initialLocale})`, async ({ page }) => {
    await page.addInitScript(locale => localStorage.setItem('cp_locale', locale), initialLocale)
    await page.goto('/')

    await expect(page.locator('html')).toHaveAttribute('lang', initialLocale)
    await expect(page.getByText(copy[initialLocale].lead, { exact: false })).toBeVisible()
    await expectPageCopy(page, initialLocale)

    const languageSwitch = page.getByRole('group', { name: copy[initialLocale].language })
    await languageSwitch.getByRole('button', { name: alternateLocale === 'nl' ? 'Nederlands' : 'English' }).click()
    await expect(page.locator('html')).toHaveAttribute('lang', alternateLocale)
    await expect(page.getByText(copy[alternateLocale].lead, { exact: false })).toBeVisible()
    await expectPageCopy(page, alternateLocale)
    await expect.poll(() => page.evaluate(() => localStorage.getItem('cp_locale'))).toBe(alternateLocale)

    await page.setViewportSize({ width: 390, height: 844 })
    await expect.poll(() => page.evaluate(() => document.documentElement.scrollWidth)).toBe(390)
    await page.setViewportSize({ width: 1440, height: 900 })

    await page.getByRole('navigation').getByRole('button', { name: copy[alternateLocale].login, exact: true }).click()
    const dialog = page.getByRole('dialog')
    await expect(dialog).toBeVisible()
    await expect(dialog.getByRole('heading', { name: copy[alternateLocale].heading })).toBeVisible()
    await dialog.locator('#auth-language').selectOption(initialLocale)
    await expect(page.locator('.auth-overlay')).toHaveAttribute('lang', initialLocale)
    await expect(dialog.getByRole('heading', { name: copy[initialLocale].heading })).toBeVisible()
    await expect.poll(() => page.evaluate(() => localStorage.getItem('cp_locale'))).toBe(initialLocale)

    await dialog.getByRole('button', { name: initialLocale === 'nl' ? 'Dialoogvenster sluiten' : 'Close dialog' }).click()
    await page.reload()
    await expect(page.locator('html')).toHaveAttribute('lang', initialLocale)
    await expect(page.getByText(copy[initialLocale].lead, { exact: false })).toBeVisible()
  })
}
