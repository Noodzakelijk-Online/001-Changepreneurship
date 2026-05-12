# LOCK ENFORCEMENT REPAIR SPEC

Date: 2026-05-12
Branch: `eco-system-wiring`

## User-Observed Bug

For a new user, the UI says later phases are locked, for example:

```text
Phase 2 is locked. Complete Phase 1 to unlock it.
```

But the user can still click Phase 2 and start filling the form.

This is not isolated to Phase 2. The same weakness applies to every locked phase.

## Current Diagnosis

The app visually labels phases as locked, but navigation is not actually blocked.

Known concrete frontend issue:

- `changepreneurship-enhanced/src/App.jsx`
- phase cards compute `isLocked`
- but card click still calls `handlePhaseSelect(phase.id)`
- `handlePhaseSelect` always opens the phase
- URL/deep-link initialization also opens locked phases directly from slug/query param

Observed patterns:

```jsx
const isLocked = gateInfo.locked === true;
```

but:

```jsx
onClick={() => handlePhaseSelect(phase.id)}
```

and:

```jsx
const handlePhaseSelect = (phaseId) => {
  setSelectedPhase(phaseId);
  updatePhase(phaseId);
  localStorage.setItem('cp_selected_phase', phaseId);
};
```

This means the app has a display lock, not an access lock.

## Product Rule

If Venture State says a phase is locked, the user must not be able to enter, edit, submit, or deep-link into that phase.

The only exception is Phase 1:

```text
Phase 1 is always accessible for a new user.
```

All phase unlock decisions must come from:

```text
/api/v1/venture/state -> phase_gates
```

Do not use:

- AssessmentContext completion
- localStorage selected phase
- frontend progress percentages
- URL phase number
- hardcoded phase unlock assumptions

## Canonical Lock Semantics

Use `phaseGates[phaseId]` from `useVentureState()`.

A phase is accessible only if:

```js
gate.locked !== true
```

and:

```js
gate.status !== 'BLOCKED'
```

For safety, if gates are not loaded yet:

```text
Only Phase 1 may be opened.
All other phases must be treated as locked until VentureState loads.
```

Rationale:

Fail closed. Do not allow Phase 4 because the frontend has not loaded the gate map yet.

## Required UX Behavior

When the user clicks a locked phase:

1. Do not open the phase form.
2. Do not call `updatePhase(lockedPhaseId)`.
3. Do not write locked phase to `localStorage`.
4. Show the existing `PhaseGate` locked screen or an inline locked modal/panel.
5. The locked screen must explain:
   - which phase is locked
   - why it is locked
   - which prerequisite phase/action unlocks it
   - CTA to go to the prerequisite/current allowed phase
   - CTA back to all phases

Existing component to reuse:

```text
changepreneurship-enhanced/src/components/assessment/PhaseGate.jsx
```

Do not build a second lock UI unless necessary.

---

# P0-1 - Centralize Frontend Phase Access Guard

## Problem

Every UI entry point can currently decide phase navigation independently.

Known entry points:

- phase card grid
- sticky top phase segment bar
- URL slug `/assessment/:slug`
- query param `/assessment?phase=2`
- previous `cp_selected_phase` localStorage
- next phase buttons inside phase forms
- dashboard phase progress cards
- any "Go to phase" CTA

If only one of these is fixed, the bug will remain through another entry point.

## Required Solution

Create one central helper for phase access.

Recommended file:

```text
changepreneurship-enhanced/src/lib/phaseAccess.js
```

Suggested implementation:

```js
import { PHASES } from './assessmentPhases.js'

export const PHASE_ORDER = [
  'self_discovery',
  'idea_discovery',
  'market_research',
  'business_pillars',
  'product_concept_testing',
  'business_development',
  'business_prototype_testing',
]

export function getPhaseGate(phaseGates, phaseId) {
  return phaseGates?.[phaseId] || null
}

export function isPhaseAccessible(phaseGates, phaseId, gatesLoaded = true) {
  if (phaseId === 'self_discovery') return true

  if (!gatesLoaded) return false

  const gate = getPhaseGate(phaseGates, phaseId)
  if (!gate) return false

  if (gate.locked === true) return false
  if (gate.status === 'BLOCKED') return false

  return true
}

export function getPhaseLockInfo(phaseGates, phaseId) {
  const gate = getPhaseGate(phaseGates, phaseId)
  const index = PHASE_ORDER.indexOf(phaseId)
  const previousPhaseId = index > 0 ? PHASE_ORDER[index - 1] : null

  return {
    phaseId,
    locked: !isPhaseAccessible(phaseGates, phaseId, Boolean(Object.keys(phaseGates || {}).length)),
    status: gate?.status || 'UNKNOWN',
    lockReason:
      gate?.lock_reason ||
      gate?.unlock_conditions?.[0] ||
      (previousPhaseId ? `Complete the previous phase to unlock this phase.` : 'This phase is not available yet.'),
    unlockConditions: gate?.unlock_conditions || [],
    previousPhaseId,
    validationMissing: gate?.validation_missing || [],
  }
}

export function firstAccessiblePhaseId(phaseGates) {
  for (const phaseId of PHASE_ORDER) {
    if (isPhaseAccessible(phaseGates, phaseId, true)) return phaseId
  }
  return 'self_discovery'
}

export function nearestAllowedPhaseId(phaseGates) {
  // Prefer first non-validated accessible phase.
  for (const phaseId of PHASE_ORDER) {
    const gate = phaseGates?.[phaseId]
    if (isPhaseAccessible(phaseGates, phaseId, true) && gate?.status !== 'VALIDATED_COMPLETE') {
      return phaseId
    }
  }
  return firstAccessiblePhaseId(phaseGates)
}
```

Adjust naming as needed, but keep the logic centralized.

## Acceptance Criteria

- There is exactly one reusable frontend access helper.
- `App.jsx` uses the helper for every phase entry point.
- Locked phase cannot be opened by card click.
- Locked phase cannot be opened by top segment click.
- Locked phase cannot be opened by URL slug.
- Locked phase cannot be opened by query param.
- Locked phase cannot be restored from `localStorage`.

## Definition Of Done

- The UI has one canonical lock decision function.
- No ad hoc phase lock checks remain in navigation code.

---

# P0-2 - Fix `App.jsx` Phase Selection

## Problem

`handlePhaseSelect` opens any phase:

```jsx
const handlePhaseSelect = (phaseId) => {
  setSelectedPhase(phaseId);
  updatePhase(phaseId);
  localStorage.setItem('cp_selected_phase', phaseId);
};
```

This is the main bug.

## Required Solution

Replace it with guarded selection.

Suggested shape:

```jsx
const gatesLoaded = Object.keys(phaseGates || {}).length > 0
const [blockedPhaseId, setBlockedPhaseId] = useState(null)

const openPhase = (phaseId) => {
  setSelectedPhase(phaseId)
  updatePhase(phaseId)
  localStorage.setItem('cp_selected_phase', phaseId)
}

const handlePhaseSelect = (phaseId) => {
  if (!isPhaseAccessible(phaseGates, phaseId, gatesLoaded)) {
    setBlockedPhaseId(phaseId)
    setSelectedPhase(null)
    updatePhase(null)
    return
  }

  setBlockedPhaseId(null)
  openPhase(phaseId)
}
```

If `blockedPhaseId` is set, render:

```jsx
<PhaseGate
  phaseId={blockedPhaseId}
  progress={...}
  getProgress={...}
  onBack={() => setBlockedPhaseId(null)}
/>
```

Important:

When a phase is blocked:

```text
Do not render the phase's actual component.
```

## Top Segment Bar

The sticky top phase bar inside selected phase view currently calls:

```jsx
onClick={() => handlePhaseSelect(p.id)}
```

Keep using `handlePhaseSelect`, but style locked segments as disabled.

Suggested:

```jsx
const segmentLocked = !isPhaseAccessible(phaseGates, p.id, gatesLoaded)
```

Button behavior:

```jsx
aria-disabled={segmentLocked}
title={segmentLocked ? gateInfo.lock_reason || 'Locked' : p.title}
```

Click behavior:

- clicking locked segment shows `PhaseGate`
- does not open form

Do not use native `disabled` if you want the click to show the lock explanation. Use `aria-disabled`.

## Phase Card Grid

The grid currently displays locked but still opens.

Required:

```jsx
onClick={() => handlePhaseSelect(phase.id)}
```

is fine only if `handlePhaseSelect` guards.

Also add visual cues:

- locked cursor style
- lock icon
- "Locked" badge
- reason

But visual cue is not enough. The handler must block.

## Acceptance Criteria

- Clicking locked Phase 2 as a new user shows `PhaseGate`, not Phase 2 form.
- `selectedPhase` does not become locked phase.
- `currentPhase` context does not become locked phase.
- `cp_selected_phase` does not become locked phase.
- Click behavior is the same from grid and sticky segment bar.

## Tests

Add Playwright test:

```text
new user / draft user:
click Phase 2 card
expect locked screen
expect Phase 2 form fields are not visible
expect localStorage.cp_selected_phase is not idea_discovery
```

Repeat for Phases 3-7.

## Definition Of Done

- `handlePhaseSelect` is impossible to use as a bypass.

---

# P0-3 - Guard Deep Links, Query Params, And LocalStorage Restore

## Problem

Even if clicks are fixed, a user can still enter locked phases through:

```text
/assessment/idea-discovery
/assessment/market-research
/assessment?phase=2
localStorage.cp_selected_phase = "idea_discovery"
```

Current initialization opens slug/query phase directly:

```jsx
if (slugPhaseId) {
  setSelectedPhase(slugPhaseId)
  updatePhase(slugPhaseId)
  localStorage.setItem('cp_selected_phase', slugPhaseId)
}
```

and:

```jsx
if (phaseParam) {
  setSelectedPhase(phaseId)
  updatePhase(phaseId)
  localStorage.setItem('cp_selected_phase', phaseId)
}
```

## Required Solution

Do not finalize URL/localStorage phase selection until VentureState gates are loaded.

Recommended flow:

1. Parse requested phase into `pendingRequestedPhaseId`.
2. Wait for `phaseGates`.
3. If requested phase accessible, open it.
4. If locked, render `PhaseGate`.
5. If unknown slug, show unknown route message.

Suggested:

```jsx
const [pendingRequestedPhaseId, setPendingRequestedPhaseId] = useState(null)

useEffect(() => {
  if (slugPhaseId) {
    setPendingRequestedPhaseId(slugPhaseId)
    return
  }

  const phaseParam = new URLSearchParams(window.location.search).get('phase')
  if (phaseParam) {
    const phaseId = phaseNumberToId(Number(phaseParam))
    if (phaseId) setPendingRequestedPhaseId(phaseId)
  }
}, [slugPhaseId])

useEffect(() => {
  if (!pendingRequestedPhaseId) return
  if (!gatesLoaded) return

  if (isPhaseAccessible(phaseGates, pendingRequestedPhaseId, gatesLoaded)) {
    openPhase(pendingRequestedPhaseId)
  } else {
    setBlockedPhaseId(pendingRequestedPhaseId)
    setSelectedPhase(null)
    updatePhase(null)
    localStorage.removeItem('cp_selected_phase')
  }
}, [pendingRequestedPhaseId, gatesLoaded, phaseGates])
```

For localStorage restore:

```jsx
const cachedPhase = localStorage.getItem('cp_selected_phase')
if (cachedPhase && isPhaseAccessible(...)) {
  openPhase(cachedPhase)
} else {
  localStorage.removeItem('cp_selected_phase')
}
```

Never trust localStorage before VentureState.

## Acceptance Criteria

- `/assessment/idea-discovery` for new user shows locked screen.
- `/assessment?phase=2` for new user shows locked screen.
- localStorage forced to `idea_discovery` does not open Phase 2 for new user.
- Once Phase 1 is truly `VALIDATED_COMPLETE`, Phase 2 becomes accessible.

## Tests

Add Playwright tests:

1. New user goes to `/assessment/idea-discovery` -> locked screen.
2. New user goes to `/assessment?phase=2` -> locked screen.
3. New user sets `localStorage.cp_selected_phase='idea_discovery'`, reloads `/assessment` -> locked screen or phase picker, not Phase 2 form.
4. Validated Phase 1 user can open Phase 2.

## Definition Of Done

- URL and localStorage cannot bypass locks.

---

# P0-4 - Backend Must Reject Locked Phase Submissions

## Problem

Frontend locks are necessary but not sufficient.

If a user can call the API directly, they may still submit data for a locked phase.

Every phase write endpoint must check VentureState before accepting writes.

Known phase endpoints likely include:

- `phase2.py`
- `phase3.py`
- `phase4.py`
- `phase5.py`
- `phase6.py`
- `phase7.py`

Phase 1 is always accessible.

## Required Backend Rule

Before saving phase N where N > 1:

```python
state = VentureStateService().get_or_compute(user.id)
gate = state.get("phase_gates", {}).get(phase_id, {})

if gate.get("locked") is True or gate.get("status") == "BLOCKED":
    return jsonify({
        "error": "PHASE_LOCKED",
        "phase_id": phase_id,
        "status": gate.get("status"),
        "lock_reason": gate.get("lock_reason"),
        "unlock_conditions": gate.get("unlock_conditions", []),
    }), 403
```

Do not use assessment progress as unlock authority.

Use VentureState only.

## Recommended Implementation

Create a reusable helper/decorator.

Suggested file:

```text
changepreneurship-backend/src/utils/phase_access.py
```

Suggested functions:

```python
PHASE_ID_BY_ORDER = {
    1: "self_discovery",
    2: "idea_discovery",
    3: "market_research",
    4: "business_pillars",
    5: "product_concept_testing",
    6: "business_development",
    7: "business_prototype_testing",
}

def get_phase_access(user_id: int, phase_id: str) -> dict:
    state = VentureStateService().get_or_compute(user_id)
    gate = state.get("phase_gates", {}).get(phase_id, {})
    locked = bool(gate.get("locked")) or gate.get("status") == "BLOCKED"
    return {
        "allowed": phase_id == "self_discovery" or not locked,
        "gate": gate,
        "state": state,
    }

def require_phase_unlocked(user_id: int, phase_id: str):
    access = get_phase_access(user_id, phase_id)
    if access["allowed"]:
        return None

    gate = access["gate"]
    return jsonify({
        "error": "PHASE_LOCKED",
        "phase_id": phase_id,
        "status": gate.get("status"),
        "lock_reason": gate.get("lock_reason"),
        "unlock_conditions": gate.get("unlock_conditions", []),
    }), 403
```

Then in each phase route:

```python
locked_response = require_phase_unlocked(user.id, "idea_discovery")
if locked_response:
    return locked_response
```

## Important Edge Case

Reading locked phase metadata may be allowed.

Writing/submitting locked phase data must not be allowed.

Allowed:

- GET phase description/questions
- GET locked reason

Forbidden:

- POST submit phase data
- PUT update phase data
- PATCH completion
- any `completePhase`-style write

## Acceptance Criteria

- New user cannot POST Phase 2 data.
- New user cannot POST Phase 3-7 data.
- Backend returns `403 PHASE_LOCKED`.
- Response includes lock reason/unlock conditions.
- Phase 1 POST still works.
- Once previous phase is `VALIDATED_COMPLETE`, next phase POST works.

## Tests

Add backend/API or Playwright API tests:

1. New user POST Phase 2 -> `403`.
2. New user POST Phase 3 -> `403`.
3. New user POST Phase 7 -> `403`.
4. New user POST Phase 1 -> allowed.
5. User with Phase 1 `VALIDATED_COMPLETE` can POST Phase 2.
6. User with Phase 1 `DRAFT_COMPLETE` cannot POST Phase 2 if sequential rule requires `VALIDATED_COMPLETE`.

## Definition Of Done

- Locked phase cannot be bypassed by direct API calls.

---

# P0-5 - Next Buttons Must Respect Locks

## Problem

Many phase forms still call:

```jsx
onNext={() => completePhase('phase_id', () => updatePhase('next_phase_id'))}
```

Examples from search:

- `IdeaDiscoveryAssessment.jsx`
- `MarketResearchTools.jsx`
- `BusinessPillarsPlanning.jsx`
- `ProductConceptTesting.jsx`
- `BusinessDevelopmentDecisionMaking.jsx`
- `BusinessPrototypeTesting.jsx`

This can move the user into a next phase even if VentureState says the next phase is locked.

## Required Solution

Do not call `updatePhase(nextPhaseId)` directly from phase forms.

Use one central guarded navigation function.

Recommended:

```js
const goToPhase = usePhaseNavigationGuard()
```

or pass guarded `onRequestPhaseChange` from `App.jsx`.

When a phase completes:

1. submit phase data
2. refresh VentureState
3. check next phase gate
4. if unlocked, open next phase
5. if locked/draft/blocker, show PhaseGate or PhaseCompletionPanel with missing requirements

Suggested:

```js
await completePhase(currentPhaseId)
await refreshVentureState()

if (isPhaseAccessible(latestPhaseGates, nextPhaseId, true)) {
  handlePhaseSelect(nextPhaseId)
} else {
  setBlockedPhaseId(nextPhaseId)
}
```

## Acceptance Criteria

- Completing Phase 1 as `DRAFT_COMPLETE` does not auto-open Phase 2.
- Completing Phase 3 as `DRAFT_COMPLETE` does not auto-open Phase 4.
- Next button shows locked explanation if next phase is not accessible.
- No phase form imports/uses `updatePhase(nextPhase)` directly for next-step navigation without guard.

## Tests

Add Playwright tests:

1. Submit Phase 1 incomplete/draft state -> Phase 2 remains locked.
2. Try "Next Phase" -> shows lock screen, does not open Phase 2 form.
3. Submit Phase 3 form-only with no evidence -> Phase 4 remains locked.
4. Try "Next Phase: Business Pillars" -> lock screen/evidence requirement shown.

## Definition Of Done

- No "next" CTA bypasses VentureState locks.

---

# P0-6 - Lock State Must Be Consistent Across UI

## Problem

Different surfaces may show different lock/open states.

Surfaces include:

- assessment phase picker
- sticky phase segment bar
- dashboard phase progress
- sidebar/app navigation
- phase completion panel
- direct phase forms
- mind map CTA
- value zone CTA
- action center recommendations

If one surface says locked but another opens it, trust breaks.

## Required Rule

Every navigation surface must use the same access helper.

Allowed display states:

```text
VALIDATED_COMPLETE  -> accessible, complete
DRAFT_COMPLETE      -> accessible for review/edit, but not enough to unlock next phase
IN_PROGRESS         -> accessible
NOT_STARTED unlocked -> accessible
BLOCKED/locked      -> not accessible
```

Note:

`DRAFT_COMPLETE` means current phase form can be revisited, but it does not unlock the next phase.

## Acceptance Criteria

- Phase picker and dashboard agree on which phases are locked.
- Locked phase CTA never opens form from dashboard.
- Locked phase CTA never opens form from sidebar/top segment.
- Locked phase CTAs show lock reason.

## Tests

Playwright "click all":

```text
For new user:
open assessment phase picker
for each phase 2-7:
  click card
  assert locked UI
  assert form fields for that phase are not visible
  go back

open dashboard
for each locked phase CTA:
  click
  assert locked UI or no navigation to form
```

## Definition Of Done

- There is no clickable UI path into a locked phase.

---

# P1-1 - Add Visual And Accessibility Lock Signals

## Problem

Locked cards currently look somewhat locked, but because they are clickable, the UX teaches the user that "locked" is cosmetic.

## Required UX

Locked phase card:

- lock icon
- red/amber locked badge
- concise reason
- cursor indicates guarded action
- click opens lock explanation, not form
- screen reader label says locked

Suggested:

```jsx
aria-disabled={isLocked}
aria-label={`${phase.title} locked. ${gateInfo.lock_reason || ''}`}
```

Do not use native `disabled` if you want click to show explanation. Use `aria-disabled` and guarded click.

## Acceptance Criteria

- Locked cards are clearly locked.
- Clicking locked card explains why.
- Keyboard activation has same behavior as mouse click.

## Tests

- Playwright keyboard test: focus locked Phase 2 card, press Enter, lock screen appears.

## Definition Of Done

- Lock behavior is accessible and understandable.

---

# P1-2 - Add Guard Tests For Lock Enforcement

## Problem

This bug should have been caught by tests.

There must be static and E2E guards so it cannot regress.

## Required Static Guards

Add to `playwright/tests/guard.spec.js`:

1. `App.jsx` must import/use `isPhaseAccessible`.
2. `handlePhaseSelect` must check phase accessibility before `setSelectedPhase`.
3. URL slug init must not directly call `setSelectedPhase(slugPhaseId)` without guard.
4. Query param init must not directly call `setSelectedPhase(phaseId)` without guard.
5. Phase forms must not call `updatePhase(nextPhaseId)` directly for next navigation without guarded wrapper.
6. Backend phase POST routes must call phase access guard/helper.

## Required E2E Tests

Create:

```text
playwright/tests/phase-locking.spec.js
```

Test matrix:

1. new user cannot click into Phase 2-7
2. new user cannot deep-link into Phase 2-7
3. new user cannot query-param into Phase 2-7
4. localStorage cannot restore locked phase
5. backend rejects POST to locked Phase 2-7
6. Phase 1 remains accessible
7. once Phase 1 is `VALIDATED_COMPLETE`, Phase 2 unlocks
8. if Phase 1 is only `DRAFT_COMPLETE`, Phase 2 remains locked

## Acceptance Criteria

- New phase locking test fails on current bug.
- New phase locking test passes only after real lock enforcement.
- Guard tests prevent reintroducing unguarded `setSelectedPhase`.

## Definition Of Done

- This exact user bug cannot come back silently.

---

# Recommended Implementation Order

1. Add `src/lib/phaseAccess.js`.
2. Refactor `App.jsx` to use guarded `handlePhaseSelect`.
3. Guard slug/query/localStorage restore.
4. Render `PhaseGate` for blocked phase attempts.
5. Update top segment and phase card styles.
6. Replace direct next-phase `updatePhase(...)` calls with guarded navigation.
7. Add backend phase write guard.
8. Add Playwright `phase-locking.spec.js`.
9. Add static guards to `guard.spec.js`.
10. Run Docker E2E.

---

# Required Final Verification

Run:

```powershell
docker compose up -d --build backend frontend
docker compose --profile e2e run --rm --no-deps playwright npx playwright test tests/guard.spec.js --config=landing.config.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/phase-locking.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/platform-source-of-truth.spec.js --project=chromium
docker compose --profile e2e run --rm playwright npx playwright test tests/ecosystem-source-of-truth.spec.js --project=chromium
```

Optional but recommended:

```powershell
docker compose --profile e2e run --rm playwright npx playwright test tests/smoke.spec.js --project=chromium
```

---

# Final Definition Of Done

This repair is done only when all are true:

1. New user can open Phase 1.
2. New user cannot open Phase 2-7 from phase picker.
3. New user cannot open Phase 2-7 from sticky phase bar.
4. New user cannot open Phase 2-7 by URL slug.
5. New user cannot open Phase 2-7 by query param.
6. New user cannot open Phase 2-7 through localStorage restore.
7. New user cannot POST locked phase data directly to backend.
8. Locked phase click shows lock explanation, not form.
9. Lock reason comes from VentureState `phase_gates`.
10. `DRAFT_COMPLETE` does not unlock next phase.
11. `VALIDATED_COMPLETE` unlocks the next phase.
12. All phase navigation surfaces use the same frontend access helper.
13. Backend phase write routes use the same VentureState lock contract.
14. Playwright tests click through every locked phase and prove forms do not render.

If any of these is false, phase locking is not fixed.
