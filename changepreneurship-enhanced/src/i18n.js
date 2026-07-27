export const DEFAULT_LOCALE = 'en';
export const LOCALE_STORAGE_KEY = 'cp_locale';

export const locales = {
  en: { label: 'English', intl: 'en-GB' },
  nl: { label: 'Nederlands', intl: 'nl-NL' },
};

export const messages = {
  en: {
    'language.english': 'English',
    'language.dutch': 'Dutch',
    'settings.title': 'Account Settings',
    'settings.username': 'Username',
    'settings.saveUsername': 'Save Username',
    'settings.usernameUpdated': 'Username updated.',
    'settings.usernameFailed': 'Failed to update username.',
    'settings.password': 'Change Password',
    'settings.currentPassword': 'Current Password',
    'settings.newPassword': 'New Password',
    'settings.confirmPassword': 'Confirm New Password',
    'settings.changePassword': 'Change Password',
    'settings.passwordChanged': 'Password changed.',
    'settings.passwordMismatch': 'Passwords do not match.',
    'settings.passwordTooShort': 'Password must be at least 8 characters.',
    'settings.passwordFailed': 'Failed to change password.',
    'settings.language.title': 'Language',
    'settings.language.label': 'Display language',
    'settings.language.hint': 'Changes apply immediately and stay on this device.',
    'action.delivered': 'Delivered',
  },
  nl: {
    'language.english': 'Engels',
    'language.dutch': 'Nederlands',
    'settings.title': 'Accountinstellingen',
    'settings.username': 'Gebruikersnaam',
    'settings.saveUsername': 'Gebruikersnaam opslaan',
    'settings.usernameUpdated': 'Gebruikersnaam bijgewerkt.',
    'settings.usernameFailed': 'Gebruikersnaam kon niet worden bijgewerkt.',
    'settings.password': 'Wachtwoord wijzigen',
    'settings.currentPassword': 'Huidig wachtwoord',
    'settings.newPassword': 'Nieuw wachtwoord',
    'settings.confirmPassword': 'Nieuw wachtwoord bevestigen',
    'settings.changePassword': 'Wachtwoord wijzigen',
    'settings.passwordChanged': 'Wachtwoord gewijzigd.',
    'settings.passwordMismatch': 'Wachtwoorden komen niet overeen.',
    'settings.passwordTooShort': 'Wachtwoord moet minstens 8 tekens bevatten.',
    'settings.passwordFailed': 'Wachtwoord kon niet worden gewijzigd.',
    'settings.language.title': 'Taal',
    'settings.language.label': 'Weergavetaal',
    'settings.language.hint': 'Wijzigingen worden direct toegepast en blijven op dit apparaat bewaard.',
    'action.delivered': 'Bezorgd',
  },
};

export function resolveLocale(value) {
  return Object.hasOwn(locales, value) ? value : DEFAULT_LOCALE;
}

export function loadLocale(storage) {
  try {
    const activeStorage = storage === undefined ? globalThis.localStorage : storage;
    return resolveLocale(activeStorage?.getItem(LOCALE_STORAGE_KEY));
  } catch {
    return DEFAULT_LOCALE;
  }
}

export function saveLocale(value, storage) {
  const locale = resolveLocale(value);
  try {
    const activeStorage = storage === undefined ? globalThis.localStorage : storage;
    activeStorage?.setItem(LOCALE_STORAGE_KEY, locale);
  } catch {
    // Storage can be unavailable in private browsing; keep the active choice in memory.
  }
  return locale;
}

export function translate(locale, key) {
  return messages[resolveLocale(locale)][key] ?? messages.en[key] ?? key;
}

export function formatLocaleDate(locale, value, options) {
  return new Intl.DateTimeFormat(locales[resolveLocale(locale)].intl, options).format(new Date(value));
}
