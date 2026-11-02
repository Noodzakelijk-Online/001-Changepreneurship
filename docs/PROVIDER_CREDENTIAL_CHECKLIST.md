# Provider Credential Verification Checklist

Do not read, print, paste, or commit a credential. This checklist verifies
configuration presence and the provider-approved test process only.

| Provider | Required configuration | Before live traffic |
| --- | --- | --- |
| Groq | `GROQ_API_KEY`, model, input/output EUR-per-million-token rates | Complete the authorized non-production procedure and all activation criteria in the [provider runbook](PROVIDER_VERIFICATION_RUNBOOK.md). |
| OpenAI | `OPENAI_API_KEY` or `LLM_API_KEY`, model, token rates | Configuration inventory only; this is not an approved live product path. |
| Azure OpenAI | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, explicit `AZURE_OPENAI_API_VERSION` (or `OPENAI_API_VERSION`), model, token rates | Configuration inventory only; this is not an approved live product path. |
| Anthropic | `ANTHROPIC_API_KEY` or `LLM_API_KEY`, model, token rates | Configuration inventory only; this is not an approved live product path. |
| Gemini / Mistral | Provider key, model, token rates | Configuration inventory only; this is not an approved live product path. |
| Stripe | `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `PUBLIC_BASE_URL` | Complete the authorized test-mode procedure and all activation criteria in the [Stripe runbook](STRIPE_VERIFICATION_RUNBOOK.md); one signed receipt alone is insufficient. |

The non-Groq AI rows are code/configuration inventory only and are not injected
by the canonical runtime manifests. Do not enable live product traffic for one
until a metered product path, provider-specific pricing
and credit controls, consent handling, fail-closed error/refund behavior, an
approved verification procedure, and a separate activation approval exist.

Run `python provider_readiness.py` from `changepreneurship-backend/` as the
operator-facing no-network readiness diagnostic. It reports only provider,
variable-name presence, model/pricing state, safety-stop state, whether account
verification is still required, and the exact next action. Use authenticated
`GET /api/v1/llm/status` only as an additional redacted application
configuration signal. It never contacts a provider and cannot prove a key is
valid, funded,
or allowed for a model. Production startup separately rejects placeholder keys
and requires pricing when a live provider key is configured.

For the authorized real-call procedure and sanitized evidence fields, follow
[`PROVIDER_VERIFICATION_RUNBOOK.md`](PROVIDER_VERIFICATION_RUNBOOK.md). Do not
infer a real connection from this checklist or from the readiness command.
