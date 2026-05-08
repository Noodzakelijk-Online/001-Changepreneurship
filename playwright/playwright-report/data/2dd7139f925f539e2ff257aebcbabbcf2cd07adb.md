# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: smoke.spec.js >> @smoke [pages] account settings renders without 404
- Location: tests/smoke.spec.js:279:5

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
      - generic [ref=e33]: "HTTP 429: TOO MANY REQUESTS"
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
  15  |   await page.context().clearCookies()
  16  |   await page.goto('/')
  17  |   await page.evaluate(() => {
  18  |     localStorage.clear()
  19  |     sessionStorage.clear()
  20  |   })
  21  |   await page.goto('/login')
  22  |   // Wait for the form to be visible
  23  |   await page.locator('input[name="username"], input[id="login-username"]').waitFor({ state: 'visible', timeout: 10_000 })
  24  |   await page.locator('input[name="username"], input[id="login-username"]').fill(creds.username)
  25  |   await page.locator('input[name="password"], input[id="login-password"]').fill(creds.password)
  26  |   await page.getByRole('button', { name: /sign in|log in|login/i }).click()
  27  |   // App may go to /onboarding (first-time) or /dashboard (returning)
> 28  |   await page.waitForURL(/\/(dashboard|onboarding)/, { timeout: 20_000 })
      |              ^ TimeoutError: page.waitForURL: Timeout 20000ms exceeded.
  29  |   if (page.url().includes('/onboarding')) {
  30  |     await page.goto('/dashboard')
  31  |     await page.waitForURL(/dashboard/, { timeout: 10_000 })
  32  |   }
  33  | }
  34  | 
  35  | // ─────────────────────────────────────────────────────────────────────────────
  36  | // JOURNEY 1 — Landing page: dark design, no light theme
  37  | // ─────────────────────────────────────────────────────────────────────────────
  38  | test('@smoke [landing] dark design — not white background', async ({ page }) => {
  39  |   await page.goto('/')
  40  |   // If redirected to dashboard that's fine (already authenticated) — skip design check
  41  |   if (page.url().includes('/dashboard')) {
  42  |     test.info().annotations.push({ type: 'note', description: 'Redirected to dashboard (already authenticated)' })
  43  |     return
  44  |   }
  45  |   // Check the root element has a dark background
  46  |   const bg = await page.evaluate(() => {
  47  |     const el = document.documentElement
  48  |     const style = window.getComputedStyle(el)
  49  |     return style.backgroundColor
  50  |   })
  51  |   // Dark backgrounds: rgb(10, 10, 15) or near-black
  52  |   // Must NOT be pure white rgb(255, 255, 255)
  53  |   expect(bg).not.toBe('rgb(255, 255, 255)')
  54  | 
  55  |   // Page should have "Start your journey" or similar CTA button
  56  |   await expect(page.getByRole('button', { name: /Start your journey|Get started|Start Building|Start Your Assessment/i }).first()).toBeVisible({ timeout: 5_000 })
  57  | 
  58  |   // Should NOT have shadcn Card components with light styling
  59  |   const lightCards = page.locator('.bg-card, .bg-background')
  60  |   // Just verify there's no visible white container dominating the layout
  61  |   const bodyBg = await page.$eval('body', el => window.getComputedStyle(el).backgroundColor)
  62  |   expect(bodyBg).not.toBe('rgb(255, 255, 255)')
  63  | })
  64  | 
  65  | // ─────────────────────────────────────────────────────────────────────────────
  66  | // JOURNEY 2 — Unauthenticated redirect
  67  | // ─────────────────────────────────────────────────────────────────────────────
  68  | test('@smoke [auth] protected routes redirect to login', async ({ page }) => {
  69  |   // Clear any stored session
  70  |   await page.context().clearCookies()
  71  |   await page.goto('/')
  72  |   await page.evaluate(() => {
  73  |     localStorage.clear()
  74  |     sessionStorage.clear()
  75  |   })
  76  | 
  77  |   await page.goto('/dashboard')
  78  |   // Should redirect to /login or / (not 404, not blank)
  79  |   await page.waitForURL(/\/(login|$|\?)/, { timeout: 10_000 })
  80  |   const url = page.url()
  81  |   expect(url.includes('/login') || url.match(/\/$/) != null).toBeTruthy()
  82  | })
  83  | 
  84  | // ─────────────────────────────────────────────────────────────────────────────
  85  | // JOURNEY 3 — Full login flow with credential form
  86  | // ─────────────────────────────────────────────────────────────────────────────
  87  | test('@smoke [auth] fill login form → reach dashboard', async ({ page }) => {
  88  |   await page.goto('/login')
  89  | 
  90  |   // Form fields must be visible and labeled
  91  |   const usernameInput = page.locator('input[name="username"], input[id="login-username"]')
  92  |   const passwordInput = page.locator('input[name="password"], input[id="login-password"]')
  93  |   await expect(usernameInput).toBeVisible({ timeout: 8_000 })
  94  |   await expect(passwordInput).toBeVisible({ timeout: 5_000 })
  95  | 
  96  |   // Fill and submit
  97  |   await usernameInput.fill(CREDS.username)
  98  |   await passwordInput.fill(CREDS.password)
  99  |   await page.getByRole('button', { name: /sign in|log in|login/i }).click()
  100 | 
  101 |   // Should land on dashboard (or onboarding for new user)
  102 |   await page.waitForURL(/\/(dashboard|onboarding)/, { timeout: 20_000 })
  103 |   if (page.url().includes('/onboarding')) {
  104 |     await page.goto('/dashboard')
  105 |     await page.waitForURL(/dashboard/, { timeout: 10_000 })
  106 |   }
  107 | 
  108 |   // Dashboard content should be visible
  109 |   await expect(page.locator('text=Dashboard').first()).toBeVisible({ timeout: 8_000 })
  110 | })
  111 | 
  112 | // ─────────────────────────────────────────────────────────────────────────────
  113 | // JOURNEY 4 — Sidebar is rendered and contains all navigation groups
  114 | // ─────────────────────────────────────────────────────────────────────────────
  115 | test('@smoke [sidebar] renders with correct nav groups and links', async ({ page }) => {
  116 |   await login(page)
  117 | 
  118 |   // Nav groups
  119 |   await expect(page.locator('text=Journey').first()).toBeVisible({ timeout: 8_000 })
  120 |   await expect(page.locator('text=Tools').first()).toBeVisible()
  121 |   await expect(page.locator('text=Account').first()).toBeVisible()
  122 | 
  123 |   // Key links present
  124 |   await expect(page.getByRole('link', { name: /Dashboard/i }).first()).toBeVisible()
  125 |   await expect(page.getByRole('link', { name: /Assessment/i }).first()).toBeVisible()
  126 |   await expect(page.getByRole('link', { name: /Venture Profile/i }).first()).toBeVisible()
  127 |   await expect(page.getByRole('link', { name: /Strategy Engine/i }).first()).toBeVisible()
  128 |   await expect(page.getByRole('link', { name: /Action Center/i }).first()).toBeVisible()
```