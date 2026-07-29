# Changepreneurship

## Venture-building simplified.

Changepreneurship is an evidence-led venture-building operating system for founders. It helps a founder move from personal readiness and a raw idea to validated decisions, experiments, operating plans, and a durable venture record.

The experience is intentionally simple: the founder focuses on the decision in front of them, the evidence behind it, and the next action. Changepreneurship connects the relevant business methods and frameworks in the background so the founder is not overloaded with a catalogue of models, templates, or jargon.

> This repository is the application source code. It is not a claim that a live production deployment is available. Follow the [live-launch runbook](docs/LIVE_LAUNCH_RUNBOOK.md) before handling real customer data.

## What the product does

### Guides a founder through a coherent venture journey

The product structures venture building into seven connected areas:

| Area | Founder outcome |
| --- | --- |
| 1. Self discovery | A grounded founder-readiness view, including constraints and operating conditions. |
| 2. Idea discovery | A clearer venture concept, problem, intended customer, and value direction. |
| 3. Market research | Evidence about demand, alternatives, stakeholders, and market assumptions. |
| 4. Business pillars | A coherent set of business-model, positioning, delivery, and viability choices. |
| 5. Product concept testing | A testable concept, learning plan, and decision criteria. |
| 6. Business development | Choices about resources, operating environment, relationships, and execution. |
| 7. Business prototype testing | Evidence from real-world testing and a responsible next-step decision. |

The journey is adaptive: progress, evidence gaps, contradictions, and venture context affect what the founder sees next. It does not treat completing a questionnaire as proof that a venture is ready.

### Keeps the Venture Brain behind the scenes

The Venture Brain maintains **44 connected venture components** - for example customer system, value proposition, economic model, operations, governance, risk, and performance learning. It uses a private business-knowledge catalogue to connect a founder's inputs to:

- the venture component that needs attention;
- dependencies and missing information;
- an evidence request;
- a decision framing; and
- a practical next action.

Founders do not need to learn or navigate the underlying frameworks. They receive a focused Builder experience: describe the current state, desired state, accountable owner, and key assumption; then review the resulting decision and evidence request.

### Turns activity into accountable progress

The platform includes:

- venture profile and cross-phase synthesis;
- a founder operating matrix and readiness signals;
- evidence ledger, assumptions, contradiction detection, and change-impact prompts;
- guided actions, manual-confirmation boundaries, and professional-referral flows;
- phase deliverables with approval, regeneration, version history, and print-ready export;
- venture cockpit, post-journey, stabilization, re-entry, and graduation paths; and
- privacy controls for exporting or deleting a founder's data.

### Uses AI carefully

When an approved provider is configured, Changepreneurship can generate contextual summaries, recommendations, and consensus-oriented insights. AI output is support for a founder's decision-making - not a substitute for evidence, professional advice, or validation.

The application is designed to fail safely when a provider cannot be used: it does not manufacture a successful AI result. Live provider usage is metered, and prepaid credit replenishment is optional and uses Stripe-hosted one-time Checkout with signed webhooks.

## Product principles

1. **Founder clarity over framework overload.** The product translates complexity into a clear current decision and next action.
2. **Evidence before confidence.** Assumptions remain visible until direct evidence supports them.
3. **Venture context is connected.** A choice about market, money, team, or delivery should influence the related parts of the venture.
4. **No false readiness.** Missing evidence, contradictions, safety constraints, and unvalidated phases should slow down claims - not be hidden.
5. **Founder data stays under the founder's control.** Authentication, privacy export/deletion, and access boundaries are first-class product concerns.
6. **Actions remain controlled.** Higher-impact actions require clear policy boundaries and confirmation; untrusted inputs must not trigger autonomous execution.

## Architecture

| Layer | Technology and responsibility |
| --- | --- |
| Founder application | React 19, Vite, Tailwind CSS, Radix UI, and a responsive dashboard experience. |
| Product API | Flask 3 and SQLAlchemy services for assessments, venture state, evidence, actions, privacy, billing, and integrations. |
| Persistence and runtime | PostgreSQL, Redis, Alembic migrations, Docker Compose, Caddy reverse proxy, and health checks. |
| AI and commercial controls | Configurable LLM providers, cost/credit controls, safe fallback behavior, optional Stripe prepaid-credit Checkout. |
| Quality controls | Unit/API tests, frontend lint/build checks, Playwright smoke tests, and documented acceptance criteria. |

The canonical frontend is in `changepreneurship-enhanced/`; the API and domain services are in `changepreneurship-backend/`. Founder sessions use the backend registration and login flow; there is no client-side authentication bypass.

## Run locally

### Prerequisites

- Docker Desktop with Docker Compose
- Git
- A private `.env` file created from `.env.example`

### Start the stack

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

For local access, the frontend container is exposed at `http://localhost:3000` and the backend health endpoint at `http://localhost:5000/api/health`. Caddy serves the configured HTTPS origin on ports 80 and 443; configure its domain, DNS, and secrets before treating it as a public deployment.

Do not set `ENABLE_TEST_HELPERS=true` in a production environment. Production startup is designed to reject that configuration.

### Run checks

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

See [acceptance tests](docs/ACCEPTANCE_TESTS.md) for the current required checks and [the operator runbook](docs/OPERATOR_RUNBOOK.md) for operating procedures.

## Configuration and safety

Never commit `.env` files, provider keys, customer data, local databases, logs, uploads, or test reports.

Before a real launch, complete these external gates:

- configure real database, Redis, Flask, Caddy, and allowed-origin secrets;
- run migrations and verify backup and restore procedures;
- configure provider credentials and current token-cost inputs if AI is enabled;
- configure Stripe secrets and register the signed webhook before offering prepaid credits;
- verify the real domain, DNS, TLS, monitoring, and privacy/legal controls; and
- complete the documented critical-path and browser checks against the running stack.

The repository includes local/test helpers for deterministic development and E2E testing. They are deliberately unavailable unless explicitly enabled outside production.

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

## Status

The repository has locally verified application checks recorded in `docs/`, but a live deployment is an external operational milestone. Do not infer production readiness from this README, a build, or a health endpoint alone.
