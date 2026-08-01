# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- **Privacy and collaboration:** Added owner-scoped workspaces, secure invitation
  acceptance and expiry, role controls, peer-review decisions, and paginated
  collaboration audit events.
- **UI and internationalization:** Added English and Dutch copy and locale
  persistence across onboarding, navigation, assessments, Action Center,
  notifications, AI insights, connected accounts, help, and workspace-team
  surfaces.
- **Compliance and CI:** Added deterministic CycloneDX and SPDX dependency
  inventories, third-party notices, checksums, and an enforced license-policy
  workflow.
- **Retention and support:** Added dry-run-first retention cleanup with bounded
  batches and retention holds, including notification and reminder cleanup and
  expired-invitation secret redaction. Added consent-referenced, metadata-only
  support bundles that must be written outside the repository.
- **Reliability:** Added notification reminders, normalized JSON API error
  envelopes, bounded VOS collection pagination, and Phase 116 browser coverage
  for critical authenticated flows.

### Changed

- **Reliability:** Hardened assessment and deliverable persistence so stale
  completions cannot overwrite newer edits or report unsaved work as saved;
  failed saves remain visible and retryable.
- **Worker and retry safety:** Changed action execution to use atomic claims,
  worker ownership heartbeats, stable idempotency keys, bounded retries,
  database recovery sweeps, and deduplication of repeated proposals.
- **Privacy and collaboration:** Expanded account export and erasure handling
  for owned workspace, connection, evidence, and collaboration records while
  preserving member isolation and transactional rollback on incomplete purge.

### Fixed

- **Worker and retry safety:** Prevented concurrent approval/cancellation races,
  duplicate remote delivery after retry or recovery, and automatic resend when
  delivery outcome is ambiguous; ambiguous deliveries now require an explicit,
  owner-scoped resolution.
- **UI and internationalization:** Corrected locale-sensitive accessibility
  labels, first-run onboarding behavior, save-status feedback, notification
  controls, and truthful retryable connected-account states.
- **Reliability:** Removed stale fixture assumptions and added deterministic
  end-to-end setup for current critical paths.

### Security

- **Privacy and collaboration:** Hardened invitation enumeration resistance,
  token rotation and expiry, append-only audit events, owner authorization, and
  reviewer decision races.
- **Retention and support:** Restricted support bundles to allowlisted
  operational metadata, normalized failure codes, private file permissions,
  and repository-escape checks for direct and symlinked output paths.
