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
  locale = 'en',
  onboardingCompleted = true,
  ventureState = defaultVentureState,
  handle,
} = {}) {
  await page.addInitScript(({ activeLocale }) => {
    sessionStorage.setItem('changepreneurship_session_token', 'phase116-browser-token')
    localStorage.setItem('cp_locale', activeLocale)
  }, { activeLocale: locale })

  await page.route('**/api/**', async route => {
    const request = route.request()
    const url = new URL(request.url())
    const path = url.pathname

    if (handle && await handle({ route, request, url, path })) return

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
            history: [],
            page: 1,
            pages: 0,
            total: 0,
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
  await expect(page.getByRole('link', { name: 'Beoordeling' })).toBeVisible()

  await page.goto('/notifications')
  await expect(page.getByRole('heading', { level: 1, name: 'Meldingen' })).toBeVisible()

  await page.goto('/ai-insights')
  await expect(page.getByRole('heading', { level: 1, name: /Jouw AI-inzichten/ })).toBeVisible()

  await page.goto('/action-center')
  await expect(page.getByRole('heading', { level: 1, name: 'Actiecentrum' })).toBeVisible()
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
  await page.getByLabel('Password').fill('StrongPassword1!')
  await page.getByRole('button', { name: 'Sign In' }).click()

  await expect(page).toHaveURL(/\/workspaces$/)
  await expect(page.getByText('Invitation accepted. The workspace is now available.')).toBeVisible()
  expect(acceptanceBody).toEqual({ invitation_token: invitationToken })
  expect(await page.evaluate(() => sessionStorage.getItem('changepreneurship_workspace_invitation_token'))).toBeNull()
})

test('@phase116 notification reminders can be scheduled and cancelled', async ({ page }) => {
  let scheduledBody = null
  let cancelledReminderId = null

  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path === '/api/v1/notifications') {
        await json(route, { data: { notifications: [], pagination: { next_cursor: null } } })
        return true
      }
      if (path === '/api/v1/notifications/reminders' && request.method() === 'GET') {
        await json(route, { data: { reminders: [] } })
        return true
      }
      if (path === '/api/v1/notifications/reminders' && request.method() === 'POST') {
        scheduledBody = request.postDataJSON()
        await json(route, {
          data: {
            reminder: {
              id: 505,
              title: scheduledBody.title,
              due_at: scheduledBody.due_at,
              recurrence_seconds: scheduledBody.recurrence_seconds,
              status: 'PENDING',
            },
          },
        }, 201)
        return true
      }
      if (path === '/api/v1/notifications/reminders/505/cancel') {
        cancelledReminderId = 505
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

  const reminderList = page.getByRole('list', { name: 'Scheduled reminders' })
  await expect(reminderList).toContainText('Review customer interview notes')
  expect(scheduledBody.title).toBe('Review customer interview notes')
  expect(scheduledBody.recurrence_seconds).toBe(604800)
  expect(scheduledBody.due_at).toMatch(/^2099-01-02T/)

  await reminderList.getByRole('button', { name: 'Cancel' }).click()
  await expect(reminderList).toBeHidden()
  expect(cancelledReminderId).toBe(505)
})

test('@phase116 AI confidence displays score, rationale, and caveats', async ({ page }) => {
  await installAuthenticatedApi(page, {
    handle: async ({ route, path }) => {
      if (path !== '/api/ai/insights-report') return false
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

  const confidence = page.getByRole('region', { name: 'Confidence' })
  await expect(confidence).toContainText('Moderate confidence')
  await expect(confidence).toContainText('72%')
  await expect(confidence).toContainText('Three completed phases provide a directional signal.')
  await expect(confidence).toContainText('Customer evidence is still limited.')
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
  await page.getByRole('button', { name: /Problem Discovery/ }).click()
  await expect(page.getByRole('heading', {
    level: 2,
    name: 'Describe 3 significant problems you have personally experienced',
  })).toBeVisible()

  const answer = 'Independent founders lose decisions when interview notes are scattered.'
  await page.getByPlaceholder(/Think about frustrations in your daily life/).fill(answer)

  await expect(page.getByRole('status')).toContainText('Your latest answer is not saved.')
  await page.getByRole('button', { name: 'Retry save' }).click()
  await expect(page.getByRole('status')).toContainText('All changes saved')

  expect(saveAttempts).toBe(2)
  expect(savedBodies.map(body => body.response_value)).toEqual([answer, answer])
})

test('@phase116 ambiguous SMTP delivery requires manual verification without automatic resend', async ({ page }) => {
  let manualConfirmation = null
  let executeRequests = 0

  const ambiguousAction = {
    id: 707,
    user_id: USER.id,
    title: 'Send customer follow-up',
    action_type: 'SEND_OUTREACH_EMAIL',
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

  await installAuthenticatedApi(page, {
    handle: async ({ route, request, path }) => {
      if (path.startsWith('/api/v1/actions/history')) {
        await json(route, {
          data: {
            history: [ambiguousAction],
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
        manualConfirmation = request.postDataJSON()
        await json(route, { data: { action: { ...ambiguousAction, approval_status: 'EXECUTED' } } })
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
  await expect(page.getByText(/verify the recipient inbox before retrying/i)).toBeVisible()
  await page.getByRole('button', { name: 'Confirm sent', exact: true }).click()

  await expect.poll(() => manualConfirmation).not.toBeNull()
  expect(manualConfirmation.confirmation).toBe(true)
  expect(manualConfirmation.notes).toBe('Confirmed from Action Center.')
  expect(executeRequests).toBe(0)
})
