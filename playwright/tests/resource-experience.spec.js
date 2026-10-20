/**
 * Presentation test with a deliberately mocked authorized catalogue.
 * The account is real but synthetic. These are invented document references:
 * no real private catalogue is read, and no source link is opened. Authorization
 * itself is covered separately by real API 401/403 tests, not by this fixture.
 */
import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';

const FRONTEND = 'http://127.0.0.1:5184';
const API = 'http://127.0.0.1:5190/api';
const resources = [
  { id: 'qa-plan', title: 'Bedrijfsplan (synthetische test)', description: 'Voorbeeld van de productrichting, doelgroep en onderbouwing. Geen echt bedrijfsdocument.', category: 'Strategie', kind: 'Google Docs', status: 'current', url: 'https://docs.google.com/document/d/qa-synthetic-business-plan/edit' },
  { id: 'qa-finance', title: 'Financieel model (synthetische test)', description: 'Voorbeeld van financiële aannames, scenario’s en kasplanning.', category: 'Financiën', kind: 'Google Sheets', status: 'current', url: 'https://docs.google.com/spreadsheets/d/qa-synthetic-financial-model/edit' },
  { id: 'qa-product', title: 'Productroute (synthetische test)', description: 'Voorbeeld van componenten en de volgorde waarin een ondernemer verder werkt.', category: 'Product', kind: 'GitHub', status: 'current', url: 'https://github.com/qa-fixture/changepreneurship-documentation' },
  { id: 'qa-archive', title: 'Eerdere scope (synthetische test)', description: 'Historisch voorbeeld; niet gebruiken als actuele productbelofte.', category: 'Strategie', kind: 'Google Docs', status: 'archive', url: 'https://docs.google.com/document/d/qa-synthetic-archive/edit' },
];

async function capture(page, testInfo, name) {
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect.poll(() => page.evaluate(() => document.fonts.status)).toBe('loaded');
  expect(await page.locator('vite-error-overlay').count()).toBe(0);
  const geometry = await page.evaluate(() => ({ width: innerWidth, height: innerHeight, document: document.documentElement.scrollWidth }));
  expect(geometry.width).toBe(testInfo.project.use.viewport.width);
  expect(geometry.height).toBe(testInfo.project.use.viewport.height);
  expect(geometry.document).toBeLessThanOrEqual(geometry.width);
  const path = testInfo.outputPath(`${name}.png`);
  await page.screenshot({ path, fullPage: false, animations: 'disabled' });
  await testInfo.attach(name, { path, contentType: 'image/png' });
}

test('synthetic authorized catalogue filters, archive, empty state and fail-closed reload', async ({ page, request, baseURL }, testInfo) => {
  test.skip(baseURL !== FRONTEND, 'Only creates a synthetic account on the isolated UI-overhaul stack.');
  const username = `ux_resources_${randomUUID().replaceAll('-', '').slice(0, 12)}`;
  const registered = await request.post(`${API}/auth/register`, { data: {
    username, email: `${username}@example.test`, password: `QA-only-${randomUUID()}!`,
  } });
  expect(registered.status()).toBe(201);
  const { session_token: token } = await registered.json();
  const pageErrors = [];
  const externalRequests = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('request', req => { if (!new URL(req.url()).hostname.match(/^(127\.0\.0\.1|localhost)$/)) externalRequests.push(req.url()); });
  await page.addInitScript(value => {
    sessionStorage.setItem('changepreneurship_session_token', value);
    localStorage.setItem('cp_locale', 'nl');
  }, token);
  let mode = 'ready';
  await page.route('**/api/v1/project-resources', route => route.fulfill({
    status: mode === 'error' ? 503 : 200,
    contentType: 'application/json',
    body: JSON.stringify(mode === 'error' ? { error: 'Synthetic catalogue unavailable' }
      : mode === 'invalid' ? { resources: [{ ...resources[0], url: 'javascript:alert(1)' }] }
        : { resources }),
  }));
  await page.goto('/resources');
  await expect(page).toHaveURL(/\/resources$/);
  await expect(page).toHaveTitle(/Changepreneurship/);
  await expect(page.getByRole('heading', { name: 'Alles achter Changepreneurship.', exact: true })).toBeVisible();
  const library = page.getByRole('region', { name: 'Projectdocumenten', exact: true });
  const entries = library.locator('.cp-resource-list > li');
  const count = library.locator('.cp-resource-toolbar [role="status"]');
  await expect(entries).toHaveCount(3);
  await expect(count).toHaveText('3 documenten');
  for (const link of await library.locator('.cp-resource-list a').all()) {
    await expect(link).toHaveAttribute('target', '_blank');
    await expect(link).toHaveAttribute('rel', 'noopener noreferrer');
    await expect(link).toHaveAttribute('referrerpolicy', 'no-referrer');
  }
  await capture(page, testInfo, 'resources-synthetic-catalogue');
  const search = library.getByRole('searchbox', { name: 'Zoek een document of onderwerp', exact: true });
  const category = library.getByRole('combobox', { name: 'Categorie', exact: true });
  await search.fill('financiële');
  await expect(entries).toHaveCount(1);
  await expect(entries).toContainText('Financieel model');
  await category.selectOption('Product');
  await expect(entries).toHaveCount(0);
  await expect(library.getByRole('heading', { name: 'Geen documenten gevonden', exact: true })).toBeVisible();
  await expect(count).toHaveText('0 documenten');
  await capture(page, testInfo, 'resources-synthetic-empty-filter');
  await library.getByRole('button', { name: 'Filters wissen', exact: true }).click();
  await expect(search).toHaveValue('');
  await expect(category).toHaveValue('');
  await expect(entries).toHaveCount(3);
  await category.selectOption('Financiën');
  await expect(entries).toHaveCount(1);
  await expect(count).toHaveText('1 document');
  await category.selectOption('');
  await library.getByRole('button', { name: 'Archief', exact: true }).click();
  await expect(entries).toHaveCount(1);
  await expect(entries).toContainText('Eerdere scope');
  await expect(library.locator('.cp-resource-archive')).toContainText('Geen actuele product- of onderzoeksclaims');
  await library.getByRole('button', { name: 'Actueel', exact: true }).click();
  await expect(entries).toHaveCount(3);

  mode = 'error';
  await page.reload();
  await expect(page.getByRole('heading', { name: 'Documenten niet beschikbaar', exact: true })).toBeVisible();
  await expect(page.locator('.cp-resource-list a')).toHaveCount(0);
  mode = 'invalid';
  await page.getByRole('button', { name: 'Opnieuw proberen', exact: true }).click();
  await expect(page.getByRole('heading', { name: 'Documenten niet beschikbaar', exact: true })).toBeVisible();
  await expect(page.locator('.cp-resource-list a')).toHaveCount(0);
  mode = 'ready';
  await page.getByRole('button', { name: 'Opnieuw proberen', exact: true }).click();
  await expect(entries).toHaveCount(3);
  expect(pageErrors).toEqual([]);
  expect(externalRequests).toEqual([]);
});
