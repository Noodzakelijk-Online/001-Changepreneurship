import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'

import { NON_PRODUCTION_MODE, resolveNonProductionMode } from '../../lib/nonProductionMode.js'

const bannerSource = readFileSync(new URL('./NonProductionBanner.jsx', import.meta.url), 'utf8')
const appSource = readFileSync(new URL('../../App.jsx', import.meta.url), 'utf8')

test('ordinary production builds do not render a non-production mode', () => {
  assert.equal(resolveNonProductionMode({ DEV: false, PROD: true, MODE: 'production' }), null)
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: '' }), null)
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: 'production' }), null)
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: 'customer-name' }), null)
})

test('development builds render the development warning', () => {
  assert.equal(
    resolveNonProductionMode({ DEV: true, PROD: false }),
    NON_PRODUCTION_MODE.DEVELOPMENT,
  )
})

test('allowlisted demo, E2E, and test-helper builds render an explicit warning', () => {
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: 'DEMO' }), NON_PRODUCTION_MODE.DEMO)
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: 'E2E' }), NON_PRODUCTION_MODE.E2E)
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: 'TEST' }), NON_PRODUCTION_MODE.TEST)
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: 'test-helper' }), NON_PRODUCTION_MODE.TEST_HELPER)
})

test('public sensitive routes and the authenticated layout both own a warning surface', () => {
  assert.match(bannerSource, /resolveNonProductionMode\(import\.meta\.env\)/)
  assert.match(bannerSource, /if \(!mode\) return null/)
  assert.match(bannerSource, /role="status"/)
  assert.match(bannerSource, /environment\.nonProduction\.description/)
  assert.match(appSource, /function PublicNonProductionLayout\(\)[\s\S]*<NonProductionBanner \/>[\s\S]*<Outlet \/>/)
  assert.match(appSource, /<Route element=\{<PublicNonProductionLayout \/>\}>[\s\S]*path="\/login"/)
  assert.match(appSource, /<NonProductionBanner withSidebarOffset \/>/)
  assert.match(bannerSource, /withSidebarOffset \? 'pl-14 pr-4' : 'px-4'/)
})

test('the explicit E2E build label is allowlisted without enabling unknown labels', () => {
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: 'E2E' }), NON_PRODUCTION_MODE.E2E)
  assert.equal(resolveNonProductionMode({ DEV: false, VITE_APP_MODE: 'customer-e2e' }), null)
})
