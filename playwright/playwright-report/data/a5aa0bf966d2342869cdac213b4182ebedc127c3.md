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
    - generic [ref=e115]:
      - generic [ref=e118]:
        - generic [ref=e119]:
          - img [ref=e121]
          - generic [ref=e123]:
            - heading "My Entrepreneurial Dashboard" [level=1] [ref=e124]
            - paragraph [ref=e125]: Complete overview of your journey
        - generic [ref=e126]:
          - button "Refresh" [ref=e127]:
            - img
            - text: Refresh
          - button "Export" [ref=e128]:
            - img
            - text: Export
      - generic [ref=e129]:
        - generic [ref=e130]:
          - generic [ref=e131]:
            - img [ref=e132]
            - generic [ref=e134]: Your Next Move
            - generic [ref=e135]: SCALE
          - paragraph [ref=e136]: All phases validated. Review your AI Insights Report.
          - paragraph [ref=e137]: "Type: REVIEW INSIGHTS"
          - link "Start" [ref=e138] [cursor=pointer]:
            - /url: /ai-insights
            - text: Start
            - img [ref=e139]
        - generic [ref=e141]:
          - generic [ref=e142]:
            - img [ref=e144]
            - generic [ref=e150]:
              - generic [ref=e151]:
                - heading "Journey Complete" [level=2] [ref=e152]
                - generic [ref=e153]: 7 / 7 Phases
                - generic [ref=e154]:
                  - text: "Scale Score:"
                  - generic [ref=e155]: 78/100
              - paragraph [ref=e156]: You have completed the full Changepreneurship framework. The platform now enters your operational support phase.
          - generic [ref=e157]:
            - generic [ref=e158]:
              - img [ref=e160]
              - generic [ref=e165]:
                - paragraph [ref=e166]: Recommended Mode
                - paragraph [ref=e167]: Operations Mode
              - generic [ref=e168]: SCALE CAREFULLY
            - paragraph [ref=e169]: Your venture has sufficient traction to operate at scale. Focus on building repeatable processes, hiring key roles, and systematizing delivery before accelerating growth.
          - generic [ref=e170]:
            - paragraph [ref=e171]: Next Actions
            - generic [ref=e172]:
              - link "Systematize delivery pipeline" [ref=e173] [cursor=pointer]:
                - /url: /venture-profile
                - generic [ref=e174]: Systematize delivery pipeline
                - img [ref=e175]
              - link "Document operating procedures" [ref=e177] [cursor=pointer]:
                - /url: /action-center
                - generic [ref=e178]: Document operating procedures
                - img [ref=e179]
              - link "Set 90-day operational metrics" [ref=e181] [cursor=pointer]:
                - /url: /ai-insights
                - generic [ref=e182]: Set 90-day operational metrics
                - img [ref=e183]
          - generic [ref=e185]:
            - paragraph [ref=e186]: "Platform sections:"
            - link "Venture Profile" [ref=e187] [cursor=pointer]:
              - /url: /venture-profile
              - img [ref=e188]
              - text: Venture Profile
            - link "Action Center" [ref=e192] [cursor=pointer]:
              - /url: /action-center
              - img [ref=e193]
              - text: Action Center
            - link "AI Insights" [ref=e196] [cursor=pointer]:
              - /url: /ai-insights
              - img [ref=e197]
              - text: AI Insights
            - link "Graduation" [ref=e207] [cursor=pointer]:
              - /url: /graduation
              - img [ref=e208]
              - text: Graduation
          - generic [ref=e214]:
            - paragraph [ref=e215]: "Operating modes:"
            - link "continue" [ref=e216] [cursor=pointer]:
              - /url: /mode/continue
            - link "pivot" [ref=e217] [cursor=pointer]:
              - /url: /mode/pivot
            - link "pause" [ref=e218] [cursor=pointer]:
              - /url: /mode/pause
            - link "stop" [ref=e219] [cursor=pointer]:
              - /url: /mode/stop
            - link "scale" [ref=e220] [cursor=pointer]:
              - /url: /mode/scale
          - generic [ref=e221]:
            - button "Accountability Check-in" [ref=e222]:
              - img [ref=e223]
              - text: Accountability Check-in
            - button "Start New Venture" [ref=e226]:
              - img [ref=e227]
              - text: Start New Venture
        - generic [ref=e229]:
          - generic [ref=e230]:
            - img [ref=e231]
            - generic [ref=e235]: Deliverable Health
            - link "View all" [ref=e236] [cursor=pointer]:
              - /url: /venture-profile
              - text: View all
              - img [ref=e237]
          - generic [ref=e239]:
            - 'generic "Readiness Profile: APPROVED" [ref=e240]':
              - img [ref=e241]
              - generic [ref=e244]: Ph1
              - generic [ref=e245]: APPROVED
            - 'generic "Venture Record: APPROVED" [ref=e246]':
              - img [ref=e247]
              - generic [ref=e250]: Ph2
              - generic [ref=e251]: APPROVED
            - 'generic "Market Report: APPROVED" [ref=e252]':
              - img [ref=e253]
              - generic [ref=e256]: Ph3
              - generic [ref=e257]: APPROVED
            - 'generic "Pillars Blueprint: MISSING" [ref=e258]':
              - img [ref=e259]
              - generic [ref=e262]: Ph4
              - generic [ref=e263]: MISSING
            - 'generic "Concept Test: MISSING" [ref=e264]':
              - img [ref=e265]
              - generic [ref=e268]: Ph5
              - generic [ref=e269]: MISSING
            - 'generic "Venture Env.: MISSING" [ref=e270]':
              - img [ref=e271]
              - generic [ref=e274]: Ph6
              - generic [ref=e275]: MISSING
            - 'generic "Prototype Report: MISSING" [ref=e276]':
              - img [ref=e277]
              - generic [ref=e280]: Ph7
              - generic [ref=e281]: MISSING
        - generic [ref=e282]:
          - generic [ref=e284]:
            - generic [ref=e285]:
              - generic [ref=e286]:
                - paragraph [ref=e287]: Progress
                - paragraph [ref=e288]: 100%
              - img [ref=e289]
            - progressbar [ref=e292]
          - generic [ref=e295]:
            - generic [ref=e296]:
              - generic [ref=e297]:
                - paragraph [ref=e298]: Phases
                - paragraph [ref=e299]: 7/7
              - img [ref=e300]
            - paragraph [ref=e303]: phases completed
          - generic [ref=e305]:
            - generic [ref=e306]:
              - generic [ref=e307]:
                - paragraph [ref=e308]: Time
                - paragraph [ref=e309]: 100m
              - img [ref=e310]
            - paragraph [ref=e313]: minutes invested
          - generic [ref=e315]:
            - generic [ref=e316]:
              - generic [ref=e317]:
                - paragraph [ref=e318]: AI Score
                - paragraph [ref=e319]: 95%
              - img [ref=e320]
            - paragraph [ref=e330]: success probability
          - generic [ref=e332]:
            - generic [ref=e333]:
              - generic [ref=e334]:
                - img [ref=e335]
                - paragraph [ref=e337]: Financial Runway
              - button [ref=e338]:
                - img [ref=e339]
            - generic [ref=e341]:
              - paragraph [ref=e342]: —
              - paragraph [ref=e343]: Update to track
        - generic [ref=e344]:
          - generic [ref=e346]:
            - img [ref=e347]
            - text: Next Steps for You
          - generic [ref=e353]:
            - generic [ref=e354]:
              - generic [ref=e355]: ⚡
              - generic [ref=e356]: All phases validated. Review your AI Insights Report.
            - link "Go" [ref=e357] [cursor=pointer]:
              - /url: /ai-insights
              - button "Go" [ref=e358]:
                - text: Go
                - img
        - generic [ref=e359]:
          - generic [ref=e360]:
            - generic [ref=e361]:
              - generic [ref=e362]: ⚡
              - text: Platform Intelligence
            - generic [ref=e363]: Routing-aware recommendations based on your actual situation, not just the next step in line
          - generic [ref=e367]:
            - img [ref=e369]
            - generic [ref=e372]:
              - generic [ref=e373]:
                - generic [ref=e374]: Platform Recommendation
                - generic [ref=e375]: INFO
              - paragraph [ref=e376]: All phases validated. Review your AI Insights Report.
              - paragraph [ref=e377]: REVIEW_INSIGHTS
        - generic [ref=e378]:
          - generic [ref=e379]:
            - generic [ref=e380]:
              - generic [ref=e381]:
                - img [ref=e382]
                - text: Phase Progress
              - generic [ref=e384]: Track your journey through all 7 assessment phases
            - generic [ref=e385]:
              - generic [ref=e386]:
                - generic [ref=e387]:
                  - generic [ref=e388]:
                    - generic [ref=e389]: 🧭
                    - generic [ref=e390]: Self Discovery
                    - img [ref=e391]
                  - generic [ref=e394]: 100%
                - progressbar [ref=e395]
              - generic [ref=e397]:
                - generic [ref=e398]:
                  - generic [ref=e399]:
                    - generic [ref=e400]: 💡
                    - generic [ref=e401]: Idea Discovery
                    - img [ref=e402]
                  - generic [ref=e405]: 100%
                - progressbar [ref=e406]
              - generic [ref=e408]:
                - generic [ref=e409]:
                  - generic [ref=e410]:
                    - generic [ref=e411]: 🔍
                    - generic [ref=e412]: Market Research
                    - img [ref=e413]
                  - generic [ref=e416]: 100%
                - progressbar [ref=e417]
              - generic [ref=e419]:
                - generic [ref=e420]:
                  - generic [ref=e421]:
                    - generic [ref=e422]: 🏛️
                    - generic [ref=e423]: Business Pillars
                    - img [ref=e424]
                  - generic [ref=e427]: 100%
                - progressbar [ref=e428]
              - generic [ref=e430]:
                - generic [ref=e431]:
                  - generic [ref=e432]:
                    - generic [ref=e433]: 🧪
                    - generic [ref=e434]: Product Testing
                    - img [ref=e435]
                  - generic [ref=e438]: 100%
                - progressbar [ref=e439]
              - generic [ref=e441]:
                - generic [ref=e442]:
                  - generic [ref=e443]:
                    - generic [ref=e444]: 📈
                    - generic [ref=e445]: Business Development
                    - img [ref=e446]
                  - generic [ref=e449]: 100%
                - progressbar [ref=e450]
              - generic [ref=e452]:
                - generic [ref=e453]:
                  - generic [ref=e454]:
                    - generic [ref=e455]: 🚀
                    - generic [ref=e456]: Prototype Testing
                    - img [ref=e457]
                  - generic [ref=e460]: 100%
                - progressbar [ref=e461]
          - generic [ref=e463]:
            - generic [ref=e464]:
              - generic [ref=e465]:
                - img [ref=e466]
                - text: AI Insights
              - generic [ref=e476]: AI-powered analysis of your business readiness
            - generic [ref=e477]:
              - generic [ref=e478]:
                - img [ref=e480]
                - generic [ref=e482]:
                  - heading "Business Insight" [level=4] [ref=e483]
                  - paragraph [ref=e484]: "Based on the assessment, here are 5 key insights:"
              - generic [ref=e485]:
                - img [ref=e487]
                - generic [ref=e489]:
                  - heading "Recommended Action" [level=4] [ref=e490]
                  - paragraph [ref=e491]: To build on this strength, it's recommended that the founder prioritizes networking and establishing relationships with potential partners, investors, and industry experts. This will help secure access to valuable resources, guidance, and funding opportunities, ultimately accelerating the startup's growth and scalability.
              - generic [ref=e492]:
                - img [ref=e494]
                - generic [ref=e496]:
                  - heading "Recommended Action" [level=4] [ref=e497]
                  - paragraph [ref=e498]: To further enhance business readiness, it's recommended that the founder conducts regular reviews and updates of their business plan, incorporating feedback from mentors, peers, and potential customers. This will help identify potential blind spots and stay adaptable in a rapidly changing market.
              - link "View Full AI Analysis" [ref=e499] [cursor=pointer]:
                - /url: /ai-insights
                - button "View Full AI Analysis" [ref=e500]:
                  - text: View Full AI Analysis
                  - img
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