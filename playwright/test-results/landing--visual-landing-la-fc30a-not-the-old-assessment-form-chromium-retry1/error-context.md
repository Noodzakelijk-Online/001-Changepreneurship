# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: landing.spec.js >> @visual @landing landing page sells the ecosystem, not the old assessment form
- Location: tests/landing.spec.js:4:5

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByText(/Less static assessment/i)
Expected: visible
Timeout: 5000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" with timeout 5000ms
  - waiting for getByText(/Less static assessment/i)

```

# Page snapshot

```yaml
- generic [ref=e3]:
  - generic [ref=e4]:
    - navigation [ref=e30]:
      - generic [ref=e31]:
        - link "Changepreneurship Venture operating system" [ref=e32] [cursor=pointer]:
          - /url: /
          - img [ref=e34]
          - generic [ref=e36]:
            - generic [ref=e37]: Changepreneurship
            - generic [ref=e38]: Venture operating system
        - generic [ref=e39]:
          - button "Log in" [ref=e40]
          - button "Start" [ref=e41]:
            - img
            - text: Start
    - generic [ref=e42]:
      - generic [ref=e43]:
        - img [ref=e44]
        - text: Living ecosystem for evidence-led ventures
      - heading "Changepreneurship" [level=1] [ref=e49]
      - paragraph [ref=e50]: A venture operating system that turns founder input, real evidence, risks, gates, and outputs into one connected model, so your next move is shaped by proof instead of guesswork.
      - generic [ref=e51]:
        - button "Build my venture system" [ref=e52]:
          - img
          - text: Build my venture system
          - img
        - button "Founder login" [ref=e53]:
          - img
          - text: Founder login
      - generic [ref=e54]:
        - generic [ref=e55]:
          - img [ref=e57]
          - generic [ref=e61]: Evidence Ledger
          - generic [ref=e62]: Proof before progress
        - generic [ref=e63]:
          - img [ref=e65]
          - generic [ref=e67]: Venture State
          - generic [ref=e68]: One source of truth
        - generic [ref=e69]:
          - img [ref=e71]
          - generic [ref=e75]: Action Center
          - generic [ref=e76]: Next moves, not noise
        - generic [ref=e77]:
          - img [ref=e79]
          - generic [ref=e81]: Phase Gates
          - generic [ref=e82]: Evidence-driven unlocks
  - main [ref=e84]:
    - generic [ref=e86]:
      - generic [ref=e87]:
        - generic [ref=e88]:
          - img [ref=e89]
          - text: From idea to operating model
        - heading "See your venture as one connected operating system." [level=2] [ref=e91]
        - paragraph [ref=e92]: "Every important signal stays connected: evidence changes gates, gates change actions, actions change outputs, and outputs point back to the proof that shaped them."
        - generic [ref=e93]:
          - generic [ref=e94]:
            - img [ref=e95]
            - generic [ref=e98]: Direct and behavioral evidence unlocks stronger gates
          - generic [ref=e99]:
            - img [ref=e100]
            - generic [ref=e103]: Desk research informs, but does not validate customer demand
          - generic [ref=e104]:
            - img [ref=e105]
            - generic [ref=e108]: Stale evidence reduces confidence until refreshed
          - generic [ref=e109]:
            - img [ref=e110]
            - generic [ref=e113]: Every output shows the signals that shaped it
      - generic [ref=e114]:
        - generic [ref=e115]:
          - generic [ref=e116]:
            - generic [ref=e117]:
              - img [ref=e119]
              - generic [ref=e121]:
                - generic [ref=e122]: Venture State
                - generic [ref=e123]: "Mode: Validate & Narrow"
            - generic [ref=e124]: Live
          - paragraph [ref=e125]: Confidence increased after two direct signals, but pricing proof is still thin.
        - generic [ref=e126]:
          - generic [ref=e127]:
            - generic [ref=e128]:
              - img [ref=e130]
              - generic [ref=e134]:
                - generic [ref=e135]: Evidence Ledger
                - generic [ref=e136]: Direct signal detected
            - generic [ref=e137]: Validated
          - paragraph [ref=e138]: Customer interview and signed LOI now affect Phase 4 gate and Value Zone fit.
        - generic [ref=e139]:
          - generic [ref=e140]:
            - generic [ref=e141]:
              - img [ref=e143]
              - generic [ref=e145]:
                - generic [ref=e146]: Mind Map
                - generic [ref=e147]: Assumption chain updated
            - generic [ref=e148]: Mapped
          - paragraph [ref=e149]: Segment pain -> buying trigger -> pilot offer -> onboarding risk are connected.
        - generic [ref=e150]:
          - generic [ref=e151]:
            - generic [ref=e152]:
              - img [ref=e154]
              - generic [ref=e158]:
                - generic [ref=e159]: Value Zone
                - generic [ref=e160]: Best-fit cluster found
            - generic [ref=e161]: Focused
          - paragraph [ref=e162]: Founder-led B2B teams with urgent prioritization pain show strongest pull.
    - generic [ref=e165]:
      - generic [ref=e166]:
        - generic [ref=e167]:
          - img [ref=e168]
          - text: Scroll flow
        - heading "One venture loop, many connected surfaces." [level=2] [ref=e172]
        - paragraph [ref=e173]: Inside the platform, the same operating rhythm keeps every decision connected to evidence, blockers, and next actions.
      - generic [ref=e177]:
        - generic [ref=e178]:
          - img [ref=e180]
          - generic [ref=e185]:
            - generic [ref=e186]: Loop 01
            - heading "Founder Input" [level=3] [ref=e187]
            - paragraph [ref=e188]: The founder captures goals, constraints, assumptions, and market signals.
          - generic [ref=e189]: Connected
        - generic [ref=e191]:
          - img [ref=e193]
          - generic [ref=e197]:
            - generic [ref=e198]: Loop 02
            - heading "Evidence Ledger" [level=3] [ref=e199]
            - paragraph [ref=e200]: Every claim is backed by source type, strength, date, phase, and validation state.
          - generic [ref=e201]: Connected
        - generic [ref=e203]:
          - img [ref=e205]
          - generic [ref=e207]:
            - generic [ref=e208]: Loop 03
            - heading "Venture State" [level=3] [ref=e209]
            - paragraph [ref=e210]: The platform recalculates risks, readiness, gate status, and recommended mode.
          - generic [ref=e211]: Connected
        - generic [ref=e213]:
          - img [ref=e215]
          - generic [ref=e217]:
            - generic [ref=e218]: Loop 04
            - heading "Mind Map" [level=3] [ref=e219]
            - paragraph [ref=e220]: Assumptions, evidence, blockers, actions, and outputs stay connected in one view.
          - generic [ref=e221]: Connected
        - generic [ref=e223]:
          - img [ref=e225]
          - generic [ref=e229]:
            - generic [ref=e230]: Loop 05
            - heading "Value Zone" [level=3] [ref=e231]
            - paragraph [ref=e232]: Best-fit customers, painful jobs, willingness to pay, and differentiation converge.
          - generic [ref=e233]: Connected
        - generic [ref=e235]:
          - img [ref=e237]
          - generic [ref=e242]:
            - generic [ref=e243]: Loop 06
            - heading "Operating Outputs" [level=3] [ref=e244]
            - paragraph [ref=e245]: The system produces action plans, deliverables, alerts, and investor-ready narratives.
          - generic [ref=e246]: Connected
    - generic [ref=e249]:
      - generic [ref=e250]:
        - generic [ref=e251]:
          - img [ref=e252]
          - text: Product preview
        - heading "A preview of the cockpit users expect to enter." [level=2] [ref=e255]
        - paragraph [ref=e256]: A guided look at how venture state, evidence, blockers, and next actions work together before you commit time, money, or team attention.
      - generic [ref=e257]:
        - generic [ref=e258]:
          - generic [ref=e259]:
            - img [ref=e261]
            - generic [ref=e265]:
              - generic [ref=e266]: Venture ecosystem preview
              - generic [ref=e267]: Preview of the connected operating cockpit
          - generic [ref=e268]: State recalculating
        - generic [ref=e270]:
          - generic [ref=e271]:
            - generic [ref=e272]:
              - generic [ref=e273]:
                - generic [ref=e274]: Mind Map
                - generic [ref=e275]: Signals connect to decisions
              - img [ref=e276]
            - generic [ref=e278]:
              - generic [ref=e280]:
                - generic [ref=e281]:
                  - img [ref=e282]
                  - generic [ref=e287]: Segment
                - generic [ref=e288]: Founder-led B2B teams
              - generic [ref=e289]:
                - generic [ref=e290]:
                  - img [ref=e291]
                  - generic [ref=e293]: Pain
                - generic [ref=e294]: Prioritization chaos
              - generic [ref=e295]:
                - generic [ref=e296]:
                  - img [ref=e297]
                  - generic [ref=e301]: Evidence
                - generic [ref=e302]: 2 direct signals
              - generic [ref=e303]:
                - generic [ref=e304]:
                  - img [ref=e305]
                  - generic [ref=e309]: Value Zone
                - generic [ref=e310]: Pilot offer focus
          - generic [ref=e314]:
            - generic [ref=e316]:
              - img [ref=e318]
              - generic [ref=e320]:
                - generic [ref=e321]:
                  - heading "Venture State" [level=3] [ref=e322]
                  - generic [ref=e323]: Confidence 68%
                - paragraph [ref=e324]: Phase 4 is not just unlocked by form progress. It waits for enough validated market evidence.
            - generic [ref=e326]:
              - img [ref=e328]
              - generic [ref=e332]:
                - generic [ref=e333]:
                  - heading "Value Zone" [level=3] [ref=e334]
                  - generic [ref=e335]: Narrowing
                - paragraph [ref=e336]: Best customer cluster, urgent pain, WTP signal, and differentiation are scored together.
            - generic [ref=e338]:
              - img [ref=e340]
              - generic [ref=e343]:
                - generic [ref=e344]:
                  - heading "Outputs" [level=3] [ref=e345]
                  - generic [ref=e346]: Evidence-linked
                - paragraph [ref=e347]: Pitch, action plan, and recommendations must cite the venture state that produced them.
    - generic [ref=e349]:
      - generic [ref=e350]:
        - generic [ref=e351]:
          - img [ref=e352]
          - text: Impact awareness
        - heading "When the founder changes one input, the system shows the ripple." [level=2] [ref=e355]
        - paragraph [ref=e356]: "This is the emotional hook: the user feels the app thinking with them. Every update should explain what changed, what became stronger, and what is still blocked."
      - generic [ref=e357]:
        - generic [ref=e358]:
          - img [ref=e360]
          - generic [ref=e365]:
            - generic [ref=e366]: Step 1
            - generic [ref=e367]: You edit a customer segment or evidence record.
          - img [ref=e368]
        - generic [ref=e370]:
          - img [ref=e372]
          - generic [ref=e376]:
            - generic [ref=e377]: Step 2
            - generic [ref=e378]: Dependent assumptions and gate rules recalculate.
          - img [ref=e379]
        - generic [ref=e381]:
          - img [ref=e383]
          - generic [ref=e386]:
            - generic [ref=e387]: Step 3
            - generic [ref=e388]: The system explains which phase, value zone, or action changed.
          - img [ref=e389]
        - generic [ref=e391]:
          - img [ref=e393]
          - generic [ref=e397]:
            - generic [ref=e398]: Step 4
            - generic [ref=e399]: Action Center promotes the next verified task.
          - img [ref=e400]
    - generic [ref=e404]:
      - img [ref=e406]
      - heading "Build a venture that can prove itself." [level=2] [ref=e411]
      - paragraph [ref=e412]: Start with your current idea, then let evidence, gates, actions, and outputs converge into one operating system.
      - button "Start building" [ref=e414]:
        - img
        - text: Start building
        - img
```

# Test source

```ts
  1  | // @ts-check
  2  | import { test, expect } from '@playwright/test'
  3  | 
  4  | test('@visual @landing landing page sells the ecosystem, not the old assessment form', async ({ page }) => {
  5  |   await page.goto('/')
  6  |   await page.waitForLoadState('networkidle')
  7  | 
  8  |   await expect(page.getByRole('heading', { name: 'Changepreneurship' })).toBeVisible()
  9  |   await expect(page.getByText(/Venture operating system/i).first()).toBeVisible()
> 10 |   await expect(page.getByText(/Less static assessment/i)).toBeVisible()
     |                                                           ^ Error: expect(locator).toBeVisible() failed
  11 | 
  12 |   await expect(page.getByText('Evidence Ledger').first()).toBeVisible()
  13 |   await expect(page.getByText('Venture State').first()).toBeVisible()
  14 |   await expect(page.getByText('Action Center').first()).toBeVisible()
  15 |   await expect(page.getByText('Phase Gates').first()).toBeVisible()
  16 | 
  17 |   await page.getByText('One venture loop, many connected surfaces.').scrollIntoViewIfNeeded()
  18 |   await expect(page.getByRole('heading', { name: 'Founder Input' })).toBeVisible()
  19 |   await expect(page.getByText('Mind Map').first()).toBeVisible()
  20 |   await expect(page.getByText('Value Zone').first()).toBeVisible()
  21 |   await expect(page.getByText('Operating Outputs')).toBeVisible()
  22 | 
  23 |   await page.getByText('A preview of the cockpit users expect to enter.').scrollIntoViewIfNeeded()
  24 |   await expect(page.getByText('Venture ecosystem preview')).toBeVisible()
  25 |   await expect(page.getByText(/real app logic must come from backend state/i)).toBeVisible()
  26 | 
  27 |   await page.getByText('When the founder changes one input, the system shows the ripple.').scrollIntoViewIfNeeded()
  28 |   await expect(page.getByText(/Dependent assumptions and gate rules recalculate/i)).toBeVisible()
  29 | })
  30 | 
  31 | test('@visual @landing landing page remains readable on mobile', async ({ page }) => {
  32 |   await page.setViewportSize({ width: 390, height: 844 })
  33 |   await page.goto('/')
  34 |   await page.waitForLoadState('networkidle')
  35 | 
  36 |   await expect(page.getByRole('heading', { name: 'Changepreneurship' })).toBeVisible()
  37 |   await expect(page.getByText(/living company cockpit/i)).toBeVisible()
  38 | 
  39 |   await page.getByText('A preview of the cockpit users expect to enter.').scrollIntoViewIfNeeded()
  40 |   await expect(page.getByText('Venture ecosystem preview')).toBeVisible()
  41 | 
  42 |   const bodyWidth = await page.evaluate(() => document.documentElement.scrollWidth)
  43 |   expect(bodyWidth).toBeLessThanOrEqual(430)
  44 | })
  45 | 
```