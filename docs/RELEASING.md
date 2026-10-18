# Release preparation

Release notes and version metadata are prepared through a reviewed draft PR.
Conventional Commit titles determine the version bump and changelog sections.
The existing `CHANGELOG.md` is the curated first history; Release Please starts
from the repository state at bootstrap SHA
`6ba0689bf2981f8f9b399a2a88e6ec55ccf9bb1d` so it does not reconstruct and
duplicate older history.

## One-time GitHub setup

An administrator must create a repository secret named
`RELEASE_PLEASE_TOKEN`. Use a GitHub App installation token or fine-grained
token scoped to this repository with Contents (read/write) and Pull requests
(read/write). It must be permitted to trigger pull-request workflows, so checks
run on the generated release PR. Do not use a broad classic personal token.

Until the secret exists, the Release Please job reports a notice and skips the
write step. No token is stored in this repository.

## Normal flow

1. Merge ordinary changes to `main` with Conventional Commit PR titles.
2. The workflow creates or updates a **draft** release PR. It synchronizes
   `VERSION`, the frontend package version, and `CHANGELOG.md`.
3. Review the generated release PR and required checks before making it ready
   and merging it.
4. Create and publish a Git tag/GitHub release separately under the existing
   release approval/runbook. The automation has `skip-github-release: true`;
   it does not publish a tag or release.

The manifest starts at `0.1.0-rc.2`, matching the current repository metadata.
The release workflow is limited to pushes on `main` and its action dependency
is pinned to a verified commit SHA.
