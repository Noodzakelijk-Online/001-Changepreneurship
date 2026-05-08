# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: smoke.spec.js >> @smoke [sidebar] click Action Center → navigate to /action-center
- Location: tests/smoke.spec.js:153:5

# Error details

```
TimeoutError: page.waitForURL: Timeout 20000ms exceeded.
=========================== logs ===========================
waiting for navigation until "load"
============================================================
```

# Page snapshot

```yaml
- generic [ref=e4]:
  - generic [ref=e5]:
    - img [ref=e7]
    - generic [ref=e17]: Changepreneurship
  - generic [ref=e18]:
    - heading "Welcome back" [level=1] [ref=e19]
    - paragraph [ref=e20]: Sign in to continue your entrepreneur journey
    - generic [ref=e21]:
      - generic [ref=e22]:
        - generic [ref=e23]: Username or Email
        - textbox "Username or Email" [ref=e24]:
          - /placeholder: Enter your username
          - text: demo_full
      - generic [ref=e25]:
        - generic [ref=e26]: Password
        - generic [ref=e27]:
          - textbox "Password" [ref=e28]:
            - /placeholder: Enter your password
            - text: DemoFull2024!
          - button [ref=e29] [cursor=pointer]:
            - img [ref=e30]
      - generic [ref=e33]: Forbidden
      - button "Sign In" [ref=e34] [cursor=pointer]
    - generic [ref=e35]:
      - text: Don't have an account?
      - link "Get started on the landing page" [ref=e36] [cursor=pointer]:
        - /url: /
```

# Test source

```ts
  1   | // @ts-check
  2   | /**
  3   |  * E2E smoke tests — real user journeys through the app.
  4   |  * Uses demo_full user who has all phases completed.
  5   |  * Tests actually interact with the UI (click, fill, navigate) not just load pages.
  6   |  */
  7   | import { test, expect } from '@playwright/test'
  8   | 
  9   | const CREDS       = { username: 'demo_full', password: 'DemoFull2024!' }
  10  | const TEST_CREDS  = { username: 'test_user', password: 'Changepreneurship2024!' }
  11  | const BASE        = 'http://frontend'
  12  | 
  13  | // ─── Auth helper ─────────────────────────────────────────────────────────────
  14  | async function login(page, creds = CREDS) {
  15  |   await page.goto('/login')
  16  |   // Wait for the form to be visible
  17  |   await page.locator('input[name="username"], input[id="login-username"]').waitFor({ state: 'visible', timeout: 10_000 })
  18  |   await page.locator('input[name="username"], input[id="login-username"]').fill(creds.username)
  19  |   await page.locator('input[name="password"], input[id="login-password"]').fill(creds.password)
  20  |   await page.getByRole('button', { name: /sign in|log in|login/i }).click()
  21  |   // App may go to /onboarding (first-time) or /dashboard (returning)
> 22  |   await page.waitForURL(/\/(dashboard|onboarding)/, { timeout: 20_000 })
      |              ^ TimeoutError: page.waitForURL: Timeout 20000ms exceeded.
  23  |   if (page.url().includes('/onboarding')) {
  24  |     await page.goto('/dashboard')
  25  |     await page.waitForURL(/dashboard/, { timeout: 10_000 })
  26  |   }
  27  | }
  28  | 
  29  | // ─────────────────────────────────────────────────────────────────────────────
  30  | // JOURNEY 1 — Landing page: dark design, no light theme
  31  | // ─────────────────────────────────────────────────────────────────────────────
  32  | test('@smoke [landing] dark design — not white background', async ({ page }) => {
  33  |   await page.goto('/')
  34  |   // If redirected to dashboard that's fine (already authenticated) — skip design check
  35  |   if (page.url().includes('/dashboard')) {
  36  |     test.info().annotations.push({ type: 'note', description: 'Redirected to dashboard (already authenticated)' })
  37  |     return
  38  |   }
  39  |   // Check the root element has a dark background
  40  |   const bg = await page.evaluate(() => {
  41  |     const el = document.documentElement
  42  |     const style = window.getComputedStyle(el)
  43  |     return style.backgroundColor
  44  |   })
  45  |   // Dark backgrounds: rgb(10, 10, 15) or near-black
  46  |   // Must NOT be pure white rgb(255, 255, 255)
  47  |   expect(bg).not.toBe('rgb(255, 255, 255)')
  48  | 
  49  |   // Page should have "Start your journey" or similar CTA button
  50  |   await expect(page.getByRole('button', { name: /Start your journey|Get started/i }).first()).toBeVisible({ timeout: 5_000 })
  51  | 
  52  |   // Should NOT have shadcn Card components with light styling
  53  |   const lightCards = page.locator('.bg-card, .bg-background')
  54  |   // Just verify there's no visible white container dominating the layout
  55  |   const bodyBg = await page.$eval('body', el => window.getComputedStyle(el).backgroundColor)
  56  |   expect(bodyBg).not.toBe('rgb(255, 255, 255)')
  57  | })
  58  | 
  59  | // ─────────────────────────────────────────────────────────────────────────────
  60  | // JOURNEY 2 — Unauthenticated redirect
  61  | // ─────────────────────────────────────────────────────────────────────────────
  62  | test('@smoke [auth] protected routes redirect to login', async ({ page }) => {
  63  |   // Clear any stored session
  64  |   await page.context().clearCookies()
  65  |   await page.evaluate(() => localStorage.clear())
  66  | 
  67  |   await page.goto('/dashboard')
  68  |   // Should redirect to /login or / (not 404, not blank)
  69  |   await page.waitForURL(/\/(login|$|\?)/, { timeout: 10_000 })
  70  |   const url = page.url()
  71  |   expect(url.includes('/login') || url.match(/\/$/) != null).toBeTruthy()
  72  | })
  73  | 
  74  | // ─────────────────────────────────────────────────────────────────────────────
  75  | // JOURNEY 3 — Full login flow with credential form
  76  | // ─────────────────────────────────────────────────────────────────────────────
  77  | test('@smoke [auth] fill login form → reach dashboard', async ({ page }) => {
  78  |   await page.goto('/login')
  79  | 
  80  |   // Form fields must be visible and labeled
  81  |   const usernameInput = page.locator('input[name="username"], input[id="login-username"]')
  82  |   const passwordInput = page.locator('input[name="password"], input[id="login-password"]')
  83  |   await expect(usernameInput).toBeVisible({ timeout: 8_000 })
  84  |   await expect(passwordInput).toBeVisible({ timeout: 5_000 })
  85  | 
  86  |   // Fill and submit
  87  |   await usernameInput.fill(CREDS.username)
  88  |   await passwordInput.fill(CREDS.password)
  89  |   await page.getByRole('button', { name: /sign in|log in|login/i }).click()
  90  | 
  91  |   // Should land on dashboard (or onboarding for new user)
  92  |   await page.waitForURL(/\/(dashboard|onboarding)/, { timeout: 20_000 })
  93  |   if (page.url().includes('/onboarding')) {
  94  |     await page.goto('/dashboard')
  95  |     await page.waitForURL(/dashboard/, { timeout: 10_000 })
  96  |   }
  97  | 
  98  |   // Dashboard content should be visible
  99  |   await expect(page.locator('text=Dashboard').first()).toBeVisible({ timeout: 8_000 })
  100 | })
  101 | 
  102 | // ─────────────────────────────────────────────────────────────────────────────
  103 | // JOURNEY 4 — Sidebar is rendered and contains all navigation groups
  104 | // ─────────────────────────────────────────────────────────────────────────────
  105 | test('@smoke [sidebar] renders with correct nav groups and links', async ({ page }) => {
  106 |   await login(page)
  107 | 
  108 |   // Nav groups
  109 |   await expect(page.locator('text=Journey').first()).toBeVisible({ timeout: 8_000 })
  110 |   await expect(page.locator('text=Tools').first()).toBeVisible()
  111 |   await expect(page.locator('text=Account').first()).toBeVisible()
  112 | 
  113 |   // Key links present
  114 |   await expect(page.getByRole('link', { name: /Dashboard/i }).first()).toBeVisible()
  115 |   await expect(page.getByRole('link', { name: /Assessment/i }).first()).toBeVisible()
  116 |   await expect(page.getByRole('link', { name: /Venture Profile/i }).first()).toBeVisible()
  117 |   await expect(page.getByRole('link', { name: /Strategy Engine/i }).first()).toBeVisible()
  118 |   await expect(page.getByRole('link', { name: /Action Center/i }).first()).toBeVisible()
  119 |   await expect(page.getByRole('link', { name: /AI Insights/i }).first()).toBeVisible()
  120 | 
  121 |   // Sign out button present in footer
  122 |   await expect(page.getByRole('button', { name: /sign out/i }).first()).toBeVisible()
```