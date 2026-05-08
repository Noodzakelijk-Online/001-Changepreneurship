# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: landing.spec.js >> @visual @landing landing page remains readable on mobile
- Location: tests/landing.spec.js:31:5

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByText(/living company cockpit/i)
Expected: visible
Timeout: 5000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" with timeout 5000ms
  - waiting for getByText(/living company cockpit/i)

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
      - generic [ref=e175]:
        - generic [ref=e176]:
          - img [ref=e178]
          - generic [ref=e183]:
            - generic [ref=e184]: Loop 01
            - heading "Founder Input" [level=3] [ref=e185]
            - paragraph [ref=e186]: The founder captures goals, constraints, assumptions, and market signals.
        - generic [ref=e187]:
          - img [ref=e189]
          - generic [ref=e193]:
            - generic [ref=e194]: Loop 02
            - heading "Evidence Ledger" [level=3] [ref=e195]
            - paragraph [ref=e196]: Every claim is backed by source type, strength, date, phase, and validation state.
        - generic [ref=e197]:
          - img [ref=e199]
          - generic [ref=e201]:
            - generic [ref=e202]: Loop 03
            - heading "Venture State" [level=3] [ref=e203]
            - paragraph [ref=e204]: The platform recalculates risks, readiness, gate status, and recommended mode.
        - generic [ref=e205]:
          - img [ref=e207]
          - generic [ref=e209]:
            - generic [ref=e210]: Loop 04
            - heading "Mind Map" [level=3] [ref=e211]
            - paragraph [ref=e212]: Assumptions, evidence, blockers, actions, and outputs stay connected in one view.
        - generic [ref=e213]:
          - img [ref=e215]
          - generic [ref=e219]:
            - generic [ref=e220]: Loop 05
            - heading "Value Zone" [level=3] [ref=e221]
            - paragraph [ref=e222]: Best-fit customers, painful jobs, willingness to pay, and differentiation converge.
        - generic [ref=e223]:
          - img [ref=e225]
          - generic [ref=e230]:
            - generic [ref=e231]: Loop 06
            - heading "Operating Outputs" [level=3] [ref=e232]
            - paragraph [ref=e233]: The system produces action plans, deliverables, alerts, and investor-ready narratives.
    - generic [ref=e235]:
      - generic [ref=e236]:
        - generic [ref=e237]:
          - img [ref=e238]
          - text: Product preview
        - heading "A preview of the cockpit users expect to enter." [level=2] [ref=e241]
        - paragraph [ref=e242]: A guided look at how venture state, evidence, blockers, and next actions work together before you commit time, money, or team attention.
      - generic [ref=e243]:
        - generic [ref=e245]:
          - img [ref=e247]
          - generic [ref=e251]:
            - generic [ref=e252]: Venture ecosystem preview
            - generic [ref=e253]: Preview of the connected operating cockpit
        - generic [ref=e254]:
          - generic [ref=e255]:
            - generic [ref=e256]:
              - generic [ref=e257]:
                - generic [ref=e258]: Mind Map
                - generic [ref=e259]: Signals connect to decisions
              - img [ref=e260]
            - generic [ref=e262]:
              - generic [ref=e264]:
                - generic [ref=e265]:
                  - img [ref=e266]
                  - generic [ref=e271]: Segment
                - generic [ref=e272]: Founder-led B2B teams
              - generic [ref=e273]:
                - generic [ref=e274]:
                  - img [ref=e275]
                  - generic [ref=e277]: Pain
                - generic [ref=e278]: Prioritization chaos
              - generic [ref=e279]:
                - generic [ref=e280]:
                  - img [ref=e281]
                  - generic [ref=e285]: Evidence
                - generic [ref=e286]: 2 direct signals
              - generic [ref=e287]:
                - generic [ref=e288]:
                  - img [ref=e289]
                  - generic [ref=e293]: Value Zone
                - generic [ref=e294]: Pilot offer focus
          - generic [ref=e298]:
            - generic [ref=e300]:
              - img [ref=e302]
              - generic [ref=e304]:
                - generic [ref=e305]:
                  - heading "Venture State" [level=3] [ref=e306]
                  - generic [ref=e307]: Confidence 68%
                - paragraph [ref=e308]: Phase 4 is not just unlocked by form progress. It waits for enough validated market evidence.
            - generic [ref=e310]:
              - img [ref=e312]
              - generic [ref=e316]:
                - generic [ref=e317]:
                  - heading "Value Zone" [level=3] [ref=e318]
                  - generic [ref=e319]: Narrowing
                - paragraph [ref=e320]: Best customer cluster, urgent pain, WTP signal, and differentiation are scored together.
            - generic [ref=e322]:
              - img [ref=e324]
              - generic [ref=e327]:
                - generic [ref=e328]:
                  - heading "Outputs" [level=3] [ref=e329]
                  - generic [ref=e330]: Evidence-linked
                - paragraph [ref=e331]: Pitch, action plan, and recommendations must cite the venture state that produced them.
    - generic [ref=e333]:
      - generic [ref=e334]:
        - generic [ref=e335]:
          - img [ref=e336]
          - text: Impact awareness
        - heading "When the founder changes one input, the system shows the ripple." [level=2] [ref=e339]
        - paragraph [ref=e340]: "This is the emotional hook: the user feels the app thinking with them. Every update should explain what changed, what became stronger, and what is still blocked."
      - generic [ref=e341]:
        - generic [ref=e342]:
          - img [ref=e344]
          - generic [ref=e349]:
            - generic [ref=e350]: Step 1
            - generic [ref=e351]: You edit a customer segment or evidence record.
        - generic [ref=e352]:
          - img [ref=e354]
          - generic [ref=e358]:
            - generic [ref=e359]: Step 2
            - generic [ref=e360]: Dependent assumptions and gate rules recalculate.
        - generic [ref=e361]:
          - img [ref=e363]
          - generic [ref=e366]:
            - generic [ref=e367]: Step 3
            - generic [ref=e368]: The system explains which phase, value zone, or action changed.
        - generic [ref=e369]:
          - img [ref=e371]
          - generic [ref=e375]:
            - generic [ref=e376]: Step 4
            - generic [ref=e377]: Action Center promotes the next verified task.
    - generic [ref=e380]:
      - img [ref=e382]
      - heading "Build a venture that can prove itself." [level=2] [ref=e387]
      - paragraph [ref=e388]: Start with your current idea, then let evidence, gates, actions, and outputs converge into one operating system.
      - button "Start building" [ref=e390]:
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
  10 |   await expect(page.getByText(/Less static assessment/i)).toBeVisible()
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
> 37 |   await expect(page.getByText(/living company cockpit/i)).toBeVisible()
     |                                                           ^ Error: expect(locator).toBeVisible() failed
  38 | 
  39 |   await page.getByText('A preview of the cockpit users expect to enter.').scrollIntoViewIfNeeded()
  40 |   await expect(page.getByText('Venture ecosystem preview')).toBeVisible()
  41 | 
  42 |   const bodyWidth = await page.evaluate(() => document.documentElement.scrollWidth)
  43 |   expect(bodyWidth).toBeLessThanOrEqual(430)
  44 | })
  45 | 
```