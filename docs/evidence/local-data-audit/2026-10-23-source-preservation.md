# Local historical source preservation - 2026-10-23

Scope: preserve relevant local source and reconstruction inputs on `inspection`
without replacing newer application files or publishing private runtime data.

The [snapshot manifest](../../../tools/recovery/2026-10-23/manifest.json) contains
30 exact-byte source copies. Each copy was SHA-256 compared to its local source;
the six runtime snapshots also matched the hashes from independent read-only
review. Previously recorded reconstruction-input hashes were checked again
where available. Original sources remain intact pending remote readback.

Gitleaks 8.30.1 scanned this preservation tree using its default rules, no
baseline/ignore file and with inline allow comments ignored: zero findings,
exit 0. Manual review found only explicitly synthetic fixture secrets. This is
a scoped source scan, not a full historical-repository or encrypted-data scan.

The [snapshot guide](../../../tools/recovery/2026-10-23/README.md) documents known
historical-verifier flaws, edited recipes, mutable dependency inputs and why
these files must not become active production configuration or a substitute for
preserving binary images.

Discovery has also found thirteen named Git checkouts, a pre-consolidation Git
bundle of 1,042,894,789 bytes, additional local refs, and eight modified/untracked
files in one checkout. Two of those eight match current source after line-ending
normalization; six differ and are retained here. This is an interim discovery
snapshot, not a completed whole-device audit.

Private GitHub draft-release assets and a private Drive folder retain the older
three encrypted volume archives. Their ciphertext Drive roundtrip hashes were
verified, but that does not prove current-source equivalence or new PostgreSQL/
Redis service restoration. Do not remove a unique database on this evidence
alone.

No current application source is changed by this checkpoint. No harness is
rerun, no full-suite or deployment acceptance is claimed, and no main promotion
or data deletion is authorized merely by adding this document. Remaining local
data must be preserved and verified before its separately scoped cleanup.
