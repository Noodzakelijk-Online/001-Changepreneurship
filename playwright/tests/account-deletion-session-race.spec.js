// @ts-check
import { test, expect } from '@playwright/test'

const USER_A = {
  id: 101,
  username: 'deletion_owner_a',
  email: 'owner-a@changepreneurship.test',
}
const USER_B = {
  id: 202,
  username: 'replacement_owner_b',
  email: 'owner-b@changepreneurship.test',
}
const TOKEN_A = 'deletion-owner-a-token'
const TOKEN_B = 'replacement-owner-b-token'
const OPERATION_STORAGE_KEY = 'changepreneurship_account_deletion_operation_v1'
const RECEIPT_STORAGE_KEY = 'changepreneurship_account_deletion_receipt_v1'
const SESSION_GENERATION_STORAGE_KEY = 'changepreneurship_account_deletion_session_generation_v1'

const json = (route, body, status = 200) => route.fulfill({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
})

function observeBrowserErrors(page, ignoreConsoleError = () => false) {
  const errors = []
  page.on('pageerror', error => errors.push(error.message))
  page.on('console', message => {
    if (message.type() === 'error' && !ignoreConsoleError(message)) {
      errors.push(message.text())
    }
  })
  return errors
}

async function installApi(page, handle) {
  await page.route('**/api/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (handle && await handle({ route, request, path })) return

    if (path === '/api/auth/verify') {
      const user = request.headers().authorization === `Bearer ${TOKEN_B}`
        ? USER_B
        : USER_A
      return json(route, { data: { user } })
    }
    if (path === '/api/auth/login') {
      return json(route, {
        data: {
          expires_at: '2026-08-02T12:00:00Z',
          session_token: TOKEN_B,
          user: USER_B,
        },
      })
    }
    if (path === '/api/auth/logout') {
      return json(route, { data: { message: 'Signed out' } })
    }
    if (path === '/api/v1/onboarding/state') {
      return json(route, { data: { completed: true } })
    }
    if (path === '/api/v1/routing/reentry') {
      return json(route, { data: { inactivity_level: 0 } })
    }
    if (path === '/api/v1/privacy/connected-accounts') {
      return json(route, {
        data: {
          connections: [],
          pagination: {
            page: 1,
            pages: 0,
            per_page: 20,
            total: 0,
          },
        },
      })
    }
    if (path === '/api/v1/venture/state' || path === '/api/v1/venture/state/refresh') {
      return json(route, {
        data: {
          phase_gates: {},
          venture_state: { blockers: [], phase_gates: {} },
        },
      })
    }
    if (path === '/api/v1/actions/pending') {
      return json(route, { data: { count: 0, pending: [] } })
    }
    if (path === '/api/v1/venture/guidance') {
      return json(route, {
        data: {
          guidance: {
            do_not_do_yet: [],
            next_responsible_action: null,
            pending_approvals: [],
            stale_items: [],
            waiting_items: [],
          },
        },
      })
    }
    if (path === '/api/assessment/phases') {
      return json(route, { data: { phases: [] } })
    }
    return json(route, { data: {} })
  })
}

test('@phase116 storage persistence failure shows secure recovery and sends no deletion request', async ({ page }, testInfo) => {
  const browserErrors = observeBrowserErrors(page)
  let deletionRequests = 0
  let recoveryRequests = 0
  await page.addInitScript(token => {
    sessionStorage.setItem('changepreneurship_session_token', token)
    const setItem = Storage.prototype.setItem
    Storage.prototype.setItem = function blockedDeletionState(key, value) {
      if (String(key).startsWith('changepreneurship_account_deletion_')) return
      setItem.call(this, key, value)
    }
  }, TOKEN_A)
  await installApi(page, async ({ path }) => {
    if (path === '/api/v1/privacy/delete-account') deletionRequests += 1
    if (path === '/api/v1/privacy/delete-account/recover') recoveryRequests += 1
    return false
  })

  await page.goto('/privacy')
  await page.getByLabel(/Type DELETE MY ACCOUNT/i).fill('DELETE MY ACCOUNT')
  await page.getByRole('button', { name: 'Delete my account permanently' }).click()

  const recovery = page.getByTestId('deletion-recovery-secure_recovery_unavailable')
  await expect(recovery).toBeVisible()
  await expect(recovery).toContainText('No deletion request was sent.')
  await expect(recovery).toContainText('Allow session storage for this site')
  await expect(page.getByRole('button', { name: 'Delete my account permanently' })).toBeDisabled()
  expect(deletionRequests).toBe(0)
  expect(recoveryRequests).toBe(0)
  expect(browserErrors).toEqual([])

  await page.screenshot({
    path: testInfo.outputPath('secure-recovery-unavailable-desktop.png'),
    fullPage: true,
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(recovery).toBeVisible()
  await expect.poll(() => page.evaluate(
    () => document.documentElement.scrollWidth <= window.innerWidth,
  )).toBe(true)
  await page.screenshot({
    path: testInfo.outputPath('secure-recovery-unavailable-mobile.png'),
    fullPage: true,
  })
})

test('@phase116 receipt recovery 429 persists a probe-only cooldown across reload', async ({ page }) => {
  const browserErrors = observeBrowserErrors(page, message => (
    message.text().includes('status of 429')
  ))
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const sessionGeneration = '11111111-1111-4111-8111-111111111111'
  let recoveryRequests = 0

  await page.clock.install({ time: new Date('2026-08-09T00:00:00.000Z') })

  await page.addInitScript(({
    operationId: savedOperationId,
    operationKey,
    sessionGeneration: savedSessionGeneration,
    sessionGenerationKey,
  }) => {
    sessionStorage.setItem(sessionGenerationKey, savedSessionGeneration)
    if (!sessionStorage.getItem(operationKey)) {
      sessionStorage.setItem(operationKey, JSON.stringify({
        expires_at: Date.now() + 60_000,
        operation_id: savedOperationId,
        owner_id: '101',
        recovery_retry_not_before: null,
        retry_classification: null,
        retry_not_before: null,
        session_generation: savedSessionGeneration,
        version: 5,
      }))
    }
  }, {
    operationId,
    operationKey: OPERATION_STORAGE_KEY,
    sessionGeneration,
    sessionGenerationKey: SESSION_GENERATION_STORAGE_KEY,
  })
  await installApi(page, async ({ route, request, path }) => {
    if (path !== '/api/v1/privacy/delete-account/recover') return false
    recoveryRequests += 1
    expect(request.method()).toBe('POST')
    expect(request.headers().authorization).toBeUndefined()
    expect(request.postDataJSON()).toEqual({ deletion_operation_id: operationId })
    if (recoveryRequests === 1) {
      await route.fulfill({
        status: 429,
        contentType: 'application/json',
        headers: { 'Retry-After': '30' },
        body: JSON.stringify({
          error: 'Too many receipt checks.',
          retry_after_seconds: 30,
        }),
      })
    } else {
      await json(route, {
        deleted_at: '2026-08-01T10:30:00+00:00',
        is_complete: true,
        receipt_id: `del_${'c'.repeat(32)}`,
      })
    }
    return true
  })

  await page.goto('/account-deleted')
  await expect(page.getByRole('heading', {
    name: 'Wait before checking the deletion receipt',
  })).toBeVisible()
  await expect(page.getByRole('button', {
    name: /^Check again in \d+s$/,
  })).toBeDisabled()
  const firstEnvelope = await page.evaluate(key => (
    JSON.parse(sessionStorage.getItem(key) || 'null')
  ), OPERATION_STORAGE_KEY)
  const pageNow = await page.evaluate(() => Date.now())
  expect(firstEnvelope.recovery_retry_not_before).toBeGreaterThan(pageNow)
  expect(firstEnvelope.retry_classification).toBeNull()

  await page.reload()
  await expect(page.getByRole('heading', {
    name: 'Wait before checking the deletion receipt',
  })).toBeVisible()
  expect(recoveryRequests).toBe(1)

  await page.clock.runFor(30_000)
  await expect(page.getByRole('button', {
    name: 'Check deletion receipt',
  })).toBeEnabled({ timeout: 4_000 })
  await page.getByRole('button', {
    name: 'Check deletion receipt',
  }).click()
  await expect(page.getByRole('heading', { name: 'Saved account-deletion receipt' })).toBeVisible()
  expect(recoveryRequests).toBe(2)
  expect(browserErrors).toEqual([])
})

test('@phase116 delayed owner-A deletion response cannot affect replacement owner B', async ({ page }, testInfo) => {
  const browserErrors = observeBrowserErrors(page)
  let releaseDeletion
  let markDeletionStarted
  let markDeletionResponded
  let deletionRequests = 0
  let recoveryRequests = 0
  const deletionRelease = new Promise(resolve => { releaseDeletion = resolve })
  const deletionStarted = new Promise(resolve => { markDeletionStarted = resolve })
  const deletionResponded = new Promise(resolve => { markDeletionResponded = resolve })

  await page.addInitScript(token => {
    sessionStorage.setItem('changepreneurship_session_token', token)
    window.__deletionSessionInvalidations = 0
    window.addEventListener('cp:session-invalidated', () => {
      window.__deletionSessionInvalidations += 1
    })
  }, TOKEN_A)
  await installApi(page, async ({ route, request, path }) => {
    if (path === '/api/v1/privacy/delete-account/recover') {
      recoveryRequests += 1
      return false
    }
    if (path !== '/api/v1/privacy/delete-account' || request.method() !== 'POST') {
      return false
    }
    deletionRequests += 1
    markDeletionStarted()
    await deletionRelease
    await json(route, {
      data: {
        deleted_at: '2026-08-01T10:30:00+00:00',
        is_complete: true,
        receipt_id: `del_${'a'.repeat(32)}`,
      },
    })
    markDeletionResponded()
    return true
  })

  await page.goto('/privacy')
  await page.getByLabel(/Type DELETE MY ACCOUNT/i).fill('DELETE MY ACCOUNT')
  await page.getByRole('button', { name: 'Delete my account permanently' }).click()
  await deletionStarted

  const ownerAOperation = await page.evaluate(operationKey => {
    return JSON.parse(sessionStorage.getItem(operationKey) || 'null')
  }, OPERATION_STORAGE_KEY)
  expect(ownerAOperation?.owner_id).toBe(String(USER_A.id))

  await page.getByRole('link', { name: 'Back to account settings' }).click()
  await expect(page).toHaveURL(/\/account-settings$/)
  await page.getByRole('navigation', { name: 'Main navigation' }).locator('.cp-account-menu > summary').click()
  await page.getByRole('button', { name: /sign out/i }).click()
  await expect(page).toHaveURL(/\/account-deleted$/)
  await expect(page.getByRole('heading', {
    name: 'Deletion status could not be confirmed',
  })).toBeVisible()
  await page.getByRole('button', { name: 'Return home' }).click()
  await expect(page.getByRole('button', { name: 'Log in' })).toBeVisible()
  await page.getByRole('button', { name: 'Log in' }).click()
  await page.getByLabel('Username or Email').fill(USER_B.username)
  await page.getByLabel('Password', { exact: true }).fill('test-only-password')
  await page.getByRole('dialog').getByRole('button', { name: /sign in/i }).click()
  await expect.poll(() => page.evaluate(
    () => sessionStorage.getItem('changepreneurship_session_token'),
  )).toBe(TOKEN_B)
  await expect(page).toHaveURL(/\/dashboard$/)
  await expect(page.getByText(USER_B.username, { exact: true })).toBeVisible()

  const ownerBStateBeforeResponse = await page.evaluate(({
    operationKey,
    sessionGenerationKey,
    tokenB,
  }) => {
    localStorage.setItem('questionProgress', 'owner-b-progress')
    return {
      operation: JSON.parse(sessionStorage.getItem(operationKey) || 'null'),
      sessionGeneration: sessionStorage.getItem(sessionGenerationKey),
      token: sessionStorage.getItem('changepreneurship_session_token'),
      tokenB,
    }
  }, {
    operationKey: OPERATION_STORAGE_KEY,
    sessionGenerationKey: SESSION_GENERATION_STORAGE_KEY,
    tokenB: TOKEN_B,
  })
  expect(ownerBStateBeforeResponse.token).toBe(ownerBStateBeforeResponse.tokenB)
  expect(ownerBStateBeforeResponse.operation?.session_generation).not.toBe(
    ownerBStateBeforeResponse.sessionGeneration,
  )

  releaseDeletion()
  await deletionResponded
  await expect.poll(() => page.evaluate(
    operationKey => sessionStorage.getItem(operationKey),
    OPERATION_STORAGE_KEY,
  )).toBeNull()

  await expect(page).toHaveURL(/\/dashboard$/)
  const finalState = await page.evaluate(receiptKey => ({
    invalidations: window.__deletionSessionInvalidations,
    ownerProgress: localStorage.getItem('questionProgress'),
    receipt: sessionStorage.getItem(receiptKey),
    token: sessionStorage.getItem('changepreneurship_session_token'),
  }), RECEIPT_STORAGE_KEY)
  expect(finalState).toEqual({
    invalidations: 0,
    ownerProgress: 'owner-b-progress',
    receipt: null,
    token: TOKEN_B,
  })
  expect(deletionRequests).toBe(1)
  expect(recoveryRequests).toBe(1)
  expect(browserErrors).toEqual([])

  await page.screenshot({
    path: testInfo.outputPath('replacement-owner-session-preserved.png'),
    fullPage: true,
  })
})

test('@phase116 erased session reload recovers receipt publicly and clears owner UI state', async ({ page }, testInfo) => {
  const browserErrors = observeBrowserErrors(page, message => (
    message.location().url.endsWith('/api/auth/verify')
      && message.text().includes('status of 401')
  ))
  const operationId = '123e4567-e89b-42d3-a456-426614174000'
  const sessionGeneration = '11111111-1111-4111-8111-111111111111'
  let recoveryRequests = 0
  let releaseRecovery
  let markRecoveryStarted
  const recoveryRelease = new Promise(resolve => { releaseRecovery = resolve })
  const recoveryStarted = new Promise(resolve => { markRecoveryStarted = resolve })

  await page.addInitScript(({
    operationId: savedOperationId,
    operationKey,
    sessionGeneration: savedSessionGeneration,
    sessionGenerationKey,
    token,
  }) => {
    sessionStorage.setItem('changepreneurship_session_token', token)
    sessionStorage.setItem(sessionGenerationKey, savedSessionGeneration)
    sessionStorage.setItem(operationKey, JSON.stringify({
      expires_at: Date.now() + 60_000,
      operation_id: savedOperationId,
      owner_id: '101',
      recovery_retry_not_before: null,
      retry_classification: null,
      retry_not_before: null,
      session_generation: savedSessionGeneration,
      version: 5,
    }))
    localStorage.setItem('questionProgress', JSON.stringify({ private_answer: true }))
    localStorage.setItem('lastLocation', JSON.stringify({ question: 'private founder answer' }))
    localStorage.setItem('cp_onboarding_v1_done', '1')
  }, {
    operationId,
    operationKey: OPERATION_STORAGE_KEY,
    sessionGeneration,
    sessionGenerationKey: SESSION_GENERATION_STORAGE_KEY,
    token: TOKEN_A,
  })

  await installApi(page, async ({ route, request, path }) => {
    if (path === '/api/auth/verify') {
      await json(route, { error: 'Session no longer exists' }, 401)
      return true
    }
    if (path !== '/api/v1/privacy/delete-account/recover') return false
    recoveryRequests += 1
    expect(request.method()).toBe('POST')
    expect(request.headers().authorization).toBeUndefined()
    expect(request.postDataJSON()).toEqual({ deletion_operation_id: operationId })
    markRecoveryStarted()
    await recoveryRelease
    await json(route, {
      deleted_at: '2026-08-01T10:30:00+00:00',
      is_complete: true,
      receipt_id: `del_${'a'.repeat(32)}`,
    })
    return true
  })

  await page.goto('/privacy')

  await expect(page).toHaveURL(/\/account-deleted$/)
  await recoveryStarted
  try {
    await expect(page.getByRole('heading', { name: 'Checking account deletion' })).toBeVisible()
    await expect(page.getByRole('button', { name: 'Return home' })).toBeVisible()
    await page.screenshot({
      path: testInfo.outputPath('erased-session-recovery-checking-desktop.png'),
      fullPage: true,
    })
    await page.setViewportSize({ width: 390, height: 844 })
    await expect.poll(() => page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    )).toBe(true)
    await page.screenshot({
      path: testInfo.outputPath('erased-session-recovery-checking-mobile.png'),
      fullPage: true,
    })
    await page.setViewportSize({ width: 1280, height: 720 })
  } finally {
    releaseRecovery()
  }
  await expect(page.getByRole('heading', { name: 'Saved account-deletion receipt' })).toBeVisible()
  await expect(page.getByText(`del_${'a'.repeat(32)}`)).toBeVisible()
  const finalState = await page.evaluate(({
    operationKey,
    receiptKey,
    sessionGenerationKey,
  }) => ({
    lastLocation: localStorage.getItem('lastLocation'),
    onboarding: localStorage.getItem('cp_onboarding_v1_done'),
    operation: sessionStorage.getItem(operationKey),
    progress: localStorage.getItem('questionProgress'),
    receipt: sessionStorage.getItem(receiptKey),
    sessionGeneration: sessionStorage.getItem(sessionGenerationKey),
    token: sessionStorage.getItem('changepreneurship_session_token'),
  }), {
    operationKey: OPERATION_STORAGE_KEY,
    receiptKey: RECEIPT_STORAGE_KEY,
    sessionGenerationKey: SESSION_GENERATION_STORAGE_KEY,
  })
  expect(finalState).toEqual({
    lastLocation: null,
    onboarding: null,
    operation: null,
    progress: null,
    receipt: expect.any(String),
    sessionGeneration,
    token: null,
  })
  expect(JSON.parse(finalState.receipt).receipt).toEqual({
    deleted_at: '2026-08-01T10:30:00.000Z',
    receipt_id: `del_${'a'.repeat(32)}`,
  })
  expect(recoveryRequests).toBe(1)
  expect(browserErrors).toEqual([])

  await page.screenshot({
    path: testInfo.outputPath('erased-session-receipt-recovered-desktop.png'),
    fullPage: true,
  })
  await page.setViewportSize({ width: 390, height: 844 })
  await expect(page.getByTestId('account-deletion-confirmation')).toBeVisible()
  await expect.poll(() => page.evaluate(
    () => document.documentElement.scrollWidth <= window.innerWidth,
  )).toBe(true)
  await page.screenshot({
    path: testInfo.outputPath('erased-session-receipt-recovered-mobile.png'),
    fullPage: true,
  })
})

test('@phase116 leaving the checking page quarantines a late public recovery receipt', async ({ page }) => {
  const browserErrors = observeBrowserErrors(page, message => (
    message.location().url.endsWith('/api/auth/verify')
      && message.text().includes('status of 401')
  ))
  const operationId = '223e4567-e89b-42d3-a456-426614174000'
  const sessionGeneration = '22222222-2222-4222-8222-222222222222'
  let releaseRecovery
  let markRecoveryStarted
  const recoveryRelease = new Promise(resolve => { releaseRecovery = resolve })
  const recoveryStarted = new Promise(resolve => { markRecoveryStarted = resolve })
  let recoveryRequests = 0

  await page.addInitScript(({
    operationId: savedOperationId,
    operationKey,
    sessionGeneration: savedSessionGeneration,
    sessionGenerationKey,
    token,
  }) => {
    sessionStorage.setItem('changepreneurship_session_token', token)
    sessionStorage.setItem(sessionGenerationKey, savedSessionGeneration)
    sessionStorage.setItem(operationKey, JSON.stringify({
      expires_at: Date.now() + 60_000,
      operation_id: savedOperationId,
      owner_id: '101',
      recovery_retry_not_before: null,
      retry_classification: null,
      retry_not_before: null,
      session_generation: savedSessionGeneration,
      version: 5,
    }))
    localStorage.setItem('questionProgress', JSON.stringify({ owner_a: true }))
  }, {
    operationId,
    operationKey: OPERATION_STORAGE_KEY,
    sessionGeneration,
    sessionGenerationKey: SESSION_GENERATION_STORAGE_KEY,
    token: TOKEN_A,
  })

  await installApi(page, async ({ route, path }) => {
    if (path === '/api/auth/verify') {
      await json(route, { error: 'Session no longer exists' }, 401)
      return true
    }
    if (path !== '/api/v1/privacy/delete-account/recover') return false
    recoveryRequests += 1
    markRecoveryStarted()
    await recoveryRelease
    await json(route, {
      deleted_at: '2026-08-01T10:30:00+00:00',
      is_complete: true,
      receipt_id: `del_${'b'.repeat(32)}`,
    })
    return true
  })

  await page.goto('/privacy')
  await expect(page).toHaveURL(/\/account-deleted$/)
  await recoveryStarted
  await expect(page.getByRole('heading', { name: 'Checking account deletion' })).toBeVisible()
  await page.getByRole('button', { name: 'Return home' }).click()
  await expect(page).toHaveURL(/\/$/)

  const recoveryResponse = page.waitForResponse(response => (
    new URL(response.url()).pathname === '/api/v1/privacy/delete-account/recover'
  ))
  releaseRecovery()
  const response = await recoveryResponse
  await response.finished()
  await page.evaluate(() => new Promise(resolve => {
    requestAnimationFrame(() => requestAnimationFrame(resolve))
  }))

  const finalState = await page.evaluate(({ operationKey, receiptKey }) => ({
    operation: JSON.parse(sessionStorage.getItem(operationKey) || 'null'),
    progress: localStorage.getItem('questionProgress'),
    receipt: sessionStorage.getItem(receiptKey),
  }), {
    operationKey: OPERATION_STORAGE_KEY,
    receiptKey: RECEIPT_STORAGE_KEY,
  })
  expect(finalState.operation?.operation_id).toBe(operationId)
  expect(JSON.parse(finalState.progress)).toEqual({ owner_a: true })
  expect(finalState.receipt).toBeNull()
  expect(recoveryRequests).toBe(1)
  expect(browserErrors).toEqual([])
})
