# Provider Credential Verification Checklist

Do not read, print, paste, or commit a credential. This checklist verifies
configuration presence and the provider-approved test process only.

| Provider | Required configuration | Before live traffic |
| --- | --- | --- |
| Groq | `GROQ_API_KEY`, model, input/output EUR-per-million-token rates | Run one approved non-production request and confirm the metered receipt. |
| OpenAI | `OPENAI_API_KEY` or `LLM_API_KEY`, model, token rates | Verify the configured model is permitted for the project. |
| Azure OpenAI | `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY`, model, token rates | Verify deployment/model routing and network access. |
| Anthropic | `ANTHROPIC_API_KEY` or `LLM_API_KEY`, model, token rates | Verify model access and cost limits. |
| Gemini / Mistral | Provider key, model, token rates | Verify the selected model and account quota. |
| Stripe | `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `PUBLIC_BASE_URL` | Send one signed test event; confirm exactly one receipt. |

Use authenticated `GET /api/v1/llm/status` only as a redacted configuration
signal. It never contacts a provider and cannot prove a key is valid, funded,
or allowed for a model. Production startup separately rejects placeholder keys
and requires pricing when a live provider key is configured.

For an authorized verification, use a non-production credential in the
protected deployment store, send the smallest provider-approved request through
the metered path, confirm the receipt and fallback behavior, then record only
the date, provider, model, operator, deployment revision, and result.
