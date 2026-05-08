# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: smoke.spec.js >> @vsa-gates [area1] phase gates shape: has status, locked, progress_percentage
- Location: tests/smoke.spec.js:901:5

# Error details

```
Error: expect(received).toBe(expected) // Object.is equality

Expected: true
Received: false
```

# Page snapshot

```yaml
- generic [ref=e3]:
  - navigation [ref=e4]:
    - generic [ref=e6]:
      - generic [ref=e7]:
        - img [ref=e10]
        - generic [ref=e13]: Changepreneurship
      - generic [ref=e15]:
        - button "Log In" [ref=e16]
        - button "Start Building" [ref=e17]
  - generic [ref=e26]:
    - heading "Know Yourself. Validate Your Idea." [level=1] [ref=e27]:
      - generic [ref=e28]: Know Yourself.
      - generic [ref=e29]: Validate Your Idea.
    - paragraph [ref=e30]:
      - text: A structured 7-stage assessment that evaluates your entrepreneurial mindset,
      - text: validates your business idea, and delivers AI-powered insights to guide your next move.
    - button "Start Building" [ref=e32]:
      - text: Start Building
      - img
    - generic [ref=e33]:
      - generic [ref=e34]:
        - img [ref=e35]
        - generic [ref=e38]: 500+ assessment questions
      - generic [ref=e39]:
        - img [ref=e40]
        - generic [ref=e43]: AI insights report
      - generic [ref=e44]:
        - img [ref=e45]
        - generic [ref=e48]: Free to start
  - generic [ref=e50]:
    - generic [ref=e51]:
      - generic [ref=e52]: How It Works
      - heading "Three steps to clarity" [level=2] [ref=e53]
      - paragraph [ref=e54]: From your first answer to a personalized AI strategy ΓÇö in under an hour.
    - generic [ref=e57]:
      - generic [ref=e58]:
        - generic [ref=e59]:
          - img [ref=e62]
          - generic [ref=e66]: "1"
        - generic [ref=e67]:
          - heading "Assess Yourself" [level=3] [ref=e68]
          - paragraph [ref=e69]: Answer structured questions about your mindset, values, risk tolerance, and entrepreneurial motivation. Understand who you are as a founder before choosing an idea.
          - generic [ref=e70]:
            - generic [ref=e71]: Self-Discovery
            - generic [ref=e72]: Values & Strengths
      - generic [ref=e73]:
        - generic [ref=e74]:
          - img [ref=e77]
          - generic [ref=e80]: "2"
        - generic [ref=e81]:
          - heading "Validate Your Idea" [level=3] [ref=e82]
          - paragraph [ref=e83]: Work through 6 additional stages ΓÇö from market research and customer validation to business modeling and prototype testing. Each phase builds on the last.
          - generic [ref=e84]:
            - generic [ref=e85]: Market Research
            - generic [ref=e86]: Customer Validation
      - generic [ref=e87]:
        - generic [ref=e88]:
          - img [ref=e91]
          - generic [ref=e102]: "3"
        - generic [ref=e103]:
          - heading "Get Your AI Report" [level=3] [ref=e104]
          - paragraph [ref=e105]: Receive a personalized AI-generated insights report ΓÇö your founder profile, idea viability score, identified risks, and concrete next steps tailored to your data.
          - generic [ref=e106]:
            - generic [ref=e107]: AI Insights
            - generic [ref=e108]: Action Plan
  - generic [ref=e110]:
    - generic [ref=e111]:
      - generic [ref=e112]: Inside the App
      - heading "See it in action" [level=2] [ref=e113]
      - paragraph [ref=e114]: A focused, distraction-free experience that guides you through every question.
    - generic [ref=e115]:
      - generic [ref=e116]:
        - generic [ref=e123]: changepreneurship.duckdns.org/assessment
        - generic [ref=e124]:
          - generic [ref=e125]:
            - generic [ref=e128]: Self Discovery
            - generic [ref=e132]: Idea Discovery
            - generic [ref=e136]: Market Research
            - generic [ref=e140]: Business Pillars
            - generic [ref=e144]: ...
          - generic [ref=e145]:
            - generic [ref=e146]: Stage 1 ΓÇö Self Discovery
            - generic [ref=e147]: Question 3 of 7
          - heading "What primarily motivates you to start a business?" [level=3] [ref=e148]
          - paragraph [ref=e149]: Select the option that best reflects your core motivation as a founder.
          - generic [ref=e150]:
            - generic [ref=e153]: Financial freedom and wealth creation
            - generic [ref=e157]: Solving a problem I personally experienced
            - generic [ref=e160]: Building something that outlasts me
            - generic [ref=e163]: Escaping traditional employment
          - generic [ref=e164]:
            - generic [ref=e165]:
              - img [ref=e166]
              - text: Progress saved automatically
            - generic [ref=e169]: Next Question ΓåÆ
      - paragraph [ref=e170]: Your answers are saved after every question ΓÇö come back anytime.
  - generic [ref=e172]:
    - generic [ref=e173]:
      - generic [ref=e174]:
        - img [ref=e175]
        - generic [ref=e177]: AI Report
      - heading "What you actually get" [level=2] [ref=e178]
      - paragraph [ref=e179]: After completing all 7 stages, the platform generates a personalized report ΓÇö here's a sample.
    - generic [ref=e180]:
      - generic [ref=e183]:
        - generic [ref=e184]:
          - img [ref=e186]
          - generic [ref=e196]: Founder Archetype
        - generic [ref=e197]:
          - generic [ref=e198]: The Problem Solver
          - paragraph [ref=e199]: You build because something frustrated you deeply. Execution-focused with high empathy for end users.
        - generic [ref=e200]:
          - generic [ref=e201]: Empathy-Driven
          - generic [ref=e202]: Systems Thinker
          - generic [ref=e203]: User-Focused
          - generic [ref=e204]: Resilient
        - generic [ref=e206]:
          - img [ref=e207]
          - paragraph [ref=e209]: Best suited for B2C SaaS, EdTech, or HealthTech ΓÇö sectors where direct user pain translates to clear product decisions.
      - generic [ref=e212]:
        - generic [ref=e213]:
          - img [ref=e215]
          - generic [ref=e217]: Idea Viability Score
        - generic [ref=e218]:
          - generic [ref=e219]: "73"
          - generic [ref=e220]: /100
          - generic [ref=e221]: Strong
        - generic [ref=e222]:
          - generic [ref=e224]:
            - generic [ref=e225]: FounderΓÇôMarket Fit
            - generic [ref=e226]: 86%
          - generic [ref=e230]:
            - generic [ref=e231]: Market Demand
            - generic [ref=e232]: 81%
          - generic [ref=e236]:
            - generic [ref=e237]: Competitive Position
            - generic [ref=e238]: 70%
          - generic [ref=e242]:
            - generic [ref=e243]: Market Timing
            - generic [ref=e244]: 64%
      - generic [ref=e249]:
        - generic [ref=e250]:
          - img [ref=e252]
          - generic [ref=e256]: Priority Actions
        - generic [ref=e257]:
          - generic [ref=e258]:
            - generic [ref=e259]: "01"
            - generic [ref=e260]:
              - generic [ref=e261]: Run 10 discovery interviews
              - generic [ref=e262]: Your market timing score needs real customer signal. Conduct 10 structured interviews within 3 weeks.
          - generic [ref=e263]:
            - generic [ref=e264]: "02"
            - generic [ref=e265]:
              - generic [ref=e266]: Define your pricing model
              - generic [ref=e267]: Revenue model ambiguity is your top risk. Choose between subscription or transactional before building.
          - generic [ref=e268]:
            - generic [ref=e269]: "03"
            - generic [ref=e270]:
              - generic [ref=e271]: Build a no-code prototype
              - generic [ref=e272]: Your founderΓÇômarket fit is strong. Validate with a Figma or Webflow prototype in 2 weeks.
    - paragraph [ref=e273]: Sample output ΓÇö generated from real assessment responses. Your report reflects your actual data.
  - generic [ref=e275]:
    - generic [ref=e276]:
      - generic [ref=e277]: Our Framework
      - heading "7-Stage Architecture" [level=2] [ref=e278]
      - paragraph [ref=e279]: Navigate every phase of your entrepreneurial journey with precision
    - generic [ref=e280]:
      - button "Open Self-Discovery Assessment assessment" [ref=e281] [cursor=pointer]:
        - generic [ref=e284]:
          - generic [ref=e285]:
            - img [ref=e287]
            - generic [ref=e291]: Stage 1
          - generic [ref=e292]:
            - generic [ref=e293]: Self-Discovery Assessment
            - img [ref=e294]
          - generic [ref=e296]: Understand your strengths, values, and entrepreneurial motivation before committing to a venture
        - generic [ref=e298]:
          - generic [ref=e299]: 60-90 minutes
          - generic [ref=e300]: Authenticate
      - button "Open Idea Discovery assessment" [ref=e301] [cursor=pointer]:
        - generic [ref=e304]:
          - generic [ref=e305]:
            - img [ref=e307]
            - generic [ref=e310]: Stage 2
          - generic [ref=e311]:
            - generic [ref=e312]: Idea Discovery
            - img [ref=e313]
          - generic [ref=e315]: Evaluate your business idea against real-world criteria and identify your target customer
        - generic [ref=e317]:
          - generic [ref=e318]: 90-120 minutes
          - generic [ref=e319]: Authenticate
      - button "Open Market Research assessment" [ref=e320] [cursor=pointer]:
        - generic [ref=e323]:
          - generic [ref=e324]:
            - img [ref=e326]
            - generic [ref=e330]: Stage 3
          - generic [ref=e331]:
            - generic [ref=e332]: Market Research
            - img [ref=e333]
          - generic [ref=e335]: Validate demand through customer research and competitive landscape analysis
        - generic [ref=e337]:
          - generic [ref=e338]: 2-3 weeks
          - generic [ref=e339]: Authenticate
      - button "Open Business Pillars Planning assessment" [ref=e340] [cursor=pointer]:
        - generic [ref=e343]:
          - generic [ref=e344]:
            - img [ref=e346]
            - generic [ref=e350]: Stage 4
          - generic [ref=e351]:
            - generic [ref=e352]: Business Pillars Planning
            - img [ref=e353]
          - generic [ref=e355]: Define your revenue model, pricing strategy, and key operational elements
        - generic [ref=e357]:
          - generic [ref=e358]: 1-2 weeks
          - generic [ref=e359]: Authenticate
      - button "Open Product Concept Testing assessment" [ref=e360] [cursor=pointer]:
        - generic [ref=e363]:
          - generic [ref=e364]:
            - img [ref=e366]
            - generic [ref=e371]: Stage 5
          - generic [ref=e372]:
            - generic [ref=e373]: Product Concept Testing
            - img [ref=e374]
          - generic [ref=e376]: Test your product concept with potential customers to refine your offering
        - generic [ref=e378]:
          - generic [ref=e379]: 2-4 weeks
          - generic [ref=e380]: Authenticate
      - button "Open Business Development assessment" [ref=e381] [cursor=pointer]:
        - generic [ref=e384]:
          - generic [ref=e385]:
            - img [ref=e387]
            - generic [ref=e391]: Stage 6
          - generic [ref=e392]:
            - generic [ref=e393]: Business Development
            - img [ref=e394]
          - generic [ref=e396]: Build your go-to-market strategy and growth framework
        - generic [ref=e398]:
          - generic [ref=e399]: 1-2 weeks
          - generic [ref=e400]: Authenticate
      - button "Open Business Prototype Testing assessment" [ref=e401] [cursor=pointer]:
        - generic [ref=e404]:
          - generic [ref=e405]:
            - img [ref=e407]
            - generic [ref=e410]: Stage 7
          - generic [ref=e411]:
            - generic [ref=e412]: Business Prototype Testing
            - img [ref=e413]
          - generic [ref=e415]: Validate your prototype and gather actionable feedback before full launch
        - generic [ref=e417]:
          - generic [ref=e418]: 3-6 weeks
          - generic [ref=e419]: Authenticate
  - generic [ref=e421]:
    - generic [ref=e422]:
      - generic [ref=e423]: Advantages
      - heading "Built for Serious Founders" [level=2] [ref=e424]
      - paragraph [ref=e425]: Evidence-based frameworks and AI analysis so you build the right thing from day one
    - generic [ref=e426]:
      - generic [ref=e429]:
        - img [ref=e431]
        - generic [ref=e435]:
          - heading "Personalized Roadmap" [level=3] [ref=e436]
          - paragraph [ref=e437]: Get a customized path based on your unique profile and goals
      - generic [ref=e440]:
        - img [ref=e442]
        - generic [ref=e445]:
          - heading "AI-Powered Insights" [level=3] [ref=e446]
          - paragraph [ref=e447]: Leverage advanced AI to optimize your business strategy
      - generic [ref=e450]:
        - img [ref=e452]
        - generic [ref=e457]:
          - heading "Structured Progress" [level=3] [ref=e458]
          - paragraph [ref=e459]: Track your journey across all 7 phases with clear milestones and completion metrics
      - generic [ref=e462]:
        - img [ref=e464]
        - generic [ref=e466]:
          - heading "Rapid Validation" [level=3] [ref=e467]
          - paragraph [ref=e468]: Quickly test and validate your business ideas
      - generic [ref=e471]:
        - img [ref=e473]
        - generic [ref=e475]:
          - heading "Risk Assessment" [level=3] [ref=e476]
          - paragraph [ref=e477]: Understand and mitigate potential business risks
      - generic [ref=e480]:
        - img [ref=e482]
        - generic [ref=e484]:
          - heading "Expert Guidance" [level=3] [ref=e485]
          - paragraph [ref=e486]: Access proven frameworks and best practices
  - generic [ref=e489]:
    - generic [ref=e490]:
      - generic [ref=e491]: 500+
      - generic [ref=e492]: Assessment Vectors
    - generic [ref=e493]:
      - generic [ref=e494]: "6"
      - generic [ref=e495]: Entrepreneur Profiles
    - generic [ref=e496]:
      - generic [ref=e497]: 45+
      - generic [ref=e498]: Strategic Assets
    - generic [ref=e499]:
      - generic [ref=e500]: "7"
      - generic [ref=e501]: Assessment Stages
  - generic [ref=e506]:
    - heading "Ready to Find Out If You're Built for This?" [level=2] [ref=e507]
    - paragraph [ref=e508]: Most founders skip self-assessment and waste months on the wrong idea. Don't.
    - button "Start Your Assessment" [ref=e509]:
      - text: Start Your Assessment
      - img
  - contentinfo [ref=e510]:
    - generic [ref=e512]:
      - generic [ref=e513]:
        - img [ref=e516]
        - generic [ref=e519]: Changepreneurship
      - paragraph [ref=e520]: ┬⌐ 2026 Changepreneurship. All rights reserved.
      - generic [ref=e522]: v1.0 ΓÇö Early Access
```

# Test source

```ts
  806  |   const headers = { 'Authorization': `Bearer ${token}`, 'Content-Type': 'application/json' }
  807  | 
  808  |   // Detect side-hustler type
  809  |   const resp = await request.post(`${BASE}/api/v1/venture/detect-user-type`, {
  810  |     headers,
  811  |     data: { text: 'I already have paying customers and it is a side hustle business' },
  812  |   })
  813  |   expect(resp.ok()).toBeTruthy()
  814  | 
  815  |   const body = await resp.json()
  816  |   expect(body.user_type).toBeDefined()
  817  |   expect(body.adaptive_flags).toBeDefined()
  818  |   expect(typeof body.adaptive_flags.skip_phases).toBe('object')
  819  | })
  820  | 
  821  | // ─────────────────────────────────────────────────────────────────────────────
  822  | // LAYER 2 — Sprint P5: Graduation criteria + mode pages
  823  | // ─────────────────────────────────────────────────────────────────────────────
  824  | test('@p5-graduation graduation check and operating mode pages', async ({ page, request }) => {
  825  |   await login(page)
  826  |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  827  |   const headers = { 'Authorization': `Bearer ${token}` }
  828  | 
  829  |   // Graduation status (quick check — no body needed)
  830  |   const statusResp = await request.get(`${BASE}/api/v1/venture/graduation-status`, { headers })
  831  |   expect(statusResp.ok()).toBeTruthy()
  832  |   const statusBody = await statusResp.json()
  833  |   expect(typeof statusBody.passed).toBe('number')
  834  |   expect(typeof statusBody.total).toBe('number')
  835  | 
  836  |   // Full graduation evaluation
  837  |   const gradResp = await request.post(`${BASE}/api/v1/venture/graduate`, { headers: { ...headers, 'Content-Type': 'application/json' } })
  838  |   expect(gradResp.ok()).toBeTruthy()
  839  |   const gradBody = await gradResp.json()
  840  |   expect(Array.isArray(gradBody.criteria)).toBe(true)
  841  |   expect(gradBody.criteria.length).toBe(10)
  842  |   expect(typeof gradBody.graduated).toBe('boolean')
  843  | 
  844  |   // Mode endpoint — continue
  845  |   const modeResp = await request.get(`${BASE}/api/v1/venture/mode/continue`, { headers })
  846  |   expect(modeResp.ok()).toBeTruthy()
  847  |   const modeBody = await modeResp.json()
  848  |   expect(modeBody.title).toBeDefined()
  849  |   expect(Array.isArray(modeBody.focus_areas)).toBe(true)
  850  | 
  851  |   // GraduationPage renders
  852  |   await page.goto('/graduation')
  853  |   await page.waitForLoadState('networkidle')
  854  |   await expect(page.getByText('Graduation').first()).toBeVisible({ timeout: 8_000 })
  855  | 
  856  |   // OperatingModePage renders
  857  |   await page.goto('/mode/continue')
  858  |   await page.waitForLoadState('networkidle')
  859  |   await expect(page.getByText('Continue Building').first()).toBeVisible({ timeout: 8_000 })
  860  | })
  861  | 
  862  | // ─────────────────────────────────────────────────────────────────────────────
  863  | // AREA 1 — VSA: Venture State as the Single Source of Truth
  864  | // ─────────────────────────────────────────────────────────────────────────────
  865  | 
  866  | test('@vsa-gates [area1] demo_full: backend phaseGates drives all completed/locked UI', async ({ page }) => {
  867  |   await login(page)
  868  | 
  869  |   // Verify backend returns phaseGates for demo_full
  870  |   const resp = await page.request.get('/api/v1/venture/state', {
  871  |     headers: { Authorization: `Bearer ${_authToken}` }
  872  |   })
  873  |   expect(resp.ok()).toBe(true)
  874  |   const body = await resp.json()
  875  |   // Response shape: { venture_state: { phase_gates: { ... } } }
  876  |   expect(body).toHaveProperty('venture_state')
  877  |   expect(body.venture_state).toHaveProperty('phase_gates')
  878  |   const gates = body.venture_state.phase_gates
  879  | 
  880  |   // All 7 phases must be present and COMPLETED for demo_full
  881  |   const phaseKeys = [
  882  |     'self_discovery', 'idea_discovery', 'market_research',
  883  |     'business_pillars', 'product_concept_testing',
  884  |     'business_development', 'business_prototype_testing'
  885  |   ]
  886  |   for (const pk of phaseKeys) {
  887  |     expect(gates).toHaveProperty(pk)
  888  |     expect(gates[pk].status).toBe('COMPLETED')
  889  |     expect(gates[pk].locked).toBe(false)
  890  |   }
  891  | 
  892  |   // Frontend /assessment should show all phases as accessible (no lock icons visible)
  893  |   await page.goto('/assessment')
  894  |   await page.waitForLoadState('networkidle')
  895  |   // Locked phases show a lock icon - demo_full should have none
  896  |   const lockIcons = page.locator('[data-testid="phase-locked"], [aria-label*="locked"], svg[class*="lock"]')
  897  |   const lockCount = await lockIcons.count()
  898  |   expect(lockCount).toBe(0)
  899  | })
  900  | 
  901  | test('@vsa-gates [area1] phase gates shape: has status, locked, progress_percentage', async ({ page }) => {
  902  |   await login(page)
  903  |   const resp = await page.request.get('/api/v1/venture/state', {
  904  |     headers: { Authorization: `Bearer ${_authToken}` }
  905  |   })
> 906  |   expect(resp.ok()).toBe(true)
       |                     ^ Error: expect(received).toBe(expected) // Object.is equality
  907  |   const body = await resp.json()
  908  |   // Response shape: { venture_state: { phase_gates: { ... } } }
  909  |   const gates = body.venture_state.phase_gates
  910  | 
  911  |   for (const [key, gate] of Object.entries(gates)) {
  912  |     expect(typeof gate.status).toBe('string')
  913  |     expect(['COMPLETED', 'IN_PROGRESS', 'NOT_STARTED', 'LOCKED']).toContain(gate.status)
  914  |     expect(typeof gate.locked).toBe('boolean')
  915  |     expect(typeof gate.progress_percentage).toBe('number')
  916  |     expect(gate.order).toBeGreaterThan(0)
  917  |   }
  918  | })
  919  | 
  920  | // ---------------------------------------------------------------------------
  921  | // AREA 2 -- Evidence Ledger as Currency
  922  | // ---------------------------------------------------------------------------
  923  | 
  924  | test('@evidence [area2] evidence ledger page renders with add form', async ({ page }) => {
  925  |   await login(page)
  926  |   await page.goto('/evidence-ledger')
  927  |   await page.waitForLoadState('networkidle')
  928  |   await expect(page.getByText('Evidence Ledger').first()).toBeVisible({ timeout: 8_000 })
  929  |   await expect(page.locator('select').first()).toBeVisible({ timeout: 5_000 })
  930  | })
  931  | 
  932  | test('@evidence [area2] add evidence via API and verify venture state reflects it', async ({ page }) => {
  933  |   await login(page)
  934  | 
  935  |   // Count existing evidence items in the ledger
  936  |   const listBefore = await page.request.get('/api/v1/evidence', {
  937  |     headers: { Authorization: `Bearer ${_authToken}` }
  938  |   })
  939  |   expect(listBefore.ok()).toBe(true)
  940  |   const listBeforeBody = await listBefore.json()
  941  |   const beforeTotal = listBeforeBody.total ?? 0
  942  | 
  943  |   // Add a DIRECT evidence item
  944  |   const addResp = await page.request.post('/api/v1/evidence', {
  945  |     headers: { Authorization: `Bearer ${_authToken}`, 'Content-Type': 'application/json' },
  946  |     data: JSON.stringify({
  947  |       evidence_type: 'customer_interview',
  948  |       strength: 'DIRECT',
  949  |       description: 'Playwright e2e evidence ' + Date.now(),
  950  |       phase: 3,
  951  |     })
  952  |   })
  953  |   expect(addResp.ok()).toBe(true)
  954  |   const addBody = await addResp.json()
  955  |   expect(addBody).toHaveProperty('entry')
  956  |   expect(addBody.entry.strength).toBe('DIRECT')
  957  |   expect(addBody.venture_state_refreshed).toBe(true)
  958  | 
  959  |   // Verify evidence list now has one more item
  960  |   const listAfter = await page.request.get('/api/v1/evidence', {
  961  |     headers: { Authorization: `Bearer ${_authToken}` }
  962  |   })
  963  |   expect(listAfter.ok()).toBe(true)
  964  |   const listAfterBody = await listAfter.json()
  965  |   expect(listAfterBody.total).toBeGreaterThanOrEqual(beforeTotal + 1)
  966  | 
  967  |   // Verify venture state marks has_direct = true (since we added DIRECT evidence)
  968  |   const stateResp = await page.request.post('/api/v1/venture/state/refresh', {
  969  |     headers: { Authorization: `Bearer ${_authToken}` }
  970  |   })
  971  |   expect(stateResp.ok()).toBe(true)
  972  | })
  973  | 
  974  | test('@evidence [area2] evidence gaps endpoint returns structured gaps', async ({ page }) => {
  975  |   await login(page)
  976  |   const resp = await page.request.get('/api/v1/evidence/gaps', {
  977  |     headers: { Authorization: `Bearer ${_authToken}` }
  978  |   })
  979  |   expect(resp.ok()).toBe(true)
  980  |   const body = await resp.json()
  981  |   expect(body).toHaveProperty('has_gaps')
  982  |   expect(body).toHaveProperty('strength_distribution')
  983  |   expect(typeof body.gaps_count).toBe('number')
  984  | })
  985  | 
  986  | // ─── S1: Evidence-Based Gates ─────────────────────────────────────────────────
  987  | 
  988  | test('@s1-gates [area1] phase 3 form-only user gets DRAFT_COMPLETE status', async ({ request }) => {
  989  |   // draft_phase3 user: Phase 3 assessment at 100%, no evidence items
  990  |   // Expected: gate.status = DRAFT_COMPLETE with non-empty validation_missing
  991  |   test.skip(!_draftToken, 'draft_phase3 token not available (seed not run?)')
  992  | 
  993  |   const resp = await request.post(`${BASE}/api/v1/venture/state/refresh`, {
  994  |     headers: { Authorization: `Bearer ${_draftToken}`, 'Content-Type': 'application/json' },
  995  |     data: JSON.stringify({}),
  996  |   })
  997  |   expect(resp.ok()).toBeTruthy()
  998  |   const body = await resp.json()
  999  |   const gate = body.venture_state?.phase_gates?.market_research
  1000 |   expect(gate).toBeDefined()
  1001 |   expect(gate.status).toBe('DRAFT_COMPLETE')
  1002 |   expect(gate.locked).toBe(false)
  1003 |   expect(Array.isArray(gate.validation_missing)).toBe(true)
  1004 |   expect(gate.validation_missing.length).toBeGreaterThan(0)
  1005 | })
  1006 | 
```