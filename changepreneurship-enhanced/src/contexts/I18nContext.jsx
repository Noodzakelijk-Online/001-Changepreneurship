import { createContext, useCallback, useContext, useMemo, useState } from 'react';
import { formatLocaleDate, loadLocale, saveLocale, translate } from '../i18n';

const I18nContext = createContext();

export function I18nProvider({ children }) {
  const [locale, setActiveLocale] = useState(loadLocale);
  const setLocale = useCallback((value) => setActiveLocale(saveLocale(value)), []);
  const t = useCallback((key) => translate(locale, key), [locale]);
  const formatDate = useCallback((value, options) => formatLocaleDate(locale, value, options), [locale]);
  const value = useMemo(() => ({ locale, setLocale, t, formatDate }), [formatDate, locale, setLocale, t]);

  return <I18nContext.Provider value={value}>{children}</I18nContext.Provider>;
}

export function useI18n() {
  const context = useContext(I18nContext);
  if (!context) throw new Error('useI18n must be used within an I18nProvider');
  return context;
}
