# Historical backend verification harnesses

These eleven byte-identical, inert `.source.txt` snapshots preserve two local verification harnesses found during the C:/D: cleanup audit. They supplement [the earlier recovery archive](../2026-10-23/README.md); they are not current application code or runnable release instructions.

The manifest records source-root aliases, relative paths, sizes and SHA-256 hashes. Git text conversion is disabled in this directory so the original bytes remain recoverable. Reconstruct filenames only in a separate, deliberately provisioned environment after reviewing every command.

## Scope and limitations

- The `final-matrix` set contains four shell, Python and synthetic SQL fixture sources.
- The `checkpoint` set contains seven shell, Python and synthetic SQL fixture sources.
- The original `launch.ps1` is excluded from normal Git because it binds credentials and contains historical, oversized resource limits. Its exact original remains local pending encrypted private preservation. This archive does not authorize its deletion.
- Historical harnesses refer to old revisions, mutable execution environments and four-worker tests. They were not executed during this preservation and must not be treated as today's supported test policy.
- Presence here proves source preservation, not a passing build, migration, application acceptance, database restore or deployment.
- Raw logs, database contents, environment variables and encryption keys do not belong in this tree.

The current application and its maintained checks remain authoritative. The dated audit note records publication verification separately from any later local deletion.
