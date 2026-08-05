# Roadmap And Blocked Items

**PDF phase:** 099 — Roadmap and blocked items

**Status:** Implemented; Phase-116 closeout is in progress

**Final-closeout PR:** [#77](https://github.com/Noodzakelijk-Online/001-Changepreneurship/pull/77)

**Last pushed revision:** `339cfb6c975dd0459d1144b607b204646dfe00da`;
[CI run 30716193732](https://github.com/Noodzakelijk-Online/001-Changepreneurship/actions/runs/30716193732)
failed. The reviewed local remediation is green but remains uncommitted and
unpushed under the owner's review-before-commit rule.

| Order | Work | Current state |
| --- | --- | --- |
| 1 | Freeze one reviewed candidate | Blocked on owner review: the working tree has completed normal/security review and no unresolved merge-blocking finding, but commits are prohibited until owner approval. |
| 2 | Run exact-candidate automated and database gates | Reconciled remote-tip candidate complete: Linux/Python 3.12 backend `1,771 passed, 66 skipped`; exact PostgreSQL CI selection `62 passed`; migration path `1 passed`; frontend `184 passed`, lint/audits/build green; deterministic tracked bundle; backup/restore passed. Exact-commit evidence still awaits freeze. |
| 3 | Run local browser and visual gates | Reconciled final candidate: exact CI browser command `49 + 4 passed` after the last review fixes. Prior full suite evidence remains `667 passed, 2 skipped`; all visual snapshots passed and changed desktop surfaces were inspected. Exact-commit evidence still awaits freeze. |
| 4 | Reconcile all completion evidence | Local and reconciled remote-tip results are recorded, including two normal-review fixes: restored action-cancel routing and bounded deep-JSON handling. Clean-clone proof, final SHA, PR check URLs, and Oracle verdict require the frozen commit. |
| 5 | Push the final reviewed revision to existing PR #77 and obtain green required checks | Blocked until the owner permits a commit. The three historical failures are fixed locally, but GitHub can only rerun them on a pushed commit. |
| 6 | Run the mandatory Oracle audit and remediate | Pending until after the final candidate is pushed to PR #77; the supplied conversation must receive the PR link and final goal question. |

The obsolete `src/main_v2.py` entry point, the unknown frontend license, the
missing retention/support implementations, and the queue-helper-only worker
description are resolved and are no longer blockers.

The real LLM/provider connection, real deployed external-environment proof,
independent non-technical-user result, and real Stripe event are user-excluded
scope exceptions. They remain unclaimed, not blocked roadmap items.
