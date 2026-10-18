// @ts-check
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { test, expect } from '@playwright/test'

const appSource = readFileSync(resolve(process.cwd(), '../changepreneurship-enhanced/src/App.jsx'), 'utf8')
const staticRoutes = [...appSource.matchAll(/<Route path="([^"]+)"/g)]
  .map(match => match[1]).filter(path => !path.includes(':') && path !== '*')
const phaseRoutes = [
  'self-discovery-assessment', 'idea-discovery', 'market-research',
  'business-pillars-planning', 'product-concept-testing',
  'business-development', 'business-prototype-testing',
].map(slug => `/assessment/${slug}`)
const modeRoutes = ['continue', 'pivot', 'pause', 'stop', 'scale', 'optimization', 'monitoring']
  .map(mode => `/mode/${mode}`)
const routes = [...new Set([...staticRoutes, ...phaseRoutes, ...modeRoutes])]
const capturedRoutes = new Set(['/dashboard', '/venture-builder', '/resources', '/account-settings'])
const expectedGateFailures = {
  '/resources': [{ path: '/api/v1/project-resources', status: 403 }],
  '/pivot-or-close': [{ path: '/api/v1/post-journey/closure-plan', status: 400 }],
  // This documented 404 means no optional legacy EntrepreneurProfile exists.
  '/profile': [{ path: '/api/auth/profile', status: 404 }],
}
const allowedDerivedPosts = new Set([
  // These existing endpoints recompute only the disposable founder's state or
  // return a closure-plan eligibility result; no delivery, payment or provider.
  '/api/v1/venture/state/refresh',
  '/api/v1/post-journey/closure-plan',
  '/api/v1/routing/contradictions',
])

let fixtureToken
test.use({ storageState: { cookies: [], origins: [] } })
test.beforeAll(async ({ request, baseURL }) => {
  expect(['127.0.0.1', 'localhost', 'frontend-e2e']).toContain(new URL(baseURL).hostname)
  const response = await request.post('/api/auth/login', {
    data: { username: 'demo_full', password: 'DemoFull2024!' },
  })
  expect(response.status(), 'The isolated demo fixture must authenticate').toBe(200)
  const data = await response.json()
  expect(typeof data.session_token).toBe('string')
  fixtureToken = data.session_token
})

test.afterAll(async ({ request }) => {
  if (fixtureToken) {
    await request.post('/api/auth/logout', { headers: { Authorization: `Bearer ${fixtureToken}` } })
  }
})

for (const width of [1440, 390]) {
  test(`@route-overhaul readonly route inventory at ${width}px`, async ({ page }, testInfo) => {
    test.setTimeout(240000)
    await page.setViewportSize({ width, height: width === 390 ? 844 : 1000 })
    await page.addInitScript(token => {
      localStorage.setItem('cp_locale', 'en')
      sessionStorage.setItem('changepreneurship_session_token', token)
    }, fixtureToken)
    let current
    page.on('pageerror', error => { current?.pageErrors.push(error.message) })
    page.on('console', message => {
      if (message.type() === 'error') current?.consoleErrors.push(message.text())
    })
    page.on('response', response => {
      if (response.status() >= 400 && new URL(response.url()).pathname.startsWith('/api/')) {
        current?.apiFailures.push({ path: new URL(response.url()).pathname, status: response.status() })
      }
    })
    await page.route('**/api/**', async route => {
      const request = route.request()
      const path = new URL(request.url()).pathname
      const readonlyJourney = path === '/api/mvp/journey-state'
        && request.method() === 'POST' && request.postDataJSON()?.create_action === false
        && !new URL(request.url()).searchParams.has('create_action')
      if (!['GET', 'HEAD', 'OPTIONS'].includes(request.method()) && !allowedDerivedPosts.has(path) && !readonlyJourney) {
        current?.blockedMutations.push({ path, method: request.method() })
        await route.fulfill({
          status: 503,
          contentType: 'application/json',
          body: JSON.stringify({ error: 'Read-only UI audit: this action was not dispatched.', code: 'QA_READ_ONLY' }),
        })
        return
      }
      await route.continue()
    })

    const audit = []
    for (const path of routes) {
      await test.step(path, async () => {
        current = { path, width, pageErrors: [], consoleErrors: [], apiFailures: [], blockedMutations: [] }
        await page.goto(path)
        await page.waitForLoadState('networkidle', { timeout: 5000 }).catch(() => {})
        const rendered = await page.evaluate(() => {
          const visible = element => {
            const rect = element.getBoundingClientRect()
            const style = getComputedStyle(element)
            return rect.width > 0 && rect.height > 0 && style.visibility !== 'hidden'
              && style.display !== 'none' && !element.closest('[inert], [aria-hidden="true"]')
          }
          const headings = [...document.querySelectorAll('h1, h2')].filter(visible)
            .map(element => ({ level: element.tagName, text: element.textContent.trim() }))
          const controls = [...document.querySelectorAll('button, input, select, textarea, a[href], summary')]
            .filter(visible).map(element => {
              const rect = element.getBoundingClientRect()
              let ancestor = element.parentElement
              let withinHorizontalScroller = false
              while (ancestor) {
                if (['auto', 'scroll'].includes(getComputedStyle(ancestor).overflowX)
                  && ancestor.scrollWidth > ancestor.clientWidth) {
                  withinHorizontalScroller = true
                  break
                }
                ancestor = ancestor.parentElement
              }
              return {
                tag: element.tagName,
                label: (element.getAttribute('aria-label') || element.getAttribute('title') || element.textContent || element.getAttribute('name') || '').trim().slice(0, 100),
                width: Math.round(rect.width), height: Math.round(rect.height),
                left: Math.round(rect.left), right: Math.round(rect.right),
                withinHorizontalScroller,
              }
            })
          return {
            title: document.title,
            fonts: ['body', 'h1', '.cp-next-step p'].map(selector => {
              const element = document.querySelector(selector)
              return { selector, fontFamily: element ? getComputedStyle(element).fontFamily : null }
            }),
            resolvedPath: location.pathname,
            headings,
            documentWidth: document.documentElement.scrollWidth,
            meaningfulTextLength: (document.querySelector('main') || document.querySelector('#root'))?.textContent.trim().length || 0,
            frameworkOverlay: Boolean(document.querySelector('vite-error-overlay')),
            compactControls: controls.filter(control => control.height < 44 || control.width < 24).slice(0, 12),
            unlabelledButtons: controls.filter(control => control.tag === 'BUTTON' && !control.label).slice(0, 12),
            clippedControls: controls.filter(control => !control.withinHorizontalScroller && (control.left < -1 || control.right > innerWidth + 1)).slice(0, 12),
          }
        })
        Object.assign(current, rendered)
        const expectedFailures = expectedGateFailures[path] || []
        current.unexpectedApiFailures = current.apiFailures.filter(failure =>
          !expectedFailures.some(expected => expected.path === failure.path && expected.status === failure.status))
        current.unexpectedConsoleErrors = current.consoleErrors.filter(message =>
          !expectedFailures.some(expected => message.startsWith('Failed to load resource:')
            && message.includes(`status of ${expected.status}`)))
        audit.push(current)
        if (capturedRoutes.has(path) || rendered.documentWidth > width + 1 || current.pageErrors.length) {
          await page.screenshot({ path: testInfo.outputPath(`${path.slice(1).replaceAll('/', '-')}-${width}.png`) })
        }
        expect.soft(rendered.title, `${path}: page identity`).toMatch(/Changepreneurship/i)
        expect.soft(rendered.meaningfulTextLength, `${path}: nonblank page or explicit gate`).toBeGreaterThan(80)
        expect.soft(rendered.frameworkOverlay, `${path}: framework error overlay`).toBe(false)
        expect.soft(current.pageErrors, `${path}: runtime errors`).toEqual([])
        expect.soft(current.unexpectedConsoleErrors, `${path}: console errors beyond expected access/eligibility gates`).toEqual([])
        expect.soft(current.unexpectedApiFailures, `${path}: API failures beyond expected access/eligibility gates`).toEqual([])
        expect.soft(rendered.headings.length, `${path}: accessible page or gate heading`).toBeGreaterThan(0)
        expect.soft(rendered.documentWidth, `${path}: horizontal overflow`).toBeLessThanOrEqual(width + 1)
      })
    }
    await testInfo.attach(`route-audit-${width}.json`, {
      body: Buffer.from(JSON.stringify(audit, null, 2)), contentType: 'application/json',
    })
    console.log(JSON.stringify({
      width, routes: audit.length,
      runtimeErrors: audit.filter(item => item.pageErrors.length).map(item => item.path),
      unexpectedConsoleErrors: audit.filter(item => item.unexpectedConsoleErrors.length).map(item => ({ path: item.path, errors: item.unexpectedConsoleErrors })),
      unexpectedApiFailures: audit.filter(item => item.unexpectedApiFailures.length).map(item => ({ path: item.path, errors: item.unexpectedApiFailures })),
      horizontalOverflow: audit.filter(item => item.documentWidth > width + 1).map(item => ({ path: item.path, documentWidth: item.documentWidth })),
      noHeading: audit.filter(item => !item.headings.length).map(item => item.path),
      blockedMutations: audit.filter(item => item.blockedMutations.length).map(item => ({ path: item.path, requests: item.blockedMutations })),
      compactControls: audit.filter(item => item.compactControls.length).map(item => ({ path: item.path, count: item.compactControls.length })),
      unlabelledButtons: audit.filter(item => item.unlabelledButtons.length).map(item => ({ path: item.path, controls: item.unlabelledButtons })),
    }))
  })
}

test('@route-followup important pages retain Segoe UI and provide desktop/mobile evidence', async ({ page }, testInfo) => {
  test.setTimeout(45000)
  await page.addInitScript(token => {
    localStorage.setItem('cp_locale', 'en')
    sessionStorage.setItem('changepreneurship_session_token', token)
  }, fixtureToken)
  for (const width of [1440, 390]) {
    await page.setViewportSize({ width, height: width === 390 ? 844 : 1000 })
    for (const path of capturedRoutes) {
      await page.goto(path)
      await page.waitForLoadState('networkidle', { timeout: 5000 }).catch(() => {})
      const fonts = await page.evaluate(() => ['body', 'h1', '.cp-next-step p'].map(selector => {
        const element = document.querySelector(selector)
        return { selector, fontFamily: element ? getComputedStyle(element).fontFamily : null }
      }))
      console.log(JSON.stringify({ path, width, fonts }))
      await page.screenshot({ path: testInfo.outputPath(`${path.slice(1)}-${width}.png`) })
      for (const entry of fonts.filter(entry => entry.fontFamily)) {
        expect.soft(entry.fontFamily, `${path} ${entry.selector}`).toContain('Segoe UI')
      }
    }
  }
})

test('@route-followup professional guidance and evidence failures never become success', async ({ page }, testInfo) => {
  let guidancePosts = 0
  let evidencePosts = 0
  await page.addInitScript(token => {
    localStorage.setItem('cp_locale', 'en')
    sessionStorage.setItem('changepreneurship_session_token', token)
  }, fixtureToken)
  await page.route('**/api/v1/actions/request-referral', async route => {
    guidancePosts += 1
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'QA guidance service unavailable.' }) })
  })
  await page.route('**/api/v1/evidence/ledger', async route => {
    if (route.request().method() !== 'POST') { await route.continue(); return }
    evidencePosts += 1
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'QA evidence save unavailable.' }) })
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/get-professional-help')
  const prepare = page.getByRole('button', { name: 'Prepare guidance', exact: true })
  await expect(prepare).toBeVisible()
  expect(guidancePosts).toBe(0)
  expect(evidencePosts).toBe(0)
  await prepare.click()
  await expect(page.getByRole('alert')).toContainText('QA guidance service unavailable.')
  expect(guidancePosts).toBe(1)
  const record = page.getByRole('button', { name: 'I have spoken with a professional', exact: true })
  await record.click()
  await expect(page.getByRole('alert')).toContainText('QA evidence save unavailable.')
  await expect(record).toBeEnabled()
  await expect(page.getByText('Evidence recorded', { exact: true })).toHaveCount(0)
  expect(evidencePosts).toBe(1)
  await page.screenshot({ path: testInfo.outputPath('professional-guidance-failure-390.png') })
})

test('@route-followup runway requires explicit values and preserves entries when saving fails', async ({ page }, testInfo) => {
  const patches = []
  await page.addInitScript(token => {
    localStorage.setItem('cp_locale', 'en')
    sessionStorage.setItem('changepreneurship_session_token', token)
  }, fixtureToken)
  await page.route('**/api/v1/user/runway', async route => {
    if (route.request().method() !== 'PATCH') { await route.continue(); return }
    patches.push(route.request().postDataJSON())
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'QA runway save unavailable.' }) })
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/dashboard')
  await page.locator('summary').filter({ hasText: 'Progress and evidence' }).click()
  await page.getByRole('button', { name: 'Edit runway', exact: true }).click()
  const savings = page.getByLabel('Savings (€)', { exact: true })
  const expenses = page.getByLabel('Monthly expenses (€)', { exact: true })
  const form = page.locator('form').filter({ has: page.locator('#runway-savings') })
  const update = form.getByRole('button', { name: 'Update Runway', exact: true })
  await expect(update).toBeDisabled()
  await expenses.fill('100')
  await expect(update).toBeDisabled()
  expect(patches).toHaveLength(0)
  await savings.fill('0')
  await expenses.fill('0')
  await update.click()
  expect(patches).toHaveLength(0)
  expect(await expenses.evaluate(element => element.validity.rangeUnderflow)).toBe(true)
  await expenses.fill('125.5')
  await update.click()
  await expect(form.getByRole('alert')).toHaveText('QA runway save unavailable.')
  expect(patches).toEqual([{ current_savings: 0, monthly_expenses: 125.5, has_income: false }])
  await expect(savings).toHaveValue('0')
  await expect(expenses).toHaveValue('125.5')
  await expect(update).toBeEnabled()
  await savings.fill('2000')
  await form.getByLabel('Has stable income').check()
  await update.click()
  await expect(form.getByRole('alert')).toHaveText('QA runway save unavailable.')
  expect(patches).toHaveLength(2)
  expect(patches[1]).toEqual({ current_savings: 2000, monthly_expenses: 125.5, has_income: true })
  await expect(savings).toHaveValue('2000')
  await expect(expenses).toHaveValue('125.5')
  await expect(update).toBeEnabled()
  await page.screenshot({ path: testInfo.outputPath('runway-save-failure-390.png') })
})

test('@route-followup optional profile reports a read failure and retries without metadata writes', async ({ page }, testInfo) => {
  let profileReads = 0
  let profileWrites = 0
  let unavailable = true
  await page.addInitScript(token => {
    localStorage.setItem('cp_locale', 'en')
    sessionStorage.setItem('changepreneurship_session_token', token)
  }, fixtureToken)
  await page.route('**/api/auth/profile', async route => {
    if (route.request().method() !== 'GET') {
      profileWrites += 1
      await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Profile writes are not part of this audit.' }) })
      return
    }
    profileReads += 1
    await route.fulfill({
      status: unavailable ? 503 : 200,
      contentType: 'application/json',
      body: JSON.stringify(unavailable ? { error: 'QA background information is temporarily unavailable.' } : { user: null, profile: null }),
    })
  })
  await page.route('**/api/assessment/profile/update', async route => {
    profileWrites += 1
    await route.fulfill({ status: 503, contentType: 'application/json', body: JSON.stringify({ error: 'Profile metadata writes are not part of this audit.' }) })
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/profile')
  await expect(page.getByRole('heading', { name: 'Your background', exact: true })).toBeVisible()
  const error = page.getByRole('alert').filter({ hasText: 'QA background information is temporarily unavailable.' })
  await expect(error).toBeVisible()
  await expect(page.getByRole('button', { name: 'Save Changes', exact: true })).toHaveCount(0)
  await expect(page.getByRole('button', { name: 'Analyze Resume', exact: true })).toBeDisabled()
  await page.waitForLoadState('networkidle')
  const firstReads = profileReads
  expect(firstReads).toBeGreaterThan(0)
  await page.screenshot({ path: testInfo.outputPath('profile-load-error-390.png') })
  unavailable = false
  await error.getByRole('button', { name: 'Try again', exact: true }).click()
  await expect.poll(() => profileReads).toBeGreaterThan(firstReads)
  await expect(error).toHaveCount(0)
  await expect(page.getByRole('heading', { name: 'Experience from your CV', exact: true })).toBeVisible()
  expect(profileWrites).toBe(0)
})

test('@route-followup account navigation remains reachable on narrow screens', async ({ page }) => {
  await page.addInitScript(token => {
    localStorage.setItem('cp_locale', 'en')
    sessionStorage.setItem('changepreneurship_session_token', token)
  }, fixtureToken)
  await page.setViewportSize({ width: 390, height: 844 })
  await page.goto('/account-settings')
  const tabs = page.locator('.cp-context-tabs')
  const pricing = tabs.getByRole('link', { name: 'Pricing', exact: true })
  await expect(tabs).toHaveCSS('overflow-x', 'auto')
  await pricing.scrollIntoViewIfNeeded()
  const bounds = await pricing.boundingBox()
  expect(bounds.x).toBeGreaterThanOrEqual(0)
  expect(bounds.x + bounds.width).toBeLessThanOrEqual(391)
  await pricing.click()
  await expect(page).toHaveURL(/\/pricing$/)
  await expect(page.getByRole('heading', { name: 'Clear pricing for real resource use.', exact: true })).toBeVisible()
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(391)
})

test('@platform-font dashboard paragraphs use the real Segoe platform font', async ({ page }) => {
  await page.addInitScript(token => {
    localStorage.setItem('cp_locale', 'en')
    sessionStorage.setItem('changepreneurship_session_token', token)
  }, fixtureToken)
  await page.goto('/dashboard')
  await expect(page.locator('.cp-next-step p').first()).toBeVisible()
  const session = await page.context().newCDPSession(page)
  await session.send('DOM.enable')
  await session.send('CSS.enable')
  const { root } = await session.send('DOM.getDocument', { depth: 0 })
  const { nodeIds } = await session.send('DOM.querySelectorAll', { nodeId: root.nodeId, selector: '.cp-next-step p' })
  expect(nodeIds.length).toBeGreaterThan(0)
  for (const [index, nodeId] of nodeIds.entries()) {
    const { fonts } = await session.send('CSS.getPlatformFontsForNode', { nodeId })
    console.log(JSON.stringify({ selector: `.cp-next-step p [index ${index}]`, platformFonts: fonts }))
    expect(fonts.some(font => font.familyName.includes('Segoe'))).toBe(true)
  }
  await session.detach()
})
