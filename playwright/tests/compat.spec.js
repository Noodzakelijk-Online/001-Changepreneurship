// @ts-check
import { readFileSync } from 'node:fs'
import { test, expect } from '@playwright/test'

let authToken = ''
try {
  authToken = readFileSync('/tmp/playwright-token.txt', 'utf8').trim()
} catch {
  // Global setup creates this file for real runs; keeping module load tolerant
  // lets `playwright test --list` remain a useful configuration check.
}

const report = {
  generated_at: '2026-07-29T00:00:00Z',
  entrepreneur: { score: 70, radar: {} },
  venture: { score: 64, radar: {} },
  alignment: { score: 67, combined_score: 67 },
  readiness: { unlocked: false },
  consensus: { responses_analyzed: 12, phases_analyzed: 3 },
}

test('@compat [phase050] AI Insights summary fits desktop and mobile engines', async ({ page }) => {
  expect(authToken, 'global setup must provide the deterministic demo session').not.toBe('')

  const pageErrors = []
  page.on('pageerror', error => pageErrors.push(error.message))

  await page.addInitScript(token => {
    sessionStorage.setItem('changepreneurship_session_token', token)
  }, authToken)
  await page.route('**/api/v1/onboarding/state*', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({ data: { completed: true } }),
  }))
  await page.route('**/api/ai/insights-report*', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      data: {
        report,
        ai_confidence: {
          label: 'MEDIUM',
          score: 0.72,
          rationale: 'Completed phases provide a directional signal.',
          caveats: ['Customer evidence is still limited.'],
        },
        // A fallback is intentionally rendered as a retryable error state.
        // This compatibility test exercises the successful report layout.
        generation: { mode: 'live' },
      },
    }),
  }))

  await page.goto('/ai-insights')
  await page.getByRole('button', { name: 'Request analysis (may use credits)', exact: true }).click()
  await expect(page.getByRole('heading', { level: 1, name: /Your AI Insights/i })).toBeVisible()

  const summary = page.locator('.ai7-combined')
  await expect(summary).toBeVisible()

  const layout = await summary.evaluate(element => {
    const rect = element.getBoundingClientRect()
    const style = getComputedStyle(element)
    const dividers = [...element.querySelectorAll('.ai7-divider')]
    return {
      documentOverflow: document.documentElement.scrollWidth - window.innerWidth,
      left: rect.left,
      right: rect.right,
      flexWrap: style.flexWrap,
      childrenContained: [...element.children].filter(child => !child.classList.contains('ai7-divider')).every(child => {
        const box = child.getBoundingClientRect()
        return box.width > 0 && box.left >= rect.left - 1 && box.right <= rect.right + 1
      }),
      dividersHidden: dividers.every(divider => getComputedStyle(divider).display === 'none'),
      viewportWidth: window.innerWidth,
    }
  })

  expect(layout.documentOverflow).toBeLessThanOrEqual(1)
  expect(layout.left).toBeGreaterThanOrEqual(-1)
  expect(layout.right).toBeLessThanOrEqual(layout.viewportWidth + 1)
  expect(layout.childrenContained, 'summary score, alignment, regenerate control and credit notice remain inside the responsive panel').toBe(true)
  await expect(summary.getByRole('button')).toBeVisible()
  expect((await summary.getByRole('button').boundingBox())?.height).toBeGreaterThanOrEqual(44)
  expect(layout.flexWrap).toBe('wrap')

  if (layout.viewportWidth <= 768) {
    expect(layout.dividersHidden).toBe(true)
  } else {
    expect(layout.dividersHidden).toBe(false)
  }

  expect(pageErrors).toEqual([])
})
