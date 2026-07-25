# Local-First Product Analytics

The product does not load a third-party analytics SDK or send browser events to
an analytics vendor. Dashboard and progress metrics are computed from the
founder's own persisted assessment, response, venture, and credit records via
the authenticated application API.

## Data boundary

- A founder can see only metrics derived from that founder's records.
- Platform-wide funnels, WAU, and other cross-founder aggregates are not
  exposed because the product has no administrator authorization model.
- Product metrics reuse records already covered by privacy export and deletion;
  no separate browser-event store is introduced.
- New vendor telemetry requires an explicit product/privacy review, a defined
  data-minimization contract, and user-facing disclosure before deployment.

This is intentionally a local-first operational dashboard, not a replacement
for a consented, governed production analytics program.
