# Frontend Architecture and UI System

The Changepreneurship web client (`changepreneurship-enhanced/`) is a **React 19 + Vite 8 + Tailwind CSS 4 + Radix UI** single-page application paired with a lightweight **static GitHub Pages marketing site** (`docs/`).

---

## 1. Application Shell & Context Hierarchy (`src/App.jsx` & `src/contexts/`)

`App.jsx` lazy-loads `44` route pages across `60` React Router routes inside `6` coordinated contexts:

```mermaid
flowchart TD
    Root["App.jsx (React Router)"] --> Theme["ThemeProvider (Obsidian Navy / Light)"]
    Theme --> I18n["I18nProvider (EN / NL Dictionary)"]
    I18n --> Auth["AuthProvider (Session + Email Verification)"]
    Auth --> Nav["NavigationProvider"]
    Nav --> Assess["AssessmentProvider (Step 0 + Phases 1-7 Drafts)"]
    Assess --> AuthLayout["AuthenticatedLayout"]
    AuthLayout --> VS["VentureStateProvider (/api/v1/venture/state)"]
    VS --> Pages["44 Lazy-Loaded Pages"]
```

| Context (`src/contexts/`) | Responsibility |
| --- | --- |
| `ThemeContext.jsx` (+ `themeState.js`) | Dual-theme toggle between **Obsidian Navy** (default dark glass theme) and **Light**, persisted in `localStorage` and mirrored via `src/styles/obsidianTheme.css`. |
| `I18nContext.jsx` | Bilingual English (`en`) and Dutch (`nl`) translation switching across landing, navigation, Step 0, assessment, and telemetry UI. |
| `AuthContext.jsx` | Session cookie/token lifecycle, user object, starter credit eligibility, and protected route redirection. |
| `NavigationContext.jsx` | Sidebar, mobile drawer, and breadcrumb navigation state across phases and tools. |
| `AssessmentContext.jsx` | Active phase progress, local draft buffering, and cross-context custom events (`cp:phase-complete`). |
| `VentureStateContext.jsx` | Single frontend source of truth fetching `GET /api/v1/venture/state` & `POST /api/v1/venture/state/refresh` on mount, window focus, `cp:phase-complete`, and `cp:evidence-added`. |

### Route Groups (`App.jsx` — 60 Routes)
- **Public Routes**: `/` (`LandingPage`), `/resources` (`ProjectResourcesPage`), `/login`, `/pricing`, `/terms`, `/privacy-notice`, `/reset-password`, `/verify-email`, `/v/:slug` (`PublicValidationSurveyPage`), `/share/:token` (`SharedDeliverablePage`), `/workspaces/invitations/accept`, `/account-deleted`.
- **Journey & Assessment Routes**: `/onboarding`, `/prepare`, `/assessment`, `/assessment/:slug` (Step 0 + Phases 1–7), `/outcome-follow-up`, `/stabilization`, `/pivot-or-close`, `/graduation`, `/post-journey`, `/mode/:mode`.
- **Venture Brain, Blueprint & Execution**: `/dashboard`, `/venture-profile`, `/venture-builder`, `/venture-blueprint`, `/strategy-engine`, `/mind-mapping`, `/value-zone`, `/venture-environment`, `/evidence-ledger`, `/assumptions`, `/action-center`, `/mvp-action-review`, `/startup-toolkit`, `/financial-records`.
- **AI, Billing, Workspaces & Privacy**: `/ai-insights`, `/ai-insights/recommendations`, `/billing`, `/workspaces`, `/notifications`, `/privacy`, `/consent-settings`, `/account-settings`, `/connected-accounts`, `/get-professional-help`, `/help`, `/system-health`, plus legacy compatibility redirects.

---

## 2. Step 0, Active Answer Coach & Smart Question Navigator

Designed around founder clarity rather than exposing raw internal system wiring:

| Component (`src/components/assessment/`) | Role |
| --- | --- |
| `FounderReadinessStep0.jsx` | Implements **Step 0 — Entrepreneurial Readiness** (*"Is someone able to be an entrepreneur?"*) ahead of Phase 1 across 8 readiness & capacity pillars (`GET/POST /api/v1/step0/founder-fit`). |
| `AnswerCoachPanel.jsx` (+ `answerCoachState.js`) | Inline AI coaching panel (`POST /api/v1/assessment/answer-coach`) that helps stuck founders sharpen vague ideas into concrete, testable answers and 1-click apply suggestions. |
| `SmartQuestionNavigator.jsx` (+ `smartQuestionNavigatorState.js`) | Replaces raw collapse lists with a clickable segmented progress bar, search/status filters (`All`, `Unanswered`, `Answered`), answer previews, and a 1-click **"Return to Question X"** anchor. |
| `journeyDependencyGraph.js` | Maps upstream-to-downstream question connections cleanly. **Design Invariant:** internal `Feeds:` consumer badges stay internal to AI/CKPG context packets (`KnowledgeGraphEngine`) and are hidden from end-user question prompts. |

---

## 3. Venture Blueprint, Master Tree & Visual Telemetry

- **`VentureTreeExplorer.jsx` & `ventureTreeState.js` (`src/components/venture/`)**: Interactive explorer for Track A (`F1..F8`), Track B, and the 10-step Online Launch Blueprint (`81` checks).
- **`VentureBlueprintPage.jsx`**: Full 19-chapter handbook reader exposing interactive checklists, business type matrices (`32`), procedures (`19`), and executable formulas (`50`) mapped via CKPG v3.0.
- **Visual Telemetry Strips (`src/components/venture/` & `src/components/dashboard/`)**:
  - `DashboardTelemetryStrip.jsx` & `TelemetryOverviewStrip.jsx`
  - `EnablementPulseCard.jsx` (`enablementPulseState.js`)
  - `ReadinessSankeyPanel.jsx`
  - `RunwayBurndownChart.jsx` (`runwayBurndownState.js`)

---

## 4. Public Static Landing Page (`docs/` → GitHub Pages)

In addition to the full authenticated SPA (`LandingPage.jsx`), the repository ships a **zero-backend static bilingual landing page** in `docs/` (`https://noodzakelijk-online.github.io/001-Changepreneurship/`):

- **Files**: `docs/index.html`, `docs/styles.css`, `docs/app.js`, `docs/.nojekyll`, `docs/favicon.ico`, `docs/favicon-32.png`, `docs/logo-192.png`.
- **Interactive Modules (`docs/app.js`)**:
  1. **Hero Live Venture Graph**: 5 clickable nodes (`Founder Fit`, `Customer`, `Offer`, `Economics`, `Next Step`) + 3 simulation pills (`Baseline`, `Shift target segment`, `Runway drops < 3m`) demonstrating live downstream AI ripple + founder sign-off.
  2. **8-Stage Journey Explorer (`Step 0 → Phase 7`)**: Interactive stage switcher showing each stage's `Evidence gate`, `AI executes`, `Your top-level direction`, and Workspace Snapshot preview.
  3. **Client-Side 60-Second Stress-Test**: Mirrors `FirstSnapshotService._compute` locally in JavaScript (zero backend requests), adds 3 one-click presets (`Healthtech`, `Side-Hustle`, `Early Idea`), SVG readiness arc gauge, `AI prepares next` + `Your top-level direction` outputs, and clipboard export.
  4. **Deliverables Proof Lens Viewer**: Switches between 3 anonymized sample deliverables and filters verified evidence vs. open assumptions.

---

**Related Wiki Pages:** [Home](./Home.md) · [Architecture and Codebase Map](./Architecture-and-Codebase-Map.md) · [Core Features and Workflows](./Core-Features-and-Workflows.md) · [Testing, CI, and Quality Gates](./Testing-CI-and-Quality-Gates.md)
