# Package-manager declaration and lock refresh

Prepared against inspection `db6b7784deef62714811aaee3908017e632240f8`.
This is a separate review draft; main promotion and deployment remain gated.
The older PostgreSQL draft #140 and closed Node draft #141 are unchanged.

## Changes

- Pin pnpm 12.15.0 with the official npm SHA-512 converted to the hexadecimal
  form used by Corepack. Replace the previous base64-form hash.
- Regenerate the manager environment document in the two-document lockfile.
- Align the Docker builder bootstrap with pnpm 12.15.0 and npm 12.2.1.
- Preserve the complete parsed application lock document, direct dependency
  declarations, scripts, overrides, native build allowlist and release-age policy.

## Verification

Using the existing portable Node 26.12.1 and pnpm 12.15.0 tools:

- `pnpm install --lockfile-only --ignore-scripts` passed.
- `pnpm install --lockfile-only --frozen-lockfile --ignore-scripts` passed.
- Both YAML documents parse; the manager resolves 12.15.0 and the application
  document is structurally identical to inspection's previous document.
- Full `pnpm audit --json`: zero known findings, 307 total dependency records.
- Manifest JSON and whitespace checks pass.

These are metadata/lock checks. No full dependency installation, lifecycle
scripts, application suites, lint, build, browser, server, database or deployment
ran for this change. The bounded frontend execution phase described in the
product release plan is not completed by lock-only verification. The historical
readiness refresh remains dated evidence. Hosted CI must qualify the new source;
prior billing failures are not passing results. No billing settings changed.
This does not establish that every application/native/transitive package is
latest, nor production acceptance.

## Sources

- [pnpm npm registry metadata](https://registry.npmjs.org/pnpm/latest)
- [npm registry metadata](https://registry.npmjs.org/npm/latest)
- [Corepack packageManager format](https://github.com/nodejs/corepack#when-authoring-packages)
- [pnpm environment and application lock documents](https://github.com/pnpm/pnpm/blob/main/pnpm/docs/lockfile.md)
