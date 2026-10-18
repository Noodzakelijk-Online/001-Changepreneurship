# Component write versions implementation plan

**Goal:** Prevent stale browser analyses and general record edits from overwriting newer component facts.

**Spec:** The unchanged full goal requires durable living component records, evidence, decisions and version history. The coverage audit identifies legacy compose/PUT as an unclosed data-loss boundary. This increment closes that boundary without claiming the remaining knowledge or production requirements are complete.

**Architecture:** Both existing compose and general PUT require a positive integer base_version. Validate after owner/component resolution and before writes/evaluation; compare against the stored record. Reuse ComponentConflictError and ORM version protection. Coverage delegates with its already-captured version. No fallback to the current server version for an unversioned production request.

**UI:** Keep the analysis editor's captured version separate from refreshed catalog metadata. Capture at initial load/selection, advance after the user's own confirmed composition or coverage save. A stale save retains all answers, clears misleading results and offers an explicit reload that replaces the analysis draft. Failed reload retains the draft. Navigation and management pause during reload. Do not silently rebase after another foundation writer changes the record.

**Constraints:** Existing Flask/React/API patterns; no schema/dependencies/.env changes, no secrets, no commit/push/deployment. Local isolated test accounts only. User autonomy permits executing this routine integrity repair without another approval ceremony.

## Execution

- [x] Add raw-client API tests in `tests/test_component_write_versions.py`: missing/invalid versions, malformed bodies, stale compose/PUT after coverage/general/foundation changes, no evaluation/history mutation on conflict, unchanged fresh-save behavior. Inspection confirmed Builder uses /api/v1 only; no new alias was added.
- [x] Run these tests against current code and observe missing protection. Implement `InvalidComponentVersionError` plus `_check_write_version(record, base_version)` in the architecture service and fixed400/409 route handling. Pass versions into compose/update and through coverage. Retain the checked instance and recheck concurrent initialization after reproducing the review findings.
- [x] Migrate existing API regression callers with explicit test-only `versioned_post/put` helpers, which fetch a version through the real catalog before ordinary writes. New concurrency tests continue to use raw clients and captured versions. No global fixture that silently injects production preconditions.
- [x] Add real-API desktop/mobile browser conflict/reload tests; observe old UI failure before changing `VentureBuilderPage.jsx`. Adapt foundation regression's external writer to supply a fetched version and retain its delayed-response test with an explicit analysis reload.
- [x] Implement analysis-version capture, retained drafts and explicit reload UI. Verify save after reload, failed reload, and successive saves.
- [x] Run complete affected backend selection, frontend tests/lint/build to isolated output, and existing/new real-API browser suites. Inspect screenshots; independent read-only review, fix findings and rerun.
- [x] Document the stricter API migration contract, exact test evidence and remaining full-goal limitations in the audit.

## Acceptance examples

```python
before = client.get('/api/v1/venture-builder/components').get_json()
version = before['components'][0]['state']['version']
assert client.put('/api/v1/venture-builder/components/venture_identity',
                  json={'base_version': version, 'current_state': 'New scope'}).status_code == 200
assert client.post('/api/v1/venture-builder/components/venture_identity/compose',
                   json={'base_version': version, 'inputs': {'current_state': 'Old scope'}}).status_code == 409
```

UI flow: open Builder → type analysis → another writer saves → compose returns409 → old draft still visible → explicitly reload saved analysis → saved facts appear → edit and compose successfully. Browser plugin not available; use the repository Playwright regression workflow.
