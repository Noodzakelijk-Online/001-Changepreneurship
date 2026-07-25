# Canonical Action State Machine

`src.models.user_action.UserAction` is the founder-facing action lifecycle.
All action mutation must use `transition()` so timestamps and the append-only
audit trail agree with the status.

```text
PROPOSED -> APPROVED -> EXECUTING -> EXECUTED -> OUTCOME_RECORDED
                    -> MANUAL_SEND_REQUIRED -> EXECUTED
                    -> CONNECTION_REQUIRED | DRAFT_ONLY
```

`CANCELLED` and `STALE` are available from open states where listed in
`VALID_TRANSITIONS`; `FAILED` is available from every open execution path.
`OUTCOME_RECORDED`, `FAILED`, and `CANCELLED` are terminal. `REVIEWED`,
`QUEUED`, `EXPIRED`, and `REJECTED` are legacy read/drain states only.

The separate `mvp_infrastructure.UserAction` model is a legacy/test-helper
workflow and is not the canonical founder-facing lifecycle.
