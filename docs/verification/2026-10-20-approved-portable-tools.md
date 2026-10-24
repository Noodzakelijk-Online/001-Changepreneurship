# Explicitly approved portable tools — 2026-10-20

Robert explicitly approved only temporary portable PowerShell7.6.7 and GitHub
CLI2.102.0, approximately122MB download plus unpack space. This supersedes the
pending-answer status recorded in the earlier API-confirmation checkpoint;
it is not permission for full dependency installation, heavy tests or a build.

The official GitHub latest-release endpoints were checked immediately before
each download. Both matched these exact approved versions and reported neither
draft nor prerelease. Asset URL, publisher SHA-256 and actual downloaded byte
length were checked before extraction:

| Official asset | Bytes | SHA-256 |
| --- | ---: | --- |
| [PowerShell-7.6.7-win-x64.zip](https://github.com/PowerShell/PowerShell/releases/tag/v7.6.7) | 106364316 | `d2f952ebdbf24386cb8923553aa58e41a846db35a6155ea04c58142a4b16dbb7` |
| [gh_2.102.0_windows_amd64.zip](https://github.com/cli/cli/releases/tag/v2.102.0) | 15512013 | `ae64e556ecc240b200f7eba60d550e4bb60d78e860e69dd88c449405b86067f4` |

Both archives were extracted into separate fresh directories under a unique
temporary root, outside the repository. Archive members were checked for path
escapes, duplicate/case-insensitive names, unsafe Windows names, links/special
files and bounded expansion. PowerShell had661 entries/256691889 expanded
bytes; CLI had2 entries/42876281 expanded bytes. Archives plus extracted files
retain421444499 bytes (approximately402MiB), excluding directory metadata and
the small preparation script. No existing files were overwritten or deleted.

Executed version probes returned `7.6.7` and `gh version 2.102.0 (2026-09-30)`.
The new PowerShell then executed a small local report-hashing check, and the
new CLI successfully read draft PR136's metadata and compared its description
with the saved baseline. Neither check changes credentials or GitHub state.
This verifies executable startup and those bounded operations, not every tool
feature, publisher identity certification or application release acceptance.

There was no installer, system/managed-runtime replacement, global PATH change,
background updater or recurring automation change. Later commands select these
temporary executables explicitly or through child-process-only PATH changes.
System defaults remain untouched. The daily version heartbeat remains paused;
this point-in-time check does not promise future automatic currency. No new
provider, payment, permissions, billing, deployment or main-promotion authority
was inferred from tool preparation.
