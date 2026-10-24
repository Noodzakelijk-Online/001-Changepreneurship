import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { DEFAULT_LOCALE, LOCALE_STORAGE_KEY, applyDocumentLocale, formatLocaleDate, loadLocale, messages, saveLocale, translate } from './i18n.js';

const storage = new Map();
const memoryStorage = {
  getItem: (key) => storage.get(key) ?? null,
  setItem: (key, value) => storage.set(key, value),
};

assert.equal(DEFAULT_LOCALE, 'en');
assert.deepEqual(Object.keys(messages.en), Object.keys(messages.nl));
assert.equal(loadLocale(memoryStorage), 'en');
assert.equal(saveLocale('nl', memoryStorage), 'nl');
assert.equal(storage.get(LOCALE_STORAGE_KEY), 'nl');
assert.equal(loadLocale(memoryStorage), 'nl');
assert.equal(loadLocale({ getItem: () => 'nl-NL' }), 'en');
const localStorageDescriptor = Object.getOwnPropertyDescriptor(globalThis, 'localStorage');
try {
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, get: () => { throw new Error('storage denied'); } });
  assert.equal(loadLocale(), 'en');
} finally {
  if (localStorageDescriptor) Object.defineProperty(globalThis, 'localStorage', localStorageDescriptor);
  else delete globalThis.localStorage;
}
assert.equal(translate('nl', 'settings.language.title'), 'Taal');
assert.equal(translate('en', 'settings.language.title'), 'Language');
assert.equal(translate('nl', 'auth.register.title'), 'Account aanmaken');
assert.equal(translate('nl', 'auth.login.title'), 'Welkom terug');
assert.equal(translate('nl', 'action.delivered'), 'Bezorgd');
assert.equal(translate('nl', 'assessment.save.retry'), 'Opnieuw opslaan');
assert.match(translate('en', 'consent.followup.notice'), /When you start an outcome check-in/);
assert.match(translate('nl', 'consent.followup.notice'), /Wanneer je een uitkomstcheck-in start/);
assert.match(translate('en', 'consent.followup.notice'), /2, 3, 5, 7, and 10 years/);
assert.match(translate('nl', 'consent.followup.notice'), /2, 3, 5, 7 en 10 jaar/);
assert.match(translate('en', 'consent.insolvency.notice'), /separate from outcome follow-up/);
assert.match(translate('nl', 'consent.insolvency.notice'), /los van vervolgmetingen/);
assert.match(translate('en', 'outcomes.insolvency.notice'), /self-reported and is not independently verified/);
assert.match(translate('nl', 'outcomes.insolvency.notice'), /zelfgerapporteerd en niet onafhankelijk geverifieerd/);
assert.equal(translate('nl', 'action.time.minutesAgo', { count: 3 }), '3 min geleden');
assert.equal(translate('en', 'common.pageOf', { page: 2, totalPages: 4 }), 'Page 2 of 4');
assert.equal(translate('en', 'common.pageOf', { page: 2 }), 'Page 2 of {totalPages}');
assert.equal(
  formatLocaleDate('nl', '2026-07-28T10:30:00Z', { day: 'numeric', month: 'long' }),
  new Intl.DateTimeFormat('nl-NL', { day: 'numeric', month: 'long' }).format(new Date('2026-07-28T10:30:00Z')),
);
assert.equal(formatLocaleDate('en', 'not-a-date'), '');
const fakeDocument = { documentElement: { lang: 'en' } };
assert.equal(applyDocumentLocale('nl', fakeDocument), 'nl');
assert.equal(fakeDocument.documentElement.lang, 'nl');
assert.equal(applyDocumentLocale('en', fakeDocument), 'en');
assert.equal(fakeDocument.documentElement.lang, 'en');

const translatedSurfaces = [
  './components/auth/AuthModal.jsx',
  './components/auth/LoginForm.jsx',
  './components/auth/RegisterForm.jsx',
  './components/assessment/AssessmentShell.jsx',
  './components/layout/SideNav.jsx',
  './pages/ActionCenterPage.jsx',
  './pages/AIInsightsPage.jsx',
  './pages/ConnectedAccountsPage.jsx',
  './pages/HelpCenterPage.jsx',
  './pages/NotificationInboxPage.jsx',
  './pages/OutcomeFollowUpPage.jsx',
  './pages/PrivacyPage.jsx',
  './pages/AccountDeletionConfirmationPage.jsx',
  './pages/ConsentSettingsPage.jsx',
  './pages/FinancialRecordsPage.jsx',
  './pages/OnboardingPage.jsx',
  './pages/WorkspaceInvitationPage.jsx',
  './pages/WorkspaceTeamPage.jsx',
];

for (const relativePath of translatedSurfaces) {
  const source = readFileSync(new URL(relativePath, import.meta.url), 'utf8');
  const keys = new Set([
    ...[...source.matchAll(/\bt\(\s*['"]([^'"]+)['"]/g)].map(match => match[1]),
    ...[...source.matchAll(/(?:headingKey|labelKey):\s*['"]([^'"]+)['"]/g)].map(match => match[1]),
  ]);
  for (const key of keys) {
    for (const locale of ['en', 'nl']) {
      assert.ok(
        Object.hasOwn(messages[locale], key),
        `${relativePath} uses missing ${locale} translation key: ${key}`,
      );
    }
  }
}
