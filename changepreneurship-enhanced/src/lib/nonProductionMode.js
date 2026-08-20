export const NON_PRODUCTION_MODE = Object.freeze({
  DEVELOPMENT: 'DEVELOPMENT',
  DEMO: 'DEMO',
  E2E: 'E2E',
  TEST: 'TEST',
  TEST_HELPER: 'TEST_HELPER',
})

const EXPLICIT_MODES = new Set([
  NON_PRODUCTION_MODE.DEMO,
  NON_PRODUCTION_MODE.E2E,
  NON_PRODUCTION_MODE.TEST,
  NON_PRODUCTION_MODE.TEST_HELPER,
])

export function resolveNonProductionMode(environment = {}) {
  const explicitMode = typeof environment.VITE_APP_MODE === 'string'
    ? environment.VITE_APP_MODE.trim().toUpperCase().replaceAll('-', '_')
    : ''

  if (EXPLICIT_MODES.has(explicitMode)) return explicitMode
  if (environment.DEV === true) return NON_PRODUCTION_MODE.DEVELOPMENT
  return null
}
