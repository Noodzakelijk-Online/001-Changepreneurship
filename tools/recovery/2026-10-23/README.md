# Historical local-source preservation

These are inert source snapshots, not current configuration or new test results.
They preserve 30 reviewed local files without reverting the application's newer
runtime, privacy, authentication, action-review or bilingual changes.

`manifest.json` records original names, source-root aliases, exact byte lengths
and SHA-256 checksums. `.gitattributes` disables line-ending conversion in this
archive so a checkout can reproduce those bytes. Executable/configuration and
dependency snapshots end in `.source.txt`; do not discover or execute them as
active application configuration.

## Contents

- Six modified/untracked runtime-source files based on main revision
  `693a1cd64bcd1a239bdbb655fac19c81fa63fbc8`. These are older alternatives, not
  approved upgrades. The PostgreSQL migration guide already matches current
  source byte-for-byte and its preflight script matches after line-ending
  normalization, so those two files are not duplicated here.
- Nine historical Docker recipes and nine accompanying dependency inputs.
- Six diagnostic harness snapshots, with the limitations below.

Unknown source-base revisions remain null in the manifest. A folder label is
not enough to invent an exact tested source revision.

## Important limitations

1. The retained full-gate Dockerfile was edited after the historical build:
   image history for `30e5e7e` installed test requirements, while this retained
   recipe installs production plus test requirements. It is not an exact
   reconstruction of that image's original Dockerfile.
2. The PostgreSQL recipe includes ICU copying and corresponds to the later
   `e039b877` fixture, not the earlier `c4e016da` variant without that copy.
3. Local parent tags, mutable APK repositories and dependency inputs without
   artifact hashes prevent a claim of byte-identical offline image rebuilding.
   Recipes do not replace verified binary-image preservation.
4. The original PostgreSQL harness uses `max(exit_code, result.returncode)`.
   A negative POSIX signal exit can be collapsed into zero. It is historical
   evidence, not a trustworthy reusable green verifier. The later harness
   normalizes nonzero exits and checks OOM evidence but still needs its original
   launcher's isolation and source-binding controls.
5. The full backend shell gate uses four pytest workers and an inherited
   database target. It must not be rerun under the approved one-workload,
   one-CPU verification constraints or against retained databases.
6. Other harnesses depend on container mounts, PID1 supervision, cgroup files
   and disposable Linux test services. They deliberately enable test helpers
   and are never production launch paths.

No historical harness is executed by this preservation change. Existing test
results remain dated evidence; this archive does not establish current hosted
CI, full application acceptance, a provider transaction or production readiness.

## What is not stored as normal Git source

No populated environment files, database payloads, container environment values,
runtime logs, uploads, generated Playwright reports, customer records or binary
images belong in this directory. Those require encrypted private artifacts and
separately verified recovery. The source manifest does not prove their backup
or authorize their local deletion.

The broader C:/D: search, local refs/bundles, Docker data and privacy-preserving
cleanup remain separate gates. `main` must remain unchanged by this additive
preservation commit.
