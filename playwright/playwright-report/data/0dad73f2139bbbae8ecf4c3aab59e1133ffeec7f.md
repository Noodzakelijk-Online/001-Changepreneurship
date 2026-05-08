# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: smoke.spec.js >> @state venture state endpoint returns valid shape
- Location: tests/smoke.spec.js:396:5

# Error details

```
Error: expect(received).toBeTruthy()

Received: null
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
  303 |   await page.locator('input[name="password"], input[id="login-password"]').fill(CREDS.password)
  304 |   await Promise.all([
  305 |     page.getByRole('button', { name: /sign in|log in|login/i }).click(),
  306 |     page.waitForFunction(
  307 |       () => sessionStorage.getItem('changepreneurship_session_token') !== null,
  308 |       { timeout: 20_000 }
  309 |     ),
  310 |   ])
  311 |   await page.waitForURL(/\/(dashboard|onboarding)/, { timeout: 15_000 })
  312 | 
  313 |   // Click the Sign Out button in the sidebar footer
  314 |   await page.getByRole('button', { name: /sign out/i }).first().click()
  315 |   // SPA client-side navigation — app removes token, redirects to / or /login
  316 |   await page.waitForURL(/\/(login|$|\?|#)/, { timeout: 15_000 })
  317 |   const url = page.url()
  318 |   const isPublic = url.includes('/login') || !!url.match(/\/$/) || url.includes('/#') || url.includes('/?')
  319 |   expect(isPublic, `Expected public URL after sign-out, got: ${url}`).toBeTruthy()
  320 |   await expect(page.getByRole('button', { name: /sign out/i })).not.toBeVisible({ timeout: 5_000 })
  321 | })
  322 | 
  323 | // ─────────────────────────────────────────────────────────────────────────────
  324 | // JOURNEY 11 — Account settings page is not broken
  325 | // ─────────────────────────────────────────────────────────────────────────────
  326 | test('@smoke [pages] account settings renders without 404', async ({ page }) => {
  327 |   await login(page)
  328 |   await page.goto('/account-settings')
  329 |   await page.waitForTimeout(1_500)
  330 |   await expect(page.locator('text=404')).not.toBeVisible()
  331 |   await expect(page.locator('text=Page Not Found')).not.toBeVisible()
  332 |   await expect(page.locator('body')).not.toBeEmpty()
  333 | })
  334 | 
  335 | // ─────────────────────────────────────────────────────────────────────────────
  336 | // JOURNEY 12 — Assessment picker shows all 7 phases
  337 | // ─────────────────────────────────────────────────────────────────────────────
  338 | test('@smoke [assessment] picker shows all 7 phases', async ({ page }) => {
  339 |   await login(page)
  340 |   await page.goto('/assessment')
  341 |   await page.waitForTimeout(2_000)
  342 | 
  343 |   // All 7 phase names should appear somewhere on the page
  344 |   const phaseNames = [
  345 |     /Self.?Discovery/i,
  346 |     /Idea.?Discovery/i,
  347 |     /Market.?Research/i,
  348 |     /Business.?Pillars/i,
  349 |     /Product.?Concept/i,
  350 |     /Business.?Development/i,
  351 |     /Prototype.?Testing/i,
  352 |   ]
  353 |   for (const pattern of phaseNames) {
  354 |     await expect(page.locator(`text=${pattern.source}`).or(page.getByText(pattern)).first()).toBeVisible({ timeout: 5_000 })
  355 |   }
  356 | })
  357 | 
  358 | // ─────────────────────────────────────────────────────────────────────────────
  359 | // JOURNEY 13 — Data integrity: Value Zone must respect Phase 7 viability verdict
  360 | // ─────────────────────────────────────────────────────────────────────────────
  361 | test('@smoke [data] value zone does not contradict phase 7 closure verdict', async ({ page }) => {
  362 |   await login(page)
  363 | 
  364 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  365 |   expect(token).toBeTruthy()
  366 | 
  367 |   const reportResponse = await page.request.get('/api/v1/phase7/report', {
  368 |     headers: { Authorization: `Bearer ${token}` },
  369 |   })
  370 |   expect(reportResponse.ok()).toBeTruthy()
  371 | 
  372 |   const reportJson = await reportResponse.json()
  373 |   const report = reportJson.report || {}
  374 |   const decision = report.decision || report.result_data?.decision
  375 | 
  376 |   await page.goto('/dashboard')
  377 |   if (decision === 'STOP') {
  378 |     await expect(page.getByText(/Recommended Mode/i)).toBeVisible({ timeout: 8_000 })
  379 |     await expect(page.getByText(/Venture Closure/i)).toBeVisible({ timeout: 8_000 })
  380 |   }
  381 | 
  382 |   await page.goto('/value-zone')
  383 |   await page.waitForLoadState('networkidle')
  384 | 
  385 |   if (['STOP', 'PIVOT', 'PAUSE'].includes(decision)) {
  386 |     const conflictPanel = page.getByTestId('value-zone-viability-conflict')
  387 |     await expect(conflictPanel).toBeVisible({ timeout: 8_000 })
  388 |     await expect(conflictPanel.getByText(/not viable yet/i)).toBeVisible()
  389 |     await expect(page.getByText(/sits inside your Value Zone/i)).not.toBeVisible()
  390 |   } else {
  391 |     await expect(page.getByTestId('value-zone-active')).toBeVisible({ timeout: 8_000 })
  392 |   }
  393 | })
  394 | 
  395 | // ─── Sprint E2: Venture State Engine ─────────────────────────────────────────
  396 | test('@state venture state endpoint returns valid shape', async ({ page, request }) => {
  397 |   await login(page)
  398 | 
  399 |   // Get token from sessionStorage (set by login helper)
  400 |   await page.goto('/dashboard')
  401 |   await page.waitForLoadState('networkidle')
  402 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
> 403 |   expect(token).toBeTruthy()
      |                 ^ Error: expect(received).toBeTruthy()
  404 | 
  405 |   // GET /api/v1/venture/state
  406 |   const resp = await request.get(`${BASE}/api/v1/venture/state`, {
  407 |     headers: { Authorization: `Bearer ${token}` },
  408 |   })
  409 |   expect(resp.ok()).toBeTruthy()
  410 | 
  411 |   const body = await resp.json()
  412 | 
  413 |   // Top-level shape
  414 |   expect(body.venture_state).toBeDefined()
  415 |   const vs = body.venture_state
  416 |   expect(vs.current_phase).toBeDefined()
  417 |   expect(vs.venture_mode).toMatch(/^(CONTINUE|PAUSE|SCALE|PIVOT|STOP)$/)
  418 |   expect(vs.routing_decision).toMatch(/^(CONTINUE|STABILIZE|PAUSE|HARD_STOP)$/)
  419 |   expect(vs.computed_at).toBeTruthy()
  420 |   expect(Array.isArray(vs.completed_phases)).toBe(true)
  421 | 
  422 |   // Phase gates: all 7 present and valid
  423 |   expect(vs.phase_gates).toBeDefined()
  424 |   const phaseIds = [
  425 |     'self_discovery', 'idea_discovery', 'market_research',
  426 |     'business_pillars', 'product_concept_testing', 'business_development',
  427 |     'business_prototype_testing',
  428 |   ]
  429 |   for (const pid of phaseIds) {
  430 |     expect(vs.phase_gates[pid], `phase gate missing: ${pid}`).toBeDefined()
  431 |     expect(vs.phase_gates[pid].status).toMatch(/^(COMPLETED|IN_PROGRESS|NOT_STARTED|LOCKED)$/)
  432 |     expect(typeof vs.phase_gates[pid].locked).toBe('boolean')
  433 |   }
  434 | 
  435 |   // demo_full has all phases completed
  436 |   expect(vs.completed_phases).toHaveLength(7)
  437 |   for (const pid of phaseIds) {
  438 |     expect(vs.phase_gates[pid].status).toBe('COMPLETED')
  439 |     expect(vs.phase_gates[pid].locked).toBe(false)
  440 |   }
  441 | 
  442 |   // Deliverables: 7 phases present
  443 |   expect(vs.deliverables).toBeDefined()
  444 |   for (let i = 1; i <= 7; i++) {
  445 |     expect(vs.deliverables[`phase_${i}`]).toBeDefined()
  446 |   }
  447 | 
  448 |   // Evidence summary shape
  449 |   expect(vs.evidence_summary).toBeDefined()
  450 |   expect(typeof vs.evidence_summary.total).toBe('number')
  451 |   expect(typeof vs.evidence_summary.has_direct_evidence).toBe('boolean')
  452 | 
  453 |   // Blockers must be an array
  454 |   expect(Array.isArray(vs.blockers)).toBe(true)
  455 | 
  456 |   // POST /api/v1/venture/state/refresh
  457 |   const refreshResp = await request.post(`${BASE}/api/v1/venture/state/refresh`, {
  458 |     headers: { Authorization: `Bearer ${token}` },
  459 |   })
  460 |   expect(refreshResp.ok()).toBeTruthy()
  461 |   const refreshBody = await refreshResp.json()
  462 |   expect(refreshBody.refreshed).toBe(true)
  463 |   expect(refreshBody.venture_state).toBeDefined()
  464 |   expect(refreshBody.venture_state['_cache_hit']).toBe(false)
  465 | })
  466 | 
  467 | // ─── Sprint E3: Evidence Ledger ───────────────────────────────────────────────
  468 | test('@evidence evidence ledger API and page work correctly', async ({ page, request }) => {
  469 |   await login(page)
  470 | 
  471 |   await page.goto('/dashboard')
  472 |   await page.waitForLoadState('networkidle')
  473 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  474 |   expect(token).toBeTruthy()
  475 | 
  476 |   // 1. GET /api/v1/evidence — should return entries array
  477 |   const listResp = await request.get(`${BASE}/api/v1/evidence`, {
  478 |     headers: { Authorization: `Bearer ${token}` },
  479 |   })
  480 |   expect(listResp.ok()).toBeTruthy()
  481 |   const listBody = await listResp.json()
  482 |   expect(Array.isArray(listBody.entries)).toBe(true)
  483 |   expect(typeof listBody.total).toBe('number')
  484 |   expect(listBody.strength_distribution).toBeDefined()
  485 |   expect(typeof listBody.has_direct).toBe('boolean')
  486 | 
  487 |   // 2. GET /api/v1/evidence/gaps — should return gap analysis
  488 |   const gapsResp = await request.get(`${BASE}/api/v1/evidence/gaps`, {
  489 |     headers: { Authorization: `Bearer ${token}` },
  490 |   })
  491 |   expect(gapsResp.ok()).toBeTruthy()
  492 |   const gapsBody = await gapsResp.json()
  493 |   expect(typeof gapsBody.has_gaps).toBe('boolean')
  494 |   expect(typeof gapsBody.gaps_count).toBe('number')
  495 |   expect(gapsBody.strength_distribution).toBeDefined()
  496 |   expect(Array.isArray(gapsBody.per_phase)).toBe(true)
  497 |   expect(typeof gapsBody.recommendation).toBe('string')
  498 | 
  499 |   // 3. POST /api/v1/evidence — add a new evidence item
  500 |   const addResp = await request.post(`${BASE}/api/v1/evidence`, {
  501 |     headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
  502 |     data: {
  503 |       evidence_type: 'customer_interview',
```