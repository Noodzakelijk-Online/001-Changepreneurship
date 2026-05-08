# Instructions

- Following Playwright test failed.
- Explain why, be concise, respect Playwright best practices.
- Provide a snippet of code with the fix, if possible.

# Test info

- Name: smoke.spec.js >> @evidence evidence form UI — fills form and submits via browser
- Location: tests/smoke.spec.js:545:5

# Error details

```
Error: expect(locator).toBeVisible() failed

Locator: getByText('Evidence saved')
Expected: visible
Timeout: 10000ms
Error: element(s) not found

Call log:
  - Expect "toBeVisible" with timeout 10000ms
  - waiting for getByText('Evidence saved')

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
          - link "Assessment" [ref=e26] [cursor=pointer]:
            - /url: /assessment
            - img [ref=e28]
            - generic [ref=e31]: Assessment
          - link "Venture Profile" [ref=e32] [cursor=pointer]:
            - /url: /venture-profile
            - img [ref=e34]
            - generic [ref=e38]: Venture Profile
          - link "Strategy Engine" [ref=e39] [cursor=pointer]:
            - /url: /strategy-engine
            - img [ref=e41]
            - generic [ref=e43]: Strategy Engine
      - generic [ref=e44]:
        - paragraph [ref=e45]: Tools
        - generic [ref=e46]:
          - link "Action Center" [ref=e47] [cursor=pointer]:
            - /url: /action-center
            - img [ref=e49]
            - generic [ref=e51]: Action Center
          - link "Evidence Ledger" [ref=e52] [cursor=pointer]:
            - /url: /evidence-ledger
            - img [ref=e54]
            - generic [ref=e56]: Evidence Ledger
            - img [ref=e57]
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
      - generic [ref=e117]:
        - generic [ref=e118]:
          - img [ref=e120]
          - generic [ref=e122]:
            - heading "Evidence Ledger" [level=1] [ref=e123]
            - paragraph [ref=e124]: Track and validate your market evidence
        - generic [ref=e125]:
          - button "Refresh" [ref=e126]:
            - img [ref=e127]
          - button "Add Evidence" [ref=e132]:
            - img [ref=e133]
            - text: Add Evidence
      - generic [ref=e134]:
        - generic [ref=e135]:
          - generic [ref=e136]:
            - img [ref=e137]
            - generic [ref=e140]:
              - paragraph [ref=e141]: "36"
              - paragraph [ref=e142]: Total
          - generic [ref=e143]:
            - img [ref=e144]
            - generic [ref=e149]:
              - paragraph [ref=e150]: "0"
              - paragraph [ref=e151]: Direct/Behavioral
          - generic [ref=e152]:
            - img [ref=e153]
            - generic [ref=e155]:
              - paragraph [ref=e156]: "0"
              - paragraph [ref=e157]: Stale items
          - generic [ref=e158]:
            - img [ref=e159]
            - generic [ref=e161]:
              - paragraph [ref=e162]: "24"
              - paragraph [ref=e163]: Validated
        - generic [ref=e164]:
          - img [ref=e165]
          - generic [ref=e167]:
            - paragraph [ref=e168]: Phase 4 is blocked
            - paragraph [ref=e169]: You need at least 1 DIRECT or BEHAVIORAL evidence to unlock Business Pillars. AI research does not count. Add a customer interview, survey, or payment record.
        - generic [ref=e170]:
          - generic [ref=e171]:
            - generic [ref=e172]:
              - paragraph [ref=e173]: Evidence Quality
              - generic [ref=e174]:
                - generic [ref=e175]:
                  - generic [ref=e176]: Belief
                  - generic [ref=e178]: "0"
                - generic [ref=e179]:
                  - generic [ref=e180]: Opinion
                  - generic [ref=e182]: "0"
                - generic [ref=e183]:
                  - generic [ref=e184]: Desk Research
                  - generic [ref=e186]: "0"
                - generic [ref=e187]:
                  - generic [ref=e188]: AI Research
                  - generic [ref=e190]: "0"
                - generic [ref=e191]:
                  - generic [ref=e192]: Indirect
                  - generic [ref=e194]: "0"
                - generic [ref=e195]:
                  - generic [ref=e196]: Direct
                  - generic [ref=e198]: "0"
                - generic [ref=e199]:
                  - generic [ref=e200]: Behavioral
                  - generic [ref=e202]: "0"
            - generic [ref=e203]:
              - paragraph [ref=e204]: What's Missing
              - generic [ref=e205]:
                - generic [ref=e206]:
                  - img [ref=e207]
                  - paragraph [ref=e209]: Phase 4 is blocked. Conduct at least 1 customer interview or collect a direct market signal (survey, LOI, pre-order) to unlock it.
                - generic [ref=e210]:
                  - generic [ref=e211]:
                    - generic [ref=e212]: "Phase 4: Business Pillars"
                    - generic [ref=e213]: Hard Block
                  - paragraph [ref=e214]: Need 1 more direct evidence — Customer interview, survey, payment, LOI, or pilot
                  - paragraph [ref=e215]: "Current: 0 items, 0 direct"
                  - list [ref=e216]:
                    - listitem [ref=e217]:
                      - generic [ref=e218]: →
                      - text: At least 1 customer interview before Phase 4
                    - listitem [ref=e219]:
                      - generic [ref=e220]: →
                      - text: "Behavioral signal: pre-order, waiting list sign-up"
          - generic [ref=e221]:
            - generic [ref=e222]:
              - img [ref=e223]
              - combobox [ref=e225]:
                - option "All strengths" [selected]
                - option "Belief"
                - option "Opinion"
                - option "Desk Research"
                - option "AI Research"
                - option "Indirect"
                - option "Direct"
                - option "Behavioral"
              - combobox [ref=e226]:
                - option "All phases" [selected]
                - option "Phase 1"
                - option "Phase 2"
                - option "Phase 3"
                - option "Phase 4"
                - option "Phase 5"
                - option "Phase 6"
                - option "Phase 7"
              - generic [ref=e227]: 36 results
            - generic [ref=e228]:
              - generic [ref=e230]:
                - generic [ref=e231]:
                  - generic [ref=e232]:
                    - generic [ref=e233]: Direct
                    - generic [ref=e234]: Customer Interview
                    - generic [ref=e235]: Phase 3
                  - paragraph [ref=e236]: "Playwright UI test: customer confirmed pain point in 20-min call"
                - generic [ref=e237]:
                  - paragraph [ref=e238]: 2026-05-07
                  - button "Validate" [ref=e239]:
                    - img [ref=e240]
                    - text: Validate
              - generic [ref=e243]:
                - generic [ref=e244]:
                  - generic [ref=e245]:
                    - generic [ref=e246]: Direct
                    - generic [ref=e247]: Customer Interview
                    - generic [ref=e248]: Phase 3
                  - paragraph [ref=e249]: "Playwright UI test: customer confirmed pain point in 20-min call"
                - generic [ref=e250]:
                  - paragraph [ref=e251]: 2026-05-07
                  - button "Validate" [ref=e252]:
                    - img [ref=e253]
                    - text: Validate
              - generic [ref=e256]:
                - generic [ref=e257]:
                  - generic [ref=e258]:
                    - generic [ref=e259]: Direct
                    - generic [ref=e260]: Customer Interview
                    - generic [ref=e261]: Phase 3
                    - generic [ref=e262]:
                      - img [ref=e263]
                      - text: Validated
                  - paragraph [ref=e265]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e267]: 2026-05-07
              - generic [ref=e269]:
                - generic [ref=e270]:
                  - generic [ref=e271]:
                    - generic [ref=e272]: Direct
                    - generic [ref=e273]: Customer Interview
                    - generic [ref=e274]: Phase 3
                  - paragraph [ref=e275]: Playwright e2e evidence 1778176102732
                - generic [ref=e276]:
                  - paragraph [ref=e277]: 2026-05-07
                  - button "Validate" [ref=e278]:
                    - img [ref=e279]
                    - text: Validate
              - generic [ref=e282]:
                - generic [ref=e283]:
                  - generic [ref=e284]:
                    - generic [ref=e285]: Direct
                    - generic [ref=e286]: Customer Interview
                    - generic [ref=e287]: Phase 3
                    - generic [ref=e288]:
                      - img [ref=e289]
                      - text: Validated
                  - paragraph [ref=e291]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e293]: 2026-05-07
              - generic [ref=e295]:
                - generic [ref=e296]:
                  - generic [ref=e297]:
                    - generic [ref=e298]: Direct
                    - generic [ref=e299]: Customer Interview
                    - generic [ref=e300]: Phase 3
                  - paragraph [ref=e301]: Playwright e2e evidence 1778176021026
                - generic [ref=e302]:
                  - paragraph [ref=e303]: 2026-05-07
                  - button "Validate" [ref=e304]:
                    - img [ref=e305]
                    - text: Validate
              - generic [ref=e308]:
                - generic [ref=e309]:
                  - generic [ref=e310]:
                    - generic [ref=e311]: Direct
                    - generic [ref=e312]: Customer Interview
                    - generic [ref=e313]: Phase 3
                  - paragraph [ref=e314]: Playwright e2e evidence 1778175960898
                - generic [ref=e315]:
                  - paragraph [ref=e316]: 2026-05-07
                  - button "Validate" [ref=e317]:
                    - img [ref=e318]
                    - text: Validate
              - generic [ref=e321]:
                - generic [ref=e322]:
                  - generic [ref=e323]:
                    - generic [ref=e324]: Direct
                    - generic [ref=e325]: Customer Interview
                    - generic [ref=e326]: Phase 3
                    - generic [ref=e327]:
                      - img [ref=e328]
                      - text: Validated
                  - paragraph [ref=e330]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e332]: 2026-05-07
              - generic [ref=e334]:
                - generic [ref=e335]:
                  - generic [ref=e336]:
                    - generic [ref=e337]: Direct
                    - generic [ref=e338]: Customer Interview
                    - generic [ref=e339]: Phase 3
                    - generic [ref=e340]:
                      - img [ref=e341]
                      - text: Validated
                  - paragraph [ref=e343]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e345]: 2026-05-07
              - generic [ref=e347]:
                - generic [ref=e348]:
                  - generic [ref=e349]:
                    - generic [ref=e350]: Direct
                    - generic [ref=e351]: Customer Interview
                    - generic [ref=e352]: Phase 3
                  - paragraph [ref=e353]: Playwright e2e evidence 1778175175986
                - generic [ref=e354]:
                  - paragraph [ref=e355]: 2026-05-07
                  - button "Validate" [ref=e356]:
                    - img [ref=e357]
                    - text: Validate
              - generic [ref=e360]:
                - generic [ref=e361]:
                  - generic [ref=e362]:
                    - generic [ref=e363]: Direct
                    - generic [ref=e364]: Customer Interview
                    - generic [ref=e365]: Phase 3
                    - generic [ref=e366]:
                      - img [ref=e367]
                      - text: Validated
                  - paragraph [ref=e369]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e371]: 2026-05-07
              - generic [ref=e373]:
                - generic [ref=e374]:
                  - generic [ref=e375]:
                    - generic [ref=e376]: Direct
                    - generic [ref=e377]: Customer Interview
                    - generic [ref=e378]: Phase 3
                  - paragraph [ref=e379]: Playwright e2e evidence 1778174856567
                - generic [ref=e380]:
                  - paragraph [ref=e381]: 2026-05-07
                  - button "Validate" [ref=e382]:
                    - img [ref=e383]
                    - text: Validate
              - generic [ref=e386]:
                - generic [ref=e387]:
                  - generic [ref=e388]:
                    - generic [ref=e389]: Direct
                    - generic [ref=e390]: Customer Interview
                    - generic [ref=e391]: Phase 3
                    - generic [ref=e392]:
                      - img [ref=e393]
                      - text: Validated
                  - paragraph [ref=e395]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e397]: 2026-05-07
              - generic [ref=e399]:
                - generic [ref=e400]:
                  - generic [ref=e401]:
                    - generic [ref=e402]: Direct
                    - generic [ref=e403]: Customer Interview
                    - generic [ref=e404]: Phase 3
                  - paragraph [ref=e405]: Playwright e2e evidence 1778174723870
                - generic [ref=e406]:
                  - paragraph [ref=e407]: 2026-05-07
                  - button "Validate" [ref=e408]:
                    - img [ref=e409]
                    - text: Validate
              - generic [ref=e412]:
                - generic [ref=e413]:
                  - generic [ref=e414]:
                    - generic [ref=e415]: Direct
                    - generic [ref=e416]: Customer Interview
                    - generic [ref=e417]: Phase 3
                  - paragraph [ref=e418]: Playwright e2e evidence 1778174722320
                - generic [ref=e419]:
                  - paragraph [ref=e420]: 2026-05-07
                  - button "Validate" [ref=e421]:
                    - img [ref=e422]
                    - text: Validate
              - generic [ref=e425]:
                - generic [ref=e426]:
                  - generic [ref=e427]:
                    - generic [ref=e428]: Direct
                    - generic [ref=e429]: Customer Interview
                    - generic [ref=e430]: Phase 3
                    - generic [ref=e431]:
                      - img [ref=e432]
                      - text: Validated
                  - paragraph [ref=e434]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e436]: 2026-05-07
              - generic [ref=e438]:
                - generic [ref=e439]:
                  - generic [ref=e440]:
                    - generic [ref=e441]: Direct
                    - generic [ref=e442]: Customer Interview
                    - generic [ref=e443]: Phase 3
                  - paragraph [ref=e444]: Playwright e2e evidence 1778174635240
                - generic [ref=e445]:
                  - paragraph [ref=e446]: 2026-05-07
                  - button "Validate" [ref=e447]:
                    - img [ref=e448]
                    - text: Validate
              - generic [ref=e451]:
                - generic [ref=e452]:
                  - generic [ref=e453]:
                    - generic [ref=e454]: Direct
                    - generic [ref=e455]: Customer Interview
                    - generic [ref=e456]: Phase 3
                  - paragraph [ref=e457]: Playwright e2e evidence 1778174633546
                - generic [ref=e458]:
                  - paragraph [ref=e459]: 2026-05-07
                  - button "Validate" [ref=e460]:
                    - img [ref=e461]
                    - text: Validate
              - generic [ref=e464]:
                - generic [ref=e465]:
                  - generic [ref=e466]:
                    - generic [ref=e467]: Direct
                    - generic [ref=e468]: Customer Interview
                    - generic [ref=e469]: Phase 3
                    - generic [ref=e470]:
                      - img [ref=e471]
                      - text: Validated
                  - paragraph [ref=e473]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e475]: 2026-05-07
              - generic [ref=e477]:
                - generic [ref=e478]:
                  - generic [ref=e479]:
                    - generic [ref=e480]: Direct
                    - generic [ref=e481]: Customer Interview
                    - generic [ref=e482]: Phase 3
                    - generic [ref=e483]:
                      - img [ref=e484]
                      - text: Validated
                  - paragraph [ref=e486]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e488]: 2026-05-07
              - generic [ref=e490]:
                - generic [ref=e491]:
                  - generic [ref=e492]:
                    - generic [ref=e493]: Direct
                    - generic [ref=e494]: Customer Interview
                    - generic [ref=e495]: Phase 3
                    - generic [ref=e496]:
                      - img [ref=e497]
                      - text: Validated
                  - paragraph [ref=e499]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e501]: 2026-05-07
              - generic [ref=e503]:
                - generic [ref=e504]:
                  - generic [ref=e505]:
                    - generic [ref=e506]: Direct
                    - generic [ref=e507]: Customer Interview
                    - generic [ref=e508]: Phase 3
                    - generic [ref=e509]:
                      - img [ref=e510]
                      - text: Validated
                  - paragraph [ref=e512]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e514]: 2026-05-07
              - generic [ref=e516]:
                - generic [ref=e517]:
                  - generic [ref=e518]:
                    - generic [ref=e519]: Direct
                    - generic [ref=e520]: Customer Interview
                    - generic [ref=e521]: Phase 3
                    - generic [ref=e522]:
                      - img [ref=e523]
                      - text: Validated
                  - paragraph [ref=e525]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e527]: 2026-05-07
              - generic [ref=e529]:
                - generic [ref=e530]:
                  - generic [ref=e531]:
                    - generic [ref=e532]: Direct
                    - generic [ref=e533]: Customer Interview
                    - generic [ref=e534]: Phase 3
                    - generic [ref=e535]:
                      - img [ref=e536]
                      - text: Validated
                  - paragraph [ref=e538]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e540]: 2026-05-07
              - generic [ref=e542]:
                - generic [ref=e543]:
                  - generic [ref=e544]:
                    - generic [ref=e545]: Direct
                    - generic [ref=e546]: Customer Interview
                    - generic [ref=e547]: Phase 3
                    - generic [ref=e548]:
                      - img [ref=e549]
                      - text: Validated
                  - paragraph [ref=e551]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e553]: 2026-05-07
              - generic [ref=e555]:
                - generic [ref=e556]:
                  - generic [ref=e557]:
                    - generic [ref=e558]: Direct
                    - generic [ref=e559]: Customer Interview
                    - generic [ref=e560]: Phase 3
                    - generic [ref=e561]:
                      - img [ref=e562]
                      - text: Validated
                  - paragraph [ref=e564]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e566]: 2026-05-07
              - generic [ref=e568]:
                - generic [ref=e569]:
                  - generic [ref=e570]:
                    - generic [ref=e571]: Direct
                    - generic [ref=e572]: Customer Interview
                    - generic [ref=e573]: Phase 3
                    - generic [ref=e574]:
                      - img [ref=e575]
                      - text: Validated
                  - paragraph [ref=e577]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e579]: 2026-05-07
              - generic [ref=e581]:
                - generic [ref=e582]:
                  - generic [ref=e583]:
                    - generic [ref=e584]: Direct
                    - generic [ref=e585]: Customer Interview
                    - generic [ref=e586]: Phase 3
                    - generic [ref=e587]:
                      - img [ref=e588]
                      - text: Validated
                  - paragraph [ref=e590]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e592]: 2026-05-07
              - generic [ref=e594]:
                - generic [ref=e595]:
                  - generic [ref=e596]:
                    - generic [ref=e597]: Direct
                    - generic [ref=e598]: Customer Interview
                    - generic [ref=e599]: Phase 3
                    - generic [ref=e600]:
                      - img [ref=e601]
                      - text: Validated
                  - paragraph [ref=e603]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e605]: 2026-05-07
              - generic [ref=e607]:
                - generic [ref=e608]:
                  - generic [ref=e609]:
                    - generic [ref=e610]: Direct
                    - generic [ref=e611]: Customer Interview
                    - generic [ref=e612]: Phase 3
                    - generic [ref=e613]:
                      - img [ref=e614]
                      - text: Validated
                  - paragraph [ref=e616]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e618]: 2026-05-07
              - generic [ref=e620]:
                - generic [ref=e621]:
                  - generic [ref=e622]:
                    - generic [ref=e623]: Direct
                    - generic [ref=e624]: Customer Interview
                    - generic [ref=e625]: Phase 3
                    - generic [ref=e626]:
                      - img [ref=e627]
                      - text: Validated
                  - paragraph [ref=e629]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e631]: 2026-05-07
              - generic [ref=e633]:
                - generic [ref=e634]:
                  - generic [ref=e635]:
                    - generic [ref=e636]: Direct
                    - generic [ref=e637]: Customer Interview
                    - generic [ref=e638]: Phase 3
                    - generic [ref=e639]:
                      - img [ref=e640]
                      - text: Validated
                  - paragraph [ref=e642]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e644]: 2026-05-07
              - generic [ref=e646]:
                - generic [ref=e647]:
                  - generic [ref=e648]:
                    - generic [ref=e649]: Direct
                    - generic [ref=e650]: Customer Interview
                    - generic [ref=e651]: Phase 3
                    - generic [ref=e652]:
                      - img [ref=e653]
                      - text: Validated
                  - paragraph [ref=e655]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e657]: 2026-05-07
              - generic [ref=e659]:
                - generic [ref=e660]:
                  - generic [ref=e661]:
                    - generic [ref=e662]: Direct
                    - generic [ref=e663]: Customer Interview
                    - generic [ref=e664]: Phase 3
                    - generic [ref=e665]:
                      - img [ref=e666]
                      - text: Validated
                  - paragraph [ref=e668]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e670]: 2026-05-07
              - generic [ref=e672]:
                - generic [ref=e673]:
                  - generic [ref=e674]:
                    - generic [ref=e675]: Direct
                    - generic [ref=e676]: Customer Interview
                    - generic [ref=e677]: Phase 3
                    - generic [ref=e678]:
                      - img [ref=e679]
                      - text: Validated
                  - paragraph [ref=e681]: "Playwright test: 30-min call confirming pain point"
                - paragraph [ref=e683]: 2026-05-07
              - generic [ref=e685]:
                - generic [ref=e686]:
                  - generic [ref=e687]:
                    - generic [ref=e688]: Direct
                    - generic [ref=e689]: Customer Interview
                    - generic [ref=e690]: Phase 3
                  - paragraph [ref=e691]: 30-min call with Maria, confirmed pain point about X
                - generic [ref=e692]:
                  - paragraph [ref=e693]: 2026-05-07
                  - button "Validate" [ref=e694]:
                    - img [ref=e695]
                    - text: Validate
```

# Test source

```ts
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
  504 |       strength: 'DIRECT',
  505 |       description: 'Playwright test: 30-min call confirming pain point',
  506 |       phase: 3,
  507 |     },
  508 |   })
  509 |   expect(addResp.ok()).toBeTruthy()
  510 |   const addBody = await addResp.json()
  511 |   expect(addBody.entry).toBeDefined()
  512 |   expect(addBody.entry.id).toBeDefined()
  513 |   expect(addBody.entry.strength).toBe('DIRECT')
  514 |   expect(addBody.strength_feedback).toBeTruthy()
  515 |   expect(addBody.changes_decision).toBeDefined()
  516 |   const entryId = addBody.entry.id
  517 | 
  518 |   // 4. GET /api/v1/evidence — newly added entry should appear
  519 |   const listResp2 = await request.get(`${BASE}/api/v1/evidence`, {
  520 |     headers: { Authorization: `Bearer ${token}` },
  521 |   })
  522 |   const listBody2 = await listResp2.json()
  523 |   const found = listBody2.entries.some(e => e.id === entryId)
  524 |   expect(found, 'Newly added entry should appear in list').toBe(true)
  525 | 
  526 |   // 5. POST /api/v1/evidence/<id>/validate
  527 |   const validateResp = await request.post(`${BASE}/api/v1/evidence/${entryId}/validate`, {
  528 |     headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
  529 |     data: { validated_by: 'Playwright test mentor' },
  530 |   })
  531 |   expect(validateResp.ok()).toBeTruthy()
  532 |   const validateBody = await validateResp.json()
  533 |   expect(validateBody.entry.externally_validated).toBe(true)
  534 |   expect(validateBody.entry.validated_by).toBe('Playwright test mentor')
  535 | 
  536 |   // 6. UI: /evidence-ledger page renders
  537 |   await page.goto('/evidence-ledger')
  538 |   await page.waitForLoadState('networkidle')
  539 |   await expect(page.getByRole('heading', { name: 'Evidence Ledger' })).toBeVisible({ timeout: 8_000 })
  540 |   // Stats row should show at least 1 total
  541 |   await expect(page.getByText(/Total/i).first()).toBeVisible({ timeout: 5_000 })
  542 | })
  543 | 
  544 | // ─── P0-4: Evidence form UI submit ───────────────────────────────────────────
  545 | test('@evidence evidence form UI — fills form and submits via browser', async ({ page }) => {
  546 |   await login(page)
  547 |   await page.goto('/evidence-ledger')
  548 |   await page.waitForLoadState('networkidle')
  549 | 
  550 |   // Read total count before adding
  551 |   await expect(page.getByText(/Total/i).first()).toBeVisible({ timeout: 8_000 })
  552 |   const beforeStat = await page.locator('.text-lg.font-bold').first().textContent()
  553 |   const beforeCount = parseInt(beforeStat || '0', 10)
  554 | 
  555 |   // Open add form (header button)
  556 |   await page.getByRole('button', { name: 'Add Evidence' }).first().click()
  557 |   await expect(page.getByRole('heading', { name: 'Add New Evidence' })).toBeVisible({ timeout: 5_000 })
  558 | 
  559 |   // Select evidence type (first <select> in the form)
  560 |   const typeSelect = page.locator('form select').first()
  561 |   await typeSelect.selectOption('customer_interview')
  562 | 
  563 |   // Select strength (second <select> in the form)
  564 |   const strengthSelect = page.locator('form select').nth(1)
  565 |   await strengthSelect.selectOption('DIRECT')
  566 | 
  567 |   // Fill description (textarea)
  568 |   await page.locator('form textarea').fill('Playwright UI test: customer confirmed pain point in 20-min call')
  569 | 
  570 |   // Set phase (number input)
  571 |   await page.locator('form input[type="number"]').fill('3')
  572 | 
  573 |   // Submit — the submit button inside the form
  574 |   await page.locator('form button[type="submit"]').click()
  575 | 
  576 |   // Expect success feedback
> 577 |   await expect(page.getByText('Evidence saved')).toBeVisible({ timeout: 10_000 })
      |                                                  ^ Error: expect(locator).toBeVisible() failed
  578 | 
  579 |   // Form should close after submit (onAdded closes it)
  580 |   await expect(page.getByRole('heading', { name: 'Add New Evidence' })).not.toBeVisible({ timeout: 5_000 })
  581 | 
  582 |   // Total count should have increased
  583 |   await page.waitForTimeout(1_500) // allow list to reload
  584 |   const afterStat = await page.locator('.text-lg.font-bold').first().textContent()
  585 |   const afterCount = parseInt(afterStat || '0', 10)
  586 |   expect(afterCount).toBeGreaterThan(beforeCount)
  587 | })
  588 | // ─── Sprint E4: Evidence-Based Phase Gates ────────────────────────────────────
  589 | test('@gates phase gate evaluator — demo_full open, fresh user blocked', async ({ page, request }) => {
  590 |   // ── 1. demo_full: all phases open/completed, Phase 4 not locked ────────────
  591 |   await login(page)
  592 |   await page.goto('/dashboard')
  593 |   await page.waitForLoadState('networkidle')
  594 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  595 |   expect(token).toBeTruthy()
  596 | 
  597 |   const stateResp = await request.get(`${BASE}/api/v1/venture/state/refresh`, {
  598 |     method: 'POST',
  599 |     headers: { Authorization: `Bearer ${token}` },
  600 |   })
  601 |   // state/refresh is POST — get fresh state for assertions
  602 |   const freshResp = await request.post(`${BASE}/api/v1/venture/state/refresh`, {
  603 |     headers: { Authorization: `Bearer ${token}` },
  604 |   })
  605 |   expect(freshResp.ok()).toBeTruthy()
  606 |   const state = await freshResp.json()
  607 |   const vs = state.venture_state
  608 | 
  609 |   // All phases should be COMPLETED for demo_full
  610 |   const gates = vs.phase_gates
  611 |   expect(gates).toBeDefined()
  612 |   expect(gates.business_pillars.locked).toBe(false)       // Phase 4 not locked
  613 |   expect(gates.business_pillars.status).toBe('COMPLETED') // already completed
  614 |   expect(gates.product_concept_testing.locked).toBe(false) // Phase 5 not locked
  615 |   expect(gates.business_development.locked).toBe(false)    // Phase 6 not locked
  616 |   expect(gates.business_prototype_testing.locked).toBe(false) // Phase 7 not locked
  617 | 
  618 |   // Deliverables should reflect APPROVED status (Phase 5/6 gates depend on this)
  619 |   const deliverables = vs.deliverables
  620 |   expect(deliverables.phase_4.status).toBe('APPROVED') // Phase 5 gate satisfied
  621 |   expect(deliverables.phase_5.status).toBe('APPROVED') // Phase 6 gate satisfied
  622 |   expect(deliverables.phase_6.status).toBe('APPROVED') // Phase 7 gate satisfied
  623 | 
  624 |   // Evidence gate is evaluated even for completed phases —
  625 |   // missing_evidence may list Phase 4 HARD_BLOCK but the gate doesn't fire
  626 |   // because Phase 4 is already_completed. The evaluator output is correct.
  627 |   // (Evidence was added in Sprint E3 @evidence test, so may or may not be missing.)
  628 | 
  629 |   // ── 2. Fresh user: Phase 4 locked ──────────────────────────────────────────
  630 |   // Register a throwaway user and verify Phase 4 is locked
  631 |   const rand = Date.now()
  632 |   const regResp = await request.post(`${BASE}/api/auth/register`, {
  633 |     headers: { 'Content-Type': 'application/json' },
  634 |     data: {
  635 |       username: `gatetest_${rand}`,
  636 |       email: `gatetest_${rand}@test.invalid`,
  637 |       password: 'GateTest2024!',
  638 |       full_name: 'Gate Test User',
  639 |     },
  640 |   })
  641 |   expect(regResp.ok()).toBeTruthy()
  642 |   const regBody = await regResp.json()
  643 |   const freshToken = regBody.session_token
  644 |   expect(freshToken).toBeTruthy()
  645 | 
  646 |   const freshStateResp = await request.get(`${BASE}/api/v1/venture/state`, {
  647 |     headers: { Authorization: `Bearer ${freshToken}` },
  648 |   })
  649 |   expect(freshStateResp.ok()).toBeTruthy()
  650 |   const freshState = await freshStateResp.json()
  651 |   const freshGates = freshState.venture_state.phase_gates
  652 | 
  653 |   // For a brand-new user: Phase 4 must be locked (sequential gate: Phase 3 not complete)
  654 |   expect(freshGates.business_pillars.locked).toBe(true)
  655 |   expect(typeof freshGates.business_pillars.lock_reason).toBe('string')
  656 |   expect(freshGates.business_pillars.unlock_conditions).toBeDefined()
  657 | 
  658 |   // Phase 1 must be accessible (always unlocked)
  659 |   expect(freshGates.self_discovery.locked).toBe(false)
  660 | })
  661 | 
  662 | test('@venture-ctx venture state context — demo_full sees all phases unlocked', async ({ page, request }) => {
  663 |   await login(page)
  664 |   const token = await page.evaluate(() => sessionStorage.getItem('changepreneurship_session_token'))
  665 |   expect(token).toBeTruthy()
  666 | 
  667 |   // Venture state endpoint should return all phase_gates
  668 |   const resp = await request.get(`${BASE}/api/v1/venture/state`, {
  669 |     headers: { Authorization: `Bearer ${token}` },
  670 |   })
  671 |   expect(resp.ok()).toBeTruthy()
  672 |   const body = await resp.json()
  673 |   const gates = body.venture_state.phase_gates
  674 |   expect(gates).toBeDefined()
  675 |   // demo_full: all 7 phases accessible — none locked for completed user
  676 |   expect(gates.self_discovery.locked).toBe(false)
  677 |   expect(gates.idea_discovery.locked).toBe(false)
```