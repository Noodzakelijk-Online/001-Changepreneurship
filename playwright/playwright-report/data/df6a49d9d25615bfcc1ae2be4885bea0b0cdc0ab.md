# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: smoke.spec.js >> @evidence [area2] evidence ledger page renders with add form
- Location: tests/smoke.spec.js:920:5

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByText('Evidence Ledger').first()
Expected: visible
Timeout: 8000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" with timeout 8000ms
  - waiting for getByText('Evidence Ledger').first()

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
  824 | 
  825 |   // Graduation status (quick check — no body needed)
  826 |   const statusResp = await request.get(`${BASE}/api/v1/venture/graduation-status`, { headers })
  827 |   expect(statusResp.ok()).toBeTruthy()
  828 |   const statusBody = await statusResp.json()
  829 |   expect(typeof statusBody.passed).toBe('number')
  830 |   expect(typeof statusBody.total).toBe('number')
  831 | 
  832 |   // Full graduation evaluation
  833 |   const gradResp = await request.post(`${BASE}/api/v1/venture/graduate`, { headers: { ...headers, 'Content-Type': 'application/json' } })
  834 |   expect(gradResp.ok()).toBeTruthy()
  835 |   const gradBody = await gradResp.json()
  836 |   expect(Array.isArray(gradBody.criteria)).toBe(true)
  837 |   expect(gradBody.criteria.length).toBe(10)
  838 |   expect(typeof gradBody.graduated).toBe('boolean')
  839 | 
  840 |   // Mode endpoint — continue
  841 |   const modeResp = await request.get(`${BASE}/api/v1/venture/mode/continue`, { headers })
  842 |   expect(modeResp.ok()).toBeTruthy()
  843 |   const modeBody = await modeResp.json()
  844 |   expect(modeBody.title).toBeDefined()
  845 |   expect(Array.isArray(modeBody.focus_areas)).toBe(true)
  846 | 
  847 |   // GraduationPage renders
  848 |   await page.goto('/graduation')
  849 |   await page.waitForLoadState('networkidle')
  850 |   await expect(page.getByText('Graduation').first()).toBeVisible({ timeout: 8_000 })
  851 | 
  852 |   // OperatingModePage renders
  853 |   await page.goto('/mode/continue')
  854 |   await page.waitForLoadState('networkidle')
  855 |   await expect(page.getByText('Continue Building').first()).toBeVisible({ timeout: 8_000 })
  856 | })
  857 | 
  858 | // ─────────────────────────────────────────────────────────────────────────────
  859 | // AREA 1 — VSA: Venture State as the Single Source of Truth
  860 | // ─────────────────────────────────────────────────────────────────────────────
  861 | 
  862 | test('@vsa-gates [area1] demo_full: backend phaseGates drives all completed/locked UI', async ({ page }) => {
  863 |   await login(page)
  864 | 
  865 |   // Verify backend returns phaseGates for demo_full
  866 |   const resp = await page.request.get('/api/v1/venture/state', {
  867 |     headers: { Authorization: `Bearer ${_authToken}` }
  868 |   })
  869 |   expect(resp.ok()).toBe(true)
  870 |   const body = await resp.json()
  871 |   // Response shape: { venture_state: { phase_gates: { ... } } }
  872 |   expect(body).toHaveProperty('venture_state')
  873 |   expect(body.venture_state).toHaveProperty('phase_gates')
  874 |   const gates = body.venture_state.phase_gates
  875 | 
  876 |   // All 7 phases must be present and COMPLETED for demo_full
  877 |   const phaseKeys = [
  878 |     'self_discovery', 'idea_discovery', 'market_research',
  879 |     'business_pillars', 'product_concept_testing',
  880 |     'business_development', 'business_prototype_testing'
  881 |   ]
  882 |   for (const pk of phaseKeys) {
  883 |     expect(gates).toHaveProperty(pk)
  884 |     expect(gates[pk].status).toBe('COMPLETED')
  885 |     expect(gates[pk].locked).toBe(false)
  886 |   }
  887 | 
  888 |   // Frontend /assessment should show all phases as accessible (no lock icons visible)
  889 |   await page.goto('/assessment')
  890 |   await page.waitForLoadState('networkidle')
  891 |   // Locked phases show a lock icon - demo_full should have none
  892 |   const lockIcons = page.locator('[data-testid="phase-locked"], [aria-label*="locked"], svg[class*="lock"]')
  893 |   const lockCount = await lockIcons.count()
  894 |   expect(lockCount).toBe(0)
  895 | })
  896 | 
  897 | test('@vsa-gates [area1] phase gates shape: has status, locked, progress_percentage', async ({ page }) => {
  898 |   await login(page)
  899 |   const resp = await page.request.get('/api/v1/venture/state', {
  900 |     headers: { Authorization: `Bearer ${_authToken}` }
  901 |   })
  902 |   expect(resp.ok()).toBe(true)
  903 |   const body = await resp.json()
  904 |   // Response shape: { venture_state: { phase_gates: { ... } } }
  905 |   const gates = body.venture_state.phase_gates
  906 | 
  907 |   for (const [key, gate] of Object.entries(gates)) {
  908 |     expect(typeof gate.status).toBe('string')
  909 |     expect(['COMPLETED', 'IN_PROGRESS', 'NOT_STARTED', 'LOCKED']).toContain(gate.status)
  910 |     expect(typeof gate.locked).toBe('boolean')
  911 |     expect(typeof gate.progress_percentage).toBe('number')
  912 |     expect(gate.order).toBeGreaterThan(0)
  913 |   }
  914 | })
  915 | 
  916 | // ---------------------------------------------------------------------------
  917 | // AREA 2 -- Evidence Ledger as Currency
  918 | // ---------------------------------------------------------------------------
  919 | 
  920 | test('@evidence [area2] evidence ledger page renders with add form', async ({ page }) => {
  921 |   await login(page)
  922 |   await page.goto('/evidence-ledger')
  923 |   await page.waitForLoadState('networkidle')
> 924 |   await expect(page.getByText('Evidence Ledger').first()).toBeVisible({ timeout: 8_000 })
      |                                                           ^ Error: expect(locator).toBeVisible() failed
  925 |   await expect(page.locator('select').first()).toBeVisible({ timeout: 5_000 })
  926 | })
  927 | 
  928 | test('@evidence [area2] add evidence via API and verify venture state reflects it', async ({ page }) => {
  929 |   await login(page)
  930 | 
  931 |   // Count existing evidence items in the ledger
  932 |   const listBefore = await page.request.get('/api/v1/evidence', {
  933 |     headers: { Authorization: `Bearer ${_authToken}` }
  934 |   })
  935 |   expect(listBefore.ok()).toBe(true)
  936 |   const listBeforeBody = await listBefore.json()
  937 |   const beforeTotal = listBeforeBody.total ?? 0
  938 | 
  939 |   // Add a DIRECT evidence item
  940 |   const addResp = await page.request.post('/api/v1/evidence', {
  941 |     headers: { Authorization: `Bearer ${_authToken}`, 'Content-Type': 'application/json' },
  942 |     data: JSON.stringify({
  943 |       evidence_type: 'customer_interview',
  944 |       strength: 'DIRECT',
  945 |       description: 'Playwright e2e evidence ' + Date.now(),
  946 |       phase: 3,
  947 |     })
  948 |   })
  949 |   expect(addResp.ok()).toBe(true)
  950 |   const addBody = await addResp.json()
  951 |   expect(addBody).toHaveProperty('entry')
  952 |   expect(addBody.entry.strength).toBe('DIRECT')
  953 |   expect(addBody.venture_state_refreshed).toBe(true)
  954 | 
  955 |   // Verify evidence list now has one more item
  956 |   const listAfter = await page.request.get('/api/v1/evidence', {
  957 |     headers: { Authorization: `Bearer ${_authToken}` }
  958 |   })
  959 |   expect(listAfter.ok()).toBe(true)
  960 |   const listAfterBody = await listAfter.json()
  961 |   expect(listAfterBody.total).toBeGreaterThanOrEqual(beforeTotal + 1)
  962 | 
  963 |   // Verify venture state marks has_direct = true (since we added DIRECT evidence)
  964 |   const stateResp = await page.request.post('/api/v1/venture/state/refresh', {
  965 |     headers: { Authorization: `Bearer ${_authToken}` }
  966 |   })
  967 |   expect(stateResp.ok()).toBe(true)
  968 | })
  969 | 
  970 | test('@evidence [area2] evidence gaps endpoint returns structured gaps', async ({ page }) => {
  971 |   await login(page)
  972 |   const resp = await page.request.get('/api/v1/evidence/gaps', {
  973 |     headers: { Authorization: `Bearer ${_authToken}` }
  974 |   })
  975 |   expect(resp.ok()).toBe(true)
  976 |   const body = await resp.json()
  977 |   expect(body).toHaveProperty('has_gaps')
  978 |   expect(body).toHaveProperty('strength_distribution')
  979 |   expect(typeof body.gaps_count).toBe('number')
  980 | })
  981 | 
```