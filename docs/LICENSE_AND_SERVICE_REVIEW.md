# License And Third-Party Service Review

**Review date:** 2026-07-23
**Decision:** Conditional — this is an inventory and escalation record, not a
legal opinion or approval to distribute the product.

## Dependency License Inventory

The installed frontend dependency inventory reports 330 packages: 286 MIT, 17
ISC, 13 Apache-2.0, 9 BSD variants, 2 MPL-2.0, 1 0BSD, 1 Python-2.0, 1
CC-BY-4.0, and 1 `Unknown` declaration. The `Unknown` entry needs manual
license verification before release.

Direct Python requirement metadata is predominantly permissive (MIT, BSD, or
Apache-2.0). `psycopg` declares **LGPL-3.0-only**; confirm the intended
distribution/container model with counsel. Several pinned packages were not
installed in this local interpreter, so their license metadata must be verified
from the resolved container image or a controlled SBOM before release.

Do not treat metadata as sufficient attribution. Preserve upstream notices and
generate a release SBOM/notices bundle in CI.

## Third-Party Services In The Current Code

| Service | Current use | Required approval before enablement |
| --- | --- | --- |
| Groq / configured LLM provider | Optional consented, metered insights | Provider terms, data-use/retention, model access, account quota, geographic handling, and protected credential owner. |
| OpenAI / Azure / Anthropic / Gemini / Mistral | Client support exists but no authorized live verification occurred | Same provider approval; configure only a documented, priced provider and do not infer approval from code support. |
| Stripe | Optional hosted one-time credit Checkout and signed webhooks | Stripe account/KYC, terms, tax/consumer obligations, webhook endpoint ownership, and support/chargeback process. |
| PostgreSQL / Redis / Caddy | Self-hosted deployment dependencies | Image licenses, hosting agreement, patch cadence, backup/restore, and operator access control. |
| SMTP/external accounts | Optional execution only after consent/approval | Provider-specific terms, authorization scopes, token retention, recipient policy, and abuse/complaint handling. |

## Release Gates

1. Resolve the frontend `Unknown` license entry and retain its notice.
2. Have legal/product owners approve LGPL and any copyleft implications for the
   chosen build/distribution model.
3. Create a reproducible SBOM plus notice bundle from the production container
   and frontend lockfile; fail CI on unresolved/forbidden licenses.
4. Record service-account owner, accepted terms version/date, approved data
   categories, region, retention, billing, and emergency contact for every
   enabled processor.
5. Disable unsupported provider/external-service paths until their gate is
   complete; source presence is not enablement approval.

## Evidence

```powershell
pnpm --dir changepreneurship-enhanced licenses list --json
python -c "from importlib.metadata import metadata; ..."
rg -n "Groq|OpenAI|Anthropic|Gemini|Mistral|Stripe|Redis|PostgreSQL|Caddy" changepreneurship-backend/src docker-compose.yml Caddyfile
```
