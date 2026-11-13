// @ts-check
import { test, expect } from '@playwright/test'

const USER = {
  id: 101,
  username: 'phase116_reviewer',
  email: 'reviewer@changepreneurship.test',
}

const json = (route, body, status = 200) => route.fulfill({
  status,
  contentType: 'application/json',
  body: JSON.stringify(body),
})

async function installReminderOperationId(page) {
  await page.addInitScript(() => {
    if (typeof globalThis.crypto.randomUUID !== 'function') {
      Object.defineProperty(globalThis.crypto, 'randomUUID', {
        configurable: true,
        value: () => '00000000-0000-4000-8000-000000000001',
      })
    }
  })
}

const defaultVentureState = {
  blockers: [],
  phase_gates: {
    self_discovery: { status: 'VALIDATED_COMPLETE', locked: false },
    idea_discovery: { status: 'VALIDATED_COMPLETE', locked: false },
  },
}

const freshVentureState = {
  blockers: [],
  phase_gates: {
    self_discovery: { status: 'NOT_STARTED', locked: false },
    idea_discovery: { status: 'NOT_STARTED', locked: true },
    market_research: { status: 'NOT_STARTED', locked: true },
    business_pillars: { status: 'NOT_STARTED', locked: true },
    product_concept_testing: { status: 'NOT_STARTED', locked: true },
    business_development: { status: 'NOT_STARTED', locked: true },
    business_prototype_testing: { status: 'NOT_STARTED', locked: true },
  },
}

async function installAuthenticatedApi(page, {
  installSession = true,
  locale = 'en',
  onboardingCompleted = true,
  ventureState = defaultVentureState,
  handle,
} = {}) {
  if (installSession) {
    await page.addInitScript(({ activeLocale }) => {
      sessionStorage.setItem('changepreneurship_session_token', 'phase116-browser-token')
      localStorage.setItem('cp_locale', activeLocale)
    }, { activeLocale: locale })
  }

  await page.route('**/api/**', async route => {
    const request = route.request()
    const url = new URL(request.url())
    const path = url.pathname

    if (handle) {
      const handled = await handle({ route, request, url, path })
      if (handled !== false) return
    }

    if (path === '/api/auth/verify') {
      return json(route, { data: { user: USER } })
    }
    if (path === '/api/v1/onboarding/state') {
      return json(route, { data: { completed: onboardingCompleted } })
    }
    if (path === '/api/v1/venture/state' || path === '/api/v1/venture/state/refresh') {
      return json(route, {
        data: {
          venture_state: ventureState,
          phase_gates: ventureState.phase_gates,
        },
      })
    }
    if (path === '/api/v1/actions/pending') {
      return json(route, { data: { pending: [], count: 0 } })
    }
    if (path === '/api/v1/venture/guidance') {
      return json(route, {
        data: {
          guidance: {
            next_responsible_action: null,
            pending_approvals: [],
            waiting_items: [],
            stale_items: [],
            do_not_do_yet: [],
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

const confidenceReport = {
  generated_at: '2026-07-28T04:00:00Z',
  entrepreneur: { score: 70, radar: {} },
  venture: { score: 64, radar: {} },
  alignment: { score: 67, combined_score: 67 },
  readiness: { unlocked: false },
  consensus: { responses_analyzed: 12, phases_analyzed: 3 },
}

test('@phase116 non-production warning precedes public login inputs', async ({ page }, testInfo) => {
  await page.goto('/login')

  const banner = page.locator('[data-environment-mode]')
  const username = page.getByLabel('Username or Email')
  await expect(banner).toBeVisible()
  await expect(banner).toContainText(/do not use real founder or customer data/i)
  await expect(username).toBeVisible()

  const bannerBox = await banner.boundingBox()
  const usernameBox = await username.boundingBox()
  expect(bannerBox).not.toBeNull()
  expect(usernameBox).not.toBeNull()
  expect(bannerBox.y + bannerBox.height).toBeLessThanOrEqual(usernameBox.y)

  await page.screenshot({
    path: testInfo.outputPath('non-production-public-login.png'),
    fullPage: true,
  })
})

test('@phase116 completed deletion signs out and retains only minimal tab-scoped proof', async ({ page }, testInfo) => {
  const receiptId = `del_${'a'.repeat(32)}`
  await installAuthenticatedApi(page, {
    installSession: false,
    handle: async ({ route, request, path }) => {
      if (path === '/api/v1/privacy/connected-accounts') {
        return json(route, {
          data: {
            connections: [],
            pagination: { page: 1, per_page: 20, total: 0, pages: 0, has_next: false },
          },
        })
      }
      if (path === '/api/v1/privacy/delete-account' && request.method() === 'POST') {
        return json(route, {
          data: {
            is_complete: true,
            receipt_id: receiptId,
            deleted_at: '2026-08-01T10:30:00+00:00',
            counts: { assessment_answers: 12 },
            email: 'must-not-survive@example.test',
            retained_note: 'server copy must not be persisted',
          },
        })
      }
      return false
    },
  })
  await page.addInitScript(() => {
    if (!sessionStorage.getItem('phase116_deletion_session_seeded')) {
      sessionStorage.setItem('phase116_deletion_session_seeded', '1')
      sessionStorage.setItem('changepreneurship_session_token', 'phase116-browser-token')
      localStorage.setItem('questionProgress', JSON.stringify({ privateAnswer: true }))
      localStorage.setItem('lastLocation', JSON.stringify({ question: 'private answer' }))
      localStorage.setItem('cp_selected_phase', 'market_research')
      localStorage.setItem('cp_onboarding_v1_done', '1')
    }
  })

  await page.goto('/privacy')
  await page.getByLabel(/Type DELETE MY ACCOUNT/i).fill('DELETE MY ACCOUNT')
  await page.getByRole('button', { name: 'Delete my account permanently' }).click()

  await expect(page).toHaveURL(/\/account-deleted$/)
  await expect(page.getByRole('heading', { level: 1, name: 'Saved account-deletion receipt' })).toBeVisible()
  await expect(page.getByText(receiptId)).toBeVisible()
  await expect(page.getByText('must-not-survive@example.test')).toHaveCount(0)

  const browserState = await page.evaluate(storageKey => ({
    authToken: sessionStorage.getItem('changepreneurship_session_token'),
    ownerProgress: localStorage.getItem('questionProgress'),
    ownerLocation: localStorage.getItem('lastLocation'),
    receiptEnvelope: JSON.parse(sessionStorage.getItem(storageKey) || 'null'),
  }), 'changepreneurship_account_deletion_receipt_v1')
  expect(browserState.authToken).toBeNull()
  expect(browserState.ownerProgress).toBeNull()
  expect(browserState.ownerLocation).toBeNull()
  expect(browserState.receiptEnvelope.receipt).toEqual({
    receipt_id: receiptId,
    deleted_at: '2026-08-01T10:30:00.000Z',
  })
  expect(JSON.stringify(browserState.receiptEnvelope)).not.toContain('must-not-survive@example.test')
  expect(JSON.stringify(browserState.receiptEnvelope)).not.toContain('assessment_answers')

  await page.screenshot({
    path: testInfo.outputPath('signed-out-deletion-confirmation.png'),
    fullPage: true,
  })

  await page.reload()
  await expect(page.getByRole('heading', { level: 1, name: 'Saved account-deletion receipt' })).toBeVisible()
  await expect.poll(() => page.evaluate(
    () => sessionStorage.getItem('changepreneurship_session_token'),
  )).toBeNull()
  await page.getByRole('button', { name: 'Clear browser copy' }).click()
  await expect(page).toHaveURL(/\/$/)
  await expect.poll(() => page.evaluate(
    storageKey => sessionStorage.getItem(storageKey),
    'changepreneurship_account_deletion_receipt_v1',
  )).toBeNull()
})

test('@phase116 first login follows authoritative onboarding state', async ({ page }) => {
  await installAuthenticatedApi(page, {
    onboardingCompleted: false,
    ventureState: freshVentureState,
  })

  await page.goto('/dashboard')

  await expect(page).toHaveURL(/\/onboarding$/)
  await expect(page.getByRole('heading', { level: 1, name: 'Welcome to Changepreneurship' })).toBeVisible()
  await expect(page.getByRole('button', { name: "I understand — let's begin" })).toBeVisible()
})

test('@phase116 Dutch locale persists across critical authenticated surfaces', async ({ page }) => {
  const dutchSandboxAction = {
    id: 706,
    user_id: USER.id,
    title: 'Sandboxbezorging controleren',
    action_type: 'SANDBOX_OUTREACH',
    approval_status: 'FAILED',
    proposed_at: '2026-07-28T03:00:00Z',
    result_data: {
      execution_mode: 'LIVE_EXTERNAL_SEND',
      executor_type: 'SANDBOX_WEBHOOK',
      delivery_status: 'AMBIGUOUS',
      requires_manual_resolution: true,
      reason: 'De ontvangstbevestiging is onderbroken.',
    },
  }

  await installAuthenticatedApi(page, {
    locale: 'nl',
    handle: async ({ route, path }) => {
      if (path === '/api/v1/workspaces') {
        await json(route, { data: { workspaces: [] } })
        return true
      }
      if (path.startsWith('/api/v1/notifications')) {
        await json(route, {
          data: path.endsWith('/reminders')
            ? { reminders: [] }
            : { notifications: [], pagination: { next_cursor: null } },
        })
        return true
      }
      if (path === '/api/ai/insights-report') {
        await json(route, {
          data: {
            report: confidenceReport,
            ai_confidence: {
              label: 'MEDIUM',
              score: 0.72,
              rationale: 'Three completed phases provide a directional signal.',
              caveats: ['Customer evidence is still limited.'],
            },
            generation: { mode: 'live' },
          },
        })
        return true
      }
      if (path.startsWith('/api/v1/actions/history')) {
        await json(route, {
          data: {
            history: [dutchSandboxAction],
            page: 1,
            pages: 1,
            total: 1,
            has_next: false,
            has_previous: false,
          },
        })
        return true
      }
      if (path === '/api/v1/actions/recommended') {
        await json(route, { data: { recommendations: [] } })
        return true
      }
      if (path === '/api/v1/venture/state/actions') {
        await json(route, { data: { actions: [] } })
        return true
      }
      return false
    },
  })

  await page.goto('/workspaces')
  await expect(page.getByRole('heading', { level: 1, name: 'Werkruimte & team' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Mijn route', exact: true })).toBeVisible()

  await page.goto('/notifications')
  await expect(page.getByRole('heading', { level: 1, name: 'Meldingen' })).toBeVisible()

  await page.goto('/ai-insights')
  await page.getByRole('button', { name: 'Analyse aanvragen (kan credits gebruiken)', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1, name: /Jouw AI-inzichten/ })).toBeVisible()

  await page.goto('/action-center')
  await expect(page.getByRole('heading', { level: 1, name: 'Actiecentrum' })).toBeVisible()
  await page.getByRole('button', { name: /Actiegeschiedenis/i }).click()
  const dutchResolutionPanel = page.getByTestId('ambiguous-delivery-resolution')
  await expect(dutchResolutionPanel.getByLabel(
    'Ik heb de ingestelde sandboxontvanger of het providerlogboek gecontroleerd.',
  )).toBeVisible()
  await expect(dutchResolutionPanel.getByRole('button', {
    name: 'Sandboxontvanger heeft het niet geregistreerd',
    exact: true,
  })).toBeDisabled()
  await expect.poll(() => page.evaluate(() => localStorage.getItem('cp_locale'))).toBe('nl')
})

test('@phase116 workspace invitation and peer reviewer decision use durable API flows', async ({ page }) => {
  let invitationBody = null
  let decisionBody = null
  let decisionSaved = false
  const invitationToken = 'phase116_workspace_invitation_token_1234567890'

  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path === '/api/v1/workspaces' && request.method() === 'GET') {
        await json(route, {
          data: {
            workspaces: [{ id: 7, name: 'Atlas Workspace', role: 'owner' }],
          },
        })
        return true
      }
      if (path === '/api/v1/workspaces/7/members' && request.method() === 'GET') {
        await json(route, {
          data: {
            members: [
              { id: 101, username: USER.username, email: USER.email, role: 'owner' },
              { id: 202, username: 'peer_reviewer', email: 'peer@changepreneurship.test', role: 'reviewer' },
            ],
          },
        })
        return true
      }
      if (path === '/api/v1/workspaces/7/members' && request.method() === 'POST') {
        invitationBody = request.postDataJSON()
        await json(route, {
          message: 'Invitation request accepted',
          invitation_token: invitationToken,
          expires_at: '2026-08-05T12:00:00Z',
        }, 202)
        return true
      }
      if (path === '/api/v1/actions/pending') {
        await json(route, { data: { pending: [], count: 0 } })
        return true
      }
      if (path === '/api/v1/workspaces/7/review-actions' && request.method() === 'GET') {
        await json(route, {
          data: {
            actions: decisionSaved
              ? []
              : [{
                  id: 404,
                  user_id: 202,
                  workspace_id: 7,
                  approval_status: 'PROPOSED',
                  title: 'Publish pricing experiment',
                  action_type: 'PUBLISH_EXPERIMENT',
                  rationale: 'A second reviewer must check the evidence.',
                }],
          },
        })
        return true
      }
      if (path === '/api/v1/workspaces/7/review-actions/404/decision') {
        decisionBody = request.postDataJSON()
        decisionSaved = true
        await json(route, { data: { action: { id: 404, review_status: 'APPROVED' } } })
        return true
      }
      return false
    },
  })

  await page.goto('/workspaces')
  await expect(page.getByRole('heading', { level: 2, name: 'Atlas Workspace team' })).toBeVisible()

  await page.getByLabel('Email address').fill('new-reviewer@example.com')
  await page.getByLabel('Role', { exact: true }).selectOption('reviewer')
  await page.getByRole('button', { name: 'Create invitation' }).click()
  await expect(page.getByText('Invitation created. No email was sent—copy the private link or code and share it yourself.')).toBeVisible()
  await expect(page.getByLabel('Private invitation link')).toHaveValue(new RegExp(`#token=${invitationToken}$`))
  await expect(page.getByLabel('Invitation code')).toHaveValue(invitationToken)
  expect(invitationBody).toEqual({ email: 'new-reviewer@example.com', role: 'reviewer' })

  await page.getByLabel('Review reason').fill('Evidence and delivery scope checked.')
  await page.getByRole('button', { name: 'Approve', exact: true }).click()
  await expect(page.getByText('Action approved by reviewer.')).toBeVisible()
  expect(decisionBody).toEqual({
    decision: 'approve',
    reason: 'Evidence and delivery scope checked.',
  })
})

test('@phase116 workspace invitation fragment survives a retry and clears after acceptance', async ({ page }) => {
  const invitationToken = 'phase116_recipient_invitation_token_123456789'
  let acceptanceBody = null
  let acceptanceRequests = 0

  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path === '/api/v1/workspaces/invitations/accept' && request.method() === 'POST') {
        acceptanceRequests += 1
        acceptanceBody = request.postDataJSON()
        if (acceptanceRequests === 1) {
          await json(route, { error: 'Service temporarily unavailable' }, 503)
          return true
        }
        await json(route, {
          workspace: { id: 7, name: 'Atlas Workspace', role: 'reviewer' },
          membership: { id: 202, workspace_id: 7, user_id: USER.id, role: 'reviewer' },
        })
        return true
      }
      if (path === '/api/v1/workspaces' && request.method() === 'GET') {
        await json(route, {
          workspaces: [{ id: 7, name: 'Atlas Workspace', role: 'reviewer' }],
        })
        return true
      }
      if (path === '/api/v1/workspaces/7/members' && request.method() === 'GET') {
        await json(route, {
          members: [{ id: 202, username: USER.username, email: USER.email, role: 'reviewer' }],
        })
        return true
      }
      if (path === '/api/v1/workspaces/7/review-actions' && request.method() === 'GET') {
        await json(route, { actions: [] })
        return true
      }
      return false
    },
  })

  await page.goto(`/workspaces/invitations/accept#token=${invitationToken}`)

  await expect(page.getByText('The invitation could not be checked right now. Try again, or check Workspaces in case it was already accepted.')).toBeVisible()
  expect(await page.evaluate(() => sessionStorage.getItem('changepreneurship_workspace_invitation_token'))).toBe(invitationToken)
  await page.getByRole('button', { name: 'Try again' }).click()
  await expect(page).toHaveURL(/\/workspaces$/)
  await expect(page.getByText('Invitation accepted. The workspace is now available.')).toBeVisible()
  expect(acceptanceBody).toEqual({ invitation_token: invitationToken })
  expect(acceptanceRequests).toBe(2)
  expect(await page.evaluate(() => sessionStorage.getItem('changepreneurship_workspace_invitation_token'))).toBeNull()
  expect(page.url()).not.toContain(invitationToken)
})

test('@phase116 workspace invitation survives the login handoff without URL leakage', async ({ page }) => {
  const invitationToken = 'phase116_login_handoff_invitation_token_123456'
  let acceptanceBody = null

  await page.route('**/api/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (path === '/api/auth/login' && request.method() === 'POST') {
      return json(route, {
        session_token: 'phase116-recipient-session',
        expires_at: '2026-08-05T12:00:00Z',
        user: USER,
      })
    }
    if (path === '/api/v1/onboarding/state') {
      return json(route, { completed: true })
    }
    if (path === '/api/v1/workspaces/invitations/accept' && request.method() === 'POST') {
      acceptanceBody = request.postDataJSON()
      return json(route, {
        workspace: { id: 7, name: 'Atlas Workspace', role: 'reviewer' },
        membership: { id: 202, workspace_id: 7, user_id: USER.id, role: 'reviewer' },
      })
    }
    if (path === '/api/v1/workspaces' && request.method() === 'GET') {
      return json(route, {
        workspaces: [{ id: 7, name: 'Atlas Workspace', role: 'reviewer' }],
      })
    }
    if (path === '/api/v1/workspaces/7/members' && request.method() === 'GET') {
      return json(route, {
        members: [{ id: 202, username: USER.username, email: USER.email, role: 'reviewer' }],
      })
    }
    if (path === '/api/v1/workspaces/7/review-actions' && request.method() === 'GET') {
      return json(route, { actions: [] })
    }
    if (path === '/api/v1/actions/pending') {
      return json(route, { pending: [], count: 0 })
    }
    if (path === '/api/v1/venture/state' || path === '/api/v1/venture/state/refresh') {
      return json(route, { venture_state: defaultVentureState })
    }
    return json(route, {})
  })

  await page.goto(`/workspaces/invitations/accept#token=${invitationToken}`)

  await expect(page).toHaveURL(/\/login$/)
  expect(page.url()).not.toContain(invitationToken)
  expect(await page.evaluate(() => sessionStorage.getItem('changepreneurship_workspace_invitation_token'))).toBe(invitationToken)
  await page.getByLabel('Username or Email').fill(USER.email)
  await page.getByLabel('Password', { exact: true }).fill('StrongPassword1!')
  await page.getByRole('button', { name: 'Sign In' }).click()

  await expect(page).toHaveURL(/\/workspaces$/)
  await expect(page.getByText('Invitation accepted. The workspace is now available.')).toBeVisible()
  expect(acceptanceBody).toEqual({ invitation_token: invitationToken })
  expect(await page.evaluate(() => sessionStorage.getItem('changepreneurship_workspace_invitation_token'))).toBeNull()
})

test('@phase116 notification reminders can be scheduled and cancelled', async ({ page }) => {
  let scheduledBody = null
  let scheduledReminder = null
  let cancelledReminderId = null

  await installReminderOperationId(page)
  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path === '/api/v1/notifications') {
        await json(route, { data: { notifications: [], pagination: { next_cursor: null } } })
        return true
      }
      if (path === '/api/v1/notifications/reminders' && request.method() === 'GET') {
        await json(route, {
          data: {
            reminders: scheduledReminder ? [scheduledReminder] : [],
            pagination: { limit: 50, next_cursor: null },
          },
        })
        return true
      }
      if (path === '/api/v1/notifications/reminders' && request.method() === 'POST') {
        scheduledBody = request.postDataJSON()
        scheduledReminder = {
          id: 505,
          title: scheduledBody.title,
          due_at: scheduledBody.due_at,
          recurrence_seconds: scheduledBody.recurrence_seconds,
          status: 'SCHEDULED',
        }
        await json(route, {
          data: {
            reminder: scheduledReminder,
          },
        }, 201)
        return true
      }
      if (path === '/api/v1/notifications/reminders/505/cancel') {
        cancelledReminderId = 505
        scheduledReminder = null
        await json(route, { data: { reminder: { id: 505, status: 'CANCELLED' } } })
        return true
      }
      return false
    },
  })

  await page.goto('/notifications')
  await page.locator('summary').filter({ hasText: /^Schedule a reminder$/ }).click()
  await page.getByLabel('What should we remind you about?').fill('Review customer interview notes')
  await page.getByLabel('When').fill('2099-01-02T09:30')
  await page.getByLabel('Repeat').selectOption('604800')
  await page.getByRole('button', { name: 'Schedule a reminder', exact: true }).click()

  const reminderList = page.getByRole('list', { name: 'Scheduled and failed reminders', exact: true })
  await expect(reminderList).toContainText('Review customer interview notes')
  expect(scheduledBody.title).toBe('Review customer interview notes')
  expect(scheduledBody.recurrence_seconds).toBe(604800)
  expect(scheduledBody.due_at).toMatch(/^2099-01-02T/)
  expect(scheduledBody.operation_id).toMatch(
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
  )

  await reminderList.getByRole('button', { name: 'Cancel' }).click()
  await expect(reminderList).toBeHidden()
  expect(cancelledReminderId).toBe(505)
})

test('@phase116 reminder cursor retries and restarts safely after scheduling and cancellation', async ({ page }) => {
  const unexpectedConsoleErrors = []
  page.on('console', message => {
    if (['error', 'warning'].includes(message.type()) && !message.text().includes('503')) {
      unexpectedConsoleErrors.push(message.text())
    }
  })
  page.on('pageerror', error => unexpectedConsoleErrors.push(error.message))
  const reminderFor = id => ({
    id,
    title: `Reminder ${id}`,
    due_at: '2099-01-02T09:30:00Z',
    status: 'SCHEDULED',
  })
  const originalReminders = Array.from({ length: 101 }, (_, index) => reminderFor(index + 1))
  const reminderCursorRequests = []
  let cursorOneAttempts = 0
  let reminderWasCancelled = false
  let scheduledBody = null
  let scheduledReminder = null
  let reminderRevision = 1
  let releaseCancellation = () => {}
  let markCancellationStarted = () => {}
  const cancellationStarted = new Promise(resolve => { markCancellationStarted = resolve })
  const currentReminders = () => [
    ...originalReminders.filter(reminder => !reminderWasCancelled || reminder.id !== 51),
    ...(scheduledReminder ? [scheduledReminder] : []),
  ]
  const cursorFor = offset => `cursor-after-${offset}-r${reminderRevision}`

  await installReminderOperationId(page)
  await installAuthenticatedApi(page, {
    handle: async ({ route, request, url, path }) => {
      if (path === '/api/v1/notifications') {
        await json(route, { data: { notifications: [], pagination: { next_cursor: null } } })
        return true
      }
      if (path === '/api/v1/notifications/reminders' && request.method() === 'GET') {
        const requestedCursor = url.searchParams.get('cursor')
        reminderCursorRequests.push(requestedCursor)
        expect(url.searchParams.get('limit')).toBe('50')
        expect(url.searchParams.has('page')).toBe(false)
        expect(url.searchParams.has('per_page')).toBe(false)
        if (requestedCursor === 'cursor-after-50-r1') {
          cursorOneAttempts += 1
          if (cursorOneAttempts === 1) {
            await json(route, { error: 'Cursor page unavailable' }, 503)
            return true
          }
        }

        let offset = 0
        if (requestedCursor !== null) {
          if (requestedCursor === cursorFor(50)) offset = 50
          else if (requestedCursor === cursorFor(100)) offset = 100
          else throw new Error(`Unexpected or stale reminder cursor: ${requestedCursor}`)
        }
        const records = currentReminders()
        const pageRecords = records.slice(offset, offset + 50)
        const nextOffset = offset + 50
        await json(route, {
          data: {
            reminders: pageRecords,
            pagination: {
              limit: 50,
              next_cursor: records.length > nextOffset ? cursorFor(nextOffset) : null,
            },
          },
        })
        return true
      }
      if (path === '/api/v1/notifications/reminders' && request.method() === 'POST') {
        scheduledBody = request.postDataJSON()
        scheduledReminder = {
          id: 1000,
          title: scheduledBody.title,
          due_at: scheduledBody.due_at,
          recurrence_seconds: scheduledBody.recurrence_seconds,
          status: 'SCHEDULED',
        }
        reminderRevision += 1
        await json(route, { data: { reminder: scheduledReminder } }, 201)
        return true
      }
      if (path === '/api/v1/notifications/reminders/51/cancel') {
        markCancellationStarted()
        await new Promise(resolve => { releaseCancellation = resolve })
        reminderWasCancelled = true
        reminderRevision += 1
        await json(route, { data: { reminder: { id: 51, status: 'CANCELLED' } } })
        return true
      }
      return false
    },
  })

  await page.goto('/notifications')
  await expect(page).toHaveURL(/\/notifications$/)
  await expect(page).toHaveTitle(/Changepreneurship/)
  await expect(page.getByRole('heading', { level: 1, name: 'Notifications' })).toBeVisible()
  await page.locator('summary').filter({ hasText: /^Schedule a reminder$/ }).click()

  const reminderList = page.getByRole('list', { name: 'Scheduled and failed reminders', exact: true })
  await expect(reminderList.getByRole('listitem')).toHaveCount(50)
  await page.getByRole('button', { name: 'Load more' }).click()

  await expect(page.getByRole('alert')).toContainText('Cursor page unavailable')
  await expect(reminderList.getByRole('listitem')).toHaveCount(50)
  await page.getByRole('button', { name: 'Try again' }).click()

  await expect(reminderList.getByRole('listitem')).toHaveCount(100)
  expect(cursorOneAttempts).toBe(2)
  expect(reminderCursorRequests.filter(cursor => cursor === 'cursor-after-50-r1')).toHaveLength(2)
  expect(reminderCursorRequests).not.toContain('cursor-after-100-r1')

  await page.getByLabel('What should we remind you about?').fill('Scheduled tail reminder')
  await page.getByLabel('When').fill('2100-01-02T09:30')
  await page.getByRole('button', { name: 'Schedule a reminder', exact: true }).click()

  await expect(page.locator('div[aria-live="polite"].sr-only')).toHaveText('Reminder scheduled.')
  await expect(reminderList.getByRole('listitem')).toHaveCount(50)
  await expect(reminderList.getByText('Scheduled tail reminder', { exact: true })).toHaveCount(0)
  expect(scheduledBody.title).toBe('Scheduled tail reminder')
  expect(scheduledBody.due_at).toMatch(/^2100-01-02T/)
  expect(scheduledBody.operation_id).toMatch(
    /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/,
  )

  await page.getByRole('button', { name: 'Load more' }).click()
  await expect(reminderList.getByRole('listitem')).toHaveCount(100)
  const cancellingReminder = reminderList.getByRole('listitem').filter({ hasText: 'Reminder 51' })
  await expect(cancellingReminder).toBeVisible()
  await cancellingReminder.getByRole('button', { name: 'Cancel' }).click()
  await cancellationStarted
  await expect(cancellingReminder.getByRole('button', { name: 'Cancelling…' })).toBeVisible()
  releaseCancellation()
  await expect(cancellingReminder).toBeHidden()
  await expect(reminderList.getByRole('listitem')).toHaveCount(50)

  const requestsBeforeFinalCursor = reminderCursorRequests.length
  await page.getByRole('button', { name: 'Load more' }).click()
  await expect(reminderList.getByRole('listitem')).toHaveCount(100)
  await page.getByRole('button', { name: 'Load more' }).click()
  await expect(reminderList.getByRole('listitem')).toHaveCount(101)
  await expect(reminderList.getByText('Reminder 101', { exact: true })).toBeVisible()
  await expect(reminderList.getByText('Scheduled tail reminder', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Load more' })).toBeHidden()
  expect(cursorOneAttempts).toBe(2)
  expect(reminderCursorRequests.slice(requestsBeforeFinalCursor)).toEqual([
    'cursor-after-50-r3',
    'cursor-after-100-r3',
  ])
  expect(await reminderList.locator('li > div > span > span').allTextContents()).toEqual([
    ...Array.from({ length: 50 }, (_, index) => `Reminder ${index + 1}`),
    ...Array.from({ length: 50 }, (_, index) => `Reminder ${index + 52}`),
    'Scheduled tail reminder',
  ])
  expect(reminderCursorRequests).toEqual([
    null,
    'cursor-after-50-r1',
    'cursor-after-50-r1',
    null,
    'cursor-after-50-r2',
    null,
    'cursor-after-50-r3',
    'cursor-after-100-r3',
  ])
  expect(unexpectedConsoleErrors).toEqual([])
})

test('@phase116 AI confidence displays score, rationale, and caveats', async ({ page }) => {
  let reportRequests = 0
  await installAuthenticatedApi(page, {
    handle: async ({ route, path }) => {
      if (path !== '/api/ai/insights-report') return false
      reportRequests += 1
      await json(route, {
        data: {
          report: confidenceReport,
          ai_confidence: {
            label: 'MEDIUM',
            score: 0.72,
            rationale: 'Three completed phases provide a directional signal.',
            caveats: ['Customer evidence is still limited.'],
          },
          generation: { mode: 'live' },
        },
      })
      return true
    },
  })

  await page.goto('/ai-insights')
  const requestAnalysis = page.getByRole('button', { name: 'Request analysis (may use credits)', exact: true })
  await expect(requestAnalysis).toBeVisible()
  expect(reportRequests).toBe(0)
  await requestAnalysis.click()

  const confidence = page.getByRole('region', { name: 'Confidence' })
  await expect(confidence).toContainText('Moderate confidence')
  await expect(confidence).toContainText('72%')
  await expect(confidence).toContainText('Three completed phases provide a directional signal.')
  await expect(confidence).toContainText('Customer evidence is still limited.')
  expect(reportRequests).toBe(1)
})

test('@phase116 AI rate-limit cooldown blocks early retry and explains recovery', async ({ page }, testInfo) => {
  let reportAttempts = 0
  await page.setViewportSize({ width: 1366, height: 768 })
  await installAuthenticatedApi(page, {
    handle: async ({ route, path }) => {
      if (path !== '/api/ai/insights-report') return false
      reportAttempts += 1
      if (reportAttempts === 1) {
        await route.fulfill({
          status: 429,
          contentType: 'application/json',
          headers: { 'Retry-After': '10' },
          body: JSON.stringify({
            error: 'Too many requests',
            code: 'RATE_LIMITED',
            retry_after_seconds: 10,
          }),
        })
      } else {
        await json(route, {
          data: {
            report: confidenceReport,
            ai_confidence: null,
            generation: { mode: 'live' },
          },
        })
      }
      return true
    },
  })

  await page.goto('/ai-insights')
  await page.getByRole('button', { name: 'Request analysis (may use credits)', exact: true }).click()

  await expect(page.getByRole('heading', { name: 'Insights are temporarily paused' })).toBeVisible()
  await expect(page.getByText('No external or manual action is required.')).toBeVisible()
  const cooldownStatus = page.locator('[role="status"][aria-live="polite"][aria-atomic="true"]')
  await expect(cooldownStatus).toHaveText(
    'The request limit was reached. Wait for the countdown before retrying.',
  )
  const retryButton = page.getByRole('button', { name: /^Retry in \d+s$/ })
  await expect(retryButton).toBeDisabled()

  const desktopScreenshot = testInfo.outputPath('ai-rate-limit-desktop.png')
  await page.screenshot({ path: desktopScreenshot, fullPage: true })
  await testInfo.attach('AI rate limit desktop', { path: desktopScreenshot, contentType: 'image/png' })

  await page.setViewportSize({ width: 390, height: 844 })
  const mobileScreenshot = testInfo.outputPath('ai-rate-limit-mobile.png')
  await page.screenshot({ path: mobileScreenshot, fullPage: true })
  await testInfo.attach('AI rate limit mobile', { path: mobileScreenshot, contentType: 'image/png' })

  await expect(cooldownStatus).toHaveText(
    'The cooldown is complete. It is safe to retry.',
    { timeout: 12_000 },
  )
  await expect(page.getByRole('button', { name: 'Retry', exact: true })).toBeEnabled()
  await page.getByRole('button', { name: 'Retry', exact: true }).click()
  await expect(page.getByText('Connecting the Dots')).toBeVisible()
  expect(reportAttempts).toBe(2)
})

test('@phase116 AI consent failure stays accessible and retryable', async ({ page }) => {
  let releaseConsentGrant
  let notifyGrantStarted
  const grantStarted = new Promise(resolve => { notifyGrantStarted = resolve })

  await installAuthenticatedApi(page, {
    handle: async ({ route, path }) => {
      if (path === '/api/ai/insights-report') {
        await json(route, {
          error: 'AI processing consent is required.',
          consent_required: ['AI_PROCESSING'],
        }, 403)
        return true
      }
      if (path === '/api/v1/consent/grant') {
        await new Promise(resolve => {
          releaseConsentGrant = resolve
          notifyGrantStarted()
        })
        await json(route, {
          error: { error: 'Consent service is temporarily unavailable. Try again.' },
        }, 503)
        return true
      }
      return false
    },
  })

  await page.goto('/ai-insights')
  await page.getByRole('button', { name: 'Request analysis (may use credits)', exact: true }).click()
  const grantButton = page.locator('button[aria-busy]')
  await expect(grantButton).toHaveAccessibleName('Enable AI Processing')
  await grantButton.click()
  await grantStarted

  await expect(grantButton).toBeDisabled()
  await expect(grantButton).toHaveAttribute('aria-busy', 'true')
  await expect(page.getByRole('button', { name: 'Enabling AI processing…' })).toBeVisible()

  releaseConsentGrant()
  await expect(page.getByRole('alert')).toContainText('Consent service is temporarily unavailable. Try again.')
  await expect(grantButton).toBeEnabled()

  const privacyLink = page.getByRole('link', { name: 'Manage privacy settings' })
  await expect(privacyLink).toHaveAttribute('href', '/consent-settings')
  expect(await privacyLink.evaluate(node => node.tagName)).toBe('A')
  expect(await privacyLink.evaluate(node => Boolean(node.closest('button')))).toBe(false)
})

test('@phase116 assessment save failure stays visible until retry succeeds', async ({ page }) => {
  let saveAttempts = 0
  const savedBodies = []

  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path === '/api/assessment/start/idea_discovery') {
        await json(route, { data: { assessment: { id: 606 } } }, 201)
        return true
      }
      if (path === '/api/assessment/606/response') {
        saveAttempts += 1
        savedBodies.push(request.postDataJSON())
        if (saveAttempts === 1) {
          await json(route, { error: 'Temporary persistence outage.' }, 503)
        } else {
          await json(route, {
            data: {
              assessment: {
                id: 606,
                progress_percentage: 10,
                is_completed: false,
                started_at: '2026-07-28T04:00:00Z',
                completed_at: null,
              },
            },
          })
        }
        return true
      }
      return false
    },
  })

  await page.goto('/assessment/idea-discovery')
  await page.getByRole('button', { name: /Problems worth solving/ }).click()
  await expect(page.getByRole('heading', {
    level: 2,
    name: 'Describe 3 significant problems you have personally experienced',
  })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Next Question', exact: true })).toBeDisabled()

  const answer = 'Independent founders lose decisions when interview notes are scattered.'
  await page.getByPlaceholder(/Think about frustrations in your daily life/).fill(answer)

  await expect(page.getByRole('status').filter({
    hasText: 'Your latest answer is not saved.',
  })).toBeVisible()
  await page.getByRole('button', { name: 'Retry save' }).click()
  await expect(page.getByRole('status').filter({ hasText: 'All changes saved' })).toBeVisible()

  expect(saveAttempts).toBe(2)
  expect(savedBodies.map(body => body.response_value)).toEqual([answer, answer])
})

test('@phase116 assessment save cooldown preserves the latest answer until retry is safe', async ({ page }, testInfo) => {
  let saveAttempts = 0
  const savedBodies = []
  await page.setViewportSize({ width: 1366, height: 768 })

  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path === '/api/assessment/start/idea_discovery') {
        await json(route, { data: { assessment: { id: 607 } } }, 201)
        return true
      }
      if (path === '/api/assessment/607/response') {
        saveAttempts += 1
        savedBodies.push(request.postDataJSON())
        if (saveAttempts === 1) {
          await route.fulfill({
            status: 429,
            contentType: 'application/json',
            headers: { 'Retry-After': '2' },
            body: JSON.stringify({
              error: 'Too many requests',
              code: 'RATE_LIMITED',
              retry_after_seconds: 2,
            }),
          })
        } else {
          await json(route, {
            data: {
              assessment: {
                id: 607,
                progress_percentage: 10,
                is_completed: false,
                started_at: '2026-07-28T04:00:00Z',
                completed_at: null,
              },
            },
          })
        }
        return true
      }
      return false
    },
  })

  await page.goto('/assessment/idea-discovery')
  await page.getByRole('button', { name: /Problems worth solving/ }).click()
  const answerInput = page.getByPlaceholder(/Think about frustrations in your daily life/)
  await answerInput.fill('Founders lose customer evidence when interview notes are fragmented.')

  const cooldownStatus = page.locator('[role="status"][aria-live="polite"][aria-atomic="true"]')
  await expect(cooldownStatus).toHaveText(
    'Saving is temporarily paused because the request limit was reached.',
  )
  const recoveryGuidance = page.getByText(
    'Retry will be safe when the countdown ends. No external or manual action is required.',
  )
  await expect(recoveryGuidance).toBeVisible()
  await expect(page.getByRole('button', {
    name: 'Saving is temporarily paused because the request limit was reached.',
  })).toBeDisabled()

  const desktopScreenshot = testInfo.outputPath('assessment-rate-limit-desktop.png')
  await page.screenshot({ path: desktopScreenshot, fullPage: true })
  await testInfo.attach('Assessment rate limit desktop', { path: desktopScreenshot, contentType: 'image/png' })

  await answerInput.fill('The newest founder answer remains queued during the cooldown.')
  expect(saveAttempts).toBe(1)

  await page.setViewportSize({ width: 390, height: 844 })
  const mobileScreenshot = testInfo.outputPath('assessment-rate-limit-mobile.png')
  await page.screenshot({ path: mobileScreenshot, fullPage: true })
  await testInfo.attach('Assessment rate limit mobile', { path: mobileScreenshot, contentType: 'image/png' })

  await expect(cooldownStatus).toHaveText(
    'The save cooldown is complete. It is safe to retry.',
    { timeout: 4_000 },
  )
  await expect(recoveryGuidance).not.toBeVisible()
  await expect(page.getByRole('button', { name: 'Retry save', exact: true })).toBeEnabled()
  await page.getByRole('button', { name: 'Retry save', exact: true }).click()
  await expect(page.getByRole('status').filter({ hasText: 'All changes saved' })).toBeVisible()

  expect(saveAttempts).toBe(2)
  expect(savedBodies.map(body => body.response_value)).toEqual([
    'Founders lose customer evidence when interview notes are fragmented.',
    'The newest founder answer remains queued during the cooldown.',
  ])
})

test('@phase116 ambiguous SMTP delivery requires manual verification without automatic resend', async ({ page }) => {
  const deliveryResolutions = []
  let manualConfirmationRequests = 0
  let executeRequests = 0
  let historyRequests = 0
  let releaseResolution = () => {}
  let markResolutionStarted = () => {}
  const resolutionStarted = new Promise(resolve => { markResolutionStarted = resolve })

  const ambiguousAction = {
    id: 707,
    user_id: USER.id,
    title: 'Send customer follow-up',
    action_type: 'SEND_OUTREACH',
    approval_status: 'MANUAL_SEND_REQUIRED',
    proposed_at: '2026-07-28T03:00:00Z',
    requires_approval: true,
    result_data: {
      execution_mode: 'LIVE_EXTERNAL_SEND',
      executor_type: 'EMAIL_SMTP',
      delivery_status: 'AMBIGUOUS',
      result_summary: 'The SMTP server closed before final confirmation.',
      reason: 'Delivery may have occurred; verify the recipient inbox before retrying.',
    },
  }
  let historyAction = ambiguousAction

  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path.startsWith('/api/v1/actions/history')) {
        historyRequests += 1
        await json(route, {
          data: {
            history: [historyAction],
            page: 1,
            pages: 1,
            total: 1,
            has_next: false,
            has_previous: false,
          },
        })
        return true
      }
      if (path === '/api/v1/actions/recommended') {
        await json(route, { data: { recommendations: [] } })
        return true
      }
      if (path === '/api/v1/venture/state/actions') {
        await json(route, { data: { actions: [] } })
        return true
      }
      if (path === '/api/v1/actions/707/execute') {
        executeRequests += 1
        await json(route, { data: { action: ambiguousAction } })
        return true
      }
      if (path === '/api/v1/actions/707/confirm-manual-execution') {
        manualConfirmationRequests += 1
        await json(route, { error: 'Ambiguous delivery requires verification.' }, 409)
        return true
      }
      if (path === '/api/v1/actions/707/resolve-ambiguous-delivery') {
        expect(request.method()).toBe('POST')
        deliveryResolutions.push(request.postDataJSON())
        markResolutionStarted()
        await new Promise(resolve => { releaseResolution = resolve })
        historyAction = {
          ...ambiguousAction,
          approval_status: 'EXECUTED',
          result_data: {
            ...ambiguousAction.result_data,
            delivery_status: 'CONFIRMED_DELIVERED',
            requires_manual_resolution: false,
            manual_resolution: {
              resolution: 'DELIVERED',
              note: 'Recipient confirmed receipt.',
            },
          },
        }
        await json(route, {
          action: historyAction,
          manual_resolution: historyAction.result_data.manual_resolution,
          duplicate: false,
          id: historyAction.id,
          approval_status: historyAction.approval_status,
          status: historyAction.approval_status,
          action_type: historyAction.action_type,
        })
        return true
      }
      if (path === '/api/v1/progress/next-action') {
        await json(route, { data: { next_action: null } })
        return true
      }
      return false
    },
  })

  await page.goto('/action-center')
  await page.getByRole('button', { name: /Action history/i }).click()

  await expect(page.getByText('Email delivery needs verification', { exact: false })).toBeVisible()
  await expect(page.getByText('It was not sent again automatically.', { exact: true })).toBeVisible()
  await expect(
    page.getByTestId('ambiguous-delivery-resolution')
      .getByText(/verify the recipient inbox before retrying/i),
  ).toBeVisible()
  await expect(page.getByRole('button', { name: 'Confirm sent', exact: true })).toHaveCount(0)

  const deliveredButton = page.getByRole('button', { name: 'Recipient received it', exact: true })
  await expect(deliveredButton).toBeDisabled()
  await page.getByLabel('I verified the delivery directly with the recipient.').check()
  await page.getByLabel('Verification note (optional)').fill('Recipient confirmed receipt.')
  const historyRequestsBeforeResolution = historyRequests
  const resolutionPanel = page.getByTestId('ambiguous-delivery-resolution')
  const resolutionButtons = resolutionPanel.getByRole('button')
  const resolutionClick = deliveredButton.click()
  await resolutionStarted

  await expect(resolutionButtons).toHaveCount(2)
  await expect(resolutionButtons.nth(0)).toBeDisabled()
  await expect(resolutionButtons.nth(1)).toBeDisabled()
  await expect(resolutionPanel.getByRole('button', { name: 'Saving…', exact: true })).toHaveCount(2)
  await resolutionButtons.nth(1).click({ force: true })
  expect(deliveryResolutions).toHaveLength(1)

  releaseResolution()
  await resolutionClick
  await expect(resolutionPanel).toHaveCount(0)
  await expect(page.getByText('Send customer follow-up', { exact: true }).locator('..').getByText(
    'Awaiting outcome',
    { exact: true },
  )).toBeVisible()
  await expect(page.getByRole('button', { name: 'Record outcome', exact: true })).toBeVisible()
  expect(historyRequests).toBeGreaterThan(historyRequestsBeforeResolution)
  expect(deliveryResolutions).toEqual([{
    resolution: 'DELIVERED',
    note: 'Recipient confirmed receipt.',
  }])
  expect(manualConfirmationRequests).toBe(0)
  expect(executeRequests).toBe(0)
})

test('@phase116 ambiguous sandbox delivery uses provider-specific verification copy', async ({ page }) => {
  const deliveryResolutions = []
  let resolutionAttempts = 0
  let historyRequests = 0
  const ambiguousAction = {
    id: 708,
    user_id: USER.id,
    title: 'Send sandbox webhook',
    action_type: 'SANDBOX_OUTREACH',
    approval_status: 'FAILED',
    proposed_at: '2026-07-28T03:00:00Z',
    requires_approval: true,
    result_data: {
      execution_mode: 'LIVE_EXTERNAL_SEND',
      executor_type: 'SANDBOX_WEBHOOK',
      delivery_status: 'AMBIGUOUS',
      requires_manual_resolution: true,
      reason: 'The sandbox receiver response was interrupted.',
    },
  }
  let historyAction = ambiguousAction

  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path.startsWith('/api/v1/actions/history')) {
        historyRequests += 1
        await json(route, { data: { history: [historyAction], page: 1, pages: 1, total: 1 } })
        return true
      }
      if (path === '/api/v1/actions/recommended') {
        await json(route, { data: { recommendations: [] } })
        return true
      }
      if (path === '/api/v1/venture/state/actions') {
        await json(route, { data: { actions: [] } })
        return true
      }
      if (path === '/api/v1/actions/708/resolve-ambiguous-delivery') {
        expect(request.method()).toBe('POST')
        resolutionAttempts += 1
        deliveryResolutions.push(request.postDataJSON())
        if (resolutionAttempts === 1) {
          await json(route, {
            error: 'Ambiguous delivery cannot be resolved in its current state',
            error_code: 'DELIVERY_RESOLUTION_CONFLICT',
          }, 409)
          return true
        }
        if (resolutionAttempts === 2) {
          await json(route, {
            error: 'Could not resolve ambiguous delivery',
            error_code: 'DELIVERY_RESOLUTION_FAILED',
          }, 500)
          return true
        }
        historyAction = {
          ...ambiguousAction,
          result_data: {
            ...ambiguousAction.result_data,
            delivery_status: 'CONFIRMED_NOT_DELIVERED',
            requires_manual_resolution: false,
            manual_resolution: {
              resolution: 'NOT_DELIVERED',
              note: 'Sandbox log had no receipt.',
            },
          },
        }
        await json(route, {
          action: historyAction,
          manual_resolution: historyAction.result_data.manual_resolution,
          duplicate: false,
          id: historyAction.id,
          approval_status: historyAction.approval_status,
          status: historyAction.approval_status,
          action_type: historyAction.action_type,
        })
        return true
      }
      if (path === '/api/v1/progress/next-action') {
        await json(route, { data: { next_action: null } })
        return true
      }
      return false
    },
  })

  await page.goto('/action-center')
  await page.getByRole('button', { name: /Action history/i }).click()

  const panel = page.getByTestId('ambiguous-delivery-resolution')
  await expect(panel).toContainText('Verify this sandbox delivery before any retry')
  await expect(panel).toContainText('Check the configured sandbox receiver or provider log')
  await expect(panel.getByText(/recipient/i)).toHaveCount(0)

  const notDeliveredButton = panel.getByRole('button', {
    name: 'Sandbox receiver did not record it',
    exact: true,
  })
  await expect(notDeliveredButton).toBeDisabled()
  const verificationCheckbox = panel.getByLabel(
    'I checked the configured sandbox receiver or provider log.',
  )
  const noteInput = panel.getByLabel('Verification note (optional)')
  await verificationCheckbox.check()
  await noteInput.fill('Sandbox log had no receipt.')
  const historyRequestsBeforeResolution = historyRequests

  await notDeliveredButton.click()
  await expect(panel.getByRole('status')).toHaveText(
    'Ambiguous delivery cannot be resolved in its current state',
  )
  await expect(verificationCheckbox).toBeChecked()
  await expect(noteInput).toHaveValue('Sandbox log had no receipt.')
  await expect(notDeliveredButton).toBeEnabled()
  expect(historyRequests).toBe(historyRequestsBeforeResolution)

  await notDeliveredButton.click()
  await expect(panel.getByRole('status')).toHaveText('Could not resolve ambiguous delivery')
  await expect(verificationCheckbox).toBeChecked()
  await expect(noteInput).toHaveValue('Sandbox log had no receipt.')
  await expect(notDeliveredButton).toBeEnabled()
  expect(historyRequests).toBe(historyRequestsBeforeResolution)

  await notDeliveredButton.click()
  await expect(panel).toHaveCount(0)
  await expect(page.getByTestId('failed-action-resolution')).toBeVisible()
  await expect(page.getByText('Send sandbox webhook', { exact: true }).locator('..').getByText(
    'Failed',
    { exact: true },
  )).toBeVisible()
  await expect(page.getByRole('button', {
    name: 'Sandbox receiver did not record it',
    exact: true,
  })).toHaveCount(0)
  expect(historyRequests).toBeGreaterThan(historyRequestsBeforeResolution)
  expect(deliveryResolutions).toEqual(Array.from({ length: 3 }, () => ({
    resolution: 'NOT_DELIVERED',
    note: 'Sandbox log had no receipt.',
  })))
})

function evidenceSnapshot(entries) {
  const byStrength = {
    BELIEF: 0,
    OPINION: 0,
    DESK_RESEARCH: 0,
    AI_RESEARCH: 0,
    INDIRECT: 0,
    DIRECT: 0,
    BEHAVIORAL: 0,
  }
  for (const entry of entries) byStrength[entry.strength] += 1
  const directCount = byStrength.DIRECT + byStrength.BEHAVIORAL
  const distribution = {
    by_strength: byStrength,
    total: entries.length,
    ledger_count: entries.length,
    strong_count: byStrength.INDIRECT + directCount,
    direct_count: directCount,
    has_direct: directCount > 0,
  }
  return {
    entries,
    total: entries.length,
    page: 1,
    per_page: 25,
    pages: entries.length ? 1 : 0,
    has_next: false,
    has_previous: false,
    sort: 'newest',
    matching_direct_count: directCount,
    strength_distribution: distribution,
    summary: {
      total: entries.length,
      direct_count: directCount,
      stale_count: entries.filter(entry => entry.is_stale).length,
      fresh_count: entries.filter(entry => !entry.is_stale).length,
      strength_distribution: distribution,
    },
    gaps: {
      has_gaps: false,
      gaps_count: 0,
      strength_distribution: distribution,
      per_phase: [],
      critical_gap: null,
      recommendation: 'Continue building stronger evidence.',
    },
    has_direct: directCount > 0,
  }
}

const evidenceEntry = (overrides = {}) => ({
  id: 901,
  phase: 3,
  evidence_type: 'customer_interview',
  strength: 'DIRECT',
  description: 'Stable evidence row',
  source_url: null,
  collected_at: '2026-08-01',
  created_at: '2026-08-01T12:00:00Z',
  is_stale: false,
  ...overrides,
})

test('@phase116 evidence first-load failure never fabricates zero totals', async ({ page }) => {
  let gapsRequests = 0
  await installAuthenticatedApi(page, {
    handle: async ({ route, path }) => {
      if (path === '/api/v1/evidence') {
        await json(route, { error: 'Evidence service temporarily unavailable' }, 503)
        return true
      }
      if (path === '/api/v1/evidence/gaps') {
        gapsRequests += 1
        await json(route, { error: 'Legacy gap request must not be sent' }, 500)
        return true
      }
      return false
    },
  })

  await page.goto('/evidence-ledger')

  await expect(page.getByRole('alert')).toContainText('Evidence could not be loaded')
  for (const label of ['Ledger total', 'Direct/Behavioral', 'Fresh items', 'Stale items']) {
    await expect(page.getByText(label, { exact: true }).locator('..').locator('p').first()).toHaveText('—')
  }
  await expect(page.getByText('Results unavailable')).toBeVisible()
  await expect(page.getByText('Guidance unavailable')).toBeVisible()
  expect(gapsRequests).toBe(0)
})

test('@phase116 evidence refresh failure retains one truthful stale snapshot', async ({ page }) => {
  let failLoads = false
  const entry = evidenceEntry()
  await installAuthenticatedApi(page, {
    handle: async ({ route, path }) => {
      if (path !== '/api/v1/evidence') return false
      if (failLoads) {
        await json(route, { error: 'Evidence service temporarily unavailable' }, 503)
      } else {
        await json(route, { data: evidenceSnapshot([entry]) })
      }
      return true
    },
  })

  await page.goto('/evidence-ledger')
  await expect(page.getByText(entry.description)).toBeVisible()
  await expect(page.getByText('Ledger total').locator('..').locator('p').first()).toHaveText('1')
  await expect(page.getByText('Evidence base looks good')).toBeVisible()

  failLoads = true
  await page.getByRole('button', { name: 'Refresh evidence ledger' }).click()

  await expect(page.getByRole('alert')).toContainText('Evidence could not be refreshed')
  await expect(page.getByText(entry.description)).toBeVisible()
  await expect(page.getByText('Ledger total').locator('..').locator('p').first()).toHaveText('1')
  await expect(page.getByText('Evidence base looks good')).toBeVisible()
})

test('@phase116 evidence ledger never offers founder self-validation', async ({ page }) => {
  let validateAttempts = 0
  const entry = evidenceEntry({
    description: 'Observed customer evidence',
    externally_validated: true,
    validated_by: 'Founder-entered reviewer',
  })
  await installAuthenticatedApi(page, {
    handle: async ({ route, path }) => {
      if (path === '/api/v1/evidence') {
        await json(route, { data: evidenceSnapshot([entry]) })
        return true
      }
      if (path === `/api/v1/evidence/${entry.id}/validate`) {
        validateAttempts += 1
        await json(route, { error: 'Founder validation is forbidden' }, 404)
        return true
      }
      return false
    },
  })

  await page.goto('/evidence-ledger')
  await expect(page.getByText(entry.description)).toBeVisible()
  await expect(page.getByRole('button', { name: 'Validate', exact: true })).toHaveCount(0)
  await expect(page.getByLabel('Who validated this evidence')).toHaveCount(0)
  await expect(page.getByText('Validated', { exact: true })).toHaveCount(0)
  expect(validateAttempts).toBe(0)
})

test('@phase116 evidence filters ignore a slower obsolete response', async ({ page }) => {
  let releaseSlowStart
  const slowStarted = new Promise(resolve => { releaseSlowStart = resolve })
  await installAuthenticatedApi(page, {
    handle: async ({ route, url, path }) => {
      if (path !== '/api/v1/evidence') return false
      const search = url.searchParams.get('search')
      if (search === 'slow') {
        releaseSlowStart()
        await new Promise(resolve => setTimeout(resolve, 250))
        await json(route, { data: evidenceSnapshot([evidenceEntry({ description: 'Obsolete slow result' })]) })
      } else if (search === 'latest') {
        await json(route, { data: evidenceSnapshot([evidenceEntry({ description: 'Latest result wins' })]) })
      } else {
        await json(route, { data: evidenceSnapshot([]) })
      }
      return true
    },
  })

  await page.goto('/evidence-ledger')
  const search = page.getByLabel('Search evidence')
  await search.fill('slow')
  await slowStarted
  await search.fill('latest')

  await expect(page.getByText('Latest result wins')).toBeVisible()
  await page.waitForTimeout(350)
  await expect(page.getByText('Obsolete slow result')).toHaveCount(0)
  await expect(search).toHaveValue('latest')
})

test('@phase116 audience document builder tailors source-backed draft and downloads it', async ({ page }) => {
  const documents = [
    {
      id: 21,
      document_type: 'PITCH_DECK',
      source_version: 'phase6-test-v1',
      status: 'GENERATED',
      title: 'Aster — Pitch deck outline',
      document_content: {
        title: 'Aster',
        generated_at: '2026-10-16T10:00:00Z',
        sections: [
          { key: 'venture', title: 'Venture', items: [
            { label: 'Summary', value: 'A founder-entered accessibility tool', source: 'Phase 6 · Venture summary' },
            { label: 'Target customer', value: 'Small care teams', source: 'Phase 6 · Target customer' },
          ] },
          { key: 'market_and_offer', title: 'Market and offer', items: [
            { label: 'Partnerships', value: 'Pilot with a local clinic', source: 'Phase 6 · Partnerships' },
          ] },
          { key: 'business_model', title: 'Business model', items: [
            { label: 'Revenue model', value: 'Annual licence', source: 'Phase 6 · Revenue model' },
          ] },
        ],
        warnings: [],
      },
    },
    {
      id: 22,
      document_type: 'FINANCIAL_MODEL',
      source_version: 'phase6-test-v1',
      status: 'GENERATED',
      document_content: {
        sections: [{ key: 'structured_projection', title: 'Structured projection', projection: { status: 'NOT_PROVIDED' } }],
        warnings: ['No complete structured projection is available.'],
      },
    },
    {
      id: 23,
      document_type: 'SOP',
      source_version: 'phase6-test-v1',
      status: 'GENERATED',
      document_content: {
        sections: [{ key: 'operating_setup', title: 'Operating setup', items: [
          { label: 'Key processes', value: 'Monthly service review', source: 'Phase 6 · Key processes' },
        ] }],
        warnings: [],
      },
    },
  ]

  await installAuthenticatedApi(page, {
    handle: async ({ route, path }) => {
      if (path === '/api/v1/venture-environment/workspace') {
        await json(route, { data: { components: [], actionable_total: 0, planned_count: 0 } })
        return true
      }
      if (path === '/api/v1/phase6/environment') {
        await json(route, { data: { environment: { decision: 'REVISE_COMPONENTS' } } })
        return true
      }
      if (path === '/api/v1/phase6/documents') {
        await json(route, { data: { documents } })
        return true
      }
      return false
    },
  })

  await page.goto('/venture-environment?tab=documents')
  const builder = page.getByTestId('audience-document-builder')
  await expect(builder).toBeVisible()
  await builder.getByLabel('Document audience').selectOption('INVESTOR_PITCH_DECK')
  await builder.getByLabel('Branding').selectOption('CO_BRANDED')
  await builder.getByLabel('Partner or co-brand name (optional)').fill('Northstar')
  await builder.getByRole('button', { name: /Create draft/ }).click()

  const audienceDraft = page.getByTestId('generated-document-INVESTOR_PITCH_DECK')
  await expect(audienceDraft.getByRole('heading', { name: 'Aster — Investor pitch deck' })).toBeVisible()
  await expect(audienceDraft.getByText('Prepared with Northstar')).toBeVisible()
  await expect(audienceDraft.getByText('A founder-entered accessibility tool')).toBeVisible()
  await expect(audienceDraft.getByText(/not an investment offer/)).toBeVisible()

  const downloadPromise = page.waitForEvent('download')
  await builder.getByRole('button', { name: /Download Markdown/ }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('investor-pitch-deck.md')
})
