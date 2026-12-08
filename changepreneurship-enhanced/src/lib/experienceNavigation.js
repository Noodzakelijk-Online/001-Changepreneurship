/** Founder-facing navigation; route identity is independent of display language. */
export const displayText = (locale, nl, en) => locale === 'nl' ? nl : en

export const primaryNavigation = [
  { path: '/dashboard', nl: 'Overzicht', en: 'Overview', icon: 'home', matches: ['/dashboard'] },
  { path: '/assessment', nl: 'Mijn route', en: 'My journey', icon: 'route', matches: ['/assessment', '/onboarding', '/prepare', '/welcome-back'] },
  { path: '/venture-builder', nl: 'Componenten', en: 'Components', icon: 'layers', matches: ['/venture-builder'] },
  { path: '/action-center', nl: 'Acties & bewijs', en: 'Actions & evidence', icon: 'check', matches: ['/action-center', '/evidence-ledger', '/assumptions', '/mvp-action-review'] },
]

export const toolNavigation = [
  { path: '/venture-profile', nl: 'Ventureprofiel', en: 'Venture profile', icon: 'profile' },
  { path: '/venture-blueprint', nl: 'Bedrijfsblauwdruk & Playbooks', en: 'Venture Blueprint & Playbooks', icon: 'network' },
  { path: '/financial-records', nl: 'Financiële administratie', en: 'Financial records', icon: 'wallet' },
  { path: '/strategy-engine', nl: 'Richting & keuzes', en: 'Direction & decisions', icon: 'compass' },
  { path: '/startup-toolkit', nl: 'Ondernemersblauwdruk & Toolkit', en: 'Founder Toolkit & Operations', icon: 'wrench' },
  { path: '/venture-environment', nl: 'Ventureomgeving', en: 'Venture environment', icon: 'building' },
  { path: '/ai-insights', nl: 'Inzichten', en: 'Insights', icon: 'sparkles' },
  { path: '/va-dashboard', nl: 'VA Kwaliteit & Scanners', en: 'VA Quality & Scanners', icon: 'sparkles', operatorOnly: true },
  { path: '/value-zone', nl: 'Jouw waarde', en: 'Your value', icon: 'lightbulb' },
  { path: '/mind-mapping', nl: 'Ideeën verbinden', en: 'Connect ideas', icon: 'network' },
  { path: '/post-journey', nl: 'Verder na de route', en: 'Beyond the journey', icon: 'flag', lateStageOnly: true },
  { path: '/graduation', nl: 'De balans opmaken', en: 'Review readiness', icon: 'flag', lateStageOnly: true },
  { path: '/pivot-or-close', nl: 'Bijstellen of stoppen', en: 'Pivot or close', icon: 'route', lateStageOnly: true },
  { path: '/get-professional-help', nl: 'Professionele hulp', en: 'Professional support', icon: 'help' },
  { path: '/assessment-history', nl: 'Eerdere antwoorden', en: 'Answer history', icon: 'history' },
  { path: '/resources', nl: 'Documentencentrum · projectteam', en: 'Documents · project team', icon: 'files', operatorOnly: true },
  { path: '/', nl: 'Changepreneurship-website', en: 'Changepreneurship website', icon: 'external' },
]

export function visibleToolNavigation(items = toolNavigation, { isOperator = false, showLateStage = false } = {}) {
  return items.filter((item) => {
    if (item.operatorOnly && !isOperator) return false
    if (item.lateStageOnly && !showLateStage) return false
    return true
  })
}

export const actionNavigation = [
  { path: '/action-center', nl: 'Acties', en: 'Actions' },
  { path: '/evidence-ledger', nl: 'Bewijs', en: 'Evidence' },
  { path: '/assumptions', nl: 'Aannames', en: 'Assumptions' },
  { path: '/mvp-action-review', nl: 'Praktijkreview', en: 'Practice review' },
]
export const accountNavigation = [
  { path: '/account-settings', nl: 'Account', en: 'Account' },
  { path: '/profile', nl: 'Profiel', en: 'Profile' },
  { path: '/connected-accounts', nl: 'Koppelingen', en: 'Connections' },
  { path: '/consent-settings', nl: 'Toestemming', en: 'Consent' },
  { path: '/privacy', nl: 'Privacy', en: 'Privacy' },
  { path: '/billing', nl: 'Tegoed & verbruik', en: 'Credits & usage' },
  { path: '/pricing', nl: 'Tarieven', en: 'Pricing' },
]
export const supportNavigation = [
  { path: '/workspaces', nl: 'Team', en: 'Team', icon: 'team' },
  { path: '/account-settings', nl: 'Instellingen', en: 'Settings', icon: 'settings', matches: accountNavigation.map(item => item.path) },
  { path: '/help', nl: 'Help', en: 'Help', icon: 'help' },
]

export function pathMatches(pathname, path) {
  return pathname === path || (path !== '/' && pathname.startsWith(`${path}/`))
}
export function navigationIsActive(item, pathname) {
  return (item.matches || [item.path]).some(path => pathMatches(pathname, path))
}
export function experienceRoute(pathname, locale = 'en') {
  const routes = [...actionNavigation, ...accountNavigation, ...primaryNavigation, ...toolNavigation, ...supportNavigation,
    { path: '/notifications', nl: 'Meldingen', en: 'Notifications' },
    { path: '/onboarding', nl: 'Kennismaken', en: 'Getting started' },
    { path: '/prepare', nl: 'Ruimte maken', en: 'Make room to begin' },
    { path: '/welcome-back', nl: 'Welkom terug', en: 'Welcome back' },
    { path: '/mode', nl: 'Volgende hoofdstuk', en: 'Your next chapter' },
  ]
  const item = routes.find(route => pathMatches(pathname, route.path))
  return item ? displayText(locale, item.nl, item.en) : displayText(locale, 'Werkruimte', 'Workspace')
}
