# Guided product experience — 12 September 2026

For the later public privacy entry, actual first-value journey, responsive
sign-out/sign-in recovery and containing-candidate checks, see
[the 2026-09-19 release-plan entry](PRODUCT_RELEASE_PLAN.md#completion-work-and-verified-boundary--2026-09-19).
The original overhaul evidence below retains its own dated verification boundary.

## Objective

Redesign the whole Changepreneurship experience: public website and sign-in,
first-session introduction, overview, seven-stage journey, components, actions
and evidence, supporting tools, team and account pages, and document hub.
Frameworks remain inside the Brain. Founders see outcomes, context, decisions,
evidence, and one relevant next step. No new provider or payment behavior.

## Selected visual direction

Agent-selected design reference (no user approval claim):
`exec-260e5772-b036-4f93-9f1c-d2a61cdd1c1e.png` in the task's generated-images
directory. Guided, component, and public-page companion references extend it.

- Canvas: cool gray `#f5f7f9`, surfaces: true white `#ffffff`.
- Ink: navy `#15313c`; muted text: `#536775`; primary teal: `#087f75`.
- Lines: `#dce5e9`; selected: `#e7f5f2`; warning/danger remain distinct.
- Segoe UI/system sans; readable 15–16px body, 13px supporting controls,
  36–40px desktop page heading. No decorative gradients or glow effects.
- 248px white navigation rail, 64px workspace header, 32–40px content gutters.
- Four primary tasks: Overview, My journey, Components, Actions & evidence.
  Supporting tools are disclosed on demand; every existing route stays reachable.
- Solid navy next-step panel, white/teal CTA; lists and timelines instead of
  nested card grids. Lucide outline icons at 18–20px, stroke width 1.8.
- Primary buttons and form fields at least 44px high; explicit labels, focus rings,
  keyboard/mobile navigation, reduced-motion support and honest save states.

## Composition and copy contract

Dashboard: workspace breadcrumb; language and notifications; “Jouw venture,
stap voor stap.”; supporting line; refresh/export; authoritative next step;
always-visible safety notices; route timeline; links to profile, components,
actions/evidence; secondary details collapsed. The initial design's example
next-action text is replaced by canonical server data when present. Empty or
failed state is never fabricated into a recommendation.

Journey: ordered stages and outcomes, one current question, optional context,
Back/Next, visible save/retry status. Onboarding: welcome, starting point,
questions, review; answers remain editable before the real final save.

Builder: component selection, focused inputs, review. Foundations and coverage
remain accessible without dominating the default view. Preserve unsaved drafts
when changing components and retain version conflicts.

Public site retains the existing truthful motto/copy and working auth actions.
Its connected-component graphic remains native interactive SVG/HTML. No new
imagery assets are needed. English equivalents, live venture data, necessary
safety notices, non-production labels and export are intentional additions to
the Dutch reference. No invented score or “success probability” in the overview.

## Invariants

- Auth, onboarding authority, invitation/resource routing, owner boundaries,
  privacy and credits are unchanged.
- Only canonical VALIDATED_COMPLETE is completion. Drafts and locked stages
  stay visibly different. Phase access is not derived from UI progress.
- Keep completePhase, save coordinator, revision fences, base_version/409,
  explicit approval, provider pricing and consent requirements.
- No product database, real account, permissions, deployment, commit or push
  is changed as part of visual implementation or local QA.

## Implemented experience

- Public website, standalone sign-in, registration dialog, document hub and
  authenticated workspace use the same white/navy/teal system. Existing SVG
  component interactions and truthful FAQ remain functional.
- The workspace has four primary destinations, contextual account/action tabs,
  optional supporting tools, a keyboard-accessible mobile menu, and route focus.
- The dashboard gives one canonical next action and a seven-stage route. Draft,
  validated, locked and needs-review states remain distinct. Real safety warnings
  remain available; ordinary future-stage prerequisites are not crisis banners.
- First-run intake is four clear steps with seven questions, review/edit and one
  final save. Fresh users no longer skip intake because later stages are locked.
- Assessments show one question at a time, clear previous/next controls, section
  progress and save status. Mobile matrices use stacked labeled rating groups;
  ranking supports keyboard controls. All 37 section titles and 22 jargon-heavy
  prompts have a human EN/NL presentation layer without changing answer contracts.
- Automatically inferred founder categories and rule-based match scores are
  optional explanations, not primary instructions or success predictions.
- The component workspace focuses on one component, with separate connections
  and foundations. Independent drafts survive switching. Reloads affect only the
  selected item, failed saves preserve inputs, and version conflicts stay visible.
- Internal navigation, browser Back and deliberate sign-out respect unsaved-work
  confirmation. An in-flight operation cannot offer a discard-and-leave action.
- AI analysis starts only after an explicit request, with the existing consent,
  usage balance and provider-error boundaries. Visiting professional guidance no
  longer creates an action automatically; failed evidence saves never say saved.
- Secondary pages inherit the same readable palette and layout. Missing accessible
  names, nested buttons, mobile refresh controls and page headings found in QA
  were corrected. Runway inputs require explicit values and retain failed edits.

### Incidental issues corrected during the overhaul

The Phase 2–4 progress effects could repeatedly update their own context when a
callback identity changed. Progress is now derived and dispatched only when it
actually differs. A delayed canonical gate refresh can now reopen the requested
phase after completion; this does not grant access from client-side progress.

The legacy `/profile` form claimed to save personal fields that the existing
assessment-profile endpoint did not accept. It is replaced by real account
details and the existing account-settings route, while optional CV import and
its persisted analysis remain available. Existing in-memory notes are retained
read-only and explicitly labeled as session notes, not saved account data. No
personal-data schema or permission was added. CV-import feedback no longer
directs the founder to a nonexistent extra Save Changes step.

## Concept-to-render fidelity ledger

The reference images and native browser renders were inspected together. These
are agent-selected direction references, not user-approved final mockups.

| Comparison | Implemented render / deliberate adjustment |
| --- | --- |
| Composition | White navigation rail, calm gray canvas, generous workspace gutter, solid navy next-step block and two-column route/link composition; stacks on mobile. |
| Navigation | Four primary tasks and optional tools match the reference. Real team, account, privacy, billing and support destinations are preserved. |
| Color | Navy `#15313c`, teal `#087f75`, white surfaces, muted slate text and subtle borders. Warning/error colors retain meaning. |
| Typography | Segoe UI/system sans, distinct page/question headings, readable form text. Chromium platform-font inspection confirmed Segoe UI for dashboard paragraphs, not just the declared CSS family. |
| Spacing and controls | Consistent field/button spacing, prominent 44px-or-larger primary controls and visible focus. Native viewport captures were used without scaling a desktop screenshot into a mobile mockup. |
| Icons and brand | Native arrow brand tile and Lucide outline icons. No image of a UI is used as a functioning interface. |
| Guided question layout | Desktop section rail plus one focused question; native mobile section picker, seven correctly numbered stages and stacked matrices. |
| Components | Search/area selector and focused input area match the reference. Actual component names, ownership controls, evidence requirements and version errors replace invented example state. |
| Public website | Exact motto and truthful Dutch product copy; real interactive SVG rather than a static image. The native interactive diagram includes explanatory detail below the selected node. |
| Safety and state | Real canonical advice, incomplete states, warning details, explicit AI request, and non-production banner intentionally take precedence over the clean example content. |

### Above-the-fold copy comparison

- Dashboard heading keeps “Jouw venture, stap voor stap.” / “Your venture, step
  by step.” The reference's example starting-point action is replaced by the
  actual server next action; a completed QA fixture therefore shows an operating
  plan action rather than a fabricated first-run prompt.
- Builder keeps “Bouw aan je venture.” / “Build your venture.” and the one-component
  subtitle. Its fields and component names come from the actual catalogue.
- Public hero keeps “Venture-building simplified.” and the founder-control message.
- Intake and assessment questions use actual saved contracts and counts. The
  reference's example six-question flow is not imposed on the real 7-question
  intake or 11-question first-stage profile.
- No password-reset link, public template catalogue, fake metrics, or automatic
  saving claim was added just because it appeared in a generated reference.

## Verification record

Verification uses a dedicated non-production Docker stack and disposable founder
accounts. The frontend is on `127.0.0.1:5184`; its explicit API proxy targets
`127.0.0.1:5190`. Port 5000 belongs to an unrelated application and was not used.
No real document catalogue, provider keys, Stripe keys or external-action worker
are mounted. Real persistence tests and explicitly mocked failure tests are
distinguished in the records.

- Full frontend ESLint: passed, no warnings or errors.
- Frontend Node tests: **264 passed, 0 failed, 0 skipped** in the latest run.
- Production build: passed, **1910 modules**, 20.64 seconds. The final build is
  outside the Git tree in the task's `production-build` output folder.
- The build still reports a **571KB minified / 175KB gzip main bundle** warning.
  It is recorded, not hidden by raising the warning threshold.
- Final frozen-source browser suites: **70 passed** across the selected suites
  below. Repeated runs of the same scenarios are not counted again.

| Browser suite | Passed | Verified scope |
| --- | ---: | --- |
| Authentication and public website | 21 | Desktop/mobile entry points, EN/NL sign-in, modal transitions, retained failed input and working public interactions. |
| Route inventory, failure states and font | 8 | 58 routes at each of 1440px and 390px: 116 visits, plus focused failure/retry checks and the actual rendered Segoe UI font. |
| Existing read-only smoke tests | 7 | Existing authenticated overview, action and journey contracts. |
| Existing component/foundation regressions | 28 | Persisted component inputs, evidence and foundation contracts, including first-edit preservation. |
| Focused component experience | 2 | Desktop/mobile independent drafts, real version conflicts, selected-item reload, navigation and cancelled sign-out. |
| Synthetic document hub | 2 | Desktop/mobile catalogue presentation and fail-closed reload; not live private-document access. |
| Guided first-run journey | 2 | Desktop/mobile real intake and Phase 1 save/retry, delayed server unlock, Phase 2 draft persistence, and locked Phase 3. |

The route inventory recorded no unexpected browser exceptions, console errors,
API failures, horizontal overflow, missing headings, or unlabeled buttons. Known
responses for inaccessible resources, an inapplicable closure plan, and an absent
legacy profile were explicitly checked rather than silently ignored. Secondary
compact controls are inventoried; this is not a blanket 44px-target certification.

The final guided evidence run passed 2/2 in 20.7 seconds with zero retries or
skips. An earlier mobile timeout during concurrent browser work is preserved;
its exact cause is unknown. Two unchanged serial runs subsequently passed with
the same timeouts and assertions. All six routing requests in the final run
returned 200. Successful reruns are not proof of the earlier failure's cause.

### Local evidence locations

Artifacts are outside Git under the task workspace's
`outputs/ux-overhaul-20260912/`. They are synthetic QA evidence, not production
customer records. Relevant configurations and results:

- `auth-playwright.config.mjs`, `auth-final-results/` and public-site captures.
- `guided-playwright.config.mjs`, `guided-final-evidence/`,
  `guided-browser-report.json`, and `guided-qa-report.md`; earlier evidence and
  the transient failure remain in `guided-test-results/` and `guided-serial-retest/`.
- `component-playwright.config.mjs`, `component-test-results/`.
- `legacy-component-playwright.config.mjs` for the 28 existing regression checks.
- `resource-playwright.config.mjs`, `resource-test-results/` for explicitly
  synthetic catalogue responses.
- `route-playwright.config.mjs`, `route-audit-report.json`, `route-final-results/`.
- `smoke-playwright.config.mjs` for the read-only existing smoke subset.

The new regression specifications live in `playwright/tests/`. The standalone
local configurations avoid the existing shared `/tmp` token setup. The normal
in-app browser was used for manual interaction; its native capture returned
tiled/incorrectly sized frames on this machine, so visual proof uses the normal
Playwright test runner's native 1440×1000 and 390×844 viewport screenshots.

The main implementation review also inspected the final guided intake desktop
and stacked mobile matrix captures against the generated guided reference.
Actual counts, truthful save status, native mobile controls and the visible
non-production banner are intentional differences, as recorded above.

### Separate backend follow-ups observed during QA

Update 13 September: the follow-ups below and related readiness/persistence
defects were subsequently repaired and regression-tested locally. See
[development execution](PRODUCT_RELEASE_PLAN.md#development-execution--2026-09-13)
for current evidence and remaining acceptance limits. The following list records
what was still open at the original UI-overhaul handoff.

These existing later-stage issues were confirmed in isolated backend logs and
source, not modified as part of this UI overhaul:

- `changepreneurship-backend/src/routes/graduation.py:151` and `:168` import
  missing `src.models.user_actions` and `src.models.user_profile` modules.
  The `action_loop_used` and `financial_runway_set` checks consequently return
  “Could not evaluate” through their existing exception handler.
- `changepreneurship-backend/src/routes/phase6.py:400` passes a state dictionary
  as the second argument of `PostJourneyRoadmapService.build`, which expects
  a string `mode_id`. The roadmap membership check raises `TypeError`; the
  caller catches it and omits the roadmap preview.

Both need a separate backend repair and regression pass before claiming full
later-stage business-flow acceptance. A clean route render does not prove those
business checks or deliverables are correct.

## Boundaries and remaining limitations

- This is local implementation and QA, not a commit, push, merge or deployment.
  Unrelated pre-existing changes in this dirty checkout were preserved.
- Paid AI providers, Stripe Checkout, real integrations, the live private Drive
  catalogue, and production infrastructure were not exercised. Synthetic resource
  UI coverage does not establish live-document access.
- The shared question renderer and every route are covered, but this does not
  claim completing every adaptive branch and every end-to-end deliverable in
  stages 3–7, every browser, or every assistive technology.
- This is not a formal WCAG certification or a live performance/load test. The
  recorded bundle-size warning remains a performance follow-up.
- No account deletion, external messaging, real-data upload, permission change,
  purchase, provider invocation, or publication was performed for this overhaul.
