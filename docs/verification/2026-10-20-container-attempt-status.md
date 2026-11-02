# Terminal container-verifier attempt records — 2026-10-20

Status: focused synthetic verifier checks passed; no real scanner/application
acceptance. Baseline: `022ec18ae4e5ac338438955315f5c0c9307af034`.

## Reproduced defect and repair

Two existing fake-transport execution tests were strengthened before changing
the adapter. Both failed because an observed, terminal scan/probe failure left
the durable bundle's execution status at `running`. The first hypothesis was
missing central exception finalization. Atomic-write failure and inheritance
of old state were alternative hypotheses; both initial failures occurred with
normal writes and a fresh attempt ID. This is a separate verifier defect, not
a reproduction or diagnosis of the earlier Linux Compose/application failures.

`execute_bundle` now catches errors throughout the reserved attempt, including
final verification. It records `failed` or `interrupted`, UTC finish time and
exception type, then re-raises the original exception. Terminal-state writes
use the existing tracked file identity and atomic replacement. A failed write
or replaced path cannot overwrite an unowned replacement or mask the primary
exception; a sanitized note/stderr warning reports the recording-error type.
Validated scanner provenance is attached only after its probe checks succeed.

No scan criteria, 17-role inventory, archive/source binding, deadlines, Docker
isolation, disk guard, timeout cleanup or production application code changed.
Execution status is not container-liveness evidence. A timeout retains its
separate inspected cleanup receipt; interrupted containers may need operator
inspection. A hard kill or unwritable/replaced file can still leave `running`.
The status field alone must never authorize restart, cleanup or promotion.

## Actual RED/GREEN evidence

Native **Python 3.15.0**, **pytest 9.1.1** and isolated **Git 2.56.0.windows.2**
were used. Python and pytest versions were refreshed against their official
[Python releases](https://www.python.org/downloads/) and
[PyPI metadata](https://pypi.org/pypi/pytest/json).
The existing native environment supplied pytest's pure-Python dependencies
through child-only `PYTHONPATH`; this is not the full locked application
environment. Plugin auto-loading and bytecode writes were disabled. No package
installation, global configuration change or Docker process was needed.

From `changepreneurship-backend`:

```text
python -B -m pytest --noconftest -p no:cacheprovider tests/test_container_evidence_verifier.py -k "test_scan_failure_preserves_nonpassing_partial_bundle or test_version_failure_cannot_inherit_previous_green_bundle" -q --tb=short
```

Before the adapter fix: **2 failed / 105 deselected**, 5.76 seconds. Both were
the exact `running` versus expected `failed` status assertion.

```text
python -B -m pytest --noconftest -p no:cacheprovider tests/test_container_evidence_verifier.py -q --tb=short --junitxml=<outside-Git-report>
```

The first expanded run was **111 passed / 3 failed**, 40.95 seconds. One
existing guard caught invalid probe provenance now becoming durable during
failure finalization; this led to validation-before-assignment. The other two
failures were new parametrized tests reusing fixture output names; each now
uses its exception type in the name. Those failed artifacts remain separate.

The pre-review complete module result was **114 passed**, zero failures/errors/
skips, 22.16 seconds (JUnit 21.719 seconds). It includes seven added cases,
the two original strengthened regressions, normal synthetic 17-role execution,
20 timeout/cleanup fault combinations, safe original-error preservation,
interruptions, final-verification failure, replaced-file refusal and redaction.
The real checkout planner case reads Git/inventory without running Docker;
all actual scanner/process transports in the execution cases are fake.
No coverage percentage is claimed. Selections overlap; do not sum them.

Read-only final QA confirmed one additional edge: a closed/broken stderr could
mask the primary failure if status recording also failed. A new test using an
actually closed `io.StringIO` reproduced that defect: **1 failed / 114
deselected**, 1.71 seconds. Diagnostic I/O now catches `OSError`/`ValueError`,
retaining the safe exception note and re-raising the original error. The
focused storage/replacement/stderr selection then passed **3 / 112 deselected**,
3.92 seconds. The final complete-module rerun passed **115 tests**, zero
failures/errors/skips, 29.01 seconds (JUnit22.893). The final source includes
eight added cases. Independent read-only review confirmed its stderr finding
resolved and reported no additional actionable findings; it ran no tests.

Raw reports remain outside Git. SHA-256:

- Initial RED log: `88a422fda7d27c5d0bd4c61e44d6116f4715d93d733ebee8f0c9b49347a366b7`
- Intermediate log: `0dc044f66e6438d481d72b55c155c7b44a84b1dc6c6e4826a55810bcdefb7bcf`
- Intermediate JUnit: `29b78072a6dfad5f2c29ce156fbf97c4a8651cfa35b92e4bd7e68c131dfa1f36`
- Pre-review114-case GREEN log: `a93dd0b0313889f06e1aa3957b3d1e3c177f88205ee5db8c29ec7a57ce5b6313`
- Pre-review114-case GREEN JUnit: `8251150d44b752dd4e804b320ee4e900274617fcbd9c91fc2b12658f052d4583`
- Stderr RED log: `97947d9b0c4d175dae8cc01e6d936d5d3ce5dbfd8f6b1af535f5af130a10cc96`
- Focused storage/stderr GREEN log: `95942f3866175b9e0cdf3841718288ef9215f051a9ca9f52a233532b392b3c8e`
- Final115-case GREEN log: `ef3332918afef47cda5c57d0beabf529109b01af4f17452f2b39c85d972120a4`
- Final115-case GREEN JUnit: `611e4456ad454662b7d8e7c5580bafd4d91c3fcca40282ae4e9d3e988538a753`

## Remaining gate

Robert's light-only restriction remains in force. No new container, real scan,
build, browser, app/database/provider/payment run or dependency installation
was performed. The earlier broad **6475 passed / 6 failed** and PostgreSQL
**144 passed / 2 failed** results remain red, not repaired by this increment.
Actual image/SBOM/license, runtime, application and complete exact-candidate
acceptance remain necessary. The daily version heartbeat stays paused; this
does not implement perpetual dependency updating. Main/inspection promotion
and deployment remain unperformed.

The diagnosis skill required an actual failing loop before the fix; Context7
and the Python documentation informed exception-preservation behavior. This
does not claim to have reproduced the original resource-sensitive Linux run.
