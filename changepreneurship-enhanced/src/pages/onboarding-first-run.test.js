import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';

const app = readFileSync(new URL('../App.jsx', import.meta.url), 'utf8');
const onboarding = readFileSync(new URL('./OnboardingPage.jsx', import.meta.url), 'utf8');
const onboardingState = readFileSync(new URL('../lib/onboardingState.js', import.meta.url), 'utf8');
const i18nContext = readFileSync(new URL('../contexts/I18nContext.jsx', import.meta.url), 'utf8');

assert.match(app, /function OnboardingGate\(\{ children \}\)/);
assert.match(app, /from ['"]\.\/contexts\/I18nContext\.jsx['"]/);
assert.match(onboarding, /from ['"]\.\.\/contexts\/I18nContext\.jsx['"]/);
assert.match(i18nContext, /from ['"]\.\.\/i18n\.js['"]/);
assert.match(app, /<I18nProvider>[\s\S]*?<AssessmentProvider>[\s\S]*?<RouterProvider router=\{appRouter\}/);
assert.match(app, /createBrowserRouter\(\[\{ path: '\*', element: <ApplicationRoutes \/> \}\]\)/);
assert.match(app, /loadOnboardingStatus\(\)/);
assert.match(onboardingState, /apiService\.request\(endpoint\)/);
assert.match(onboardingState, /request\('\/v1\/onboarding\/state'\)/);
assert.match(app, /status === ONBOARDING_STATUS\.UNKNOWN/);
assert.match(app, /status === ONBOARDING_STATUS\.INCOMPLETE && location\.pathname !== '\/onboarding'/);
assert.match(app, /status === ONBOARDING_STATUS\.COMPLETE && location\.pathname === '\/onboarding'/);
assert.match(app, /<OnboardingGate>/);
assert.match(onboarding, /result\.success/);
assert.match(onboarding, /markOnboardingDone\(\);/);
