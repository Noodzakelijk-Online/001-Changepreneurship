# Genuine Git context for immutable verification snapshots

`scripts/export_verification_snapshot.py` exports an **existing explicit
40-character SHA-1 commit**, not the working tree. It never creates a commit,
changes branches, stages files or copies the host `.git` directory. The default
produces source only; `--include-git` additionally creates genuine, sanitized
depth-one metadata for tests that need an index and ignore rules.

## Why an archive alone is insufficient

Two tests in `changepreneurship-backend/tests/test_deployment_config.py` execute
real Git commands, rather than merely inspect file contents:

- `test_default_compose_path_cannot_be_weakened_by_a_tracked_local_override`
  checks `ls-files`, a deletion diff and `check-ignore --no-index` for
  `docker-compose.override.yml`.
- `test_ci_scans_full_history_with_a_pinned_gitleaks_image` checks that
  `.gitleaksignore` is tracked. Its other assertions inspect the configured
  full-history CI scan; a shallow snapshot does **not** run that history scan.

Neither test should be skipped or replaced with a fake Git executable. The
metadata archive supplies the real commit/tree/blobs/index without transferring
host credentials, remotes, hooks, reflogs, worktrees or object alternates.

## Export

Run the script with Python 3.12 or newer and real Git. Use a **new output directory
outside every Git worktree**, whose parent already exists:

```powershell
python scripts/export_verification_snapshot.py `
  --repo C:/absolute/path/to/repository `
  --commit 98104d2738c7a6bce216c50a69e8e7f256970c4f `
  --output C:/absolute/non-git-parent/new-verification-snapshot `
  --include-git
```

The same CLI works on Linux with ordinary shell argument continuation. The SHA
above is an example checkpoint, not an instruction to test an obsolete revision.
Use the intended final committed SHA; uncommitted changes are deliberately absent.
No package installation or provider/network credentials are needed. Fetch is
restricted to the local `file` transport, with a 120-second limit and one packing
thread. Ordinary Git commands have a 30-second limit. Do not run even a local
full-repository export during disk/RAM pressure.

Outputs:

- `source.tar`: a Git archive from the exact commit in a fresh sanitized
  repository. Host CRLF checkouts cannot change the committed source bytes.
- `git-metadata.tar`, only with `--include-git`: the fresh repository's genuine
  `.git` object database, shallow boundary, HEAD, snapshot ref, config and index.
- `manifest.json`: commit, tree, index tree, Git version, every regular file's
  mode/Git blob/SHA-256/size, logical-source digest and archive SHA-256 hashes.
- `failure.json`, on a failure after output creation: bounded stage/type/error
  information; Git stderr and potentially sensitive host settings are not copied.

The exporter initializes a fresh empty-template repository, locally fetches only
the specified commit with depth one, no tags/FETCH_HEAD/submodules/maintenance,
sets a local `snapshot` ref, and uses `read-tree` **without `-u`**. It never checks
out the host working tree. System/global Git config and inherited `GIT_*`
injections are excluded. The only automatic cleanup is its exact newly-created
temporary scratch directory, confined to the chosen output parent. Durable output
is never overwritten or automatically removed, including partial failed output.

Global attributes are separate from global Git configuration: Git can still read
`$XDG_CONFIG_HOME/git/attributes` (or `$HOME/.config/git/attributes`) when global
configuration is disabled. Every exporter Git command therefore explicitly uses
`-c core.attributesFile=<platform null device>`. This is a process-only override;
Windows `NUL` is never persisted into the portable Linux metadata config. See
the official [attribute precedence/defaults](https://git-scm.com/docs/gitattributes).

Every exported regular file is checked against its exact committed Git blob ID;
the complete path set and executable modes must match. This is not blanket newline
rewriting: intentional CRLF and binary blobs remain byte-for-byte unchanged.
Unsupported symlinks, submodules, non-portable paths, and committed `export-ignore`
or `export-subst` attributes fail closed. This prevents silently omitting or
transforming files while claiming exact source identity.

The portable path guard rejects absolute/dot-segment/non-canonical paths,
backslashes, Windows drive/ADS colons, ASCII controls (including NUL/DEL),
Windows-forbidden punctuation, trailing dots/spaces and DOS device components
such as `CON`, `PRN`, `AUX`, `NUL`, `COM1`–`COM9` and `LPT1`–`LPT9` (including
extensions and the Windows-recognized superscript digit variants). Ordinary
Unicode paths remain allowed. Tree-wide validation also rejects exact duplicate
paths and ambiguous file/directory prefixes under NFC normalization followed by
Unicode case folding. For example, `README.md`/`readme.md`, `Docs/a`/`docs/b`
and `Data`/`data/child` fail before an archive is emitted. Committed names are
never rewritten. This is a conservative portability policy, not an exact model
of every filesystem's name equivalence; path-length limits, short-name aliases
and all other platform-specific extraction behavior remain uncertified.
See the [RED/GREEN collision checkpoint](verification/2026-10-20-snapshot-path-collisions.md).

This is **not a secret scanner**. Any accidentally committed sensitive content
would remain part of the exact committed blobs. Apply the existing secret/privacy
release gates before transferring or publishing an archive. Sanitized metadata
means host configuration/credential material is not copied; it does not certify
that the committed source itself contains no secrets.

## Linux harness consumption

Use a pinned, already-verified image with real Git and the intended Python/dependency
versions. Keep both archives read-only inputs and verify their SHA-256 values
against the retained manifest **before extraction**. Extract the source archive
and, when present, the metadata archive into the same new private workspace.
Validate archive names/types before extraction; do not accept arbitrary external
tar files just because they share these filenames.

The example below describes in-container preparation, not a currently completed
Linux run. `/workspace` must be a fresh task-owned directory, not a host mount:

```bash
tar -xf /inputs/source.tar -C /workspace
tar -xf /inputs/git-metadata.tar -C /workspace
# Root preparation only: ownership is confined to this fresh workspace and .git.
chown 1000:1000 /workspace
chown -R 1000:1000 /workspace/.git
chmod -R a-w /workspace
```

Then run preflight and tests as UID/GID 1000, with a private writable report/tmp
directory, no network/ports/credentials/socket, read-only root filesystem, dropped
capabilities, default seccomp, no-new-privileges and bounded CPU/RAM/PIDs. Keep
the existing application-specific writable log paths separate. Do not weaken
ownership checks with global `safe.directory=*`.

Set only the child-process environment, without changing global host settings:

```bash
export GIT_CONFIG_NOSYSTEM=1 GIT_CONFIG_GLOBAL=/dev/null GIT_ATTR_NOSYSTEM=1
export GIT_OPTIONAL_LOCKS=0 GIT_TERMINAL_PROMPT=0 GIT_ALLOW_PROTOCOL=file
export GIT_NO_REPLACE_OBJECTS=1 GIT_NO_LAZY_FETCH=1
export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.attributesFile GIT_CONFIG_VALUE_0=/dev/null
git -C /workspace rev-parse HEAD
git -C /workspace rev-parse 'HEAD^{tree}'
git -C /workspace diff --cached --exit-code HEAD --
git -C /workspace ls-files --error-unmatch -- .gitleaksignore
git -C /workspace check-ignore --no-index -- docker-compose.override.yml
```

Compare HEAD/tree with the manifest, not an assumed branch name. Assert that
`ls-files --error-unmatch -- docker-compose.override.yml` returns exactly 1 for
the current untracked policy, not 128 (missing/unsafe Git context), and that its
deletion diff is empty. `GIT_OPTIONAL_LOCKS=0` prevents optional index refresh
writes during read-only consumers. Record source and metadata manifests before
and after testing; test reports must not be placed in the source tree.

Native consumers use the same two archives and identity assertions, with platform
appropriate extraction/permissions and `GIT_CONFIG_GLOBAL=NUL` on Windows.
Use the native null device for the child-only `core.attributesFile` override too;
do not persist a platform-specific null path in `.git/config`.
Windows read-only file attributes are not proof of Linux UID/permission isolation.

## Verification boundary and primary sources

The subsequent [current-CLI check](verification/2026-10-20-native-context-and-current-cli.md)
reran all49 exporter cases with isolated official Git2.56.0.windows.2, alongside
five real deployment/context cases: **54 passed**. This updates the native Git
version evidence below without claiming Linux/full-repository acceptance or a
system-wide Git upgrade.

Focused tests use tiny synthetic local repositories, including a CRLF Windows
checkout, intentional CRLF/binary blobs, poisoned host archive attributes, a
synthetic credential-bearing remote, unsupported tree entries, non-overwrite
and real Git index/ignore consumers. No real customer repository export, container
execution or full-history secret scan is implied by those tests.

The final focused native run on 2026-10-20 passed **49 tests, zero failures/errors/skips**,
in 14.44 seconds, using Python **3.12.14** and Git **2.53.0.windows.2**. The new
synthetic XDG global-attributes regression first failed against the old helper
(one failed case, 48 deselected), then passed with the command-only override;
the portable metadata config contains no native null-device path. This does
not establish Python 3.15/Linux execution, Linux UID enforcement, a full-repository
export or final release acceptance. Reports remain outside Git.

Git 2.53.0.windows.2 is the local executable inspected for this increment; it is
not claimed to be the newest release. On 2026-10-20 the official
[Git for Windows latest-release metadata](https://api.github.com/repos/git-for-windows/git/releases/latest)
reported **v2.56.0.windows.2**, stable/non-prerelease, published
2026-10-05T21:42:10Z. No Git installation/global configuration change is part
of this exporter. Refresh official release metadata when choosing a verification
image; native Git behavior is not proof for an untested Linux Git version.

References: [Git fetch](https://git-scm.com/docs/git-fetch),
[Git init](https://git-scm.com/docs/git-init),
[read-tree](https://git-scm.com/docs/git-read-tree),
[optional locks](https://git-scm.com/docs/git#Documentation/git.txt-codeGITOPTIONALLOCKScode),
[ownership checks](https://git-scm.com/docs/git-config#Documentation/git-config.txt-safedirectory).
