# Groq AI Integration

Groq is the supported provider for the optional metered insights report. The
normal dashboard remains deterministic and local; loading or refreshing it
never sends founder data to a provider and never charges credits.

## Runtime boundary

The only live generation path is the authenticated insights-report API. Before
dispatching it, the backend requires all of the following:

- current `AI_PROCESSING` consent;
- a usable Groq provider key and model;
- explicitly configured non-zero input and output prices;
- enough prepaid credits for the reservation;
- available rate-limit and generation-lock capacity; and
- an inactive `ai_provider` operator safety stop.

The request reserves credit before provider dispatch and settles only observed
usage. Provider failures, malformed results, and unused reservation value do
not become fake success and are refunded according to the billing ledger.

## Configuration

Store provider credentials in the deployment secret store, never in source
control. Configure the provider, model, and both token prices through the
documented deployment environment. The retired `USE_LLM` and `LLM_CONSENSUS`
dashboard flags have no effect.

Run the network-free readiness diagnostic from the backend runtime before an
authorized provider test:

```powershell
python provider_readiness.py
```

The diagnostic reports configuration names and readiness state without
printing secret values or contacting Groq. Follow
[`docs/PROVIDER_VERIFICATION_RUNBOOK.md`](docs/PROVIDER_VERIFICATION_RUNBOOK.md)
for the separately authorized non-production call and sanitized evidence.

## Operational checks

1. Confirm readiness exits successfully without exposing a credential.
2. Confirm a consent-free request is rejected before provider or credit work.
3. Confirm insufficient credit is rejected before provider dispatch.
4. Confirm `OPERATOR_SAFETY_STOP=ai_provider` prevents dispatch.
5. Use a non-sensitive test founder for any authorized live verification.

A configured account or green local test is not proof of a real provider call.
Do not claim provider success until the runbook evidence has been performed and
independently validated for the exact candidate commit.
