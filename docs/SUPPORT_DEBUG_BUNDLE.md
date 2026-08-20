# Support And Debug Bundle

PDF phase: 101 — Support/debug bundle design

`src/services/support_bundle_service.py` generates a deliberately narrow,
metadata-only JSON file. It never discovers application state: the caller must
provide the app version, an explicit consent reference, an absolute output
directory, and dependency checks or already-computed dependency results.

## Output contract

The stable `support_debug_bundle.v1` schema contains only:

```json
{
  "app_version": "2.1.0",
  "consent_reference_sha256": "<64 lowercase hexadecimal characters>",
  "dependencies": {
    "database": {"error_code": null, "status": "ready"},
    "redis": {"error_code": "CACHE_TIMEOUT", "status": "degraded"}
  },
  "generated_at": "2026-07-28T12:30:00Z",
  "schema_version": "support_debug_bundle.v1"
}
```

Dependency names are safe identifiers. Status is limited to `ready`,
`degraded`, `unavailable`, or `unknown`; error codes are bounded uppercase
identifiers. Extra callback fields are discarded. Callback exceptions become
`CHECK_FAILED`, invalid results become `INVALID_CHECK_RESULT`, and raw
exception text is never serialized.

The consent reference is required but only its SHA-256 digest is written. Do
not use a founder name, email address, or other personal data as the reference;
use the opaque identifier created by the approved support-consent workflow.

## Storage safety

The output directory must already exist, be absolute, and resolve outside the
repository. Both lexical and resolved paths are checked, so a symlink cannot
redirect output into the checkout. The JSON is written to a restricted
temporary file, flushed, and atomically renamed. POSIX permissions are `0600`;
Windows applies the restrictive mode supported by `os.chmod`, and the target
storage must additionally enforce an operator-only ACL.

Never include environment or configuration values, tokens, cookies, URLs,
passwords, provider or Stripe credentials, PII, assessment answers, resume
content, prompts or model responses, raw exceptions, database records, logs,
or uploaded files. Store bundles only in encrypted, access-controlled support
storage with an approved expiry and deletion process.

## Operator CLI

Run the command only from an access-controlled application host after an
administrator or support operator has recorded founder consent:

```powershell
flask --app src.main support-bundle `
  --output-directory "C:\secure-support-bundles" `
  --app-version "2.1.0"
```

The directory must already exist, be absolute, and be outside the repository.
The command then prompts for `Consent reference` with input hidden. There is
deliberately no consent-reference command-line option, preventing the
reference from entering shell history or process listings.

The command runs bounded `SELECT 1` and Redis `PING` checks. It records only
`ready` or `unavailable` plus the fixed codes `DATABASE_UNAVAILABLE` and
`REDIS_UNAVAILABLE`; exception details and configuration values are discarded.
Its only success output is `support_bundle: <created-path>`. Invalid paths or
versions return safe validation messages, while unexpected failures return
the generic `Support bundle generation failed.` message.

The CLI does not collect logs, records, requests, environment values,
configuration values, URLs, or application content. Transfer the resulting
file to the approved encrypted support store, enforce an operator-only Windows
ACL when applicable, and delete it under the approved retention schedule.
`TROUBLESHOOTING.md` remains the manual alternative.
