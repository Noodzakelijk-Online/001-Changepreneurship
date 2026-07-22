# AI Developer Best Practices

Date reviewed: 2026-07-22

Primary coding agents for this repository: Claude Code and Codex.

## Source-Informed Defaults

These practices are based on current official guidance from:

- OpenAI Codex manual, fetched 2026-07-22 from
  `https://developers.openai.com/codex/codex-manual.md`
- Claude Code docs:
  `https://code.claude.com/docs/en/best-practices`
- Claude Code memory docs:
  `https://code.claude.com/docs/en/memory`
- Context7 docs:
  `https://context7.com/docs/clients/claude-code`
  and `https://context7.com/docs/clients/codex`

## Operating Model

- Treat AI agents as configurable teammates, not one-off chat boxes.
- Keep durable repo rules in `AGENTS.md`; Claude imports it from `CLAUDE.md`.
- Keep detailed workflows in `SKILLS.md`, `.claude/skills/`, and specialized
  agent files.
- Keep rules short, concrete, and verifiable. If guidance grows large, split it
  into path-scoped Claude rules or workflow skills.
- When an agent repeats a mistake twice, update the durable instruction that
  would have prevented it.

## Prompt Shape

Good task prompts should include:

- Goal: what should change.
- Context: relevant files, docs, screenshots, errors, or endpoint names.
- Constraints: security, privacy, design, architecture, and files to avoid.
- Done when: tests, build, lint, screenshots, or manual acceptance criteria.

Use plan-first mode for ambiguous, high-risk, cross-stack, auth, billing,
privacy, migration, or AI-provider work. Skip planning for tiny obvious fixes.

## Verification

- Give agents a check they can run: tests, build, lint, migration check,
  Playwright screenshot, or Docker healthcheck.
- Prefer narrow checks first, then broaden when shared behavior changes.
- Ask for evidence, not assertions: command, result, and remaining risk.
- Use a separate read-only review pass for important diffs.

## Context Management

- Let agents explore with targeted `rg` and focused file reads.
- Use Context7 or official docs before coding against third-party APIs.
- Use subagents for broad research, docs lookup, security review, and QA so the
  main working context stays cleaner.
- Avoid dumping huge logs or generated files into context; search and summarize.

## Context7 Policy

Use Context7 when:

- Adding or changing code that depends on framework/library APIs.
- Version-specific behavior matters.
- You need setup/configuration examples.
- You see uncertainty about React, Vite, Tailwind, Radix, Flask, SQLAlchemy,
  Alembic, Redis, pytest, Stripe, OpenAI, Groq, or provider SDKs.

Preferred prompts:

```text
use context7 with /facebook/react for React 19 form state patterns
use context7 with /pallets/flask for Flask 3 blueprint error handling
use context7 with /sqlalchemy/sqlalchemy for SQLAlchemy 2 relationship loading
```

If Context7 is not available, use official documentation with links and say the
Context7 lookup was unavailable.

## Claude Code Setup

- `CLAUDE.md` imports `AGENTS.md` with `@AGENTS.md` so Claude and Codex share
  the main rules.
- `.claude/rules/` contains path-scoped rules for frontend, backend, security,
  testing, and Context7 usage.
- `.claude/agents/` contains read-only or specialist subagents.
- `.claude/skills/` contains repeatable workflows.
- Use `/context` in Claude Code to confirm `CLAUDE.md` loaded.
- Use `/memory` to audit local auto memory when behavior becomes surprising.

Context7 install options for Claude Code:

```powershell
npx ctx7 setup --claude
claude mcp add --scope user context7 -- npx -y @upstash/context7-mcp --api-key YOUR_API_KEY
```

## Codex Setup

- Codex reads `AGENTS.md` automatically.
- `.codex/agents/*.toml` defines project-scoped custom agents.
- `.codex/config.toml` sets project agent concurrency and documents Context7
  MCP configuration placeholders.
- Use Context7 plugin or MCP for current library docs.

Context7 install options for Codex:

```powershell
npx ctx7 setup --codex
codex plugin marketplace add upstash/context7
codex plugin add context7@context7-marketplace
codex mcp add context7 -- npx -y @upstash/context7-mcp --api-key YOUR_API_KEY
```

On Windows, if Context7 MCP startup times out, increase startup timeout and use
the absolute `npx.cmd` path with required environment variables.
