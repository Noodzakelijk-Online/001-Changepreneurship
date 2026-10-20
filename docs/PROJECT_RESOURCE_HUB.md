# Unified website and company resource hub

The public website `/`, authenticated founder application and company resource
centre `/resources` share the existing React/Vite app. The website remains
reachable after login. The resource centre is not a founder document library.

## Access boundary

`GET /api/v1/project-resources` verifies the existing user session and then a
server-side immutable user-ID allowlist. Founder workspace owner/admin roles
do not grant company access. Emails are not an authority because this app does
not prove mailbox ownership during registration. No IDs are enabled by default.

Set `CHANGEPRENEURSHIP_RESOURCE_USER_IDS` to the explicitly authorized positive
user IDs as a comma-separated string. Verify these against the intended user
accounts in the target database before configuring them. Do not infer IDs from
development fixtures. This configuration grants read access to the catalogue.

Robert nominated the existing username `Noodzakelijk Online` for access.
The corresponding immutable ID still needs verification in the target user
database before enabling access. Do not create a replacement account, change
credentials, or use the disposable QA reader's ID for this assignment.

Set `CHANGEPRENEURSHIP_RESOURCE_CATALOGUE` to an absolute, privately mounted
JSON file path on the backend. The root is an array of at most 100 objects:

```json
[
  {
    "id": "source-document",
    "title": "Source document",
    "description": "Purpose of this source.",
    "category": "Strategy",
    "kind": "Google Docs",
    "status": "current",
    "url": "https://docs.google.com/document/d/REPLACE_WITH_AUTHORIZED_FILE_ID/edit"
  }
]
```

All seven fields are required. IDs are unique. Status is `current` or `archive`.
Unknown fields, invalid URLs and malformed configuration fail closed. URL
validation repeatedly decodes values to detect hidden controls and invitation
routes, and rejects a URL that is still changing after eight decoding rounds.
Responses are private/no-store. No remote source is fetched or embedded by the
service.

Keep real document IDs, share links and this file outside Git, frontend source,
Vite environment variables and public static assets. A local inventory has been
prepared separately from the repository based on the user-supplied Google Sites
page and the current plan/model. It deliberately excludes invitation links.
Configure the private mount and variables separately for production; this
increment does not modify deployments or grant live account access.

### Optional deployment wiring

`docker-compose.resources.yml` is an explicitly selected overlay, not an
automatically loaded override. It adds the allowlist and a read-only private
file mount only to the backend. It does not grant access until an operator
supplies verified IDs; it refuses missing configuration and does not create a
missing host path. The catalogue content remains validated by the backend.

After identifying the intended deployment and confirming the nominated user's
immutable ID, set `CHANGEPRENEURSHIP_RESOURCE_USER_IDS` and
`CHANGEPRENEURSHIP_RESOURCE_CATALOGUE_FILE` in its protected configuration.
The latter must be an absolute path to the existing private JSON file outside
Git. Select both files explicitly:

```powershell
docker compose -f docker-compose.yml -f docker-compose.resources.yml config --quiet
```

This command validates configuration without deploying. Review the target and
obtain deployment authorization before applying it. Do not put the catalogue
or allowlist in frontend build arguments. This preparation does not identify
the live account, start a deployment, or grant a QA account company access.

## Information architecture

- Current: business plan, financial model, research source, problem/audience
  analysis, source repository and original project overview.
- Archive: earlier landing, Render MVP and shared build history. The original
  plan was selectively consolidated into the current Google Doc and moved to
  Drive's bin at Robert's request; its link is removed from the local catalogue.
- Research is linked as source material, not republished as validated statistics.
- Empty source sections are not represented as fabricated documents.
- Trello invitation URLs must not be used as navigation links. Obtain a normal
  board URL and authorization before adding one.

Google/other source permissions remain authoritative and unchanged. Catalogue
access does not grant file access. Conversely, anyone-with-link files can still
be viewed by someone who has obtained their link outside this hub.

## UI and verification contract

Search, category filters, current/archive views, accessible external links and
empty/denied/unavailable states are native UI. Anonymous visitors see the login
entry, not metadata. Login returns to `/resources` without founder onboarding.
Session invalidation or account changes remove the mounted private library.

The new design follows the existing white/blue landing visual system: open
ruled list, 72px desktop headline, 20px document titles, 16px controls, navy text,
blue focus/selection and pale-blue access note. Existing landing content and
founder workflows are preserved. Mobile stacks metadata below document titles.

Run frontend unit tests/lint/build, backend `tests/test_project_resources.py`,
and `playwright/tests/project-resources.spec.js`. The current local browser
contract uses a synthetic session and intercepted API responses to verify that
anonymous visitors never request the catalogue, a signed-in but unapproved
user sees no catalogue data, and an allowed synthetic catalogue supports
current/archive views, search and filter reset. Provider, payment, real-account
access, database-backed resource access, full application release and public
deployment acceptance remain separate.
