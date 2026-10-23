# Plain SQLite memory startup — 2026-10-23

Status: scoped startup/pool repair, not full release acceptance. Production
continues to require PostgreSQL. No schema, retained database, provider,
permission, deployment, main/inspection ref or paused automation is changed.
The complete recovered 17-message / 44-component / 13-foundation assignment
and all outstanding production gates remain active.

## Actual failure and repair

A fresh isolated subprocess imports the real `src.main`, without the existing
application conftest's file-database bootstrap/engine-reset workaround. The
original `sqlite:///:memory:` case actually fails: Flask-SQLAlchemy selects
`StaticPool`, but global `pool_size` and `max_overflow` options cause a
`TypeError` at `db.init_app`. RED: one failure, no errors/skips, 8.020s,
exit 1/no OOM or memory-cap events, peak 210509824 bytes.

The new `database_engine_options` helper uses public `make_url` and matches
Flask-SQLAlchemy 3.1.1's exact plain memory forms: `sqlite` or
`sqlite+pysqlite` with an absent, empty or `:memory:` database. It removes
queue-only options and sets recycling to -1: recycling the sole connection
after 300 seconds would erase the process-local database. Pre-ping remains
enabled; Flask-SQLAlchemy retains ownership of its StaticPool/thread defaults.
All other URLs retain the previous 10/5/300/pre-ping queue settings.

The [official Flask-SQLAlchemy defaults](https://github.com/pallets-eco/flask-sqlalchemy/blob/main/docs/config.rst)
and installed framework source were checked. Named/shared-cache SQLite URIs
are deliberately not treated as ordinary memory URLs. SQLAlchemy 2.1's
[URI/pool changes](https://github.com/sqlalchemy/sqlalchemy/blob/main/doc/build/changelog/changelog_21.rst)
have different connection/transaction semantics; the negative URI cases here
prove only unchanged classification, **not successful advanced-URI startup**.
There is no claim of concurrent transaction safety or persistence across
process exit, explicit engine disposal or connection failure.

## Final scoped evidence

- Options module: **26 passed**, 2.645s, zero failures/errors/skips/warnings.
  Six plain-memory forms survive aging the actual connection record by
  301 seconds and crossing app contexts. A separate 300-second-recycle control
  really loses its synthetic table. File SQLite uses its unchanged real
  QueuePool; PostgreSQL engine construction proves unchanged pool parameters
  **without making a database connection**. Six SQLite production refusals,
  two PostgreSQL URL validations, URI/filename classification and independent
  option dictionaries are included, not additional totals. Peak 129224704 bytes.
- Real app subprocess module: **5 passed**, 33.431s, zero failures/errors/
  skips/warnings. `sqlite://`, `sqlite:///`, `sqlite:///:memory:` and
  `sqlite+pysqlite:///:memory:` each import the real app and retain a committed
  synthetic table across separate contexts and sequential worker-thread use.
  A temporary file-database app retains QueuePool/recycle 300. Peak 227721216 bytes.
- Related action-binding, MAO and operator modules: **63 passed**, 20.921s,
  zero failures/errors/skips, 1685 existing datetime deprecation warnings.
  Peak 269205504 bytes. These overlap earlier action/MAO checkpoint selections;
  they are not new passes to add to historical totals.

All three GREEN groups (94 distinct selected cases in this increment) exit
0/no OOM, with zero cap/OOM/kill events.
An earlier options launch was refused by the host RAM guard before a container
started; it is not counted as a test result. No limit was lowered. Only after
free RAM exceeded 716800 KiB did the normal fixture start.

Tests run serially on Python 3.15.1/pytest 9.1.1/Flask-SQLAlchemy 3.1.1 and
attested native SQLAlchemy 2.1.6 (eight modules). The fixed cached image starts
with 2.1.5; the verified source/native overlay is not a fresh canonical install
or shipping build. Each fixture is nonroot/read-only/network-none, 512 MiB
no-swap, one CPU/64 pids, with PID1 hard deadline 90s. Source/test/runner hashes
match before/after execution. Fixtures use only synthetic data under tmpfs;
no PostgreSQL service, provider contact, image pull or dependency install occurs.

## Reproduction and retained receipts

Backend-native regression commands, after installing the pinned test runtime:

```text
python -m pytest -o addopts= --noconftest tests/test_database_engine_options.py
python -m pytest -o addopts= --noconftest tests/test_application_database_boot.py
```

The bounded local wrapper and raw receipts remain outside Git at
`C:/Users/NO/AppData/Local/Temp/cp-sqlite-boot-20261023-qa01`.
Invoke its `run.ps1` with explicit portable PowerShell 7.6.8 and
`-Group options`, `-Group boot` or `-Group regression`, using a fresh attempt
name. It checks host resource floors, refuses evidence overwrite, verifies
terminal container/JUnit state and rejects OOM/cap events.
No raw runtime log/database is committed.

| Retained receipt | SHA-256 |
| --- | --- |
| red-qa01.log | `0c95f92c9ad526f4407d53e3714e6262e5677faaba7cc844838b381d55469369` |
| red-qa01-reports/sqlite-boot.xml | `b433b5624973c0c55cae503a02facfd8ce569d9dadce7283068a6c15b70e0bfc` |
| options-qa01.log | `6ddd2a480f2c3f310f7dbc404f4350f99c60f632b0f24b34f0710724071e6beb` |
| options-qa01-reports/sqlite-boot.xml | `0dcb47a359e1c5b96cca898f8a61c372173d0b97dbaa43eaad60b6f228c42b20` |
| boot-qa01.log | `95b80a3ea14af12a9f7081d8f864838ec41e203a8e904d86b7523270a93c9db6` |
| boot-qa01-reports/sqlite-boot.xml | `d409fd5c36f038c4b5cde9e6fca8931306e0a107870519f229d3ac01e306ce7a` |
| regression-qa01.log | `a8186eb8bcd4e25c26ebc8995a1cdcf7e503267513964b9f30170efbf89cba71` |
| regression-qa01-reports/sqlite-boot.xml | `1fa78f191b602d0208ea7e81426584fa2b294f82d225c82969f3b04873d01e12` |

Read-only specialist review found no scope/correctness blocker; it did not
run tests. Private pool-record aging is restricted to the version-coupled
test, not production code. Windows startup, real PostgreSQL connections,
advanced SQLite URI boot and concurrent transactions remain unproven here.
Full final-manifest image/audit/SBOM/notices, regression/restore, browser,
provider/payment/operator and recovered product/site/plan/workbook/hub gates
remain open. The earlier full migration profile is not rerun or relabeled.
