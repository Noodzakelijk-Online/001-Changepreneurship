# SQLAlchemy trial bytecode/layout investigation — 2026-10-23

Status: isolated test-environment investigation, not production acceptance or
an approved dependency upgrade. The full recovered product/release assignment
remains active; production SQLAlchemy pins remain 2.1.5.

## Question and measurements

The [native-fidelity follow-up](2026-10-23-sqlalchemy-native-fidelity.md)
records failed native 2.1.5 and 2.1.6 runs through identical uncached temporary
venvs. It does not prove a dependency regression. Three hypotheses were retained:
host bind-mount Python-source I/O, interpreter-layout cost and variable host
contention. These import-only probes use the same trusted native 2.1.5 bytes,
isolated subprocesses and unchanged 512MiB/one-CPU/no-network/noexec controls.
They start no PostgreSQL service and exercise no application/provider work.

Copying only Python/data/metadata into tmpfs, with the exact eight native
extensions symlinked to their verified read-only input, does not establish a
speedup: three SQLAlchemy+ORM imports have median 2.975s from the bind source
and 3.233s from local uncached source. Bare-interpreter starts remain below 0.079s.
Do not attribute the entire runtime failure to the bind mount.

A separate three-round, rotating-order comparison isolates bytecode preparation:

| Same native 2.1.5 input | Import range | Median |
| --- | --- | --- |
| Existing cached image installation | 1.194–1.768s | 1.712s |
| Local source without bytecode | 2.250–3.206s | 2.724s |
| Local source with checked-hash bytecode | 1.275–1.688s | 1.387s |

The last layout is closer to the existing installation in this small sample.
This is evidence that uncached source adds import cost, not proof of the sole
runtime failure cause or robust speed. The original failed runs are retained.
Context7's [CPython isolated-mode source](https://github.com/python/cpython/blob/main/Python/initconfig.c)
and [site implementation](https://github.com/python/cpython/blob/main/Lib/site.py)
were consulted for venv/-I behavior; actual selected-interpreter probes, not
documentation alone, establish the exercised paths.

## Equivalent controlled layout

Both versions use the same fresh `/work/candidate-venv/bin/python`. Original
source, data and distribution metadata are copied without modification after
exact file-set/byte verification against the cached 2.1.5 installation or the
official-hash-verified 2.1.6 musllinux wheel. Only the eight `.so` files become
symlinks to their exact verified read-only input paths. `/work` stays noexec;
no container capability, executable mount, memory/CPU/pid limit or test budget
is increased. The whole environment remains disposable and network-disabled.

The interpreter generates checked-hash `.pyc` files before application startup,
as temporary installation preparation, not deferred work inside an admitted
AI operation. Each header, checked-hash flags, source hash and decoded code
object is checked against the original source and compiler. No supplied cache
or native binary is regenerated. The real selected interpreter then attests
package/metadata identity and all eight compiled native origins before the
original five-module runtime selection starts. No smaller selection substitutes
for its full 54 target; each module retains its 120s limit.

The byte-identical exercised preparation helper is retained as
`scripts/diagnostics/sqlalchemy_candidate_layout.py` (SHA-256
`692e37e70caae3d268b2fad2ed50d93bfe49cc9e24a5b1dd23e3909272feb2a8`).
It is a Linux-only disposable-fixture helper, not an application installer.
Its explicit container contract is `/comparison-package` for verified package
inputs, `/comparison` for the approved wheel and fixed timing observer,
`/attestation.py` for the diagnostic, `/snapshot.tar` for frozen application
source, `/reports` for disposable reports and `/probe/run_one_pg_test.py` for
the existing bounded fixture runner. `CP_COMPARE_VERSION` accepts only 2.1.5
or 2.1.6; the fixture separately checks `SOURCE_ARCHIVE_SHA256` and its allowed
`CP_DEADLINE_NODES`. Do not run it against retained data or an unguarded service.
The launcher/helper and timing-observer hashes were checked before the candidate
run; their host bind inputs were not edited during either full fixture.

## Diagnostic regression

Read-only review identified that the previous native diagnostic checked a
single representative extension, while the global compiled flag did not bind
every module's origin. A new test substitutes a different engine module's origin:
the original diagnostic actually fails that counterexample (10 cases/1 failure:
the intended exception was missing). The corrected diagnostic checks all eight
fixed module names, compiled status, exact resolved module paths and ABI suffix.

The default native root remains strictly the selected package root. An explicit
`--expected-native-root` is available only to identify separately verified native
input in split-source trials; it does not relax package or METADATA origin.
Fourteen offline contract cases pass in 0.217s, including the initial regression,
split-root acceptance, unchanged metadata rejection, path substitution and a
false individual compiled flag. These contract cases do not prove binary loading.
The unchanged full runtime runs provide separate actual-native observations.

The final diagnostic also accepts the hash-verified actual Windows 2.1.6 wheel
with all eight native modules, without database work. A real replay of the
wrong manylinux wheel on musl still reports native false and is rejected by
the final diagnostic with the intended fallback error; the negative container
exits 1/no OOM and its observer confirms that expected rejection. This is a
test-sensitivity control, not a passing native candidate.

## Evidence and remaining gate

Local raw logs are not committed. SHA-256 identifiers:

- Source-location comparison: `331c2a23eac5f51370dcc6c8a7a7920adb5fecad631727b325addd5611eb7277`.
- Cache comparison: `9b5c0bb814bc93243565eec2733ca27ac23715d8ee99c824249290d229c634ef`.
- Original-origin negative regression: `ddd13e0400839ae5b5269a287968da850674b8c9225ca7b8dba5396b3f23fa2a`.
- Fourteen final contract cases: `00110430afda5c4c0e6d6d21ce0dc0199e44983e1c671f0b57014650669385cd`.
- Final all-eight Windows control: `9bec6d684ffa3561d67485ea5c86e6f56a04bbbe61f94a631f1fc3b0ef2323fd`.
- Final wrong-ABI rejection: `cd9f7b6072ddad46a60854c683e6021eebdc6e70a04c7b5af73f11fa485f7a72`.
- Final diagnostic: `4868aa2a148b0fa74d25cc32eabc07807ee3b1993b16e5813beb558da04c4751`.

Both versions complete the full 54 selection with five successful JUnit reports
each, fixture exit 0/no OOM, zero cgroup cap/OOM events and graceful PostgreSQL
shutdown. Reference peak memory is 466608128 bytes; candidate peak is 481136640.

| Complete module | 2.1.5 reference | 2.1.6 candidate |
| --- | --- | --- |
| Startup overlap (7) | 12.818s | 12.357s |
| Execution controller (13) | 24.825s | 23.833s |
| Outer registry runtime (20) | 90.620s | 87.656s |
| Scalar authentication (6) | 21.425s | 28.086s |
| Uncertainty (8) | 2.940s | 2.971s |

These are new equivalent-layout results, not retroactive passes for uncached
attempts. One sequential pass per version does not establish robust timing or
prove cache cost was the sole cause. Reference runtime log:
`63aa7aa9fc0e48c784e0215506f41de1fd6999778ec938747b89bdde96feb7ed`.
Candidate runtime log:
`17cc2847eac90e7a411593ce719427f578cec4cf4cf691870e40c785a515f80c`.
Earlier 312 policy passes remain scoped policy evidence, not runtime, migration/restore,
Windows timing, complete HTTP, browser, provider/payment or operator acceptance.
The source archive remains
`9b944b654a77275390659f4e5d6af5421cafa3f0ec039031a09fafffacb8fd9c`;
new diagnostics and external trial helpers are additional inputs, not claimed
to be part of that frozen application source. No deployment, main/inspection
promotion, global install or maintenance-heartbeat activation follows.
