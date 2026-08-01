# Feature Flag Rollout Controls

This application uses deploy-time environment flags. They are read during
process startup, so changing a flag requires a controlled restart; there is no
remote, per-user, or runtime flag service.

## Production locks

Production startup rejects these unsafe settings:

| Flag | Required production value | Reason |
| --- | --- | --- |
| `ENABLE_TEST_HELPERS` | `false` | Keeps fixture and mock endpoints unavailable. |
| `SANDBOX_EXECUTOR_ENABLED` | `false` | Keeps the internal sandbox endpoint and action executor out of production. |
| `RATELIMIT_ENABLED` | `true` | Retains request-abuse protection. |

Outside production, enabling the sandbox executor or test helpers also requires
a dedicated `SANDBOX_WEBHOOK_SECRET` of at least 32 bytes. The executor signs
the exact callback body and the receiver rejects unsigned or altered requests.

## Controlled optional behavior

| Flag | Default | Rollout boundary |
| --- | --- | --- |
| `EMAIL_EXECUTOR_ENABLED` | `false` | Enable only after the SMTP connection, delivery monitoring, and a non-production send test are approved. |
| `USE_LLM` / `LLM_CONSENSUS` | `true` / `true` in Compose; otherwise application defaults | Provider work remains subject to existing pricing, credit, and fallback guards. Set both explicitly to `false` for a no-provider rollback. |
| `LLM_CACHE_ENABLED` / `LLM_AUDIT_LOGGING` | `true` | Operational behavior only; changing either requires the same restart and verification. |
| `AUTO_CREATE_SQLITE_SCHEMA` | `true` | Local SQLite convenience only; production requires PostgreSQL migrations. |

## Rollout procedure

1. Record the proposed flag value and rollback value in the deployment change.
2. Apply the value through the deployment secret/configuration store; never commit it to the repository.
3. Restart the service, then check `/api/health` and `/api/readiness`.
4. Verify the affected workflow with a non-sensitive test account and monitor errors, rate-limit responses, and provider-credit behavior.
5. On regression, restore the recorded value and restart. Do not use test helpers or the sandbox as a production rollback mechanism.
