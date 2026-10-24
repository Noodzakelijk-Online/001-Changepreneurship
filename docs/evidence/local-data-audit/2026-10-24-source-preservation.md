# Additional historical harness preservation — 24 October 2026

Eleven additional local harness sources were identified after the initial recovery-source archive. They are preserved without execution under [`tools/recovery/2026-10-24`](../../../tools/recovery/2026-10-24/README.md), with original bytes, source-root aliases and per-file SHA-256 hashes.

The two groups contain four final-matrix inputs and seven checkpoint inputs. Fixtures use synthetic test data. A separate original PowerShell launcher is deliberately not copied into ordinary Git: credential bindings and obsolete resource settings require encrypted private preservation instead.

Before publication, compare each original/copy hash and run the default Gitleaks rules without inline suppressions. Publish only additive recovery paths to `inspection`, read back the remote tree/blob identities and manifest bytes, and retain a machine-readable publication receipt. `main` must remain unchanged.

This is historical recovery evidence, not an instruction to execute these harnesses, a fresh successful test result or permission to delete the launcher, databases, images, unreviewed files or shared histories. Full-device discovery and encrypted recovery verification are separate, still-open gates.
