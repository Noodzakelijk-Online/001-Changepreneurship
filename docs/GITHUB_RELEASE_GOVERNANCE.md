# GitHub Release Governance

The repository declares its minimum `main` branch controls in
`.github/repository-governance.json`. The policy is source-controlled and
testable; GitHub repository settings remain owner-controlled external state.

## Required check contexts

- `Repository CI gate` — fail-closed aggregate of the five core CI jobs.
- `License policy and SBOM` — dependency license, vulnerability and SBOM gate.
- `Backend import check` — MVP backend import/runtime boundary.
- `Frontend build check` — MVP frontend build boundary.

The aggregate job uses `if: always()` and fails unless every dependency reports
`success`, so a failed, cancelled or skipped core job cannot produce a green
gate. Compliance and MVP checks remain explicit because GitHub Actions cannot
make a job in one workflow depend on a job in another workflow.

## Read-only verification

With GitHub CLI authenticated for read access, run:

```powershell
python scripts/verify_github_governance.py --repo Noodzakelijk-Online/001-Changepreneurship
```

The command reads the branch-protection API, never changes repository settings,
does not print credentials, and returns:

- `0` when the live controls meet or exceed policy;
- `1` when GitHub returned protection but one or more controls are missing;
- `2` when policy/input/API access is unavailable or invalid.

An exported branch-protection JSON response can be checked offline with
`--snapshot PATH`. A repository owner must configure the four exact check
contexts, strict up-to-date checks, at least one approval, stale-review
dismissal, conversation resolution, admin enforcement, and disabled force
push/deletion. If the repository plan or visibility does not support those
controls, changing the plan/visibility remains an external release blocker.
