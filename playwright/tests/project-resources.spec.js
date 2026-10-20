import { test, expect } from '@playwright/test'
import { tmpdir } from 'node:os'
import { join } from 'node:path'

const sessionToken = 'synthetic-project-resources-session'
const user = { id: 900001, username: 'synthetic-resource-reader' }
const currentResource = {
  id: 'current-plan',
  title: 'Synthetic current business plan',
  description: 'Test-only current planning document.',
  category: 'Strategy',
  kind: 'Google Docs',
  status: 'current',
  url: 'https://docs.google.com/document/d/synthetic-current/edit',
}
const archivedResource = {
  id: 'archived-plan',
  title: 'Synthetic archived plan',
  description: 'Test-only historical source.',
  category: 'Archive',
  kind: 'Google Docs',
  status: 'archive',
  url: 'https://docs.google.com/document/d/synthetic-archive/edit',
}

async function installSyntheticSession(page) {
  await page.addInitScript(token => {
    sessionStorage.setItem('changepreneurship_session_token', token)
  }, sessionToken)
  await page.route('**/api/auth/verify', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ valid: true, user, session: { expires_at: '2099-01-01T00:00:00Z' } }),
  }))
}

test('anonymous project visitors are asked to log in before any catalogue request', async ({ page }) => {
  const catalogueRequests = []
  page.on('request', request => {
    if (request.url().includes('/api/v1/project-resources')) catalogueRequests.push(request.url())
  })

  await page.goto('/resources')
  await expect(page.getByRole('heading', { name: 'Alles bij elkaar.' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Log in voor het documentencentrum' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Inloggen voor projecttoegang' })).toHaveAttribute('href', '/login')
  expect(catalogueRequests).toEqual([])

  await page.getByRole('link', { name: 'Inloggen voor projecttoegang' }).click()
  await expect(page).toHaveURL(/\/login$/)
})

test('authenticated but unapproved visitors see denial without catalogue content', async ({ page }) => {
  await installSyntheticSession(page)
  await page.route('**/api/v1/project-resources', route => route.fulfill({
    status: 403,
    contentType: 'application/json',
    body: JSON.stringify({ error: 'Project resource access is not enabled.' }),
  }))

  await page.goto('/resources')
  await expect(page.getByRole('heading', { name: 'Toegang voor het projectteam' })).toBeVisible()
  await expect(page.getByText('Synthetic current business plan')).toHaveCount(0)
  await expect(page.getByText('Synthetic archived plan')).toHaveCount(0)
})

test('authorized synthetic catalogue supports current/archive views and search reset', async ({ page }) => {
  const pageErrors = []
  page.on('pageerror', error => pageErrors.push(error.message))
  await page.setViewportSize({ width: 1440, height: 900 })
  await installSyntheticSession(page)
  await page.route('**/api/v1/project-resources', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ resources: [currentResource, archivedResource], total: 2 }),
  }))

  await page.goto('/resources')
  await expect(page.getByRole('heading', { name: 'Alles bij elkaar.' })).toBeVisible()
  await expect(page).toHaveTitle(/Changepreneurship/)
  await expect(page.getByText('Synthetic current business plan')).toBeVisible()
  await expect(page.getByText('Synthetic archived plan')).toHaveCount(0)
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  const runId = `${Date.now()}-${process.pid}`
  const desktopScreenshot = join(tmpdir(), `changepreneurship-resource-hub-${runId}-desktop.png`)
  await page.screenshot({ path: desktopScreenshot, fullPage: false })

  const search = page.getByRole('searchbox', { name: 'Zoek een document of onderwerp' })
  await search.fill('no matching project document')
  await expect(page.getByRole('heading', { name: 'Geen documenten gevonden' })).toBeVisible()
  await page.getByRole('button', { name: 'Filters wissen' }).click()
  await expect(page.getByText('Synthetic current business plan')).toBeVisible()

  await page.getByRole('button', { name: 'Archief' }).click()
  await expect(page.getByText('Synthetic archived plan')).toBeVisible()
  await expect(page.getByText('Synthetic current business plan')).toHaveCount(0)
  await expect(page.getByText('Historische bronnen en eerdere versies. Geen actuele product- of onderzoeksclaims.')).toBeVisible()

  await page.setViewportSize({ width: 390, height: 844 })
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true)
  const mobileScreenshot = join(tmpdir(), `changepreneurship-resource-hub-${runId}-mobile.png`)
  await page.screenshot({ path: mobileScreenshot, fullPage: false })
  expect(pageErrors).toEqual([])
  console.log(`Resource hub screenshots saved outside the repository: ${desktopScreenshot}; ${mobileScreenshot}`)
})
