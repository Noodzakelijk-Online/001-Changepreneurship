import assert from 'node:assert/strict';
import { DEFAULT_LOCALE, LOCALE_STORAGE_KEY, formatLocaleDate, loadLocale, messages, saveLocale, translate } from './i18n.js';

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
assert.equal(translate('nl', 'action.delivered'), 'Bezorgd');
assert.equal(
  formatLocaleDate('nl', '2026-07-28T10:30:00Z', { day: 'numeric', month: 'long' }),
  new Intl.DateTimeFormat('nl-NL', { day: 'numeric', month: 'long' }).format(new Date('2026-07-28T10:30:00Z')),
);
