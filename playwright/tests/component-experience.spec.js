/**
 * Real, isolated Builder UX regression. Unique synthetic account per viewport.
 * Never runs against the default environment or invokes metered AI/providers.
 */
import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';

const FRONTEND = 'http://127.0.0.1:5184';
const API = 'http://127.0.0.1:5190/api';
const fieldLabels = [
  'What is true about this area today?',
  'What would good look like in the next stage?',
  'Who is accountable for moving this forward?',
  'What must be tested or clarified before relying on this?',
];
const savedAnswers = [
  'Independent retailers need a clearer way to handle surplus stock.',
  'Review three shop-owner interviews before choosing a pilot.',
  'The founder owns the next customer review.',
  'We still need evidence of repeated demand for this workflow.',
];

async function json(response, status = 200) {
  expect(response.status()).toBe(status);
  return response.json();
}

async function capture(page, testInfo, name, { scrollTop = true } = {}) {
  if (scrollTop) await page.evaluate(() => window.scrollTo(0, 0));
  await expect.poll(() => page.evaluate(() => document.fonts.status)).toBe('loaded');
  expect(await page.locator('vite-error-overlay').count()).toBe(0);
  const geometry = await page.evaluate(() => ({
    width: window.innerWidth, height: window.innerHeight,
    documentWidth: document.documentElement.scrollWidth,
  }));
  expect(geometry.width).toBe(testInfo.project.use.viewport.width);
  expect(geometry.height).toBe(testInfo.project.use.viewport.height);
  expect(geometry.documentWidth, `${name}: no horizontal document overflow`).toBeLessThanOrEqual(geometry.width);
  const path = testInfo.outputPath(`${name}.png`);
  await page.screenshot({ path, fullPage: false, animations: 'disabled' });
  await testInfo.attach(name, { path, contentType: 'image/png' });
}

async function selectComponent(page, component) {
  if (await page.locator('#builder-component-mobile').isVisible()) {
    await page.locator('#builder-component-mobile').selectOption(component.id);
  } else {
    await page.locator('#builder-domain').selectOption('');
    await page.locator('.cp-builder-component-list button').filter({ has: page.getByText(component.title, { exact: true }) }).click();
  }
  await expect(page.locator('#builder-component-title')).toHaveText(component.title);
}

async function overviewLink(page) {
  const mobileToggle = page.getByRole('button', { name: 'Open navigation', exact: true });
  if (await mobileToggle.isVisible()) await mobileToggle.click();
  await page.getByRole('navigation', { name: 'Main navigation', exact: true }).filter({ visible: true })
    .getByRole('link', { name: 'Overview', exact: true }).click();
}

test('component drafts, saved results, real 409 recovery, guarded navigation and foundation drafts', async ({ page, request, baseURL }, testInfo) => {
  test.skip(baseURL !== FRONTEND, 'Creates synthetic accounts only on the isolated UI-overhaul loopback stack.');
  const username = `ux_components_${randomUUID().replaceAll('-', '').slice(0, 12)}`;
  const registration = await json(await request.post(`${API}/auth/register`, {
    data: { username, email: `${username}@example.test`, password: `QA-only-${randomUUID()}!` },
  }), 201);
  const token = registration.session_token;
  expect(token).toBeTruthy();
  const headers = { Authorization: `Bearer ${token}` };
  await json(await request.post(`${API}/v1/onboarding/intake`, {
    headers, data: { starting_point: 'vague_idea', answers: {
      q_problem: savedAnswers[0], q_who: 'Independent retail operators with one to three shops.',
      q_evidence: 'customerConversations', q_runway: 'sixPlusMonths', q_time: 'fifteenPlusHours',
      q_fear: 'Using limited validation time before understanding demand.', q_regulatory: 'no',
    } },
  }), 201);
  const catalogue = await json(await request.get(`${API}/v1/venture-builder/components`, { headers }));
  const first = catalogue.components.find(component => component.id === 'venture_identity');
  const second = catalogue.components.find(component => component.id !== first.id && component.phase === first.phase);
  expect(first).toBeTruthy(); expect(second).toBeTruthy();
  const errors = [];
  const unexpectedProviderRequests = [];
  const logoutRequests = [];
  page.on('pageerror', error => { errors.push(error.message); console.log(`Component QA runtime error: ${error.message}`); });
  page.on('request', req => {
    if (/\/api\/(?:ai\/|.*(?:execute|checkout))/.test(req.url()) && req.method() !== 'GET') unexpectedProviderRequests.push(req.url());
    if (req.url().endsWith('/api/auth/logout') && req.method() === 'POST') logoutRequests.push(req.url());
  });
  await page.addInitScript(value => {
    sessionStorage.setItem('changepreneurship_session_token', value);
    localStorage.setItem('cp_locale', 'en');
  }, token);
  await page.goto('/venture-builder');
  await expect(page).toHaveURL(/\/venture-builder$/);
  await expect(page).toHaveTitle(/Changepreneurship/);
  await expect(page.getByTestId('venture-builder-page')).toBeVisible();
  await expect(page.getByRole('heading', { name: 'Build your venture.', exact: true })).toBeVisible();
  await selectComponent(page, first);
  const form = page.getByTestId('analysis-form');
  const firstInput = form.getByLabel(fieldLabels[0], { exact: false });
  const initialFirst = await firstInput.inputValue();
  await capture(page, testInfo, 'builder-entry');

  for (let index = 0; index < fieldLabels.length; index++) await form.getByLabel(fieldLabels[index], { exact: false }).fill(savedAnswers[index]);
  await expect(page.locator('.cp-builder-draft-notice')).toContainText('1 component');
  await selectComponent(page, second);
  await firstInput.fill('A second component draft stays separate.');
  await selectComponent(page, first);
  for (let index = 0; index < fieldLabels.length; index++) await expect(form.getByLabel(fieldLabels[index], { exact: false })).toHaveValue(savedAnswers[index]);
  await expect(page.locator('.cp-builder-draft-notice')).toContainText('2 components');
  await page.getByRole('tab', { name: 'Connections & foundations', exact: true }).click();
  await expect(page.getByTestId('venture-foundations')).toBeVisible();
  await expect(form).toBeHidden();
  await page.getByRole('tab', { name: 'Components', exact: true }).click();
  await expect(firstInput).toHaveValue(savedAnswers[0]);
  await capture(page, testInfo, 'builder-retained-draft');

  // Explicit reload replaces only the selected draft; no hidden implicit rebase.
  await form.getByRole('button', { name: 'Reload saved analysis (replaces this draft)', exact: true }).click();
  await expect(firstInput).toHaveValue(initialFirst);
  await expect(form.getByRole('status')).toContainText('Saved analysis loaded');
  await selectComponent(page, second);
  await expect(firstInput).toHaveValue('A second component draft stays separate.');
  await form.getByRole('button', { name: 'Reload saved analysis (replaces this draft)', exact: true }).click();
  await expect(page.locator('.cp-builder-draft-notice')).toHaveCount(0);
  await selectComponent(page, first);
  for (let index = 0; index < fieldLabels.length; index++) await form.getByLabel(fieldLabels[index], { exact: false }).fill(savedAnswers[index]);
  const composed = page.waitForResponse(response => response.url().endsWith(`/components/${first.id}/compose`) && response.status() === 200);
  await form.getByRole('button', { name: 'Connect my answers', exact: true }).click();
  const saved = await (await composed).json();
  expect(saved.component.id).toBe(first.id);
  expect(saved.component.state.version).toBeGreaterThan(first.state.version);
  await expect(page.getByTestId('venture-builder-result')).toBeVisible();
  await expect(page.locator('.cp-builder-save-state')).toHaveText('Answers saved');
  const persisted = await json(await request.get(`${API}/v1/venture-builder/components`, { headers }));
  expect(persisted.components.find(component => component.id === first.id).draft_inputs.current_state).toBe(savedAnswers[0]);
  await page.reload();
  await expect(firstInput).toHaveValue(savedAnswers[0]);
  await expect(page.getByTestId('venture-builder-result')).toBeVisible();
  await page.getByTestId('venture-builder-result').scrollIntoViewIfNeeded();
  await capture(page, testInfo, 'builder-saved-result', { scrollTop: false });

  // The concurrent write is real and confined to this synthetic account.
  const current = (await json(await request.get(`${API}/v1/venture-builder/components`, { headers }))).components.find(component => component.id === first.id);
  await firstInput.fill('Keep this unsaved answer if newer facts arrive.');
  await json(await request.put(`${API}/v1/venture-builder/components/${first.id}`, {
    headers, data: { base_version: current.state.version, current_state: 'A newer saved scope from the same QA account.' },
  }));
  const conflict = page.waitForResponse(response => response.url().endsWith(`/components/${first.id}/compose`) && response.status() === 409);
  await form.getByRole('button', { name: 'Connect my answers', exact: true }).click();
  await conflict;
  await expect(form.getByRole('alert')).toContainText('Venture facts changed');
  await expect(firstInput).toHaveValue('Keep this unsaved answer if newer facts arrive.');
  await expect(form.getByRole('button', { name: 'Connect my answers', exact: true })).toBeDisabled();
  await selectComponent(page, second); await selectComponent(page, first);
  await expect(firstInput).toHaveValue('Keep this unsaved answer if newer facts arrive.');
  await page.route('**/api/v1/venture-builder/components', route => route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'QA reload interruption' }) }), { times: 1 });
  await form.getByRole('button', { name: 'Reload saved analysis (replaces this draft)', exact: true }).click();
  await expect(form.getByRole('alert')).toContainText('QA reload interruption');
  await expect(firstInput).toHaveValue('Keep this unsaved answer if newer facts arrive.');
  await form.scrollIntoViewIfNeeded();
  await capture(page, testInfo, 'builder-conflict', { scrollTop: false });
  await form.getByRole('button', { name: 'Reload saved analysis (replaces this draft)', exact: true }).click();
  await expect(firstInput).toHaveValue('A newer saved scope from the same QA account.');
  await expect(form.getByRole('button', { name: 'Connect my answers', exact: true })).toBeEnabled();

  // A submitted snapshot is distinct from edits made while its response is pending.
  let releaseSave;
  let markPersisted;
  const heldSave = new Promise(resolve => { releaseSave = resolve; });
  const serverSaved = new Promise(resolve => { markPersisted = resolve; });
  await page.route(`**/api/v1/venture-builder/components/${first.id}/compose`, async route => {
    const response = await route.fetch();
    markPersisted();
    await heldSave;
    await route.fulfill({ response });
  }, { times: 1 });
  try {
    await form.getByRole('button', { name: 'Connect my answers', exact: true }).click();
    await serverSaved;
    await expect(page.getByRole('tab', { name: 'Connections & foundations', exact: true })).toBeDisabled();
    await firstInput.fill('This newer edit must remain unsaved after the submitted snapshot finishes.');
    await overviewLink(page);
    const busyDialog = page.getByRole('alertdialog');
    await expect(busyDialog).toContainText('An operation is still running');
    await expect(busyDialog.getByRole('button', { name: 'Leave without saving', exact: true })).toHaveCount(0);
    await busyDialog.getByRole('button', { name: 'Stay here', exact: true }).click();
  } finally { releaseSave(); }
  await expect(form.getByRole('status')).toContainText('Your newer edits are not yet saved');
  await expect(firstInput).toHaveValue('This newer edit must remain unsaved after the submitted snapshot finishes.');
  await expect(page.getByTestId('venture-builder-result')).toHaveCount(0);
  const afterPending = await json(await request.get(`${API}/v1/venture-builder/components`, { headers }));
  expect(afterPending.components.find(component => component.id === first.id).draft_inputs.current_state).toBe('A newer saved scope from the same QA account.');
  await form.getByRole('button', { name: 'Reload saved analysis (replaces this draft)', exact: true }).click();
  await expect(firstInput).toHaveValue('A newer saved scope from the same QA account.');

  // Foundation editors retain their own statements and captured source basis.
  await page.getByRole('tab', { name: 'Connections & foundations', exact: true }).click();
  const panel = page.getByTestId('venture-foundations');
  await panel.getByRole('button', { name: 'Review foundations', exact: true }).click();
  const select = panel.getByLabel('Foundation to review', { exact: false });
  const criteria = await select.locator('option').evaluateAll(options => options.map(option => option.value));
  expect(criteria.length).toBeGreaterThan(1);
  await select.selectOption(criteria[0]);
  await panel.getByRole('textbox', { name: 'Your current answer', exact: true }).fill('Our local service has a written boundary and explicit exclusions.');
  await select.selectOption(criteria[1]);
  await panel.getByRole('textbox', { name: 'Your current answer', exact: true }).fill('The second foundation has an independent unsaved review.');
  await select.selectOption(criteria[0]);
  await expect(page.getByRole('tab', { name: 'Connections & foundations', exact: true })).toHaveAttribute('aria-selected', 'true');
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('Our local service has a written boundary and explicit exclusions.');
  await expect(panel.locator('#foundation-draft-status')).toContainText('2 foundation drafts');
  await page.getByRole('tab', { name: 'Components', exact: true }).click();
  await page.getByRole('tab', { name: 'Connections & foundations', exact: true }).click();
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('Our local service has a written boundary and explicit exclusions.');
  await capture(page, testInfo, 'foundation-retained-draft');

  // Explicit sign-out also offers a chance to keep the draft and current session.
  const mobileMenu = page.getByRole('button', { name: 'Open navigation', exact: true });
  if (await mobileMenu.isVisible()) await mobileMenu.click();
  const navigation = page.getByRole('navigation', { name: 'Main navigation', exact: true }).filter({ visible: true });
  await navigation.locator('.cp-account-menu summary').click();
  await navigation.getByRole('button', { name: 'Sign out', exact: true }).click();
  const signOutDialog = page.getByRole('alertdialog');
  await expect(signOutDialog).toContainText('You have an unsaved draft');
  await expect(signOutDialog.getByRole('button', { name: 'Discard draft and sign out', exact: true })).toBeVisible();
  await signOutDialog.getByRole('button', { name: 'Stay here', exact: true }).click();
  await expect(page).toHaveURL(/\/venture-builder$/);
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('Our local service has a written boundary and explicit exclusions.');
  expect(await page.evaluate(value => sessionStorage.getItem('changepreneurship_session_token') === value, token)).toBe(true);
  expect((await request.get(`${API}/auth/verify`, { headers })).status()).toBe(200);
  expect(logoutRequests).toEqual([]);

  // Internal navigation honors foundation dirty state even with clean components.
  await overviewLink(page);
  const discard = page.getByRole('alertdialog');
  await expect(discard).toContainText('You have an unsaved draft');
  await discard.getByRole('button', { name: 'Stay here', exact: true }).click();
  await expect(page).toHaveURL(/\/venture-builder$/);
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('Our local service has a written boundary and explicit exclusions.');
  await overviewLink(page);
  await discard.getByRole('button', { name: 'Leave without saving', exact: true }).click();
  await expect(page).toHaveURL(/\/dashboard$/);
  await page.goto('/venture-builder');
  await page.getByRole('tab', { name: 'Connections & foundations', exact: true }).click();
  await panel.getByRole('button', { name: 'Review foundations', exact: true }).click();
  await select.selectOption(criteria[0]);
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('');
  await select.selectOption(criteria[1]);
  await expect(panel.getByRole('textbox', { name: 'Your current answer', exact: true })).toHaveValue('');
  expect(errors).toEqual([]);
  expect(unexpectedProviderRequests).toEqual([]);
});
