<div align="center">

# Changepreneurship

### Venture-building simplified.

**An evidence-led operating system that helps founders turn a venture idea into clear decisions, practical experiments, and a venture they can actually run.**

[![CI](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/workflows/ci.yml/badge.svg)](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/workflows/ci.yml)

</div>

---

## Stay with the bigger picture

Founders should not have to learn dozens of business frameworks before they can move forward. Changepreneurship keeps the experience focused on three things:

> **What is the decision? What evidence do we need? What should happen next?**

Behind that simple experience, the Venture Brain connects business knowledge, venture context, dependencies, assumptions, and evidence. The frameworks stay in the background; the founder stays in control.

```mermaid
flowchart LR
    F[Founder context] --> B[Changepreneurship Brain]
    B --> D[Clear decision]
    B --> E[Evidence to collect]
    B --> A[Practical next action]
    E --> V[Living venture record]
    D --> V
    A --> V
```

## From possibility to a defensible next move

| | Founder focus | What changes |
| --- | --- | --- |
| 🧭 **1. Understand** | Readiness, motivation, constraints, and operating conditions | A grounded view of what is possible now. |
| 💡 **2. Define** | Problem, customer, value direction, and venture concept | A clearer venture worth investigating. |
| 🔎 **3. Validate** | Demand, alternatives, assumptions, and market signals | Evidence replaces intuition where it matters most. |
| 🧱 **4. Design** | Business model, positioning, delivery, and viability | The choices start to form a coherent system. |
| 🧪 **5. Test** | Concepts, experiments, learning criteria, and feedback | Claims become testable. |
| ⚙️ **6. Build** | Resources, operating environment, relationships, and execution | The venture becomes more actionable and accountable. |
| 🚀 **7. Prove** | Prototype evidence and responsible next-step decisions | A clearer basis to continue, adapt, pause, or scale. |

The journey is adaptive. Progress, evidence gaps, contradictions, and venture context determine what the founder needs next. Completing a questionnaire is never treated as proof that a venture is ready.

## What founders get

| A living venture record | Evidence-led decisions | Guided momentum |
| --- | --- | --- |
| Cross-phase venture profile, founder operating matrix, and connected venture components. | Assumptions, evidence ledger, contradiction checks, change-impact prompts, and decision framing. | Action cards, deliverables, version history, print-ready exports, and post-journey paths. |

### The Venture Brain, kept out of the way

The Brain maintains **44 connected venture components** - including customer system, value proposition, economic model, operations, governance, risk, and performance learning.

For every component, it connects the founder's current input to the relevant dependency, evidence request, decision framing, and next action. A founder does not need to navigate the underlying models or see internal routing logic. They describe their current state, desired state, accountable owner, and key assumption; Changepreneurship handles the complexity in the background.

## Built to keep founders in control

- **Evidence before confidence.** Assumptions remain visible until direct evidence supports them.
- **No false readiness.** Missing evidence, contradictions, safety constraints, and unvalidated phases slow down claims instead of being hidden.
- **AI is support, not authority.** Configured providers can generate contextual summaries and consensus-oriented insights, but never replace evidence, professional advice, or validation.
- **Controlled actions.** Higher-impact actions use policy boundaries and confirmation. Untrusted input cannot silently trigger autonomous execution.
- **Founder data matters.** Authentication, privacy export/deletion, and resource-level access boundaries are part of the product, not an afterthought.

When a configured AI provider cannot be used, the application fails safely rather than manufacturing a successful result. Live usage is metered; optional prepaid-credit replenishment uses Stripe-hosted one-time Checkout and signed webhooks.

## For builders and operators

<details>
<summary><strong>Technology</strong></summary>

| Layer | Technology and responsibility |
| --- | --- |
| Founder application | React 19, Vite, Tailwind CSS, Radix UI, and a responsive dashboard experience. |
| Product API | Flask 3 and SQLAlchemy services for assessments, venture state, evidence, actions, privacy, billing, and integrations. |
| Runtime | PostgreSQL, Redis, Alembic migrations, Docker Compose, Caddy reverse proxy, and health checks. |
| Quality controls | Unit/API tests, frontend lint/build checks, Playwright smoke tests, and documented acceptance criteria. |

The canonical frontend is in `changepreneurship-enhanced/`; the API and domain services are in `changepreneurship-backend/`. Founder sessions use the backend registration and login flow; there is no client-side authentication bypass.

</details>

<details>
<summary><strong>Run locally</strong></summary>

### Prerequisites

- Docker Desktop with Docker Compose
- Git
- A private `.env` file created from `.env.example`

```bash
git clone https://github.com/Noodzakelijk-Online/001-Changepreneurship.git
cd 001-Changepreneurship

# Create a local, uncommitted configuration file.
cp .env.example .env

# Replace every CHANGE_ME value before starting. Keep real provider and Stripe
# credentials blank unless you intend to configure and verify those integrations.
docker compose up --build -d

docker compose ps
curl http://localhost:5000/api/health
```

For local access, use `http://localhost:3000` for the frontend and `http://localhost:5000/api/health` for backend health. Caddy serves the configured HTTPS origin on ports 80 and 443; configure its domain, DNS, and secrets before treating it as public.

Do not set `ENABLE_TEST_HELPERS=true` in a production environment. Production startup is designed to reject that configuration.

</details>

<details>
<summary><strong>Verify a change</strong></summary>

```bash
# Backend
cd changepreneurship-backend
python -m pytest tests -q

# Frontend (pnpm 10.4.1 is pinned by package.json)
cd ../changepreneurship-enhanced
pnpm install --frozen-lockfile
pnpm run lint
pnpm run test
pnpm run build

# Browser smoke tests, with a non-production stack running
cd ../playwright
npm test -- --grep @smoke
```

</details>

## Repository map

```text
changepreneurship-enhanced/   React founder experience
changepreneurship-backend/    Flask API, domain services, models, and migrations
playwright/                   Browser smoke tests
docs/                         Acceptance criteria, security notes, audits, and runbooks
docker-compose.yml            Local/deployment-oriented service stack
.env.example                  Safe configuration template (never commit a real .env)
```

## Operational documentation

- [Acceptance tests](docs/ACCEPTANCE_TESTS.md)
- [Security controls and requirements](docs/SECURITY.md)
- [Operator runbook](docs/OPERATOR_RUNBOOK.md)
- [Live-launch runbook](docs/LIVE_LAUNCH_RUNBOOK.md)
- [Critical-path checks](docs/CRITICAL_PATH.md)
- [Latest verification report](docs/FINAL_VERIFICATION_REPORT.md)

---

### Launch status

This repository contains locally verified application checks recorded in `docs/`. A live deployment remains an external operational milestone: do not infer production readiness from this README, a build, or a health endpoint alone.
