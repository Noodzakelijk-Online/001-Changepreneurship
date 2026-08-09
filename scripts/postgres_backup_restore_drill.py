#!/usr/bin/env python3
"""Prove that an isolated PostgreSQL backup can be restored safely."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import re
import secrets
import shutil
import subprocess
import threading
from dataclasses import dataclass
from time import monotonic

SOURCE_PASSWORD_ENV = "BACKUP_DRILL_SOURCE_PASSWORD"
TARGET_PASSWORD_ENV = "BACKUP_DRILL_TARGET_PASSWORD"
SOURCE_SSLROOTCERT_ENV = "BACKUP_DRILL_SOURCE_SSLROOTCERT"
TARGET_SSLROOTCERT_ENV = "BACKUP_DRILL_TARGET_SSLROOTCERT"
COMMAND_TIMEOUT_ENV = "BACKUP_DRILL_COMMAND_TIMEOUT_SECONDS"
TARGET_DISPOSABLE_CONFIRMATION_ENV = (
    "BACKUP_DRILL_TARGET_CONFIRMED_DISPOSABLE"
)
TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV = (
    "BACKUP_DRILL_TARGET_CLUSTER_CONFIRMED_DISPOSABLE"
)
SOURCE_CLUSTER_DISPOSABLE_CONFIRMATION_ENV = (
    "BACKUP_DRILL_SOURCE_CLUSTER_CONFIRMED_DISPOSABLE"
)
SAME_CLUSTER_TEST_OPT_IN_ENV = (
    "BACKUP_DRILL_ALLOW_SAME_CLUSTER_FOR_DISPOSABLE_TESTS"
)
SENTINEL_SCHEMA = "backup_restore_drill"
SENTINEL_MARKER = "changepreneurship-backup-restore-drill-v1"
OWNERSHIP_SCHEMA = "backup_restore_drill_owner"
TARGET_PREFIX = "changepreneurship_restore_drill_"
TARGET_CLAIM_PREFIX = "changepreneurship-backup-restore-drill-claim-v1:"
TARGET_RANDOM_SUFFIX = re.compile(r"(?:^|_)[0-9a-f]{24,32}$")
SAFE_DATABASE_NAME = re.compile(r"^[a-z][a-z0-9_]{2,62}$")
SYSTEM_DATABASES = {"postgres", "template0", "template1"}
LOOPBACK_HOSTS = {"127.0.0.1", "::1"}
POSTGRES_TOOL_NAMES = ("pg_dump", "psql", "createdb", "dropdb")
DRILL_ARGUMENT_OPTIONS = (
    "--source-host",
    "--source-port",
    "--source-database",
    "--source-user",
    "--source-sslmode",
    "--target-host",
    "--target-port",
    "--target-database",
    "--target-user",
    "--target-sslmode",
    "--confirm-target-database",
)
CLIENT_ENV_ALLOWLIST = (
    "PATH",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
    "PATHEXT",
    "TEMP",
    "TMP",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
)
BACKUP_KIND = "live_logical_stream"
CLUSTER_ISOLATION_SEPARATE = "separate_clusters"
CLUSTER_ISOLATION_SAME_DISPOSABLE_TEST = "same_disposable_test_cluster"
CLEANUP_NOT_CREATED = "not_created"
CLEANUP_DROPPED = "dropped"
CLEANUP_QUARANTINED = "quarantined"
CLEANUP_RETAINED_AMBIGUOUS = "retained_ambiguous"
CLEANUP_DROP_RETRIES = 2
CLEANUP_RESERVE_SECONDS = 60.0
PROCESS_TERMINATE_GRACE_SECONDS = 1.0

SENTINEL_SQL = f"""

-- Deterministic, non-sensitive proof appended to the temporary drill artifact.
CREATE SCHEMA {SENTINEL_SCHEMA};
CREATE TABLE {SENTINEL_SCHEMA}.sentinel (
    id integer PRIMARY KEY,
    marker text NOT NULL
);
INSERT INTO {SENTINEL_SCHEMA}.sentinel (id, marker)
VALUES (1, '{SENTINEL_MARKER}');
""".encode("utf-8")


class DrillError(RuntimeError):
    """A safe-to-display drill failure with non-sensitive cleanup state."""

    def __init__(
        self,
        message: str,
        *,
        cleanup_status: str | None = None,
        target_database: str | None = None,
    ) -> None:
        super().__init__(message)
        self.cleanup_status = cleanup_status
        self.target_database = target_database


@dataclass(frozen=True)
class Endpoint:
    host: str
    port: int
    database: str
    user: str
    password_environment: str
    sslmode: str
    sslrootcert_environment: str


@dataclass(frozen=True)
class DrillConfig:
    source: Endpoint
    target: Endpoint
    confirmed_target_database: str


@dataclass(frozen=True)
class CommandRuntime:
    tools: dict[str, str]
    deadline: float


def _require_true_environment(name: str) -> None:
    if os.environ.get(name, "").strip().lower() != "true":
        raise DrillError(f"{name}=true is required")


def _validate_argument_tokens(tokens: list[str]) -> None:
    """Reject endpoint option spellings whose precedence could be ambiguous."""
    seen = set()
    options = set(DRILL_ARGUMENT_OPTIONS)
    for token in tokens:
        option_token = token.split("=", 1)[0]
        if option_token in options and "=" in token:
            raise DrillError(
                f"{option_token} must use a separate value token"
            )
        if token in options:
            if token in seen:
                raise DrillError(f"{token} may be provided only once")
            seen.add(token)
            continue
        if option_token.startswith("--") and any(
            option.startswith(option_token) for option in options
        ):
            raise DrillError("abbreviated command-line options are not allowed")


def _parse_arguments() -> DrillConfig:
    raw_arguments = os.sys.argv[1:]
    _validate_argument_tokens(raw_arguments)
    parser = argparse.ArgumentParser(
        description=(
            "Dump an explicit PostgreSQL source, restore it to a newly created "
            "isolated target, verify it, and remove the target."
        ),
        allow_abbrev=False,
    )
    for prefix in ("source", "target"):
        parser.add_argument(f"--{prefix}-host", required=True)
        parser.add_argument(f"--{prefix}-port", required=True, type=int)
        parser.add_argument(f"--{prefix}-database", required=True)
        parser.add_argument(f"--{prefix}-user", required=True)
        parser.add_argument(
            f"--{prefix}-sslmode",
            required=True,
            choices=("verify-full", "disable"),
            help="'disable' is accepted only for a literal loopback host.",
        )
    parser.add_argument(
        "--confirm-target-database",
        required=True,
        help="Must exactly repeat --target-database before the target can be created.",
    )
    arguments = parser.parse_args(raw_arguments)
    return DrillConfig(
        source=Endpoint(
            arguments.source_host,
            arguments.source_port,
            arguments.source_database,
            arguments.source_user,
            SOURCE_PASSWORD_ENV,
            arguments.source_sslmode,
            SOURCE_SSLROOTCERT_ENV,
        ),
        target=Endpoint(
            arguments.target_host,
            arguments.target_port,
            arguments.target_database,
            arguments.target_user,
            TARGET_PASSWORD_ENV,
            arguments.target_sslmode,
            TARGET_SSLROOTCERT_ENV,
        ),
        confirmed_target_database=arguments.confirm_target_database,
    )


def validate_config(config: DrillConfig) -> None:
    """Reject ambiguous endpoints before any PostgreSQL command runs."""
    for label, endpoint in (("source", config.source), ("target", config.target)):
        if not endpoint.host or any(
            character.isspace() or character in "*,/\\;"
            for character in endpoint.host
        ):
            raise DrillError(f"{label} host is unsafe or ambiguous")
        if endpoint.host in {"0.0.0.0", "::"}:
            raise DrillError(f"{label} host must identify one PostgreSQL server")
        if not 1 <= endpoint.port <= 65535:
            raise DrillError(f"{label} port is outside the valid range")
        if not SAFE_DATABASE_NAME.fullmatch(endpoint.database):
            raise DrillError(f"{label} database name is unsafe or too broad")
        if endpoint.database in SYSTEM_DATABASES:
            raise DrillError(f"{label} database must not be a PostgreSQL system database")
        if not endpoint.user.strip() or any(
            character.isspace() or character in ";/\\"
            for character in endpoint.user
        ):
            raise DrillError(f"{label} user is unsafe or ambiguous")
        if endpoint.sslmode == "disable":
            if endpoint.host not in LOOPBACK_HOSTS:
                raise DrillError(
                    f"{label} may disable TLS only for a literal loopback host"
                )
        elif endpoint.sslmode == "verify-full":
            if not os.environ.get(endpoint.sslrootcert_environment):
                raise DrillError(
                    f"required process variable "
                    f"{endpoint.sslrootcert_environment} is missing"
                )
        else:
            raise DrillError(f"{label} sslmode must be verify-full or disable")

    if config.source.database == config.target.database:
        raise DrillError("source and target database names must be distinct")
    if not config.target.database.startswith(TARGET_PREFIX):
        raise DrillError(
            f"target database must start with the safety prefix {TARGET_PREFIX!r}"
        )
    target_suffix = config.target.database.removeprefix(TARGET_PREFIX)
    if not TARGET_RANDOM_SUFFIX.search(target_suffix):
        raise DrillError(
            "target database must end with a freshly generated 24-32 "
            "character lowercase hexadecimal suffix"
        )
    if config.confirmed_target_database != config.target.database:
        raise DrillError("target database confirmation does not match")
    _require_true_environment(TARGET_DISPOSABLE_CONFIRMATION_ENV)
    _require_true_environment(TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV)
    for endpoint in (config.source, config.target):
        if not os.environ.get(endpoint.password_environment):
            raise DrillError(
                f"required process variable {endpoint.password_environment} is missing"
            )
    _command_timeout_seconds()


def _connection_arguments(endpoint: Endpoint, database: str | None = None) -> list[str]:
    return [
        "--host",
        endpoint.host,
        "--port",
        str(endpoint.port),
        "--username",
        endpoint.user,
        "--dbname",
        database or endpoint.database,
        "--no-password",
    ]


def _command_environment(
    endpoint: Endpoint,
    *,
    timeout_seconds: float,
) -> dict[str, str]:
    """Build a minimal environment containing only one endpoint's secret."""
    source = os.environ
    password = source.get(endpoint.password_environment)
    if not password:
        raise DrillError(
            f"required process variable {endpoint.password_environment} is missing"
        )
    environment = {
        name: source[name]
        for name in CLIENT_ENV_ALLOWLIST
        if source.get(name)
    }
    environment["PGPASSWORD"] = password
    environment["PGSSLMODE"] = endpoint.sslmode
    environment["PGCONNECT_TIMEOUT"] = str(
        max(1, min(math.ceil(timeout_seconds), 30))
    )
    environment["PGAPPNAME"] = "changepreneurship-backup-restore-drill"
    if endpoint.sslmode == "verify-full":
        sslrootcert = source.get(endpoint.sslrootcert_environment)
        if not sslrootcert:
            raise DrillError(
                "required process variable "
                f"{endpoint.sslrootcert_environment} is missing"
            )
        environment["PGSSLROOTCERT"] = sslrootcert
    return environment


def _command_timeout_seconds() -> int:
    raw_value = os.environ.get(COMMAND_TIMEOUT_ENV, "1800")
    try:
        timeout = int(raw_value)
    except ValueError:
        raise DrillError(f"{COMMAND_TIMEOUT_ENV} must be an integer") from None
    if not 5 <= timeout <= 86400:
        raise DrillError(f"{COMMAND_TIMEOUT_ENV} must be between 5 and 86400")
    return timeout


def _resolve_tool_paths() -> dict[str, str]:
    """Resolve every client once so children cannot follow a changed PATH."""
    paths = {}
    for tool in POSTGRES_TOOL_NAMES:
        resolved = shutil.which(tool)
        if resolved is None:
            raise DrillError(
                f"required PostgreSQL client tool {tool} is unavailable"
            )
        # Ubuntu's PostgreSQL clients are dispatching symlinks to pg_wrapper;
        # preserve each client basename so the wrapper selects the right tool.
        paths[tool] = os.path.abspath(resolved)
    return paths


def _remaining_timeout(runtime: CommandRuntime) -> float:
    remaining = runtime.deadline - monotonic()
    if remaining <= 0:
        raise DrillError("backup/restore drill exceeded its total deadline")
    return remaining


def _cleanup_stage_runtime(
    runtime: CommandRuntime,
    *,
    remaining_stages: int,
) -> CommandRuntime:
    """Reserve deadline capacity for every destructive-cleanup fallback."""
    if remaining_stages < 1:
        raise ValueError("remaining_stages must be positive")
    started_at = monotonic()
    remaining = runtime.deadline - started_at
    if remaining <= 0:
        raise DrillError("backup/restore drill exceeded its total deadline")
    return CommandRuntime(
        tools=runtime.tools,
        deadline=started_at + (remaining / remaining_stages),
    )


def _wait_for_process(
    process: subprocess.Popen[bytes],
    runtime: CommandRuntime,
    *,
    label: str,
) -> int:
    """Wait only within the shared operation deadline."""
    try:
        return process.wait(timeout=_remaining_timeout(runtime))
    except subprocess.TimeoutExpired:
        try:
            process.kill()
        except OSError:
            pass
        raise DrillError(f"{label} timed out") from None


def _stop_processes_before_deadline(
    processes: tuple[subprocess.Popen[bytes] | None, ...],
    runtime: CommandRuntime,
) -> None:
    """Best-effort terminate and reap without extending the shared deadline."""
    live_processes = []
    for process in processes:
        if process is None or process.poll() is not None:
            continue
        live_processes.append(process)
        try:
            process.terminate()
        except OSError:
            pass

    grace_deadline = min(
        runtime.deadline,
        monotonic() + PROCESS_TERMINATE_GRACE_SECONDS,
    )
    for process in live_processes:
        if process.poll() is not None:
            continue
        remaining_grace = grace_deadline - monotonic()
        if remaining_grace <= 0:
            break
        try:
            process.wait(timeout=remaining_grace)
        except subprocess.TimeoutExpired:
            pass

    for process in live_processes:
        if process.poll() is None:
            try:
                process.kill()
            except OSError:
                pass

    for process in live_processes:
        if process.poll() is not None:
            continue
        remaining = runtime.deadline - monotonic()
        if remaining <= 0:
            break
        try:
            process.wait(timeout=remaining)
        except subprocess.TimeoutExpired:
            break


def _run_server_tool(
    tool: str,
    endpoint: Endpoint,
    arguments: list[str],
    runtime: CommandRuntime,
) -> str:
    timeout = _remaining_timeout(runtime)
    try:
        result = subprocess.run(
            [
                runtime.tools[tool],
                "--host",
                endpoint.host,
                "--port",
                str(endpoint.port),
                "--username",
                endpoint.user,
                "--no-password",
                *arguments,
            ],
            env=_command_environment(endpoint, timeout_seconds=timeout),
            stdin=subprocess.DEVNULL,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise DrillError(f"{tool} timed out") from None
    if result.returncode:
        raise DrillError(f"{tool} failed with exit code {result.returncode}")
    return result.stdout.strip()


def _query(
    endpoint: Endpoint,
    sql: str,
    runtime: CommandRuntime,
    database: str | None = None,
) -> list[str]:
    timeout = _remaining_timeout(runtime)
    try:
        result = subprocess.run(
            [
                runtime.tools["psql"],
                *_connection_arguments(endpoint, database),
                "--no-psqlrc",
                "--tuples-only",
                "--no-align",
                "--set",
                "ON_ERROR_STOP=1",
                "--command",
                sql,
            ],
            env=_command_environment(endpoint, timeout_seconds=timeout),
            stdin=subprocess.DEVNULL,
            check=False,
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        raise DrillError("psql query timed out") from None
    if result.returncode:
        raise DrillError(f"psql failed with exit code {result.returncode}")
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _cluster_system_identifier(
    endpoint: Endpoint,
    runtime: CommandRuntime,
    *,
    database: str | None = None,
) -> str:
    rows = _query(
        endpoint,
        (
            "SELECT system_identifier::text "
            "FROM pg_catalog.pg_control_system();"
        ),
        runtime,
        database=database,
    )
    if len(rows) != 1 or not rows[0].isdigit():
        raise DrillError(
            "PostgreSQL cluster identity query returned an unexpected result"
        )
    return rows[0]


def _validate_cluster_isolation(
    config: DrillConfig,
    *,
    source_system_identifier: str,
    target_system_identifier: str,
) -> str:
    """Require a disposable target cluster and tightly gate same-cluster CI."""
    _require_true_environment(TARGET_CLUSTER_DISPOSABLE_CONFIRMATION_ENV)
    if source_system_identifier != target_system_identifier:
        return CLUSTER_ISOLATION_SEPARATE

    if (
        config.source.host not in LOOPBACK_HOSTS
        or config.target.host not in LOOPBACK_HOSTS
    ):
        raise DrillError(
            "source and target resolve to the same PostgreSQL cluster; "
            "the disposable test exception requires literal loopback endpoints"
        )
    _require_true_environment(SOURCE_CLUSTER_DISPOSABLE_CONFIRMATION_ENV)
    _require_true_environment(SAME_CLUSTER_TEST_OPT_IN_ENV)
    return CLUSTER_ISOLATION_SAME_DISPOSABLE_TEST


def _database_identity(endpoint: Endpoint, runtime: CommandRuntime) -> str:
    rows = _query(endpoint, "SELECT current_database();", runtime)
    if len(rows) != 1:
        raise DrillError("database identity query returned an unexpected result")
    return rows[0]


def _database_oid(endpoint: Endpoint, runtime: CommandRuntime) -> str:
    rows = _query(
        endpoint,
        (
            "SELECT oid::text FROM pg_catalog.pg_database "
            f"WHERE datname = '{endpoint.database}';"
        ),
        runtime,
        database="postgres",
    )
    if len(rows) != 1 or not rows[0].isdigit():
        raise DrillError("target database OID query returned an unexpected result")
    return rows[0]


def _quote_literal(value: str) -> str:
    return "'" + value.replace("'", "''") + "'"


def _target_claim_value(ownership_token: str) -> str:
    token_digest = hashlib.sha256(ownership_token.encode()).hexdigest()
    return f"{TARGET_CLAIM_PREFIX}{token_digest}"


def _target_claim_record(
    endpoint: Endpoint,
    runtime: CommandRuntime,
) -> tuple[str, str]:
    rows = _query(
        endpoint,
        (
            "SELECT json_build_array("
            "oid::text, "
            "COALESCE(pg_catalog.shobj_description(oid, 'pg_database'), '')"
            ")::text "
            "FROM pg_catalog.pg_database "
            f"WHERE datname = {_quote_literal(endpoint.database)};"
        ),
        runtime,
        database="postgres",
    )
    if len(rows) != 1:
        raise DrillError("target ownership claim is missing")
    try:
        oid, claim = json.loads(rows[0])
    except (TypeError, ValueError):
        raise DrillError("target ownership claim query was malformed") from None
    if not isinstance(oid, str) or not oid.isdigit() or not isinstance(claim, str):
        raise DrillError("target ownership claim query was malformed")
    return oid, claim


def _verify_target_claim(
    endpoint: Endpoint,
    runtime: CommandRuntime,
    *,
    expected_oid: str,
    ownership_token: str,
) -> None:
    if not expected_oid.isdigit():
        raise DrillError("target database OID is malformed; refusing cleanup")
    actual_oid, actual_claim = _target_claim_record(endpoint, runtime)
    if actual_oid != expected_oid:
        raise DrillError("target database OID changed before cleanup; refusing")
    if not secrets.compare_digest(
        actual_claim,
        _target_claim_value(ownership_token),
    ):
        raise DrillError("target ownership claim changed before cleanup; refusing")


def _claim_target_database(
    endpoint: Endpoint,
    runtime: CommandRuntime,
    *,
    expected_oid: str,
    ownership_token: str,
) -> None:
    """Claim a freshly created target from the maintenance database."""
    if not expected_oid.isdigit():
        raise DrillError("target database OID is malformed; refusing to claim")
    claim = _target_claim_value(ownership_token)
    _query(
        endpoint,
        (
            f"COMMENT ON DATABASE {_quote_identifier(endpoint.database)} "
            f"IS {_quote_literal(claim)};"
        ),
        runtime,
        database="postgres",
    )
    _verify_target_claim(
        endpoint,
        runtime,
        expected_oid=expected_oid,
        ownership_token=ownership_token,
    )


def _alembic_revision(
    endpoint: Endpoint,
    runtime: CommandRuntime,
) -> tuple[str, ...]:
    rows = _query(
        endpoint,
        "SELECT version_num FROM public.alembic_version ORDER BY version_num;",
        runtime,
    )
    if not rows:
        raise DrillError("alembic_version has no recorded revision")
    return tuple(rows)


def _quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _row_count_fingerprint(
    endpoint: Endpoint,
    runtime: CommandRuntime,
) -> dict[str, object]:
    table_rows = _query(
        endpoint,
        """
        SELECT json_build_array(schemaname, tablename)::text
        FROM pg_catalog.pg_tables
        WHERE schemaname NOT IN (
            'pg_catalog',
            'information_schema',
            'backup_restore_drill',
            'backup_restore_drill_owner'
        )
        ORDER BY schemaname, tablename;
        """,
        runtime,
    )
    counts: dict[str, int] = {}
    for row in table_rows:
        schema, table = json.loads(row)
        qualified_table = (
            f"{_quote_identifier(schema)}.{_quote_identifier(table)}"
        )
        result = _query(
            endpoint,
            f"SELECT count(*) FROM {qualified_table};",
            runtime,
        )
        if len(result) != 1:
            raise DrillError("row-count query returned an unexpected result")
        counts[f"{schema}.{table}"] = int(result[0])

    sequence_rows = _query(
        endpoint,
        """
        SELECT json_build_array(schemaname, sequencename)::text
        FROM pg_catalog.pg_sequences
        WHERE schemaname NOT IN (
            'pg_catalog',
            'information_schema',
            'backup_restore_drill',
            'backup_restore_drill_owner'
        )
        ORDER BY schemaname, sequencename;
        """,
        runtime,
    )
    sequence_states = {}
    for row in sequence_rows:
        schema, sequence = json.loads(row)
        qualified_sequence = (
            f"{_quote_identifier(schema)}.{_quote_identifier(sequence)}"
        )
        result = _query(
            endpoint,
            f"SELECT last_value, is_called FROM {qualified_sequence};",
            runtime,
        )
        if len(result) != 1:
            raise DrillError("sequence-state query returned an unexpected result")
        sequence_states[f"{schema}.{sequence}"] = result[0]

    manifest = json.dumps(
        {"counts": counts, "sequence_states": sequence_states},
        sort_keys=True,
        separators=(",", ":"),
    ).encode()
    return {
        "tables": len(counts),
        "rows": sum(counts.values()),
        "sequences": len(sequence_states),
        "checksum": hashlib.sha256(manifest).hexdigest(),
        "counts": counts,
        "sequence_states": sequence_states,
    }


def _stream_dump_to_target(
    source: Endpoint,
    target: Endpoint,
    runtime: CommandRuntime,
) -> str:
    dump = None
    restore = None
    timed_out = threading.Event()
    timer = None
    try:
        dump_timeout = _remaining_timeout(runtime)
        dump = subprocess.Popen(
            [
                runtime.tools["pg_dump"],
                *_connection_arguments(source),
                "--format=plain",
                "--encoding=UTF8",
                "--no-owner",
                "--no-privileges",
            ],
            env=_command_environment(
                source,
                timeout_seconds=dump_timeout,
            ),
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        restore_timeout = _remaining_timeout(runtime)
        restore = subprocess.Popen(
            [
                runtime.tools["psql"],
                *_connection_arguments(target),
                "--no-psqlrc",
                "--set",
                "ON_ERROR_STOP=1",
                "--single-transaction",
            ],
            env=_command_environment(
                target,
                timeout_seconds=restore_timeout,
            ),
            stdin=subprocess.PIPE,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        def stop_on_timeout() -> None:
            timed_out.set()
            for process in (dump, restore):
                if process is not None and process.poll() is None:
                    try:
                        process.kill()
                    except OSError:
                        pass

        timer = threading.Timer(_remaining_timeout(runtime), stop_on_timeout)
        timer.daemon = True
        timer.start()
        checksum = hashlib.sha256()
        restore_input_failed = False
        assert dump.stdout is not None
        assert restore.stdin is not None
        for block in iter(lambda: dump.stdout.read(1024 * 1024), b""):
            checksum.update(block)
            if not restore_input_failed:
                try:
                    restore.stdin.write(block)
                except BrokenPipeError:
                    restore_input_failed = True
        dump.stdout.close()
        dump_returncode = _wait_for_process(
            dump,
            runtime,
            label="pg_dump",
        )

        if dump_returncode == 0 and not restore_input_failed:
            try:
                restore.stdin.write(SENTINEL_SQL)
            except BrokenPipeError:
                restore_input_failed = True
        try:
            restore.stdin.close()
        except BrokenPipeError:
            restore_input_failed = True
        restore_returncode = _wait_for_process(
            restore,
            runtime,
            label="psql restore",
        )

        if timed_out.is_set():
            raise DrillError("streaming backup/restore timed out")
        if dump_returncode:
            raise DrillError(f"pg_dump failed with exit code {dump_returncode}")
        if restore_input_failed or restore_returncode:
            raise DrillError(f"psql restore failed with exit code {restore_returncode}")
        return checksum.hexdigest()
    finally:
        if timer is not None:
            timer.cancel()
        _stop_processes_before_deadline((dump, restore), runtime)


def _create_target(endpoint: Endpoint, runtime: CommandRuntime) -> None:
    _run_server_tool(
        "createdb",
        endpoint,
        [
            "--maintenance-db",
            "postgres",
            "--template",
            "template0",
            endpoint.database,
        ],
        runtime,
    )


def _target_database_exists(
    endpoint: Endpoint,
    runtime: CommandRuntime,
) -> bool:
    rows = _query(
        endpoint,
        (
            "SELECT count(*) FROM pg_catalog.pg_database "
            f"WHERE datname = {_quote_literal(endpoint.database)};"
        ),
        runtime,
        database="postgres",
    )
    if rows not in (["0"], ["1"]):
        raise DrillError("target existence query returned an unexpected result")
    return rows == ["1"]


def _target_database_presence(
    endpoint: Endpoint,
    runtime: CommandRuntime,
    *,
    expected_oid: str,
) -> tuple[bool, bool]:
    """Return presence by configured name and by the claimed database OID."""
    if not expected_oid.isdigit():
        raise DrillError("target database OID is malformed; refusing cleanup")
    rows = _query(
        endpoint,
        (
            "SELECT json_build_array("
            "EXISTS (SELECT 1 FROM pg_catalog.pg_database "
            f"WHERE datname = {_quote_literal(endpoint.database)}), "
            "EXISTS (SELECT 1 FROM pg_catalog.pg_database "
            f"WHERE oid = {expected_oid}::oid)"
            ")::text;"
        ),
        runtime,
        database="postgres",
    )
    if len(rows) != 1:
        raise DrillError("target presence query returned an unexpected result")
    try:
        name_exists, oid_exists = json.loads(rows[0])
    except (TypeError, ValueError):
        raise DrillError(
            "target presence query returned an unexpected result"
        ) from None
    if not isinstance(name_exists, bool) or not isinstance(oid_exists, bool):
        raise DrillError("target presence query returned an unexpected result")
    return name_exists, oid_exists


def _drop_target(
    endpoint: Endpoint,
    runtime: CommandRuntime,
    *,
    expected_oid: str,
    ownership_token: str,
) -> None:
    _verify_target_claim(
        endpoint,
        runtime,
        expected_oid=expected_oid,
        ownership_token=ownership_token,
    )
    _run_server_tool(
        "dropdb",
        endpoint,
        ["--maintenance-db", "postgres", "--if-exists", endpoint.database],
        runtime,
    )
    name_exists, oid_exists = _target_database_presence(
        endpoint,
        runtime,
        expected_oid=expected_oid,
    )
    if name_exists or oid_exists:
        raise DrillError(
            "dropdb returned success but the target name or claimed OID still exists"
        )


def _target_is_quarantined(
    endpoint: Endpoint,
    runtime: CommandRuntime,
    *,
    expected_oid: str,
    ownership_token: str,
) -> bool:
    _verify_target_claim(
        endpoint,
        runtime,
        expected_oid=expected_oid,
        ownership_token=ownership_token,
    )
    rows = _query(
        endpoint,
        (
            "SELECT json_build_array("
            "NOT database.datallowconn, "
            "(SELECT count(*) FROM pg_catalog.pg_stat_activity AS activity "
            "WHERE activity.datid = database.oid)"
            ")::text "
            "FROM pg_catalog.pg_database AS database "
            f"WHERE database.oid = {expected_oid}::oid "
            f"AND database.datname = {_quote_literal(endpoint.database)};"
        ),
        runtime,
        database="postgres",
    )
    if len(rows) != 1:
        return False
    try:
        connections_disabled, active_connections = json.loads(rows[0])
    except (TypeError, ValueError):
        return False
    return connections_disabled is True and active_connections == 0


def _quarantine_target(
    endpoint: Endpoint,
    runtime: CommandRuntime,
    *,
    expected_oid: str,
    ownership_token: str,
) -> None:
    """Fence a verified drill target before retrying guarded deletion."""
    _verify_target_claim(
        endpoint,
        runtime,
        expected_oid=expected_oid,
        ownership_token=ownership_token,
    )
    _query(
        endpoint,
        (
            f"ALTER DATABASE {_quote_identifier(endpoint.database)} "
            "WITH ALLOW_CONNECTIONS false; "
            f"REVOKE CONNECT ON DATABASE {_quote_identifier(endpoint.database)} "
            "FROM PUBLIC;"
        ),
        runtime,
        database="postgres",
    )
    _query(
        endpoint,
        (
            "SELECT COALESCE(bool_and("
            "pg_catalog.pg_terminate_backend(activity.pid, 5000)"
            "), true) "
            "FROM pg_catalog.pg_stat_activity AS activity "
            f"WHERE activity.datid = {expected_oid}::oid "
            "AND activity.pid <> pg_catalog.pg_backend_pid();"
        ),
        runtime,
        database="postgres",
    )
    if not _target_is_quarantined(
        endpoint,
        runtime,
        expected_oid=expected_oid,
        ownership_token=ownership_token,
    ):
        raise DrillError("verified target could not be fully quarantined")


def _cleanup_target(
    endpoint: Endpoint,
    runtime: CommandRuntime,
    *,
    target_created: bool | None,
    target_claimed: bool,
    expected_oid: str | None,
    ownership_token: str,
) -> tuple[str, DrillError | None]:
    if target_created is False:
        return CLEANUP_NOT_CREATED, None
    if target_created is None:
        return (
            CLEANUP_RETAINED_AMBIGUOUS,
            DrillError(
                "target creation outcome could not be verified; "
                "refusing destructive cleanup"
            ),
        )
    if not target_claimed or expected_oid is None:
        return (
            CLEANUP_RETAINED_AMBIGUOUS,
            DrillError(
                "created target was not safely claimed; refusing destructive cleanup"
            ),
        )

    try:
        _quarantine_target(
            endpoint,
            _cleanup_stage_runtime(
                runtime,
                remaining_stages=CLEANUP_DROP_RETRIES + 2,
            ),
            expected_oid=expected_oid,
            ownership_token=ownership_token,
        )
    except DrillError as quarantine_error:
        return (
            CLEANUP_RETAINED_AMBIGUOUS,
            DrillError(f"target quarantine failed: {quarantine_error}"),
        )

    last_drop_error = "drop was not attempted"
    for attempt in range(CLEANUP_DROP_RETRIES):
        try:
            _drop_target(
                endpoint,
                _cleanup_stage_runtime(
                    runtime,
                    remaining_stages=(
                        CLEANUP_DROP_RETRIES - attempt + 1
                    ),
                ),
                expected_oid=expected_oid,
                ownership_token=ownership_token,
            )
            return CLEANUP_DROPPED, None
        except DrillError as retry_error:
            last_drop_error = str(retry_error)

    try:
        quarantined = _target_is_quarantined(
            endpoint,
            _cleanup_stage_runtime(runtime, remaining_stages=1),
            expected_oid=expected_oid,
            ownership_token=ownership_token,
        )
    except DrillError as verification_error:
        return (
            CLEANUP_RETAINED_AMBIGUOUS,
            DrillError(
                "cleanup retries failed and quarantine could not be verified: "
                f"{verification_error}"
            ),
        )
    if quarantined:
        return (
            CLEANUP_QUARANTINED,
            DrillError(
                "verified target remains quarantined after cleanup retries: "
                f"{last_drop_error}"
            ),
        )
    return (
        CLEANUP_RETAINED_AMBIGUOUS,
        DrillError(
            "cleanup retries failed and the retained target is not quarantined"
        ),
    )


def run_drill(config: DrillConfig) -> dict[str, object]:
    validate_config(config)
    timeout = float(_command_timeout_seconds())
    started_at = monotonic()
    total_deadline = started_at + timeout
    cleanup_reserve = min(CLEANUP_RESERVE_SECONDS, timeout / 2.0)
    tool_paths = _resolve_tool_paths()
    operation_runtime = CommandRuntime(
        tools=tool_paths,
        deadline=total_deadline - cleanup_reserve,
    )
    cleanup_runtime = CommandRuntime(
        tools=tool_paths,
        deadline=total_deadline,
    )

    source_system_identifier = _cluster_system_identifier(
        config.source,
        operation_runtime,
    )
    target_system_identifier = _cluster_system_identifier(
        config.target,
        operation_runtime,
        database="postgres",
    )
    cluster_isolation = _validate_cluster_isolation(
        config,
        source_system_identifier=source_system_identifier,
        target_system_identifier=target_system_identifier,
    )

    if (
        _database_identity(config.source, operation_runtime)
        != config.source.database
    ):
        raise DrillError("source database identity does not match the explicit source")
    reserved_schemas = (SENTINEL_SCHEMA, OWNERSHIP_SCHEMA)
    for schema in reserved_schemas:
        if _query(
            config.source,
            (
                "SELECT count(*) FROM pg_catalog.pg_namespace "
                f"WHERE nspname = '{schema}';"
            ),
            operation_runtime,
        ) != ["0"]:
            raise DrillError(f"source already contains reserved schema {schema}")
    if _target_database_exists(config.target, operation_runtime):
        raise DrillError("target database already exists; refusing to overwrite it")

    source_revision_before = _alembic_revision(config.source, operation_runtime)
    source_fingerprint_before = _row_count_fingerprint(
        config.source,
        operation_runtime,
    )
    target_creation_attempted = False
    target_created: bool | None = False
    target_claimed = False
    target_oid: str | None = None
    ownership_token = secrets.token_hex(32)
    result: dict[str, object] | None = None
    operation_error: BaseException | None = None

    try:
        target_creation_attempted = True
        _create_target(config.target, operation_runtime)
        target_created = True
        target_oid = _database_oid(config.target, operation_runtime)
        _claim_target_database(
            config.target,
            operation_runtime,
            expected_oid=target_oid,
            ownership_token=ownership_token,
        )
        target_claimed = True
        if (
            _database_identity(config.target, operation_runtime)
            != config.target.database
        ):
            raise DrillError("target database identity does not match the explicit target")

        dump_checksum = _stream_dump_to_target(
            config.source,
            config.target,
            operation_runtime,
        )

        source_revision_after = _alembic_revision(
            config.source,
            operation_runtime,
        )
        source_fingerprint_after = _row_count_fingerprint(
            config.source,
            operation_runtime,
        )
        if source_revision_after != source_revision_before:
            raise DrillError("source Alembic revision changed during the dump")
        if source_fingerprint_after != source_fingerprint_before:
            raise DrillError("source row counts or sequence state changed during the dump")

        sentinel_rows = _query(
            config.target,
            (
                f"SELECT marker FROM {SENTINEL_SCHEMA}.sentinel "
                "WHERE id = 1;"
            ),
            operation_runtime,
        )
        if sentinel_rows != [SENTINEL_MARKER]:
            raise DrillError("restored sentinel verification failed")

        target_revision = _alembic_revision(config.target, operation_runtime)
        target_fingerprint = _row_count_fingerprint(
            config.target,
            operation_runtime,
        )
        if target_revision != source_revision_before:
            raise DrillError("restored Alembic revision differs from the source")
        if target_fingerprint != source_fingerprint_before:
            raise DrillError(
                "restored row-count or sequence checksum differs from the source"
            )

        result = {
            "status": "passed",
            "backup_kind": BACKUP_KIND,
            "retained_artifact_verified": False,
            "ownership_and_acl_verified": False,
            "cluster_isolation": cluster_isolation,
            "source_database": config.source.database,
            "target_database": config.target.database,
            "alembic_revision": list(target_revision),
            "tables": target_fingerprint["tables"],
            "rows": target_fingerprint["rows"],
            "sequences": target_fingerprint["sequences"],
            "row_count_checksum": target_fingerprint["checksum"],
            "dump_sha256": dump_checksum,
            "sentinel_sha256": hashlib.sha256(SENTINEL_MARKER.encode()).hexdigest(),
        }
    except BaseException as error:
        operation_error = error

    if target_creation_attempted and target_created is False:
        try:
            target_created = _target_database_exists(
                config.target,
                _cleanup_stage_runtime(
                    cleanup_runtime,
                    remaining_stages=CLEANUP_DROP_RETRIES + 4,
                ),
            )
        except BaseException:
            target_created = None

    if target_created is True and not target_claimed and target_oid is not None:
        try:
            _verify_target_claim(
                config.target,
                _cleanup_stage_runtime(
                    cleanup_runtime,
                    remaining_stages=CLEANUP_DROP_RETRIES + 3,
                ),
                expected_oid=target_oid,
                ownership_token=ownership_token,
            )
        except Exception:
            pass
        else:
            target_claimed = True

    try:
        cleanup_status, cleanup_error = _cleanup_target(
            config.target,
            cleanup_runtime,
            target_created=target_created,
            target_claimed=target_claimed,
            expected_oid=target_oid,
            ownership_token=ownership_token,
        )
    except Exception:
        cleanup_status = (
            CLEANUP_NOT_CREATED
            if target_created is False
            else CLEANUP_RETAINED_AMBIGUOUS
        )
        cleanup_error = DrillError("target cleanup failed unexpectedly")

    if operation_error is not None:
        if isinstance(operation_error, DrillError):
            message = str(operation_error)
            if cleanup_error is not None:
                message = f"{message}; additionally, {cleanup_error}"
            raise DrillError(
                message,
                cleanup_status=cleanup_status,
                target_database=config.target.database,
            ) from operation_error
        if cleanup_error is not None:
            operation_error.add_note(
                f"cleanup_status={cleanup_status}: {cleanup_error}"
            )
        if isinstance(operation_error, Exception):
            message = "backup/restore drill failed unexpectedly"
            if cleanup_error is not None:
                message = f"{message}; additionally, {cleanup_error}"
            raise DrillError(
                message,
                cleanup_status=cleanup_status,
                target_database=config.target.database,
            ) from operation_error
        raise operation_error
    if cleanup_error is not None:
        raise DrillError(
            str(cleanup_error),
            cleanup_status=cleanup_status,
            target_database=config.target.database,
        ) from cleanup_error
    assert result is not None
    result["cleanup_status"] = cleanup_status
    return result


def main() -> int:
    config = None
    try:
        config = _parse_arguments()
        result = run_drill(config)
    except DrillError as error:
        failure: dict[str, object] = {
            "status": "failed",
            "backup_kind": BACKUP_KIND,
            "retained_artifact_verified": False,
            "ownership_and_acl_verified": False,
            "cleanup_status": error.cleanup_status or CLEANUP_NOT_CREATED,
            "error": str(error),
        }
        target_database = error.target_database
        if target_database is None and config is not None:
            target_database = config.target.database
        if target_database is not None:
            failure["target_database"] = target_database
        print(json.dumps(failure, sort_keys=True), file=os.sys.stderr)
        return 1
    except Exception:
        failure = {
            "status": "failed",
            "backup_kind": BACKUP_KIND,
            "retained_artifact_verified": False,
            "ownership_and_acl_verified": False,
            "cleanup_status": (
                CLEANUP_RETAINED_AMBIGUOUS
                if config is not None
                else CLEANUP_NOT_CREATED
            ),
            "error": "backup/restore drill failed unexpectedly",
        }
        if config is not None:
            failure["target_database"] = config.target.database
        print(json.dumps(failure, sort_keys=True), file=os.sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
