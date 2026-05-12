# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: smoke.spec.js >> @deliverables deliverable approve and HTML export work
- Location: tests/smoke.spec.js:764:5

# Error details

```
Error: expect(received).toBeTruthy()

Received: false
```

# Page snapshot

```yaml
- generic [ref=e3]:
  - generic [ref=e5]:
    - generic [ref=e6]:
      - img [ref=e8]
      - generic [ref=e11]: Changepreneurship
      - button [ref=e12]:
        - img [ref=e13]
    - generic [ref=e14]:
      - generic [ref=e15]:
        - paragraph [ref=e16]: Journey
        - generic [ref=e17]:
          - link "Dashboard" [ref=e18] [cursor=pointer]:
            - /url: /dashboard
            - img [ref=e20]
            - generic [ref=e25]: Dashboard
            - img [ref=e26]
          - link "Assessment" [ref=e28] [cursor=pointer]:
            - /url: /assessment
            - img [ref=e30]
            - generic [ref=e33]: Assessment
          - link "Venture Profile" [ref=e34] [cursor=pointer]:
            - /url: /venture-profile
            - img [ref=e36]
            - generic [ref=e40]: Venture Profile
          - link "Strategy Engine" [ref=e41] [cursor=pointer]:
            - /url: /strategy-engine
            - img [ref=e43]
            - generic [ref=e45]: Strategy Engine
      - generic [ref=e46]:
        - paragraph [ref=e47]: Tools
        - generic [ref=e48]:
          - link "Action Center" [ref=e49] [cursor=pointer]:
            - /url: /action-center
            - img [ref=e51]
            - generic [ref=e53]: Action Center
          - link "Evidence Ledger" [ref=e54] [cursor=pointer]:
            - /url: /evidence-ledger
            - img [ref=e56]
            - generic [ref=e58]: Evidence Ledger
          - link "AI Insights" [ref=e59] [cursor=pointer]:
            - /url: /ai-insights
            - img [ref=e61]
            - generic [ref=e71]: AI Insights
          - link "Value Zone" [ref=e72] [cursor=pointer]:
            - /url: /value-zone
            - img [ref=e74]
            - generic [ref=e76]: Value Zone
          - link "Mind Mapping" [ref=e77] [cursor=pointer]:
            - /url: /mind-mapping
            - img [ref=e79]
            - generic [ref=e82]: Mind Mapping
      - generic [ref=e83]:
        - paragraph [ref=e84]: Account
        - generic [ref=e85]:
          - link "Settings" [ref=e86] [cursor=pointer]:
            - /url: /account-settings
            - img [ref=e88]
            - generic [ref=e91]: Settings
          - link "Connected Accounts" [ref=e92] [cursor=pointer]:
            - /url: /connected-accounts
            - img [ref=e94]
            - generic [ref=e96]: Connected Accounts
          - link "Privacy & Consent" [ref=e97] [cursor=pointer]:
            - /url: /consent-settings
            - img [ref=e99]
            - generic [ref=e101]: Privacy & Consent
    - generic [ref=e102]:
      - generic [ref=e103]:
        - generic [ref=e105]: D
        - generic [ref=e106]:
          - paragraph [ref=e107]: demo_full
          - paragraph [ref=e108]: demo_full@changepreneurship.test
      - button "Sign out" [ref=e109]:
        - img [ref=e110]
        - generic [ref=e113]: Sign out
  - main [ref=e114]:
    - generic [ref=e116]:
      - img [ref=e117]
      - generic [ref=e122]: Loading your dashboard...
```

# Test source

```ts
  671 | })
  672 | 
  673 | test('@venture-ctx venture state context — demo_full sees all phases unlocked', async ({ page, request }) => {
  674 |   await login(page)
  675 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  676 |   expect(token).toBeTruthy()
  677 | 
  678 |   // Venture state endpoint should return all phase_gates
  679 |   const resp = await request.get(`${BASE}/api/v1/venture/state`, {
  680 |     headers: { Authorization: `Bearer ${token}` },
  681 |   })
  682 |   expect(resp.ok()).toBeTruthy()
  683 |   const body = await resp.json()
  684 |   const gates = body.venture_state.phase_gates
  685 |   expect(gates).toBeDefined()
  686 |   // demo_full: all 7 phases accessible — none locked for completed user
  687 |   expect(gates.self_discovery.locked).toBe(false)
  688 |   expect(gates.idea_discovery.locked).toBe(false)
  689 |   expect(gates.market_research.locked).toBe(false)
  690 |   expect(gates.business_pillars.locked).toBe(false)
  691 |   expect(gates.product_concept_testing.locked).toBe(false)
  692 |   expect(gates.business_development.locked).toBe(false)
  693 |   expect(gates.business_prototype_testing.locked).toBe(false)
  694 | 
  695 |   // Assessment page renders all phase cards
  696 |   await page.goto('/assessment')
  697 |   await page.waitForLoadState('networkidle')
  698 |   await expect(page.getByText('Self Discovery').first()).toBeVisible({ timeout: 8_000 })
  699 |   await expect(page.getByText('Business Pillars').first()).toBeVisible()
  700 |   // demo_full should NOT see any Locked badge
  701 |   await expect(page.getByText('Locked 🔒').first()).not.toBeVisible()
  702 | })
  703 | 
  704 | test('@actions-e6 recommended actions endpoint and action center renders', async ({ page, request }) => {
  705 |   await login(page)
  706 |   await page.goto('/dashboard')
  707 |   await page.waitForLoadState('networkidle')
  708 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  709 |   expect(token).toBeTruthy()
  710 | 
  711 |   // GET /actions/recommended returns valid shape
  712 |   const recResp = await request.get(`${BASE}/api/v1/actions/recommended`, {
  713 |     headers: { Authorization: `Bearer ${token}` },
  714 |   })
  715 |   expect(recResp.ok()).toBeTruthy()
  716 |   const recBody = await recResp.json()
  717 |   expect(Array.isArray(recBody.recommendations)).toBe(true)
  718 |   expect(typeof recBody.count).toBe('number')
  719 | 
  720 |   // Action center page renders without crashing
  721 |   await page.goto('/action-center')
  722 |   await page.waitForLoadState('networkidle')
  723 |   await expect(page.getByRole('heading', { name: 'Action Center' })).toBeVisible({ timeout: 8_000 })
  724 | })
  725 | 
  726 | test('@p1-cockpit operating cockpit dashboard renders all 6 panels', async ({ page, request }) => {
  727 |   await login(page)
  728 |   await page.goto('/dashboard')
  729 |   await page.waitForLoadState('networkidle')
  730 | 
  731 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  732 |   expect(token).toBeTruthy()
  733 | 
  734 |   // Verify venture state endpoint responds with all required fields
  735 |   const stateResp = await request.get(`${BASE}/api/v1/venture/state`, {
  736 |     headers: { Authorization: `Bearer ${token}` },
  737 |   })
  738 |   expect(stateResp.ok()).toBeTruthy()
  739 |   const stateBody = await stateResp.json()
  740 |   const vs = stateBody.venture_state
  741 |   expect(vs.phase_gates).toBeDefined()
  742 |   expect(vs.blockers).toBeDefined()
  743 |   expect(vs.missing_evidence).toBeDefined()
  744 |   expect(vs.deliverables).toBeDefined()
  745 | 
  746 |   // Dashboard heading visible
  747 |   await expect(page.getByRole('heading', { name: /dashboard/i }).first()).toBeVisible({ timeout: 8_000 })
  748 | 
  749 |   // Phase Progress section should be visible with all 7 phases
  750 |   await expect(page.getByText('Phase Progress').first()).toBeVisible({ timeout: 8_000 })
  751 |   await expect(page.getByText('Self Discovery').first()).toBeVisible()
  752 |   await expect(page.getByText('Business Pillars').first()).toBeVisible()
  753 | 
  754 |   // Deliverable Health row visible (demo_full has deliverables)
  755 |   await expect(page.getByText('Deliverable Health').first()).toBeVisible({ timeout: 6_000 })
  756 | 
  757 |   // Metrics row visible
  758 |   await expect(page.getByText('Progress').first()).toBeVisible({ timeout: 6_000 })
  759 | })
  760 | 
  761 | // ─────────────────────────────────────────────────────────────────────────────
  762 | // LAYER 2 — Sprint P2: Deliverable versioning
  763 | // ─────────────────────────────────────────────────────────────────────────────
  764 | test('@deliverables deliverable approve and HTML export work', async ({ page, request }) => {
  765 |   await login(page)
  766 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  767 |   const headers = { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' }
  768 | 
  769 |   // Approve a deliverable
  770 |   const approveResp = await request.post(`${BASE}/api/v1/deliverables/phase_3/approve`, { headers })
> 771 |   expect(approveResp.ok()).toBeTruthy()
      |                            ^ Error: expect(received).toBeTruthy()
  772 |   const approveBody = await approveResp.json()
  773 |   expect(approveBody.status).toBe('APPROVED')
  774 | 
  775 |   // Export deliverable as HTML
  776 |   const exportResp = await request.get(`${BASE}/api/v1/export/phase_3`, { headers })
  777 |   expect(exportResp.ok()).toBeTruthy()
  778 |   const ct = exportResp.headers()['content-type'] || ''
  779 |   expect(ct).toContain('text/html')
  780 | 
  781 |   // VentureProfilePage renders with Export button visible
  782 |   await page.goto('/venture-profile')
  783 |   await page.waitForLoadState('networkidle')
  784 |   await expect(page.getByText('Venture Profile').first()).toBeVisible({ timeout: 8_000 })
  785 |   // Export button should be present on at least one delivered phase
  786 |   await expect(page.locator('text=Export').first()).toBeVisible({ timeout: 8_000 })
  787 | })
  788 | 
  789 | // ─────────────────────────────────────────────────────────────────────────────
  790 | // LAYER 2 — Sprint P3: No-mock enforcement — mentor search returns gracefully
  791 | // ─────────────────────────────────────────────────────────────────────────────
  792 | test('@p3-guard mentor search returns 200 with integration_available flag', async ({ page, request }) => {
  793 |   await login(page)
  794 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  795 |   const headers = { 'Authorization': `Bearer ${token}` }
  796 | 
  797 |   const resp = await request.get(`${BASE}/api/v1/actions/mentors?q=saas+growth`, { headers })
  798 |   // Must be 200 (not 503) — Sprint P3 fix
  799 |   expect(resp.ok()).toBeTruthy()
  800 |   expect(resp.status()).toBe(200)
  801 | 
  802 |   const body = await resp.json()
  803 |   expect(Array.isArray(body.mentors)).toBe(true)
  804 |   // integration_available must be a boolean (not undefined)
  805 |   expect(typeof body.integration_available).toBe('boolean')
  806 | })
  807 | 
  808 | // ─────────────────────────────────────────────────────────────────────────────
  809 | // LAYER 2 — Sprint P4: Adaptive user-type detection
  810 | // ─────────────────────────────────────────────────────────────────────────────
  811 | test('@p4-adaptive user type detection endpoint works', async ({ page, request }) => {
  812 |   await login(page)
  813 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  814 |   const headers = { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' }
  815 | 
  816 |   // Detect side-hustler type
  817 |   const resp = await request.post(`${BASE}/api/v1/venture/detect-user-type`, {
  818 |     headers,
  819 |     data: { text: 'I already have paying customers and it is a side hustle business' },
  820 |   })
  821 |   expect(resp.ok()).toBeTruthy()
  822 | 
  823 |   const body = await resp.json()
  824 |   expect(body.user_type).toBeDefined()
  825 |   expect(body.adaptive_flags).toBeDefined()
  826 |   expect(typeof body.adaptive_flags.skip_phases).toBe('object')
  827 | })
  828 | 
  829 | // ─────────────────────────────────────────────────────────────────────────────
  830 | // LAYER 2 — Sprint P5: Graduation criteria + mode pages
  831 | // ─────────────────────────────────────────────────────────────────────────────
  832 | test('@p5-graduation graduation check and operating mode pages', async ({ page, request }) => {
  833 |   await login(page)
  834 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  835 |   const headers = { 'Authorization': `Bearer ${token}` }
  836 | 
  837 |   // Graduation status (quick check — no body needed)
  838 |   const statusResp = await request.get(`${BASE}/api/v1/venture/graduation-status`, { headers })
  839 |   expect(statusResp.ok()).toBeTruthy()
  840 |   const statusBody = await statusResp.json()
  841 |   expect(typeof statusBody.passed).toBe('number')
  842 |   expect(typeof statusBody.total).toBe('number')
  843 | 
  844 |   // Full graduation evaluation
  845 |   const gradResp = await request.post(`${BASE}/api/v1/venture/graduate`, { headers: { ...headers, 'Content-Type': 'application/json' } })
  846 |   expect(gradResp.ok()).toBeTruthy()
  847 |   const gradBody = await gradResp.json()
  848 |   expect(Array.isArray(gradBody.criteria)).toBe(true)
  849 |   expect(gradBody.criteria.length).toBe(10)
  850 |   expect(typeof gradBody.graduated).toBe('boolean')
  851 | 
  852 |   // Mode endpoint — continue
  853 |   const modeResp = await request.get(`${BASE}/api/v1/venture/mode/continue`, { headers })
  854 |   expect(modeResp.ok()).toBeTruthy()
  855 |   const modeBody = await modeResp.json()
  856 |   expect(modeBody.title).toBeDefined()
  857 |   expect(Array.isArray(modeBody.focus_areas)).toBe(true)
  858 | 
  859 |   // GraduationPage renders
  860 |   await page.goto('/graduation')
  861 |   await page.waitForLoadState('networkidle')
  862 |   await expect(page.getByText('Graduation').first()).toBeVisible({ timeout: 8_000 })
  863 | 
  864 |   // OperatingModePage renders
  865 |   await page.goto('/mode/continue')
  866 |   await page.waitForLoadState('networkidle')
  867 |   await expect(page.getByText('Continue Building').first()).toBeVisible({ timeout: 8_000 })
  868 | })
  869 | 
  870 | // ─────────────────────────────────────────────────────────────────────────────
  871 | // AREA 1 — VSA: Venture State as the Single Source of Truth
```