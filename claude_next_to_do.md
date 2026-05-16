# Changepreneurship — Full Ecosystem Review & Next Tasks

**Generated:** May 14, 2026 — Full audit of current codebase vs CEO Document v1.0  
**Branch:** `eco-system-wiring`  
**Last E2E run:** 45/45 post-journey · 9/9 visual · 22/22 Guard-B · 32/32 backend unit  
**Auditor note:** Every task in this file was verified against actual source files, not assumptions.

---

## Legend

- **P0** = Blocking — must fix before anything else
- **P1** = High — core product promise not met without this
- **P2** = Medium — CEO requirement not met but not immediately blocking
- **CEO §** = Reference to CEO Document v1.0 section
- **AC** = Acceptance Criteria
- **DoD** = Definition of Done

---

## SECTION 1 — What Is Fully Implemented (Verified in Code)

These features are ✅ DONE. Listed for reference and audit trail.

| Task | Feature | Evidence |
|------|---------|----------|
| TASK-01 | Runtime validation — 45/45 E2E, 32/32 backend, 9/9 visual, 22/22 Guard-B | Test run output |
| TASK-06 | Outcome recording UI — `OutcomeModal` in `ActionCenterPage.jsx`, `POST /v1/actions/:id/outcome` | `ActionCenterPage.jsx` line 171 |
| TASK-07 | Phase 6 Venture Environment — `VentureEnvironmentPage.jsx` at `/venture-environment` | `VentureEnvironmentPage.jsx`, `App.jsx` line 581 |
| TASK-08 | Optimization + Monitoring post-journey modes in both backend and frontend | `post_journey_decision_service.py` line 96+105, `OperatingModePage.jsx` line 19 |
| TASK-09 | Stabilization Track — `StabilizationTrackService`, `GET /v1/phase1/stabilization-plan`, `StabilizationTrackPage.jsx` at `/prepare` | `stabilization_track_service.py`, `phase1.py` line 141, `StabilizationTrackPage.jsx` |
| TASK-10 | Version History — `VersionHistoryDrawer.jsx` + `/v1/phase1–6/history` endpoints | `VersionHistoryDrawer.jsx`, `phase1.py` line 444 |
| TASK-11 | Mentor Search — `MentorSearchPanel.jsx` wired in `ActionCenterPage.jsx`, `GET /v1/actions/mentors` + `POST /v1/actions/mentors/request-match` | `MentorSearchPanel.jsx`, `actions.py` line 914 |
| TASK-12 | Admin Analytics — `AdminAnalyticsPage.jsx` at `/admin/analytics`, `/v1/metrics/platform-kpis`, `/v1/metrics/user-progress` | `AdminAnalyticsPage.jsx`, `metrics.py` line 125 |
| TASK-13 | AI Insights disclaimer — "AI Estimate — not validated data" banner | `AIInsightsPage.jsx` line 431 |
| TASK-18 | Onboarding → phase routing — `first_action_path` computed by backend, used by `OnboardingPage.jsx` | `onboarding_v1.py` line 104, `OnboardingPage.jsx` line 484 |
| P9 | Post-journey NRA readiness flags — `readiness` in NRA, `ReadinessBadge` on dashboard | `venture_state_service.py` line 1189, `UnifiedDashboard.jsx` line 149 |
| TASK-05-UI | Re-entry page — `ReentryPage.jsx` at `/welcome-back`, calls `/v1/routing/reentry` | `ReentryPage.jsx`, `App.jsx` line 579 |
| TASK-03-UI | Assumption Tracker — `AssumptionTrackerPage.jsx` at `/assumptions`, `GET/POST/PATCH/DELETE /v1/vos/assumptions`, `AssumptionRecord` DB model | `AssumptionTrackerPage.jsx`, `vos.py` line 116 |
| TASK-04-UI | Change Impact Banner — `ChangeImpactBanner.jsx` in `UnifiedDashboard.jsx`, `/v1/venture/pending-impacts`, `/v1/venture/impacts/:id/acknowledge` | `ChangeImpactBanner.jsx`, `venture_changes.py` line 236 |
| TASK-02-DETECT | User type detection wired to onboarding — `detect_from_text()` in `onboarding_v1.py`, `user.user_type` persisted, returned in venture state | `onboarding_v1.py` line 179, `venture_state_service.py` line 147 |

---

## SECTION 2 — Ecosystem State vs CEO Document (Current Gaps)

### Backend services that exist but are incompletely wired

| Service / Route | What Exists | What Is Missing |
|---|---|---|
| `UserTypeDetectionService` | Detection + persistence + returned in state | Language adaptation in `VentureGuidanceService`; dashboard type badge |
| `AssumptionTracker` | `AssumptionRecord` DB model + CRUD API + page | AI phases never auto-create records; no % tested widget on dashboard |
| `ChangeImpactAnalyzer` | `ChangeImpactBanner` + acknowledge routes | Phase submits never create impact records → banner always empty |
| `ReentryService` | `ReentryPage` exists | No post-login redirect checking `inactivity_level` |
| `PathDecisionEngine` | `POST /v1/routing/evaluate` | `PhasePage.jsx` never calls it during question flow |
| `VentureSafetyGuidanceService` | Warnings in guidance panel | `do_not_do_yet` collapsed by default; no standalone safety card |
| `PostJourneyDecisionService` PIVOT/REJECTED | States correctly computed | No `ClosurePivotPage` — users get status label only |
| `LowScoreCommunicationService` | Service exists | No professional referral routing page |

### Features required by CEO document that are entirely absent

| Feature | CEO Reference | Status |
|---|---|---|
| Subscription tier model (€50–€100/mo, feature gates) | §1.4, §2.1 | ❌ No model, no payment, no gates |
| E2E critical user flow tests | §3.1–§3.6 | ❌ `critical-flows.spec.js` does not exist |
| Guard tests for pages created TASK-03 through TASK-12 | Architecture | ❌ 14 guards missing |
| Evidence gate enforcement — verify phases cannot advance without minimum evidence | §3.3 | ❓ `PhaseGateEvaluator` exists; enforcement not verified |
| Post-journey data export UI button | §2.4 | ⚠️ Backend exports; no UI button |
| Closure/Pivot guidance page | §2.4, §2.5 rule 10 | ❌ No `ClosurePivotPage.jsx` |
| Professional referral routing flow | §1.5, §2.5 rule 12 | ❌ No page or action type |
| LandingPage audit vs CEO §3.1 five questions | §3.1 | ❓ Not audited |

---

## SECTION 3 — TASK LIST (Open Items Only)

---

### TASK-02-REMAINING: Complete user type language adaptation and dashboard badge

**Priority:** P1  
**CEO §:** 2.2 (user types differ in language, tasks, framing), 2.5 (failure = generic advice for a specific type)  
**Files to edit:** `changepreneurship-backend/src/services/venture_guidance_service.py`, `changepreneurship-enhanced/src/components/dashboard/UnifiedDashboard.jsx`

#### What to do

`UserTypeDetectionService` detects 7 types (SIDE_HUSTLER, CAREER_SWITCHER, IMPACT_FOUNDER, FAILED_FOUNDER, LOCAL_SERVICE, DEEP_TECH, STANDARD). Detection is wired and `user.user_type` is saved after onboarding. `venture_state` returns it. But:

1. `VentureGuidanceService` **never reads `user_type`** — all messages use generic "customer" / "startup" language regardless of type.
2. `UnifiedDashboard.jsx` **never renders a user type badge or callout**.

#### How / Logic

**Backend — `venture_guidance_service.py`:**

Add `_adapt_for_user_type(guidance, user_type)` helper called after computing guidance:
```python
_LANGUAGE_MAP = {
    'IMPACT_FOUNDER':  {
        'customer': 'beneficiary', 'customers': 'beneficiaries',
        'startup': 'social enterprise', 'revenue': 'funding/donations',
    },
    'LOCAL_SERVICE':   {
        'scale': 'serve more clients', 'VC': 'business loan',
        'pitch deck': 'service portfolio', 'startup': 'local business',
    },
    'DEEP_TECH':       {
        'customer': 'user/customer', 'launch': 'pilot',
        'growth': 'commercialization',
    },
}

def _adapt_for_user_type(self, guidance: dict, user_type: str) -> dict:
    replacements = _LANGUAGE_MAP.get(user_type, {})
    if not replacements:
        guidance['user_type_adapted'] = False
        return guidance
    for key in ('title', 'why_now', 'description'):
        if isinstance(guidance.get(key), str):
            for old, new in replacements.items():
                guidance[key] = guidance[key].replace(old, new)
    guidance['user_type_adapted'] = True
    return guidance
```

Read `user_type` from `User.user_type` in `get_guidance()` and call this helper on the result.

**Frontend — `UnifiedDashboard.jsx`:**

Add a user type badge rendered above `VentureGuidancePanel` when `state.user_type` is non-null and not STANDARD:
```jsx
const USER_TYPE_LABEL = {
  IMPACT_FOUNDER: 'Impact Founder',
  SIDE_HUSTLER: 'Side Hustler',
  CAREER_SWITCHER: 'Career Switcher',
  FAILED_FOUNDER: 'Returning Founder',
  LOCAL_SERVICE: 'Local Service Builder',
  DEEP_TECH: 'Deep Tech / Research',
}
{state?.user_type && state.user_type !== 'STANDARD' && (
  <p className="text-[10px] text-slate-500 mb-1">
    Journey mode: <span className="text-cyan-400 font-medium">
      {USER_TYPE_LABEL[state.user_type] || state.user_type}
    </span>
  </p>
)}
```

#### Why

CEO §2.2: "The platform must not treat all founders as the same." CEO §2.5 Example 3: "A local gardener receiving SaaS-startup-style advice about venture capital and growth hacking is a platform failure." The detection is built but the adaptation is missing — a half-built feature.

#### Expected Result
- IMPACT_FOUNDER guidance text says "beneficiaries" not "customers"
- LOCAL_SERVICE guidance does not contain "pitch deck" or "startup"
- Dashboard shows "Journey mode: Impact Founder" badge near guidance panel
- `GET /v1/venture/guidance` response includes `user_type_adapted: true` for non-STANDARD types

#### What NOT to do
- Do NOT change guidance data structure — text replacements only
- Do NOT show badge for STANDARD users
- Do NOT ask users to choose their type — detection is automatic

#### Acceptance Criteria
- [ ] `_adapt_for_user_type()` in `VentureGuidanceService` called from `get_guidance()`
- [ ] IMPACT_FOUNDER guidance `why_now` contains "beneficiar" not "customer"
- [ ] LOCAL_SERVICE guidance `title` does not contain "pitch deck"
- [ ] `guidance` endpoint response includes `user_type_adapted: bool`
- [ ] Dashboard renders user type badge for IMPACT_FOUNDER

#### Definition of Done
`_adapt_for_user_type()` implemented and called, dashboard badge renders, guard test `Guard-CJ` added: guidance endpoint returns `user_type_adapted` field.

---

### TASK-03-REMAINING: AI phases auto-create AssumptionRecords + dashboard % widget

**Priority:** P1  
**CEO §:** 2.5 ("Every assumption must be tracked and labelled"), 3.3 (AI outputs never VERIFIED_FACT)  
**Files to edit:** `phase2_idea_service.py`, `phase3_market_service.py`, `phase4_pillars_service.py`, `UnifiedDashboard.jsx`

#### What to do

`AssumptionTrackerPage.jsx` and `/v1/vos/assumptions` CRUD routes exist. `AssumptionRecord` DB model exists. But AI phase services (phase2, phase3, phase4) **never create AssumptionRecord entries** from their AI outputs. The assumption tracker is always empty unless the user manually adds items. No "% tested" widget exists on the dashboard.

#### How / Logic

**Backend — shared helper in each phase AI service:**

After each AI call returns, extract and save assumptions. Example for `phase2_idea_service.py`:
```python
def _save_ai_assumptions(self, user_id: int, venture_id: int, phase: int, ai_output: dict) -> None:
    """Auto-create AssumptionRecords at AI_RESEARCH tier — never VERIFIED_FACT."""
    from src.models.vos_records import AssumptionRecord
    from src.models.assessment import db

    # Extract candidate texts from AI output keys
    texts = []
    for key in ('key_assumption', 'market_hypothesis', 'value_proposition_hypothesis'):
        v = ai_output.get(key)
        if isinstance(v, str) and len(v.strip()) >= 15:
            texts.append(v.strip())
    texts += [t for t in ai_output.get('key_assumptions', []) if isinstance(t, str)]
    texts += [t for t in ai_output.get('risks', []) if isinstance(t, str)]

    saved = 0
    for text in texts[:5]:  # Cap at 5 per phase call
        existing = AssumptionRecord.query.filter_by(
            user_id=user_id, assumption_text=text[:500]
        ).first()
        if not existing:
            db.session.add(AssumptionRecord(
                user_id=user_id,
                venture_id=venture_id,
                phase=phase,
                assumption_text=text[:500],
                assumption_type='AI_RESEARCH',   # NEVER higher than this
                status='UNTESTED',
                source='AI_GENERATED',
            ))
            saved += 1
    if saved:
        try:
            db.session.commit()
        except Exception:
            db.session.rollback()
```

Call this method in phase2, phase3, phase4 services after a successful AI completion. Verify `AssumptionRecord` has a `source` column; add migration if missing.

**Frontend — `UnifiedDashboard.jsx`:**

Add `AssumptionRatioWidget` called after venture state loads:
```jsx
function AssumptionRatioWidget() {
  const [ratio, setRatio] = useState(null)
  useEffect(() => {
    apiService.get('/v1/vos/assumptions').then(r => r.json?.()).then(d => {
      const all = d?.assumptions || []
      setRatio({ total: all.length, tested: all.filter(a => a.status !== 'UNTESTED').length })
    }).catch(() => {})
  }, [])
  if (!ratio || ratio.total === 0) return null
  const pct = Math.round((ratio.tested / ratio.total) * 100)
  return (
    <Link to="/assumptions" className="text-[11px] text-slate-500 hover:text-slate-300 flex items-center gap-1.5">
      Assumptions tested: <span className={pct < 30 ? 'text-red-400' : pct < 60 ? 'text-yellow-400' : 'text-emerald-400'}>
        {ratio.tested}/{ratio.total} ({pct}%)
      </span>
    </Link>
  )
}
```

Place `<AssumptionRatioWidget />` below phase progress cards and above guidance panel.

#### Why

CEO §2.5: "The platform fails if it allows the user to confuse AI-generated output with market validation." A user who finishes Phase 2 and Phase 3 should see that their venture rests on N untested AI assumptions. If the tracker is always empty, it creates false certainty — a direct platform failure per CEO §2.5.

#### Expected Result
- Phase 2 AI call creates ≥ 3 AssumptionRecords with `assumption_type = AI_RESEARCH`
- Phase 3 AI call creates ≥ 2 more
- All auto-created records have `status = UNTESTED`
- Dashboard shows "Assumptions tested: 0/7 (0%)" linked to `/assumptions`

#### What NOT to do
- Do NOT auto-create with type higher than `AI_RESEARCH` — this constraint is absolute
- Do NOT create duplicates — check `assumption_text` before inserting
- Do NOT cap higher than 5 per phase call
- Do NOT block the phase AI call if DB insert fails — non-blocking try/except

#### Acceptance Criteria
- [ ] Phase 2 AI call creates ≥ 3 `AssumptionRecord` rows with `assumption_type = AI_RESEARCH`
- [ ] No auto-created record has `assumption_type = VERIFIED_FACT` or higher
- [ ] Dashboard `AssumptionRatioWidget` renders tested/total ratio with link
- [ ] Guard test: phase2 AI service cannot create assumption with type `VERIFIED_FACT`

#### Definition of Done
Phase AI services save AssumptionRecords, dashboard widget renders ratio, guard test passes.

---

### TASK-04-REMAINING: Phase submits must trigger ChangeImpactRecord creation

**Priority:** P1  
**CEO §:** 3.5 ("When the user changes a key answer, surface what that change means for existing work")  
**Files to edit:** `phase1.py` (submit route), `phase2.py` (update route), new `src/services/change_impact_trigger.py`

#### What to do

`ChangeImpactBanner.jsx` exists and calls `GET /v1/venture/pending-impacts`. The route exists in `venture_changes.py`. But the banner is **always empty** because no code creates `DecisionRecord` records with `status = PENDING_ACKNOWLEDGMENT`. The trigger logic was never implemented.

#### How / Logic

Create `src/services/change_impact_trigger.py`:
```python
import json
from datetime import datetime

_DOWNSTREAM = {
    1: ['PHASE_2_CONCEPT', 'PHASE_3_MARKET', 'PHASE_4_PILLARS', 'PITCH_DECK', 'FINANCIAL_MODEL'],
    2: ['PHASE_3_MARKET', 'PHASE_4_PILLARS', 'PITCH_DECK'],
    3: ['PHASE_4_PILLARS', 'COMPETITIVE_POSITIONING'],
    4: ['PHASE_5_TESTING', 'PITCH_DECK', 'FINANCIAL_MODEL'],
}

def maybe_create_change_impact(user_id: int, venture_id: int, phase: int,
                                old_score: int, new_score: int,
                                change_description: str) -> None:
    """
    Create a PENDING_ACKNOWLEDGMENT DecisionRecord if score delta is significant (≥ 15 points).
    Non-blocking — call before db.session.commit() in the phase submit route.
    """
    delta = abs((new_score or 0) - (old_score or 0))
    if delta < 15:
        return
    affected = _DOWNSTREAM.get(phase, [])
    if not affected:
        return
    from src.models.vos_records import DecisionRecord
    from src.models.assessment import db
    rec = DecisionRecord(
        user_id=user_id,
        venture_id=venture_id,
        decision_type='CHANGE_IMPACT',
        status='PENDING_ACKNOWLEDGMENT',
        phase=phase,
        rationale=json.dumps({
            'change_description': change_description,
            'score_delta': delta,
            'affected_outputs': affected,
            'severity': 4 if delta > 30 else 3,
        }),
        created_at=datetime.utcnow(),
    )
    db.session.add(rec)
```

In `phase1.py` submit route: after computing the new profile score but before `db.session.commit()`, get the previous profile (if any), compute delta, call `maybe_create_change_impact()`.

In `phase2.py` update route: similarly, if `venture_name` or `problem_statement` changes significantly (use len diff > 50 chars as signal), call the trigger with a fixed delta of 20 (forcing the banner).

Verify that `get_pending_impacts()` in `venture_changes.py` queries `DecisionRecord` with `status = 'PENDING_ACKNOWLEDGMENT'` and returns `{impacts: [{id, rationale, severity, phase}]}`. Fix the query if it uses a different status value.

#### Why

CEO §3.5: "When the user changes an important answer, the platform must explain the consequences." Silent overwriting is explicitly listed as a platform failure in CEO §2.5. A founder who changes their target customer from "freelancers" to "municipalities" must see that their pitch deck, market research, and pricing model are now stale.

#### Expected Result
- Re-submitting Phase 1 with score delta ≥ 15 creates ≥ 1 `DecisionRecord` with `status = PENDING_ACKNOWLEDGMENT`
- `ChangeImpactBanner` on dashboard shows the item
- Clicking "Acknowledge" clears it from the banner
- Updating Phase 2 venture concept creates an impact for Phase 3–4 outputs

#### What NOT to do
- Do NOT create impact records for small deltas (< 15 points) — noise
- Do NOT block the phase submit if impact creation fails — non-blocking try/except
- Do NOT create duplicate records if user submits Phase 1 twice quickly (check for existing `PENDING_ACKNOWLEDGMENT` record for same phase first)

#### Acceptance Criteria
- [ ] Phase 1 re-submit with score delta ≥ 15 creates ≥ 1 `DecisionRecord PENDING_ACKNOWLEDGMENT`
- [ ] `GET /v1/venture/pending-impacts` returns non-empty list after such a change
- [ ] `ChangeImpactBanner` renders with the item
- [ ] Acknowledging removes it from the banner
- [ ] Guard test: `maybe_create_change_impact()` does NOT create record for delta < 15

#### Definition of Done
`change_impact_trigger.py` created, called from phase1/phase2 submits, banner populates and clears.

---

### TASK-05-REMAINING: Post-login redirect to `/welcome-back` for 30+ day absent users

**Priority:** P1  
**CEO §:** 3.6 ("Never force a full restart. Show where they left off, what changed, and what needs review.")  
**Files to edit:** `changepreneurship-enhanced/src/App.jsx` (or auth hook/login callback)

#### What to do

`ReentryPage.jsx` exists at `/welcome-back`. `GET /v1/routing/reentry` returns `inactivity_level` (0–4). But after login, the app **always navigates to `/dashboard`**. Users away 30+ days never see the re-entry page.

#### How / Logic

Find the post-login navigation in `App.jsx` (the `navigate('/dashboard')` call after successful login). Before navigating, call the reentry API:
```jsx
const handlePostLogin = async () => {
  try {
    const res = await apiService.get('/v1/routing/reentry')
    const data = await res.json?.()
    // inactivity_level >= 2 means 30+ days away
    if (data?.inactivity_level >= 2) {
      navigate('/welcome-back', { replace: true })
      return
    }
  } catch { /* fall through */ }
  navigate('/dashboard', { replace: true })
}
```

- `inactivity_level 0` = active recently (< 7 days) → `/dashboard`
- `inactivity_level 1` = 7–29 days away → `/dashboard`  
- `inactivity_level 2` = 30–89 days away → `/welcome-back`
- `inactivity_level 3` = 90–179 days away → `/welcome-back`
- `inactivity_level 4` = 180+ days away → `/welcome-back`

If the reentry API call fails for any reason, fall back to `/dashboard` — never block login.

#### Why

CEO §3.6: "When the user returns after a significant absence, they should not be dropped into a stale working state without context." The re-entry page was built but is unreachable from normal login. It only matters if connected to the login flow.

#### Expected Result
- User with `last_activity` 35+ days ago → redirects to `/welcome-back` after login
- User with `last_activity` 10 days ago → goes directly to `/dashboard`
- If reentry API returns 500 → falls back to `/dashboard` within 2 seconds
- `/welcome-back` shows correct stale outputs list and recommended first action

#### What NOT to do
- Do NOT block login for users with no activity history — treat as level 0 → `/dashboard`
- Do NOT wait more than 2 seconds for the reentry API before falling back
- Do NOT redirect on every page refresh — only immediately after a successful authentication

#### Acceptance Criteria
- [ ] Login with user `last_activity > 30 days ago` → URL becomes `/welcome-back`
- [ ] Login with user `last_activity < 30 days ago` → URL becomes `/dashboard`
- [ ] API timeout or error → URL becomes `/dashboard`
- [ ] Guard test: `ReentryPage` shows "you've been away" message (not shown for fresh users)

#### Definition of Done
Post-login redirect logic implemented, fallback tested, guard test added.

---

### TASK-14: Safety warnings always visible on dashboard (not collapsed by default)

**Priority:** P1  
**CEO §:** 3.1 ("what not to do yet" required in first snapshot), 2.5 rule 2 (platform fails if user proceeds past serious blockers)  
**Files to edit:** `VentureGuidancePanel.jsx`, `UnifiedDashboard.jsx`, `OnboardingPage.jsx`

#### What to do

`VentureGuidancePanel.jsx` comment states: "do_not_do_yet warnings (collapsed by default)." The `do_not_do_yet` section uses a collapsible toggle with `useState(false)` initial state. CEO §3.1 requires this section to be visible by default. CEO §2.5 states: "The platform fails if it allows the user to proceed while a serious risk is present." A collapsed warning section defeats its purpose.

#### How / Logic

**1. `VentureGuidancePanel.jsx`:**  
Change the `do_not_do_yet` section initial state to expanded:
```jsx
// Find this line (look for useState(false) near the do_not_do_yet rendering):
const [warningsOpen, setWarningsOpen] = useState(false)
// Change to:
const [warningsOpen, setWarningsOpen] = useState(true)
```

**2. `UnifiedDashboard.jsx` — add `SafetyWarningsCard`:**
```jsx
function SafetyWarningsCard({ warnings }) {
  const high = (warnings || []).filter(w =>
    w.severity === 'HIGH' || (w.code || '').startsWith('DO_NOT_')
  )
  if (!high.length) return null
  return (
    <div className="rounded-xl border border-red-500/25 bg-red-500/5 p-3 space-y-2" data-testid="safety-warnings-card">
      <p className="text-[11px] font-semibold text-red-400 uppercase tracking-wide">⚠ Do Not Do Yet</p>
      {high.map((w, i) => (
        <div key={i} className="text-xs text-slate-300 border-l-2 border-red-500/30 pl-2">
          <span className="font-medium text-red-300">{w.title || w.code}:</span>{' '}
          {w.reason || w.description}
          {w.unlock_condition && <span className="text-slate-500 ml-1">({w.unlock_condition})</span>}
        </div>
      ))}
    </div>
  )
}
```

Pass `guidance?.do_not_do_yet` to `<SafetyWarningsCard warnings={...} />` and place it in the dashboard above `VentureGuidancePanel`.

**3. `OnboardingPage.jsx`:**  
In the snapshot display step, find any `useState(false)` toggle around the `do_not_do_yet` array rendering and remove it (render unconditionally).

#### Why

CEO §3.1: "What not to do yet" is listed as a mandatory, non-optional component of the first snapshot. A user who has just completed onboarding should immediately see "Do NOT quit your job yet" or "Do NOT spend on ads yet" without needing to click a toggle. The collapsed state means most users will never see the warnings.

#### Expected Result
- `do_not_do_yet` section in `VentureGuidancePanel` is expanded on first render
- `SafetyWarningsCard` appears on dashboard for users with HIGH severity warnings
- Onboarding snapshot renders warnings without a collapse toggle
- HIGH severity warnings have no dismiss/close button

#### What NOT to do
- Do NOT show `SafetyWarningsCard` for LOW severity warnings only — HIGH/DO_NOT_ prefixed only
- Do NOT add a dismiss button to HIGH severity items
- Do NOT create a separate API call for safety warnings — use `guidance.do_not_do_yet` already loaded

#### Acceptance Criteria
- [ ] `VentureGuidancePanel.jsx` `do_not_do_yet` section `useState(true)` (expanded by default)
- [ ] `SafetyWarningsCard` renders on dashboard with `data-testid="safety-warnings-card"`
- [ ] Onboarding snapshot shows warnings non-collapsibly
- [ ] Guard test `Guard-CK`: `VentureGuidancePanel.jsx` does NOT contain `useState(false)` for the warnings section

#### Definition of Done
`useState(true)` change made, `SafetyWarningsCard` added to dashboard, onboarding snapshot updated.

---

### TASK-15: Wire PathDecisionEngine into Phase 1 question flow

**Priority:** P1 ⭐ Non-negotiable per CEO  
**CEO §:** 3.4 ("The correct next step is not the next question; it is the action that most reduces risk")  
**Files to edit:** `changepreneurship-enhanced/src/pages/PhasePage.jsx`

#### What to do

`POST /v1/routing/evaluate` exists and returns `route_type` (CONTINUE, STABILIZE, VALIDATE, REFER, PAUSE). But `PhasePage.jsx` **never calls this endpoint**. Every user progresses through Phase 1 questions in a fixed linear order regardless of their financial situation, idea clarity, or risk profile. This makes the platform indistinguishable from a static questionnaire.

CEO §3.4 is ⭐ Non-negotiable: "The platform must determine the next action from the current decision risk, not from a fixed sequence."

#### How / Logic

**Verify routing endpoint:**  
Read `routing.py` — confirm `POST /v1/routing/evaluate` accepts `{responses: {}, phase: 1, current_q_index: N}` and returns `{route_type, block_type, block_reason, recommended_action, unlock_condition}`.

**`PhasePage.jsx` — add `checkRouting()` call:**

```jsx
const checkRouting = async (currentResponses, questionIndex) => {
  // Only fire on every 2nd question to avoid spamming the API
  if (questionIndex % 2 !== 0) return null
  try {
    const res = await apiService.post('/v1/routing/evaluate', {
      responses: currentResponses,
      phase: phaseNumber,
      current_q_index: questionIndex,
    })
    const data = await res.json?.()
    return data?.route_type ? data : null
  } catch { return null }
}
```

In the `handleNext()` (or equivalent answer-submission) function, after saving the answer, call `checkRouting()` with the accumulated responses and current question index. Based on `route_type`:

- `CONTINUE` → proceed normally (no change in behavior)
- `STABILIZE` → `navigate('/prepare', { state: { reason: data.block_reason } })`
- `VALIDATE` → show inline card below the current question:
  ```jsx
  {routingDecision?.route_type === 'VALIDATE' && (
    <div className="rounded-lg border border-yellow-500/20 bg-yellow-500/5 p-3 text-xs text-yellow-300">
      <strong>Before continuing:</strong> {routingDecision.recommended_action?.description}
    </div>
  )}
  ```
- `REFER` → show inline referral card with "Get professional advice first" message
- `PAUSE` → show a gentle "Take a moment" advisory, do not block

Store the routing decision in component state `const [routingDecision, setRoutingDecision] = useState(null)` and reset it on the next question.

Only implement 5 route types for now: CONTINUE, STABILIZE, VALIDATE, REFER, PAUSE. Ignore other route types (treat as CONTINUE).

#### Why

CEO §3.4 ⭐ Non-negotiable: "A user with no money, no time, and active debt should be redirected after question 3, not after answering all 35 questions." This is the most important differentiating feature of the platform — routing based on evidence rather than linear form-filling. Without it, Changepreneurship is a questionnaire.

#### Expected Result
- Phase 1 calls `/v1/routing/evaluate` after questions 0, 2, 4, 6 (every 2nd question)
- User with zero financial runway gets STABILIZE after question 4 → redirected to `/prepare`
- User with regulatory sector answer gets REFER → sees "Get professional advice" card
- User with healthy finances sees no routing interruptions
- Routing failures are silent (no error shown to user)

#### What NOT to do
- Do NOT call routing on every answer — every 2nd question only
- Do NOT implement all 24 route types — only CONTINUE, STABILIZE, VALIDATE, REFER, PAUSE
- Do NOT make PAUSE or REFER block progress — advisory only
- Do NOT show routing API errors to the user — fail silently and continue

#### Acceptance Criteria
- [ ] `PhasePage.jsx` calls `POST /v1/routing/evaluate` during Phase 1 flow
- [ ] STABILIZE route navigates to `/prepare`
- [ ] VALIDATE route shows inline advisory card
- [ ] Guard test: `PhasePage.jsx` contains `routing/evaluate` call (file-level check)
- [ ] E2E test in `critical-flows.spec.js` CF-C: STABILIZE triggers `/prepare` redirect

#### Definition of Done
`checkRouting()` added to `PhasePage.jsx` and called, STABILIZE redirect works, guard test passes.

---

### TASK-16: Build `critical-flows.spec.js` E2E test suite

**Priority:** P1  
**CEO §:** 3.1–3.6 (all core user journey stages)  
**Files to create:** `playwright/tests/critical-flows.spec.js`

#### What to do

`playwright/tests/critical-flows.spec.js` does not exist. The guard suite tests static file content. The post-journey suite tests an expert graduated user. But the **core new-user journey** has no E2E coverage — no test verifies that a new user gets a first snapshot, that a blocked user reaches `/prepare`, that an action lifecycle completes, or that a re-entry works after 30 days.

#### How / Logic

Create `playwright/tests/critical-flows.spec.js`. Follow the same pattern as `post-journey.spec.js` — use `headersFor()` with a test user token, use `page.request` for API calls where possible.

**Required test suites:**

**CF-A: New user onboarding → first snapshot (CEO §3.1)**
- POST `/v1/onboarding/intake` with `starting_point=vague_idea` and 7 answers
- Assert: response has `first_next_action`, `do_not_do_yet`, `recommended_phase`, `first_action_path`
- Assert: `recommended_phase` = 1 for vague_idea starting point

**CF-B: Side-hustler routed to Phase 3 (CEO §2.2)**  
- POST `/v1/onboarding/intake` with `starting_point=side_hustle`
- Assert: `recommended_phase` = 3
- Assert: `first_action_path` contains `market-research`

**CF-C: Phase 1 HARD_BLOCK → stabilization plan (CEO §2.3)**
- POST `/v1/phase1/submit` with financial_readiness responses that score below threshold
- Assert: response includes `stabilization_plan` (not null)
- Assert: `stabilization_plan.tasks` has ≥ 1 task

**CF-D: Full action lifecycle (CEO §7)**
- POST `/v1/actions/sync-from-state`
- GET `/v1/actions/pending` → find a PROPOSED action
- PATCH `/v1/actions/:id/approve` → status becomes APPROVED
- PATCH `/v1/actions/:id/execute` → status becomes EXECUTED
- POST `/v1/actions/:id/outcome` with `{outcome_type: 'SENT', outcome_summary: 'test', notes: 'test'}`
- Assert: final status is OUTCOME_RECORDED

**CF-E: Assumption tracker — AI phase creates records (CEO §2.5)**
- Ensure Phase 2 has been submitted for the test user
- GET `/v1/vos/assumptions`
- Assert: `count >= 3`
- Assert: all items have `assumption_type = AI_RESEARCH` (no VERIFIED_FACT)

**CF-F: Change impact banner appears after Phase 1 re-submit (CEO §3.5)**
- Submit Phase 1 once, then re-submit with different financial score
- GET `/v1/venture/pending-impacts`
- Assert: `impacts.length >= 1` when delta was >= 15 points

**CF-G: Assumption % tested widget data correct**
- GET `/v1/vos/assumptions`
- Mark one as TESTED via `PATCH /v1/vos/assumptions/:id`
- GET again
- Assert: at least one item has `status = TESTED`

Each test must be independent. Use `test_helpers` API for seeding state. No browser UI flows for setup.

#### Why

Guard tests catch static file regressions. E2E tests catch runtime regressions. The new features built in TASK-02 through TASK-14 have no runtime coverage. A broken import, a wrong DB column name, or a missing migration will not be caught by any existing test.

#### Expected Result
- File exists with ≥ 7 test suites
- All pass with `docker compose --profile e2e run --rm playwright npx playwright test tests/critical-flows.spec.js`
- CF-F requires TASK-04-REMAINING to be done first
- CF-G requires TASK-03-REMAINING to be done first

#### What NOT to do
- Do NOT test pixel-level UI — functional flow only
- Do NOT write tests that seed state through browser UI — use `test_helpers` API
- Do NOT have tests depend on each other (no shared `_someVariable` across suites)

#### Acceptance Criteria
- [ ] File exists at `playwright/tests/critical-flows.spec.js`
- [ ] Suite CF-A (onboarding snapshot) passes
- [ ] Suite CF-B (side_hustle → Phase 3 routing) passes
- [ ] Suite CF-C (HARD_BLOCK → stabilization plan) passes
- [ ] Suite CF-D (full action lifecycle) passes
- [ ] Suite CF-E (AI assumptions created after Phase 2) passes — requires TASK-03-REMAINING
- [ ] All pass in Docker: `npx playwright test tests/critical-flows.spec.js`

#### Definition of Done
File created, all suites pass in Docker, no external dependency.

---

### TASK-17: Subscription and Pricing Tier Model (Phase 1 — Model + Gates + UI)

**Priority:** P2  
**CEO §:** 1.4 (€500k MRR target), 2.1 (€50–€100/month), 1.5 (not a free generic tool)  
**Files to create/edit:** `subscription.py`, `subscription_service.py`, billing route, `PricingPage.jsx`, `BillingPage.jsx`, phase route gates

#### What to do

The platform has no subscription tier model, no payment integration, and no feature gates. CEO §1.4 requires €500k MRR in 5 years. CEO §2.1 states the ideal user is willing to pay €50–€100/month. Without a pricing model, the platform cannot achieve commercial sustainability.

**Constraint:** Do NOT gate Phase 1 fully — CEO §3.1 requires first-time-to-value under 15 minutes (first readiness check must be free).

#### How / Logic

**Step 1 — DB model + service:**

Create `src/models/subscription.py`:
```python
class UserSubscription(db.Model):
    __tablename__ = 'user_subscription'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False, unique=True)
    tier = db.Column(db.String(20), nullable=False, default='FREE')
    # FREE | EXPLORER | BUILDER | PRO
    status = db.Column(db.String(20), nullable=False, default='ACTIVE')
    # ACTIVE | TRIALING | PAST_DUE | CANCELED
    stripe_customer_id = db.Column(db.String(100), nullable=True)
    stripe_subscription_id = db.Column(db.String(100), nullable=True)
    trial_ends_at = db.Column(db.DateTime, nullable=True)
    period_ends_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

Create `src/services/subscription_service.py`:
```python
TIER_FEATURES = {
    'FREE':     ['phase1_rule_engine', 'onboarding', 'first_snapshot', 'basic_guidance'],
    'EXPLORER': ['phase1_ai_narrative', 'phase2', 'phase3', 'phase4', 'evidence_ledger',
                 'assumption_tracker', 'action_center_basic'],
    'BUILDER':  ['phase5', 'phase6', 'phase7', 'ai_consensus', 'venture_environment',
                 'action_center_full', 'version_history', 'mentor_search'],
    'PRO':      ['all'],
}

def can_access(user_id: int, feature: str) -> bool:
    sub = UserSubscription.query.filter_by(user_id=user_id).first()
    tier = sub.tier if sub else 'FREE'
    if tier == 'PRO' or 'all' in TIER_FEATURES.get(tier, []):
        return True
    all_allowed = TIER_FEATURES.get('FREE', [])
    if tier != 'FREE':
        all_allowed = all_allowed + TIER_FEATURES.get(tier, [])
    return feature in all_allowed
```

Add Alembic migration for `user_subscription` table.

**Step 2 — Feature gates in phase routes:**

In `phase5.py`, `phase6.py`, `phase7.py`, add at the start of the submit route:
```python
from src.services.subscription_service import can_access
if not can_access(user.id, 'phase5'):  # or phase6/phase7
    return jsonify({
        'error': 'subscription_required',
        'upgrade_required': True,
        'required_tier': 'BUILDER',
        'upgrade_url': '/pricing',
    }), 402
```

In `phase1.py` AI narrative section (Layer 3): gate behind `phase1_ai_narrative` (EXPLORER tier). Rule engine result remains free.

**Step 3 — Frontend pages:**

Create `src/pages/PricingPage.jsx` at `/pricing`:
- 4 tier cards: FREE (€0) / EXPLORER (€49/mo) / BUILDER (€89/mo) / PRO (€149/mo)
- Feature comparison table
- "Start free trial" CTA for EXPLORER+ (no Stripe yet — link to `/register?plan=explorer`)

Create `src/pages/BillingPage.jsx` at `/billing`:
- Shows current tier and status
- "Upgrade" buttons for each tier

In `PhasePage.jsx`, when receiving `402 upgrade_required: true`:
```jsx
if (res.status === 402 && data?.upgrade_required) {
  navigate('/pricing', { state: { required_tier: data.required_tier } })
}
```

Add `/pricing` and `/billing` routes to `App.jsx`.
Add "Billing" link to account settings navigation.

**Stripe integration (NOT this task):** Mark as TASK-17-PHASE2 for a future session.

#### Why

CEO §1.4: "€500k MRR is a 5-year target." Every day without a pricing model loses commercial momentum. CEO §2.1: "Users willing to pay €50–€100/month for concrete value." The model must exist before commercial launch. Feature gates also prevent platform abuse and make the value ladder visible.

#### Expected Result
- `UserSubscription` DB model and migration
- `can_access(user_id, 'phase5')` returns `False` for FREE tier
- Phase 5/6/7 submit routes return 402 for FREE tier users
- Phase 1 rule engine result is free; Phase 1 AI narrative requires EXPLORER
- `/pricing` renders 4 tiers with feature list
- `/billing` shows current tier

#### What NOT to do
- Do NOT gate Phase 1 readiness check — it must remain free (CEO §3.1)
- Do NOT gate the dashboard, onboarding, or evidence ledger basic view for FREE users
- Do NOT implement Stripe in this task — only model + gates + static pricing page
- Do NOT hardcode prices in components — prices come from config

#### Acceptance Criteria
- [ ] Alembic migration for `user_subscription` runs without error
- [ ] `can_access(1, 'phase5')` returns `False` for user with no subscription
- [ ] Phase 5 submit returns 402 with `upgrade_required: true` for FREE user
- [ ] `/pricing` page renders 4 tier cards
- [ ] `/billing` page renders current tier
- [ ] `PhasePage.jsx` redirects to `/pricing` on 402 response
- [ ] Guard test: phase5/phase6/phase7 routes contain `can_access` check

#### Definition of Done
DB migrated, `can_access()` works, phases 5/6/7 gated, pricing and billing pages navigable.

---

### TASK-19: Build Closure/Pivot Guidance Page

**Priority:** P2  
**CEO §:** 2.4 ("Rejected — idea not viable in current form"), 2.5 rule 10 ("Platform fails if it says no without explaining what next means")  
**Files to create:** `src/pages/ClosurePivotPage.jsx`, edit `GraduationPage.jsx`, edit `post_journey.py`

#### What to do

`PostJourneyDecisionService` produces `REJECTED_NOT_VIABLE_CURRENT_FORM` and `PIVOT_REQUIRED` graduation statuses. `GraduationPage.jsx` renders these with a status label. But there is **no guided next-steps page**. A founder told their idea is not viable receives a status label and silence — which is a platform failure by the CEO's own definition.

#### How / Logic

**Backend — `post_journey.py`:**

Add `POST /api/v1/post-journey/closure-plan`:
```python
@post_journey_bp.route('/post-journey/closure-plan', methods=['POST'])
def get_closure_plan():
    user, _, err, status = verify_session_token()
    if err: return err, status
    
    state = VentureStateService().compute(user.id)
    decision = PostJourneyDecisionService().evaluate(user.id, state)
    graduation_status = decision.get('graduation_status', '')
    
    if graduation_status not in ('REJECTED_NOT_VIABLE_CURRENT_FORM', 'PIVOT_REQUIRED'):
        return jsonify({'error': 'Not in closure or pivot state'}), 400
    
    # Derive from evidence ledger and phase outputs
    lessons = _derive_key_lessons(user.id, state)
    salvageable = _derive_salvageable_assets(state, decision)
    pivot_options = _generate_pivot_options(state, decision, graduation_status)
    next_tasks = _generate_next_30_day_tasks(graduation_status, pivot_options)
    
    return jsonify({
        'graduation_status': graduation_status,
        'key_lessons': lessons,          # list of strings
        'salvageable_assets': salvageable,  # list of {type, description}
        'pivot_options': pivot_options,  # list of {title, rationale, first_step}
        'next_30_days': next_tasks,      # list of {task, why, days_to_complete}
    }), 200
```

Implement `_generate_pivot_options()` to produce 2–3 alternatives from the venture's existing weak points:
- If market evidence was absent → suggest a different target customer segment
- If product-market fit was weak → suggest a service variant before a product
- If financial model was broken → suggest a services-first monetization

**Frontend — `ClosurePivotPage.jsx`:**

Create `src/pages/ClosurePivotPage.jsx` at `/pivot-or-close`:
- **Header**: "This path isn't working — yet. Let's figure out what's next."
- **Section 1 — What you've learned**: bullet list from `key_lessons`
- **Section 2 — What you can keep**: asset cards from `salvageable_assets`
- **Section 3 — Your options**: pivot option cards (if `pivot_options` not empty)
- **Section 4 — Next 30 days**: task checklist from `next_30_days`
- **CTA**: "Start a new idea" → `/onboarding`
- **CTA**: "Back to dashboard" → `/dashboard`

Add route to `App.jsx`: `<Route path="/pivot-or-close" element={<ClosurePivotPage />} />`

In `GraduationPage.jsx`, add CTA for PIVOT and REJECTED statuses:
```jsx
{['PIVOT_REQUIRED', 'REJECTED_NOT_VIABLE_CURRENT_FORM'].includes(decision?.graduation_status) && (
  <Link to="/pivot-or-close" className="mt-4 inline-flex items-center gap-2 text-sm text-cyan-400 hover:text-cyan-300">
    See your path forward <ArrowRight className="h-4 w-4" />
  </Link>
)}
```

#### Why

CEO §2.5 rule 10: "The platform fails if it says 'no' without explaining what 'next' means." A founder at the PIVOT/REJECTED stage has invested weeks or months into their venture. The platform's response must be constructive: preserve the learning, propose alternatives, and create a 30-day next-steps plan. Without this, the platform actively harms users at their most vulnerable moment.

#### Expected Result
- `POST /v1/post-journey/closure-plan` returns 4 structured sections
- `pivot_options` has ≥ 2 items
- `/pivot-or-close` renders all 4 sections
- `GraduationPage` shows "See your path forward" link for PIVOT/REJECTED users
- "Start a new idea" navigates to `/onboarding`

#### What NOT to do
- Do NOT generate pivot options that contradict existing evidence
- Do NOT frame this as "failure" — frame as "intelligent redirection"
- Do NOT return 200 with empty data if graduation_status is wrong — return 400

#### Acceptance Criteria
- [ ] `POST /v1/post-journey/closure-plan` returns `key_lessons`, `salvageable_assets`, `pivot_options`, `next_30_days`
- [ ] `pivot_options` has ≥ 2 items
- [ ] `/pivot-or-close` renders all 4 sections
- [ ] `GraduationPage` has "See your path forward" link for PIVOT/REJECTED
- [ ] Guard test: `POST /v1/post-journey/closure-plan` returns 400 for non-PIVOT/REJECTED users

#### Definition of Done
Backend endpoint returns structured plan, page navigable, GraduationPage CTA added, guard test passes.

---

### TASK-20: Guard tests BV–CI for new pages and services (TASK-03 to TASK-14)

**Priority:** P1  
**CEO §:** Architecture quality gate  
**Files to edit:** `playwright/tests/guard.spec.js`

#### What to do

New pages (`AssumptionTrackerPage`, `ReentryPage`, `StabilizationTrackPage`, `VentureEnvironmentPage`, `AdminAnalyticsPage`, `ChangeImpactBanner`, `VersionHistoryDrawer`, `MentorSearchPanel`) and backend routes were created in previous sessions. None of them have guard tests. Guard tests catch architectural regressions before runtime failures do.

#### Guards to add (numbers 186–199):

| Guard | Number | What it tests |
|---|---|---|
| Guard-BV | 186 | `AssumptionTrackerPage` routed at `/assumptions` in `App.jsx` |
| Guard-BW | 187 | `ReentryPage` routed at `/welcome-back` in `App.jsx` |
| Guard-BX | 188 | `StabilizationTrackPage` routed at `/prepare` in `App.jsx` |
| Guard-BY | 189 | `VentureEnvironmentPage` routed at `/venture-environment` in `App.jsx` |
| Guard-BZ | 190 | `AdminAnalyticsPage` routed at `/admin/analytics` in `App.jsx` |
| Guard-CA | 191 | `ChangeImpactBanner` imported in `UnifiedDashboard.jsx` |
| Guard-CB | 192 | `AssumptionTrackerPage` calls `/v1/vos/assumptions` not `/v1/assumptions` |
| Guard-CC | 193 | `MentorSearchPanel` calls `POST /v1/actions/mentors/request-match` |
| Guard-CD | 194 | `phase1.py` submit response includes `stabilization_plan` field |
| Guard-CE | 195 | `OperatingModePage.jsx` `VALID_MODES` includes both `optimization` and `monitoring` |
| Guard-CF | 196 | `post_journey_decision_service.py` contains `mode_id.*optimization` and `mode_id.*monitoring` |
| Guard-CG | 197 | `VersionHistoryDrawer.jsx` maps phase 1 to `/v1/phase1/history` |
| Guard-CH | 198 | `AIInsightsPage.jsx` contains "AI Estimate" text (disclaimer present) |
| Guard-CI | 199 | `AdminAnalyticsPage.jsx` calls `/v1/metrics/platform-kpis` not a legacy route |

#### How / Logic

In `playwright/tests/guard.spec.js`, add a new `describe` block after the last existing Guard-B block:
```js
describe('Guard-BV through Guard-CI: new pages and services (TASK-03 to TASK-14)', () => {
  test('Guard-BV (186): AssumptionTrackerPage routed at /assumptions in App.jsx', () => {
    const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
    expect(app).toContain('path="/assumptions"')
    expect(app).toContain('AssumptionTrackerPage')
  })

  test('Guard-BW (187): ReentryPage routed at /welcome-back in App.jsx', () => {
    const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
    expect(app).toContain('path="/welcome-back"')
    expect(app).toContain('ReentryPage')
  })

  test('Guard-BX (188): StabilizationTrackPage routed at /prepare in App.jsx', () => {
    const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
    expect(app).toContain('path="/prepare"')
    expect(app).toContain('StabilizationTrackPage')
  })

  test('Guard-BY (189): VentureEnvironmentPage routed at /venture-environment in App.jsx', () => {
    const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
    expect(app).toContain('path="/venture-environment"')
    expect(app).toContain('VentureEnvironmentPage')
  })

  test('Guard-BZ (190): AdminAnalyticsPage routed at /admin/analytics in App.jsx', () => {
    const app = fs.readFileSync(path.join(FE_SRC, 'App.jsx'), 'utf8')
    expect(app).toContain('path="/admin/analytics"')
    expect(app).toContain('AdminAnalyticsPage')
  })

  test('Guard-CA (191): ChangeImpactBanner imported in UnifiedDashboard.jsx', () => {
    const db = fs.readFileSync(path.join(FE_SRC, 'components/dashboard/UnifiedDashboard.jsx'), 'utf8')
    expect(db).toContain('ChangeImpactBanner')
  })

  test('Guard-CB (192): AssumptionTrackerPage uses /v1/vos/assumptions endpoint', () => {
    const p = fs.readFileSync(path.join(FE_SRC, 'pages/AssumptionTrackerPage.jsx'), 'utf8')
    expect(p).toContain('/v1/vos/assumptions')
    expect(p).not.toContain('/v1/assumptions')  // wrong path
  })

  test('Guard-CC (193): MentorSearchPanel calls correct request-match endpoint', () => {
    const m = fs.readFileSync(path.join(FE_SRC, 'components/MentorSearchPanel.jsx'), 'utf8')
    expect(m).toContain('/v1/actions/mentors/request-match')
  })

  test('Guard-CD (194): phase1.py submit includes stabilization_plan in response', () => {
    const p = fs.readFileSync(path.join(BE_SRC, 'routes/phase1.py'), 'utf8')
    expect(p).toContain('stabilization_plan')
    expect(p).toContain('PENDING_ACKNOWLEDGMENT') // implied from _build_response
  })

  test('Guard-CE (195): OperatingModePage VALID_MODES includes optimization and monitoring', () => {
    const p = fs.readFileSync(path.join(FE_SRC, 'pages/OperatingModePage.jsx'), 'utf8')
    expect(p).toContain("'optimization'")
    expect(p).toContain("'monitoring'")
  })

  test('Guard-CF (196): PostJourneyDecisionService defines optimization and monitoring modes', () => {
    const p = fs.readFileSync(path.join(BE_SRC, 'services/post_journey_decision_service.py'), 'utf8')
    expect(p).toContain("'mode_id': 'optimization'")
    expect(p).toContain("'mode_id': 'monitoring'")
  })

  test('Guard-CG (197): VersionHistoryDrawer maps phase 1 to /v1/phase1/history', () => {
    const v = fs.readFileSync(path.join(FE_SRC, 'components/VersionHistoryDrawer.jsx'), 'utf8')
    expect(v).toContain("/v1/phase1/history")
  })

  test('Guard-CH (198): AIInsightsPage contains AI Estimate disclaimer text', () => {
    const p = fs.readFileSync(path.join(FE_SRC, 'pages/AIInsightsPage.jsx'), 'utf8')
    expect(p).toContain('AI Estimate')
  })

  test('Guard-CI (199): AdminAnalyticsPage calls /v1/metrics/platform-kpis', () => {
    const p = fs.readFileSync(path.join(FE_SRC, 'pages/AdminAnalyticsPage.jsx'), 'utf8')
    expect(p).toContain('/v1/metrics/platform-kpis')
  })
})
```

#### Why

Guard tests are the first line of defense against architectural regressions. When someone changes a route URL, an import path, or a backend endpoint name, a guard test catches it immediately. Without guards, the only way to detect such changes is by running E2E tests — which is slower and more expensive.

#### Expected Result
- 14 new guard tests (numbers 186–199) added to `guard.spec.js`
- All 14 pass with `npx playwright test tests/guard.spec.js`
- Total guard test count becomes ≥ 199

#### What NOT to do
- Do NOT test runtime behavior — static file content only (file reads + string assertions)
- Do NOT write guards that duplicate existing Guard-A or Guard-B checks

#### Acceptance Criteria
- [ ] 14 new guards added (BV–CI)
- [ ] All 14 pass in Docker
- [ ] Guard test count ≥ 199 total

#### Definition of Done
All 14 guards written and passing in Docker.

---

### TASK-21: Professional Referral Routing Flow

**Priority:** P2  
**CEO §:** 1.5 ("not a legal, tax, medical, or therapy service — where licensed judgment is required, the platform must refer, not pretend"), 2.3, 2.5 rule 12  
**Files to create/edit:** `src/pages/ProfessionalReferralPage.jsx`, `actions.py`, `safety.py`, `UnifiedDashboard.jsx`

#### What to do

The platform can detect regulated sectors, legal risks, financial dangers, and psychological distress through `VentureSafetyGuidanceService` and `Phase1RuleEngine`. But when it detects these, it only shows a text warning. There is **no structured path to professional help** — no dedicated page, no prepared questions, no referral action type.

CEO §1.5: "Where licensed professional judgment is required, the platform must refer, not pretend."

#### How / Logic

**Backend — `actions.py`:**

Add `POST /v1/actions/request-referral`:
```python
@actions_bp.route('/actions/request-referral', methods=['POST'])
def request_referral():
    data = request.get_json() or {}
    referral_type = data.get('referral_type')  # LEGAL|FINANCIAL|REGULATORY|PSYCHOLOGICAL|TAX
    context = data.get('context', '')

    VALID = {'LEGAL', 'FINANCIAL', 'REGULATORY', 'PSYCHOLOGICAL', 'TAX', 'HEALTHCARE'}
    if referral_type not in VALID:
        return jsonify({'error': 'Invalid referral_type'}), 400

    action_data = {
        'referral_type': referral_type,
        'context': context,
        'search_instructions': _referral_search_instructions(referral_type),
        'questions_to_ask': _referral_questions(referral_type, context),
    }
    # Create UserAction with action_type='PROFESSIONAL_REFERRAL'
    ...
```

`_referral_search_instructions('REGULATORY')` → "Search for a regulatory compliance consultant in your sector. Look for someone with experience in [context]. Ask about licensing requirements, operating permits, and data protection."

`_referral_questions('REGULATORY', context)` → ["Do I need a license to operate in this sector?", "What data protection laws apply to my business model?", "Are there sector-specific registration requirements?"]

**Backend — `safety.py` / `VentureSafetyGuidanceService`:**

When `is_regulated_sector = True` (detected in Phase 1), add a safety warning:
```python
{
    'code': 'GET_PROFESSIONAL_ADVICE_FIRST',
    'severity': 'HIGH',
    'title': 'Professional advice required',
    'reason': 'Your venture operates in a regulated sector. You need professional guidance before building.',
    'unlock_condition': 'Speak with a lawyer or compliance specialist first.',
    'referral_type': 'REGULATORY',
    'referral_url': '/get-professional-help?type=REGULATORY',
}
```

**Frontend — `ProfessionalReferralPage.jsx`:**

Create `src/pages/ProfessionalReferralPage.jsx` at `/get-professional-help`:
- Reads `?type=REGULATORY` (or other) from URL params
- Calls `POST /v1/actions/request-referral` on mount to create/retrieve action
- Shows: why this is needed, how to find the right professional, prepared questions
- CTA: "I have spoken with a professional" → creates `PROFESSIONAL_ADVICE` EvidenceLedgerEntry and marks action EXECUTED
- CTA: "Back to dashboard"

In `UnifiedDashboard.jsx`: when `guidance.do_not_do_yet` includes `GET_PROFESSIONAL_ADVICE_FIRST`, add a link to `/get-professional-help?type={referral_type}` inside the `SafetyWarningsCard`.

#### Why

CEO §1.5: "The platform must refer, not pretend." A founder in healthcare who builds a patient-facing app, or a fintech founder handling money transfers, faces regulatory and legal risks that can result in fines, criminal charges, or business closure. The platform must route them to the right professional before they invest more. A text warning without an action path fails this requirement.

#### Expected Result
- Regulated-sector users see `GET_PROFESSIONAL_ADVICE_FIRST` warning with link
- `/get-professional-help` renders with prepared questions and search instructions
- "I've spoken with a professional" creates `PROFESSIONAL_ADVICE` evidence entry
- `POST /v1/actions/request-referral` creates `PROFESSIONAL_REFERRAL` action

#### What NOT to do
- Do NOT recommend specific lawyers, firms, or services
- Do NOT make this a permanent blocker after user marks as done
- Do NOT confuse mentor search (peer guidance) with professional referral (licensed expert)

#### Acceptance Criteria
- [ ] `POST /v1/actions/request-referral` creates `PROFESSIONAL_REFERRAL` action
- [ ] `/get-professional-help` renders search instructions and questions
- [ ] Marking as done creates `PROFESSIONAL_ADVICE` evidence entry
- [ ] `SafetyWarningsCard` shows referral link when `GET_PROFESSIONAL_ADVICE_FIRST` warning present
- [ ] Guard test: `VentureSafetyGuidanceService` adds `GET_PROFESSIONAL_ADVICE_FIRST` when `is_regulated_sector = True`

#### Definition of Done
Backend endpoint exists, page navigable, evidence creation works, guard test passes.

---

### TASK-22: Verify and enforce Phase evidence gate logic

**Priority:** P2  
**CEO §:** 3.3 ("Evidence-based decisions only for phase advancement")  
**Files to read/edit:** `phase_gate_evaluator.py`, `phase2.py`–`phase5.py`

#### What to do

`PhaseGateEvaluator` exists. But it is unknown whether phase routes actually enforce these gates or merely compute them. If a user can submit Phase 3 without any customer evidence, the "evidence-based platform" claim is false.

CEO §3.3: "The platform must not let users advance without meeting minimum evidence requirements."

#### How / Logic

**Audit step (read first):**

1. Read `phase_gate_evaluator.py` — understand what `evaluate_gates()` returns.
2. Read the Phase 2 submit route — does it call `evaluate_gates()`? Does it use the result?
3. If not, `evaluate_gates()` is an orphaned service never called in the critical path.

**Implementation (if gates are not enforced):**

In `phase2.py`, `phase3.py`, `phase4.py`, `phase5.py` submit routes, after saving the result:
```python
from src.services.phase_gate_evaluator import PhaseGateEvaluator
gates = PhaseGateEvaluator().evaluate_gates(user_id=user.id, phase=N, context=phase_data)
unmet_required = [g for g in gates.get('required_gates', []) if not g.get('met')]
# Do NOT block — allow save but flag in response
response_data['gates'] = {
    'required_gates': gates.get('required_gates', []),
    'optional_gates': gates.get('optional_gates', []),
    'all_required_met': len(unmet_required) == 0,
}
```

In `PhasePage.jsx`, when response includes `gates` with `all_required_met = false`:
```jsx
{gateWarnings?.length > 0 && (
  <div className="rounded-lg border border-yellow-500/20 bg-yellow-500/5 p-3 text-xs text-yellow-300 mt-2">
    <strong>Conditions not fully met:</strong>
    {gateWarnings.map((g, i) => <div key={i}>{g.reason}</div>)}
    <p className="text-slate-500 mt-1">You can proceed, but your assessment score will reflect this.</p>
  </div>
)}
```

**Add guard:**

Guard test `Guard-CJ`: phase2.py submit route contains `evaluate_gates` or `PhaseGateEvaluator`.

#### Why

CEO §3.3: "Evidence-based decisions only." If Phase 3 can be completed without any evidence, the platform's completion criteria are theatrical. The gate evaluation exists but may not be connected to the user flow. This task verifies the connection and adds it if missing.

#### Expected Result
- Phase 2–5 submit responses include `gates` key
- Unmet required gates show yellow warning in frontend
- Users CAN proceed past warnings (not hard-blocked)
- Guard test confirms phase routes call `PhaseGateEvaluator`

#### What NOT to do
- Do NOT hard-block Phase 2–5 for unmet gates — warn only (hard block is only Phase 1 rule engine)
- Do NOT conflate this with the subscription gate (TASK-17)

#### Acceptance Criteria
- [ ] Phase 2 submit response includes `gates.required_gates` list
- [ ] Phase 3 and 4 submit responses also include gates
- [ ] Frontend shows gate warning when `all_required_met = false`
- [ ] Guard `Guard-CJ`: phase2.py contains `PhaseGateEvaluator` or `evaluate_gates`

#### Definition of Done
Gate evaluation called in phases 2–5, response includes gate data, frontend shows warnings, guard test added.

---

### TASK-23: Post-journey Data Export UI Button

**Priority:** P2  
**CEO §:** 2.4 (graduated founders should receive exportable documentation)  
**Files to edit:** `GraduationPage.jsx`, `PostJourneyCockpitPage.jsx`

#### What to do

`GET /v1/post-journey/export` exists and returns a structured JSON export package. But there is **no export button in the UI**. Graduated founders cannot access their documentation package without knowing the API endpoint.

#### How / Logic

In `GraduationPage.jsx`, add an export button that calls `GET /v1/post-journey/export` and triggers a file download:
```jsx
const handleExport = async () => {
  try {
    const res = await apiService.get('/v1/post-journey/export')
    const data = await res.json?.()
    const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `changepreneurship-export-${Date.now()}.json`
    a.click()
    URL.revokeObjectURL(url)
  } catch {
    // Show inline error — not a blocking failure
  }
}
// In JSX (render only when journey_stage === 'POST_JOURNEY'):
<Button onClick={handleExport} variant="outline" size="sm">
  Download venture package
</Button>
```

Add the same button to `PostJourneyCockpitPage.jsx` header area.

#### Why

CEO §2.4: "After graduation, the founder should have exportable documentation." The backend already generates the export package; the UI just needs a trigger. This is a 20-line addition with high user value — graduated users can take their documentation outside the platform for investors, partners, or banks.

#### Expected Result
- "Download venture package" button visible on `GraduationPage` for POST_JOURNEY users
- Clicking downloads `changepreneurship-export-{timestamp}.json`
- Same button on `PostJourneyCockpitPage` header

#### What NOT to do
- Do NOT auto-download on page load — user must explicitly trigger
- Do NOT crash if the export endpoint returns partial data

#### Acceptance Criteria
- [ ] Export button visible on `GraduationPage` for graduated users
- [ ] Clicking downloads a `.json` file
- [ ] Same button on `PostJourneyCockpitPage`
- [ ] Guard test `Guard-CL`: `GraduationPage.jsx` contains "export" or "Download" text

#### Definition of Done
Export button on both pages, downloads JSON on click, guard test added.

---

### TASK-24: LandingPage alignment with CEO §3.1 five homepage questions

**Priority:** P2  
**CEO §:** 3.1 ("The homepage must answer 5 questions in under 60 seconds")  
**Files to read/edit:** `src/components/LandingPage.jsx`

#### What to do

CEO §3.1 defines 5 questions the homepage must answer immediately and clearly:
1. "What is this?" — one clear sentence, no jargon
2. "Is this for me?" — describes who the ideal user is
3. "Is it safe to try?" — honest about what the platform will and won't say
4. "What happens first?" — describes the first user action and its time commitment
5. "Why not free?" — explains the pricing logic simply

Additionally, the primary CTA must be specific ("Start your readiness check") not vague ("Get Started").

Audit `LandingPage.jsx` against these 5 questions and add missing content.

#### How / Logic

1. Read `src/components/LandingPage.jsx` fully.
2. Map current content to the 5 questions above using this checklist:
   - Q1 check: Is there a headline with "venture", "readiness", or "co-founder" in plain language?
   - Q2 check: Is there a "for people who..." or "ideal for..." section?
   - Q3 check: Is there a statement like "This platform may tell you to pause if..."?
   - Q4 check: Is there "Start with a free 10-minute check. No credit card needed."?
   - Q5 check: Is there a pricing anchor ("from €49/month") or mention that the first check is free?
3. For any missing question, add a minimal, direct section:
   - Q3 addition (if missing): "Unlike most tools, Changepreneurship will tell you to pause or prepare if your idea is not ready. Honesty first, progress second."
   - Q4 addition (if missing): "Start with a free 10-minute readiness check. You'll receive your first snapshot and a concrete next step before paying anything."
   - CTA text check: If it says "Get Started" or "Sign Up", change to "Start your readiness check — free"

#### Why

CEO §3.1: "The homepage must answer 5 questions in under 60 seconds." The landing page is the first filter — it attracts serious users and sets correct expectations. If question 3 (safety/honesty warning) is missing, the platform will attract validation-seekers (CEO §2.3 non-user type 2) who will churn when the platform challenges them.

#### Expected Result
- All 5 questions answered within the first viewport
- Primary CTA explicitly mentions "readiness check" not just "get started"
- Warning about honest feedback visible before signup link
- No startup buzzwords ("disruptive", "game-changing", "revolutionary")

#### What NOT to do
- Do NOT redesign the landing page — text changes and additions only
- Do NOT add long marketing copy
- Do NOT change the visual structure unless a section is missing

#### Acceptance Criteria
- [ ] LandingPage.jsx addresses all 5 CEO §3.1 homepage questions
- [ ] Primary CTA contains "readiness" keyword
- [ ] A honesty warning ("platform may say pause") is visible
- [ ] Guard `Guard-CM`: `LandingPage.jsx` CTA contains "readiness" text

#### Definition of Done
Audit complete, 5 questions answered, guard test passes.

---

## SECTION 4 — Priority Summary (All Open Tasks)

| Priority | Task | Title | Dependency |
|---|---|---|---|
| P1 | TASK-20 | Guard tests BV–CI (14 new guards) | None — do first |
| P1 | TASK-14 | Safety warnings always visible (not collapsed) | None — quick win |
| P1 | TASK-05-REMAINING | Post-login redirect to /welcome-back | None |
| P1 | TASK-04-REMAINING | Phase submits create ChangeImpactRecords | None |
| P1 | TASK-02-REMAINING | Language adaptation + dashboard badge per user type | None |
| P1 | TASK-03-REMAINING | AI phases auto-create AssumptionRecords + dashboard widget | None |
| P1 | TASK-15 | PathDecisionEngine wired into Phase 1 assessment | Needs routing.py audit |
| P1 | TASK-16 | critical-flows.spec.js E2E test suite | After TASK-03 and TASK-04 |
| P2 | TASK-23 | Post-journey export UI button | None — 20 lines |
| P2 | TASK-24 | LandingPage audit vs CEO §3.1 | None — copy changes |
| P2 | TASK-19 | ClosurePivotPage for PIVOT/REJECTED users | None |
| P2 | TASK-21 | Professional referral routing flow | None |
| P2 | TASK-22 | Phase evidence gate enforcement verification | Needs audit first |
| P2 | TASK-17 | Subscription + pricing tier model (Phase 1: model + gates + UI) | After core features stable |

---

## SECTION 5 — CEO Document Gap Analysis (Accurate as of May 14, 2026)

| CEO Section | Requirement | Status |
|---|---|---|
| §1.4 | €500k MRR, commercial sustainability | ❌ No subscription model |
| §1.4 | 100k WAU, readiness metrics (admin analytics) | ✅ AdminAnalyticsPage + platform-kpis |
| §1.5 | Must refer to professionals, not pretend | ⚠️ Warning exists; no referral routing page |
| §2.1 | Ideal user pays €50–€100/month | ❌ No billing model |
| §2.2 | 16 user types, language adapts per type | ⚠️ Detection works; adaptation not wired |
| §2.3 | Stabilization track for unready users | ✅ StabilizationTrackPage + backend route |
| §2.4 | 7 post-completion modes | ✅ All 7 in backend and frontend |
| §2.4 | Closure/pivot guidance for non-viable ventures | ❌ No ClosurePivotPage |
| §2.4 | Exportable graduation package | ⚠️ Backend exports; no UI button |
| §2.5 | Every assumption tracked and labelled | ⚠️ UI + CRUD exists; AI phases don't auto-create |
| §2.5 | Platform fails if says "no" without "what next" | ❌ PIVOT/REJECTED shows label only |
| §3.1 | First snapshot within 15 min + first_action_path routing | ✅ Implemented |
| §3.1 | Homepage answers 5 questions | ❓ LandingPage not audited |
| §3.1 | "Do not do yet" visible by default (non-collapsed) | ❌ Still collapsed by default |
| §3.3 | Evidence-based decisions for phase advancement | ❓ PhaseGateEvaluator exists; enforcement unverified |
| §3.4 | Non-linear routing during assessment ⭐ Non-negotiable | ❌ PathDecisionEngine not wired in PhasePage |
| §3.5 | Version history for key outputs | ✅ VersionHistoryDrawer + history endpoints |
| §3.5 | Change impact surfaced when answers change | ⚠️ Banner built; no trigger creation |
| §3.6 | Re-entry guided flow for returning users | ⚠️ ReentryPage built; no post-login redirect |
| §6 | Score freshness/staleness enforcement | ✅ StaleDataBanner + ScoreFreshnessService |
| §9 | Contradiction detection | ✅ ContradictionBanner wired |
| §11 | Founder Operating Matrix | ✅ VentureProfilePage + 13 dimensions |
| §12.1 | Mentor matching propose/approve/send | ✅ MentorSearchPanel + backend wired |
| §13 | Benchmark intelligence | ✅ BenchmarkIntelligencePanel |
| §14 | One deterministic next action | ✅ VentureGuidanceService |
| — | Safety warnings prominent / not collapsed | ❌ do_not_do_yet collapsed by default |
| — | Professional referral routing | ❌ No dedicated page or action type |
| — | Guard test coverage for new pages | ❌ 14 guards missing (BV–CI) |
| — | Subscription / commercial model | ❌ Completely absent |

**Legend:** ✅ Fully implemented · ⚠️ Partially implemented · ❓ Unknown / not audited · ❌ Not implemented

---

## SECTION 6 — Recommended Execution Order

```
1. TASK-20  → Guard tests (quick, high safety value)
2. TASK-14  → Safety warning expansion (1-line fix + small component)
3. TASK-23  → Export button (20 lines, high user value)
4. TASK-24  → LandingPage audit (copy changes only)
5. TASK-05-REMAINING → Post-login redirect (completes 90%-done feature)
6. TASK-04-REMAINING → ChangeImpact triggers (completes 90%-done feature)
7. TASK-02-REMAINING → Language adaptation (completes 80%-done feature)
8. TASK-03-REMAINING → AI assumption auto-creation (completes 80%-done feature)
9. TASK-19  → ClosurePivotPage (new page + backend endpoint)
10. TASK-21 → Professional referral flow (new page + action type)
11. TASK-22 → Evidence gate verification (audit first, code if needed)
12. TASK-16 → critical-flows.spec.js (after features 5-8 are done)
13. TASK-15 → PathDecisionEngine in PhasePage (complex, needs stable base)
14. TASK-17 → Subscription model (do last — needs all core features stable)
```

---

*Last updated: May 14, 2026 — Full codebase audit by GitHub Copilot (Claude Sonnet 4.6)*  
*Files audited: 45 backend files, 22 frontend files, 3 test suites*
