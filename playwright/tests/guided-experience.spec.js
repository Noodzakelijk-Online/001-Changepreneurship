/**
 * End-to-end guided UI regression. Requires the disposable UI-overhaul stack:
 * frontend 127.0.0.1:5184 and API 127.0.0.1:5190. Dedicated synthetic accounts
 * only; no demo fixture changes, paid provider calls, or production data.
 */
import { test, expect } from '@playwright/test';
import { randomUUID } from 'node:crypto';

const FRONTEND = 'http://127.0.0.1:5184';
const API = 'http://127.0.0.1:5190/api';
const PASSWORD = 'Guided-QA-Only-2026!';
const problem = 'Independent retailers lose useful stock because surplus planning is fragmented.';
const editedProblem = 'Independent neighbourhood retailers lose useful stock through fragmented surplus planning.';
const who = 'Independent neighbourhood retail operators with one to three shops.';
const fear = 'Spending limited validation time before understanding customer demand.';
const routingDiagnostics = new Map();

test.beforeEach(async ({ page }, testInfo) => {
  const requests = new Map();
  routingDiagnostics.set(testInfo.testId, requests);
  page.on('request', request => {
    if (request.url().endsWith('/api/v1/routing/evaluate')) requests.set(request, { started: Date.now() });
  });
  page.on('response', response => {
    const entry = requests.get(response.request());
    if (entry) Object.assign(entry, { received: Date.now(), status: response.status() });
  });
  page.on('requestfinished', request => {
    const entry = requests.get(request);
    if (entry) entry.finished = Date.now();
  });
});

test.afterEach(async ({}, testInfo) => {
  const requests = routingDiagnostics.get(testInfo.testId) || new Map();
  const diagnostics = [...requests].map(([request, entry]) => ({ ...entry, timing: request.timing(), failure: request.failure() }));
  await testInfo.attach('routing-network-timing', { body: JSON.stringify(diagnostics, null, 2), contentType: 'application/json' });
  routingDiagnostics.delete(testInfo.testId);
});

async function apiJson(response) {
  expect(response.ok(), `API status ${response.status()}`).toBeTruthy();
  return response.json();
}

async function snapshot(page, testInfo, name) {
  await page.evaluate(() => window.scrollTo(0, 0));
  await expect.poll(() => page.evaluate(() => document.fonts.status)).toBe('loaded');
  const geometry = await page.evaluate(() => ({
    viewport: window.innerWidth,
    document: document.documentElement.scrollWidth,
    height: window.innerHeight,
  }));
  expect(geometry.document, `${name} has no horizontal document overflow`).toBeLessThanOrEqual(geometry.viewport);
  expect(geometry.viewport).toBe(testInfo.project.use.viewport.width);
  expect(geometry.height).toBe(testInfo.project.use.viewport.height);
  const path = testInfo.outputPath(`${name}.png`);
  await page.screenshot({ path, fullPage: false, animations: 'disabled' });
  await testInfo.attach(name, { path, contentType: 'image/png' });
}

async function nextPhase1(page) {
  await page.locator('.cp-phase1 .cp-guided-button-primary').click();
  await expect(page.locator('.cp-phase1')).toHaveAttribute('aria-busy', 'false');
  await expect(page.locator('.cp-phase1 .cp-guided-question-heading')).toBeFocused();
}

test('real first-run intake, reviewed atomic profile, persisted stage-two draft and locked later stages', async ({ page, request, baseURL }, testInfo) => {
  test.skip(baseURL !== FRONTEND, 'This account-creating suite runs only against its isolated loopback QA stack.');
  const username = `ux_guided_${randomUUID().replaceAll('-', '').slice(0, 16)}`;
  const registered = await apiJson(await request.post(`${API}/auth/register`, {
    data: { username, email: `${username}@example.test`, password: PASSWORD },
  }));
  expect(registered.user.username).toBe(username);
  const token = registered.session_token;
  expect(token).toBeTruthy();
  const headers = { Authorization: `Bearer ${token}` };
  const stateBefore = await apiJson(await request.get(`${API}/v1/onboarding/state`, { headers }));
  expect(stateBefore.completed).toBe(false);

  const pageErrors = [];
  const updateDepthErrors = [];
  const consoleErrors = [];
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('console', message => {
    if (message.type() === 'error') consoleErrors.push(message.text());
    if (message.type() === 'error' && /Maximum update depth exceeded/.test(message.text())) updateDepthErrors.push(message.text());
  });
  await page.addInitScript(() => localStorage.setItem('cp_locale', 'en'));
  await page.goto('/login');
  await page.getByLabel('Username or Email', { exact: true }).fill(username);
  await page.getByLabel('Password', { exact: true }).fill(PASSWORD);
  await page.getByRole('button', { name: 'Sign In', exact: true }).click();
  await expect(page).toHaveURL(/\/onboarding$/);
  await expect(page.getByRole('heading', { name: 'Welcome to Changepreneurship', exact: true })).toBeVisible();
  await snapshot(page, testInfo, 'onboarding-welcome');
  await page.locator('.cp-onboarding-primary').click();
  await page.locator('input[name="starting-point"][value="vague_idea"]').check();
  await page.locator('.cp-onboarding-primary').click();
  const question = page.locator('#onboarding-question');
  await expect(question).toBeFocused();
  await page.locator('.cp-onboarding-input').fill(problem);
  const cancelledSignOut = page.waitForEvent('dialog').then(async dialog => {
    expect(dialog.message()).toContain('have not been saved');
    await dialog.dismiss();
  });
  await page.getByRole('button', { name: 'Sign out', exact: true }).click();
  await cancelledSignOut;
  await expect(page.locator('.cp-onboarding-input')).toHaveValue(problem);
  await snapshot(page, testInfo, 'onboarding-question');
  await page.locator('.cp-onboarding-primary').click();
  await page.locator('.cp-onboarding-input').fill(who);
  await page.locator('.cp-onboarding-footer .cp-onboarding-secondary').click();
  await expect(page.locator('.cp-onboarding-input')).toHaveValue(problem);
  await page.locator('.cp-onboarding-input').fill(editedProblem);
  await page.locator('.cp-onboarding-primary').click();
  await expect(page.locator('.cp-onboarding-input')).toHaveValue(who);
  await page.locator('.cp-onboarding-primary').click();
  for (const value of ['customerConversations', 'sixPlusMonths', 'fifteenPlusHours']) {
    await page.locator('.cp-onboarding-input').selectOption(value);
    await page.locator('.cp-onboarding-primary').click();
  }
  await page.locator('.cp-onboarding-input').fill(fear);
  await page.locator('.cp-onboarding-primary').click();
  await page.locator('.cp-onboarding-input').selectOption('no');
  await page.locator('.cp-onboarding-primary').click();
  await expect(page.locator('.cp-onboarding-review')).toContainText(editedProblem);
  await expect(page.locator('.cp-onboarding-review')).toContainText('Customer conversations or repeated signals');
  await page.locator('.cp-onboarding-review button').first().click();
  await expect(page.locator('.cp-onboarding-input')).toHaveValue(editedProblem);
  await page.getByRole('button', { name: '4 Review', exact: true }).click();
  await snapshot(page, testInfo, 'onboarding-review');
  expect((await apiJson(await request.get(`${API}/v1/onboarding/state`, { headers }))).completed).toBe(false);

  // Controlled transport failure proves review is retained and no local success bypass exists.
  await page.route('**/api/v1/onboarding/intake', route => route.fulfill({
    status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'QA controlled save interruption' }),
  }), { times: 1 });
  await page.locator('.cp-onboarding-primary').click();
  await expect(page.getByRole('alert')).toContainText('QA controlled save interruption');
  await expect(page).toHaveURL(/\/onboarding$/);
  expect((await apiJson(await request.get(`${API}/v1/onboarding/state`, { headers }))).completed).toBe(false);
  const intakeResponse = page.waitForResponse(response => response.url().endsWith('/api/v1/onboarding/intake') && response.status() === 201);
  await page.locator('.cp-onboarding-primary').click();
  const intake = await (await intakeResponse).json();
  expect(intake.first_action_path).toBeTruthy();
  const persistedIntake = await apiJson(await request.get(`${API}/v1/onboarding/state`, { headers }));
  expect(persistedIntake.completed).toBe(true);
  expect(persistedIntake.snapshot.problem_statement).toBe(editedProblem);
  expect(persistedIntake.snapshot.target_user).toBe(who);
  expect(persistedIntake.snapshot.existing_evidence).toBe('customerConversations');
  await expect(page.locator('.cp-phase1')).toBeVisible();
  await snapshot(page, testInfo, 'phase1-question');

  const lockedBefore = await request.post(`${API}/assessment/start/idea_discovery`, { headers });
  expect([403, 409]).toContain(lockedBefore.status());
  const phase1Next = page.locator('.cp-phase1 .cp-guided-button-primary');
  await expect(phase1Next).toBeDisabled();
  await page.locator('#phase1-idea_description').fill(editedProblem);
  await page.getByRole('button', { name: 'Back to my journey', exact: true }).click();
  await expect(page.getByRole('alertdialog')).toBeVisible();
  await page.getByRole('button', { name: 'Stay here', exact: true }).click();
  await expect(page.locator('#phase1-idea_description')).toHaveValue(editedProblem);
  await page.getByRole('button', { name: 'Back to my journey', exact: true }).click();
  await page.getByRole('button', { name: 'Leave without saving', exact: true }).click();
  await expect(page).toHaveURL(/\/assessment$/);
  await page.goto('/assessment/self-discovery');
  await page.locator('#phase1-idea_description').fill(editedProblem);
  await nextPhase1(page);
  await page.locator('#phase1-motivation_raw').fill('I want to help independent retailers reduce preventable waste.');
  await page.locator('.cp-phase1 .cp-guided-button-secondary').click();
  await expect(page.locator('#phase1-idea_description')).toHaveValue(editedProblem);
  await nextPhase1(page);
  await expect(page.locator('#phase1-motivation_raw')).not.toHaveValue('');
  await nextPhase1(page);
  await page.locator('#phase1-target_user_description').fill(who);
  await nextPhase1(page);
  await expect(phase1Next).toBeDisabled();
  await page.locator('#phase1-weekly_available_hours').fill('20');
  await nextPhase1(page);
  await expect(phase1Next).toBeDisabled();
  await page.locator('#phase1-financial_runway_months').fill('12');
  await expect(phase1Next).toBeDisabled();
  await page.locator('input[name="phase1-income_stable"][value="true"]').check();
  await nextPhase1(page);
  await page.locator('input[name="phase1-has_spoken_to_users"][value="yes_multiple"]').check();
  await nextPhase1(page);
  // Skills and committed support are explicit inputs, not inferred from the
  // reported customer conversations or silently defaulted to a safe score.
  await expect(page.getByRole('heading', { name: 'What experience can you build on?', exact: true })).toBeVisible();
  await expect(phase1Next).toBeDisabled();
  await page.locator('input[name="phase1-domain-skill-level"][value="3"]').check();
  await page.getByRole('button', { name: 'Confirm 0 years', exact: true }).click();
  await expect(phase1Next).toBeDisabled();
  await page.locator('input[name="phase1-execution-history"][value="false"]').check();
  await nextPhase1(page);
  await expect(page.getByRole('heading', { name: 'What support or delivery route is already in place?', exact: true })).toBeVisible();
  await expect(phase1Next).toBeDisabled();
  await page.locator('input[name="phase1-relevant-mentor"][value="false"]').check();
  await page.locator('input[name="phase1-technical-cofounder"][value="false"]').check();
  await expect(phase1Next).toBeDisabled();
  await page.locator('input[name="phase1-nocode-route"][value="true"]').check();
  await nextPhase1(page);
  await page.locator('input[name="phase1-paying_customers_exist"][value="false"]').check();
  await nextPhase1(page);
  await page.locator('input[name="phase1-legal-restrictions-none"]').check();
  await nextPhase1(page);
  await page.locator('#phase1-primary_fear').fill(fear);
  await nextPhase1(page);
  await page.locator('input[name="phase1-stress-level"][value="0"]').check();
  await expect(phase1Next).toBeDisabled();
  await page.locator('input[name="phase1-energy-level"][value="5"]').check();
  await nextPhase1(page);
  await page.locator('input[name="phase1-burnout-signals-none"]').check();
  await expect(phase1Next).toBeDisabled();
  await page.locator('input[name="phase1-life-chaos-signals-none"]').check();
  await nextPhase1(page);
  await expect(page.locator('.cp-phase1-review')).toBeVisible();
  await expect(page.locator('.cp-phase1-review')).toContainText('0');
  await snapshot(page, testInfo, 'phase1-review');

  const submittedKeys = [];
  page.on('request', request => {
    if (request.url().endsWith('/api/v1/phase1/submit')) submittedKeys.push(request.headers()['idempotency-key']);
  });
  await page.route('**/api/v1/phase1/submit', route => route.fulfill({
    status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'QA controlled profile interruption' }),
  }), { times: 1 });
  await phase1Next.click();
  await expect(page.locator('.cp-phase1 [role="alert"]')).toContainText('QA controlled profile interruption');
  await expect(page.locator('.cp-phase1-review')).toBeVisible();
  // Hold the real server refresh to reproduce a founder clicking Next before
  // the canonical gate update reaches the UI. No gate values are fabricated.
  let releaseGateRefresh;
  let heldGateRefreshes = 0;
  const gateRefreshRelease = new Promise(resolve => { releaseGateRefresh = resolve; });
  await page.route('**/api/v1/venture/state/refresh', async route => {
    const response = await route.fetch();
    heldGateRefreshes += 1;
    await gateRefreshRelease;
    await route.fulfill({ response });
  });
  const submitResponse = page.waitForResponse(response => response.url().endsWith('/api/v1/phase1/submit') && response.status() < 300);
  await phase1Next.click();
  const confirmedSubmit = await submitResponse;
  const profile = await confirmedSubmit.json();
  expect(confirmedSubmit.request().postDataJSON()).toMatchObject({
    paying_customers_exist: false,
    stress_level: 0,
    energy_level: 5,
    financial_runway_months: 12,
    weekly_available_hours: 20,
    burnout_signals: [],
    life_chaos_signals: [],
    domain_skill_level: 3,
    relevant_experience_years: 0,
    execution_history: false,
    has_relevant_mentor: false,
    has_technical_cofounder: false,
    using_nocode_tools: true,
  });
  expect(profile.profile_id).toBeGreaterThan(0);
  expect(submittedKeys).toHaveLength(2);
  expect(submittedKeys[0]).toBeTruthy();
  expect(submittedKeys[1]).toBe(submittedKeys[0]);
  await expect(page.locator('.cp-phase1-result')).toBeVisible();
  const resultGutter = page.viewportSize().width <= 720 ? '20px' : '32px';
  await expect(page.locator('.cp-phase1-result')).toHaveCSS('padding-left', resultGutter);
  await expect(page.locator('.cp-phase1-result')).toHaveCSS('padding-right', resultGutter);
  await snapshot(page, testInfo, 'phase1-result');

  // API truth, not a UI claim, controls whether stage 2 is reachable.
  const venture = await apiJson(await request.get(`${API}/v1/venture/state`, { headers }));
  expect(venture.phase_gates.self_discovery.assessment_id).toBeTruthy();
  await expect.poll(() => heldGateRefreshes).toBeGreaterThan(0);
  await page.getByRole('button', { name: 'Continue to my idea', exact: true }).click();
  await expect(page).toHaveURL(/\/assessment\/idea-discovery$/);
  await expect(page.getByRole('heading', { name: /Idea Discovery is not yet accessible/i })).toBeVisible();
  releaseGateRefresh();
  const stage2 = page.locator('.cp-guided-assessment').filter({ has: page.locator('.cp-guided-question-heading') });
  await expect(stage2).toBeVisible();
  await page.unroute('**/api/v1/venture/state/refresh');
  await expect(page.locator('.cp-guided-question-heading')).toHaveText('Rate your passion and skill level for different types of work');
  await expect(page.locator('.cp-guided-matrix-row')).toHaveCount(5);
  const lastRating = page.getByRole('button', { name: 'Creative Work (Design, Writing, Art), Growth Potential: 5 of 5', exact: true });
  const savedCell = page.waitForResponse(response => /\/api\/assessment\/\d+\/response$/.test(new URL(response.url()).pathname) && response.request().postDataJSON()?.question_id === 'passion-work-matrix');
  await lastRating.click();
  const matrixSaved = await savedCell;
  expect(matrixSaved.status()).toBe(200);
  expect(matrixSaved.request().postDataJSON().response_value).toEqual({ 'creative-work': { potential: 5 } });
  expect((await matrixSaved.json()).assessment.is_completed).toBe(false);
  await expect(lastRating).toHaveAttribute('aria-pressed', 'true');
  const ratingBounds = await lastRating.boundingBox();
  expect(ratingBounds.x + ratingBounds.width).toBeLessThanOrEqual(testInfo.project.use.viewport.width);
  const ratingsFit = await page.locator('.cp-guided-matrix button').evaluateAll(buttons => buttons.every(button => {
    const bounds = button.getBoundingClientRect();
    return bounds.width >= 44 && bounds.height >= 44 && bounds.left >= 0 && bounds.right <= window.innerWidth;
  }));
  expect(ratingsFit, 'Every matrix rating is at least 44px and reachable without horizontal scrolling').toBe(true);
  await snapshot(page, testInfo, 'phase2-matrix');
  const mobile = testInfo.project.use.viewport.width < 768;
  const selectSection = async value => {
    if (mobile) await page.locator('#phase-2-section').selectOption(value);
    else await page.locator('.cp-guided-section-button').filter({ hasText: value === 'skills-assessment' ? 'Your strengths' : value === 'problem-identification' ? 'Problems worth solving' : 'What suits you' }).click();
  };
  await selectSection('skills-assessment');
  await page.locator('.cp-guided-button-secondary').click();
  await expect(page.locator('.cp-guided-question-heading')).toHaveText('Which causes or missions resonate most strongly with you?');
  await expect(page.locator('.cp-guided-question-heading')).toBeFocused();
  await snapshot(page, testInfo, 'phase2-ranking');
  await page.locator('.cp-guided-ranking-available button').first().click();
  await expect(page.locator('.cp-guided-ranking-actions')).toHaveCount(1);
  await selectSection('problem-identification');
  const draft = 'Shop owners discard surplus, duplicate stock checks, and lack reliable demand signals.';
  const saveResponse = page.waitForResponse(response => /\/api\/assessment\/\d+\/response$/.test(response.url()) && response.status() < 300);
  await page.locator('textarea.cp-guided-input').fill(draft);
  expect((await page.locator('textarea.cp-guided-input').boundingBox()).height).toBeGreaterThanOrEqual(120);
  const saved = await (await saveResponse).json();
  expect(saved).toBeTruthy();
  await expect(page.locator('.cp-guided-save')).toContainText(/Saved|saved/);
  await snapshot(page, testInfo, 'phase2-draft');
  await page.reload();
  await expect(page.locator('.cp-guided-question-heading')).toBeVisible();
  await selectSection('core-alignment');
  await expect(page.getByRole('button', { name: 'Creative Work (Design, Writing, Art), Growth Potential: 5 of 5', exact: true })).toHaveAttribute('aria-pressed', 'true');
  await expect(page.locator('.cp-guided-matrix button[aria-pressed="true"]')).toHaveCount(1);
  await snapshot(page, testInfo, 'phase2-single-cell-restored-with-no-inferred-ratings');
  await selectSection('problem-identification');
  await expect(page.locator('textarea.cp-guided-input')).toHaveValue(draft);

  // A persisted partial answer is not phase completion or market readiness.
  await page.goto('/dashboard');
  const canonicalResponse = await apiJson(await request.get(`${API}/v1/venture/state`, { headers }));
  const canonical = canonicalResponse.venture_state;
  expect(canonical.phase_gates.idea_discovery.validated).toBe(false);
  expect(canonical.phase_gates.market_research.locked).toBe(true);
  const nextRoute = await page.locator('.cp-next-step a').getAttribute('href');
  expect(nextRoute).toBe('/assessment/idea-discovery');
  await expect(page.locator('#dashboard-next-title')).toHaveText('Continue phase 2: Your idea');
  await expect(page.locator('.cp-safety-guidance summary').filter({ hasText: 'Hiring a team' })).toBeVisible();
  await expect(page.locator('.cp-safety-guidance summary').filter({ hasText: 'Public launch' })).toBeVisible();
  await page.getByRole('combobox', { name: 'Language', exact: true }).selectOption('nl');
  await expect(page.locator('#dashboard-next-title')).toHaveText('Ga verder met stap 2: Je idee');
  await expect(page.locator('.cp-safety-guidance summary').filter({ hasText: 'Mensen aannemen' })).toBeVisible();
  await expect(page.locator('.cp-safety-guidance summary').filter({ hasText: 'Publiek lanceren' })).toBeVisible();
  await expect(page.locator('.cp-next-step a')).toHaveAttribute('href', nextRoute);
  await snapshot(page, testInfo, 'dashboard-canonical-live-nl');
  await page.getByRole('combobox', { name: 'Taal', exact: true }).selectOption('en');
  await expect(page.locator('#dashboard-next-title')).toHaveText('Continue phase 2: Your idea');
  await expect(page.locator('.cp-next-step a')).toHaveAttribute('href', nextRoute);
  await page.goto('/assessment/idea-discovery');
  await expect(page.locator('.cp-guided-question-heading')).toBeVisible();
  await selectSection('problem-identification');
  await expect(page.locator('textarea.cp-guided-input')).toHaveValue(draft);
  if (mobile) await page.locator('#phase-2-section').selectOption('results');
  else await page.locator('.cp-guided-section-button').filter({ hasText: 'Review your answers' }).click();
  await expect(page.locator('.cp-guided-button-primary')).toBeDisabled();
  const lockedLater = await request.post(`${API}/assessment/start/market_research`, { headers });
  expect([403, 409]).toContain(lockedLater.status());
  await page.goto('/assessment/market-research');
  await expect(page.locator('.cp-guided-question-heading')).toHaveCount(0);
  await expect(page.getByRole('heading', { name: /Market Research is not yet accessible/i })).toBeVisible();
  expect(pageErrors).toEqual([]);
  expect(updateDepthErrors).toEqual([]);
  // The two deliberate transport failures above are the only expected errors.
  expect(consoleErrors.filter(message => !/status of 503\b/.test(message))).toEqual([]);
  expect(consoleErrors.filter(message => /status of 503\b/.test(message))).toHaveLength(2);
});
