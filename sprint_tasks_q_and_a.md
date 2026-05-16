# Sprint Tasks — from Q&A Review (May 2026)

Tasks derived from `questions.md` analysis. Priority order: P0 = blocker, P1 = critical, P2 = important, P3 = UX improvement.

---

## P0 — BUGS (ship-blockers)

### BUG-1 — Assumptions save does nothing
**File:** `changepreneurship-enhanced/src/pages/AssumptionTrackerPage.jsx`  
**Root cause:** Uses `apiService.get()` / `apiService.post()` / `apiService.patch()` which do not exist. ApiService only exposes `apiService.request(endpoint, options)` which returns `{ success, data }` — not a raw Response with `.json()`.

**Fix:**
```diff
- const res = await apiService.get('/v1/vos/assumptions')
- const data = await res.json?.()
- if (Array.isArray(data?.assumptions)) {
+ const res = await apiService.request('/v1/vos/assumptions')
+ if (res.success && Array.isArray(res.data?.assumptions)) {

- const res = await apiService.post('/v1/vos/assumptions', { ... })
- const data = await res.json?.()
- if (data?.assumption) {
+ const res = await apiService.request('/v1/vos/assumptions', { method: 'POST', body: JSON.stringify({ ... }) })
+ if (res.success && res.data?.assumption) {

- const res = await apiService.patch(`/v1/vos/assumptions/${id}`, { status })
- if (res.ok || res.status === 200) {
-   const data = await res.json?.()
-   setAssumptions(prev => prev.map(a => a.id === id ? (data?.assumption || { ...a, status }) : a))
+ const res = await apiService.request(`/v1/vos/assumptions/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) })
+ if (res.success) {
+   setAssumptions(prev => prev.map(a => a.id === id ? (res.data?.assumption || { ...a, status }) : a))
```

**Acceptance:** User can type assumption text, click Add, and it appears in the list. Refresh reloads it. Status change (Tested / Validated) persists.

---

### BUG-2 — AI Insights never loads (Groq API key missing/expired)
**File:** `changepreneurship-backend/src/services/llm_client.py`  
**Root cause:** Single provider (Groq), no fallback. If `GROQ_API_KEY` is unset or expired → all AI Insights calls fail silently.

**Fix — Add multi-provider fallback chain:**
1. Read `LLM_PROVIDER_CHAIN` env var (comma-separated, e.g. `groq,gemini,mistral`)
2. On each call: try providers in order, return first successful response
3. Add Gemini Flash free tier provider (`https://generativelanguage.googleapis.com/v1beta/models/gemini-1.5-flash:generateContent`)
4. Add Mistral free tier provider (`https://api.mistral.ai/v1/chat/completions` with `open-mistral-7b`)
5. Ollama as local fallback for dev (`http://localhost:11434`)

**Env vars to add to `.env` and `docker-compose.yml`:**
```
GROQ_API_KEY=...              # existing
GEMINI_API_KEY=...            # new — free at aistudio.google.com
MISTRAL_API_KEY=...           # new — free at console.mistral.ai
LLM_PROVIDER_CHAIN=groq,gemini,mistral
LLM_FALLBACK_TIMEOUT_SECONDS=10
```

**Acceptance:** If Groq fails, AI Insights loads using Gemini or Mistral. No blank page. Error shown only if all providers fail.

---

## P1 — CRITICAL IMPROVEMENTS

### TASK-A1 — Dashboard Cockpit Redesign
**Current problem:** Long scroll, too much information, no clear hierarchy.

**Target layout — single-screen cockpit (1440px):**
```
┌──────────────────────────────────────────────────────────┐
│  TOP BAR: Venture name + Phase + Gate status + Score     │
├──────────────────┬───────────────────┬───────────────────┤
│  NEXT ACTION     │  BLOCKERS         │  QUICK ACTIONS    │
│  (1 item only)   │  (max 3)          │  + Add Evidence   │
│                  │                   │  ▶ Run Assessment │
│                  │                   │  ⚙ Strategy       │
├──────────────────┴───────────────────┴───────────────────┤
│  READINESS TREND  [sparkline]   +5 vs last week          │
│  EVIDENCE: 7 items • 3 validated • 4 pending             │
└──────────────────────────────────────────────────────────┘
```

**Rules:**
- **One** next action shown (not a list) — the most important one from `venture_state.next_required_action`
- Blockers: max 3 visible, with "show more" toggle
- Quick actions: Add Evidence, Run Assessment, View Strategy — always visible
- Readiness score sparkline: last 30 days, no table
- Remove: long phase progress bars, duplicate action lists, raw JSON debug text
- Mobile: stack vertically, same 3 zones just stacked

**Files:**
- `changepreneurship-enhanced/src/pages/UnifiedDashboard.jsx` (or equivalent)
- Keep all API calls, just reorganize the render output

---

### TASK-A2 — LLM Fallback Provider Chain (backend)
See BUG-2 above. Separate task because it also needs:
- Health check endpoint `GET /api/v1/llm/status` that returns which providers are reachable
- Frontend: show "AI Insights unavailable — all providers down" with retry button when all fail
- Cache: successful responses cached for 1h to reduce API calls

---

### TASK-A3 — Value Zone UX Clarification
**Current problem:** Purpose unclear, visually similar to Strategy Engine.

**Changes:**
1. Rename page title from "Value Zone" to **"Validation Map"** (or subtitle it)
2. Add top banner: *"This page shows whether your validated evidence supports your value proposition claims."*
3. Each claim card shows: claim text + tier badge + evidence count + "Add Evidence" button if count=0
4. Claims with 0 evidence get a red outline and "No evidence — this is a hypothesis" label
5. Remove any sections that duplicate Strategy Engine content

**Files:** `changepreneurship-enhanced/src/pages/ValueZonePage.jsx`

---

## P2 — IMPORTANT

### TASK-B1 — Venture Environment page: fix UI and add onboarding copy
**Current issues:**
- Page 500'd (fixed: `vr.idea_raw` bug) — needs rebuild
- UI doesn't explain what "Venture Environment" means
- 12 component modules shown without context

**Changes:**
1. Add explanation header: *"Your operating environment tracks what you've built — documents, systems, metrics, and infrastructure. This is required before Phase 7 (external readiness)."*
2. Each module card must show: status badge + what is missing + direct action button
3. "MISSING" modules show in red with CTA "What do I need to create this?"
4. Add link to CEO §6 reference in tooltip

**Files:** `changepreneurship-enhanced/src/pages/VentureEnvironmentPage.jsx`

---

### TASK-B2 — Assumptions: add evidence linking UI
After BUG-1 is fixed:
1. Assumption card shows a "+ Link Evidence" button
2. Clicking opens a dropdown/modal with evidence items from Evidence Ledger
3. Selecting an item calls `PATCH /v1/vos/assumptions/:id` with `{ evidence_ids: [...] }`
4. Linked evidence shows as a badge with `ArrowRight` to Evidence Ledger

**Why:** This closes the loop between "I tested this assumption" and "here is the evidence that proves/disproves it".

---

### TASK-B3 — Strategy Engine: fix loading state and add clear page purpose
**Current issues:**
- 500'd (fixed: wrong import) — needs rebuild
- No clear "This is the decision cockpit" header copy
- When strategy data loads, evidence_sentences section is buried

**Changes:**
1. Add header copy: *"The Strategy Engine synthesises your evidence, phase gates, and venture state into a recommended next decision."*
2. "Strategic Mode" badge (IN_PROGRESS / STABILIZE / OPERATE / GROW) — always visible at top
3. "Why this mode?" expandable section with 3 key reasons
4. Evidence panel: show `claim_label` prominently, not just `impact_sentence`

---

## P3 — UX IMPROVEMENTS

### TASK-C1 — Navigation: add icon tooltips for all sidebar items
Many users don't know what "Venture Environment" or "Value Zone" means from the icon alone.
- Add tooltip text on hover for each nav item
- On mobile: show label under icon

### TASK-C2 — Add "empty state" page for new users
New users who haven't completed Phase 1 land on Strategy Engine / Value Zone with blank content.
- Each page should detect if `readiness_score == 0` and show "Start with Phase 1 assessment" card instead of empty state

### TASK-C3 — AI Insights: show stale cache when providers down
When all LLM providers fail, show last cached response with timestamp ("Generated 2 hours ago") instead of blank.

---

## Delivery order

```
BUG-1  →  BUG-2  →  TASK-A2  →  TASK-A1  →  TASK-A3
→  TASK-B1  →  TASK-B2  →  TASK-B3
→  TASK-C1, C2, C3 (parallel)
```

BUG-1 and BUG-2 are ship-blockers and must be first.
