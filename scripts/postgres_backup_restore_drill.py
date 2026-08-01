#!/usr/bin/env python3
"""Prove that an isolated PostgreSQL backup can be restored safely."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import secrets
import shutil
import subprocess
import threading
from dataclasses import dataclass

SOURCE_PASSWORD_ENV = "BACKUP_DRILL_SOURCE_PASSWORD"
TARGET_PASSWORD_ENV = "BACKUP_DRILL_TARGET_PASSWORD"
SOURCE_SSLROOTCERT_ENV = "BACKUP_DRILL_SOURCE_SSLROOTCERT"
TARGET_SSLROOTCERT_ENV = "BACKUP_DRILL_TARGET_SSLROOTCERT"
COMMAND_TIMEOUT_ENV = "BACKUP_DRILL_COMMAND_TIMEOUT_SECONDS"
SENTINEL_SCHEMA = "backup_restore_drill"
SENTINEL_MARKER = "changepreneurship-backup-restore-drill-v1"
OWNERSHIP_SCHEMA = "backup_restore_drill_owner"
TARGET_PREFIX = "changepreneurship_restore_drill_"
SAFE_DATABASE_NAME = re.compile(r"^[a-z][a-z0-9_]{2,62}$")
SYSTEM_DATABASES = {"postgres", "template0", "template1"}
LOOPBACK_HOSTS = {"127.0.0.1", "::1"}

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
    """A safe-to-display drill failure."""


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


def _parse_arguments() -> DrillConfig:
    parser = argparse.ArgumentParser(
        description=(
            "Dump an explicit PostgreSQL source, restore it to a newly created "
            "isolated target, verify it, and remove the target."
        )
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
    arguments = parser.parse_args()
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
    if config.confirmed_target_database != config.target.database:
        raise DrillError("target database confirmation does not match")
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
    ]


def _command_environment(endpoint: Endpoint) -> dict[str, str]:
    environment = os.environ.copy()
    for name in list(environment):
        if name.upper().startswith("PG"):
            environment.pop(name)
    environment["PGPASSWORD"] = environment[endpoint.password_environment]
    environment["PGSSLMODE"] = endpoint.sslmode
    environment["PGCONNECT_TIMEOUT"] = str(min(_command_timeout_seconds(), 30))
    environment["PGAPPNAME"] = "changepreneurship-backup-restore-drill"
    if endpoint.sslmode == "verify-full":
        environment["PGSSLROOTCERT"] = environment[endpoint.sslrootcert_environment]
    else:
        environment.pop("PGSSLROOTCERT", None)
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


def _run_server_tool(
    tool: str,
    endpoint: Endpoint,
    arguments: list[str],
) -> str:
    try:
        result = subprocess.run(
            [
                tool,
                "--host",
                endpoint.host,
                "--port",
                str(endpoint.port),
                "--username",
                endpoint.user,
                *arguments,
            ],
            env=_command_environment(endpoint),
            check=False,
            capture_output=True,
            text=True,
            timeout=_command_timeout_seconds(),
        )
    except subprocess.TimeoutExpired:
        raise DrillError(f"{tool} timed out") from None
    if result.returncode:
        raise DrillError(f"{tool} failed with exit code {result.returncode}")
    return result.stdout.strip()


def _query(endpoint: Endpoint, sql: str, database: str | None = None) -> list[str]:
    try:
        result = subprocess.run(
            [
                "psql",
                *_connection_arguments(endpoint, database),
                "--no-psqlrc",
                "--tuples-only",
                "--no-align",
                "--set",
                "ON_ERROR_STOP=1",
                "--command",
                sql,
            ],
            env=_command_environment(endpoint),
            check=False,
            capture_output=True,
            text=True,
            timeout=_command_timeout_seconds(),
        )
    except subprocess.TimeoutExpired:
        raise DrillError("psql query timed out") from None
    if result.returncode:
        raise DrillError(f"psql failed with exit code {result.returncode}")
    return [line.strip() for line in result.stdout.splitlines() if line.strip()]


def _database_identity(endpoint: Endpoint) -> str:
    rows = _query(endpoint, "SELECT current_database();")
    if len(rows) != 1:
        raise DrillError("database identity query returned an unexpected result")
    return rows[0]


def _database_oid(endpoint: Endpoint) -> str:
    rows = _query(
        endpoint,
        (
            "SELECT oid::text FROM pg_catalog.pg_database "
            f"WHERE datname = '{endpoint.database}';"
        ),
        database="postgres",
    )
    if len(rows) != 1:
        raise DrillError("target database OID query returned an unexpected result")
    return rows[0]


def _create_ownership_marker(endpoint: Endpoint, token: str) -> None:
    _query(
        endpoint,
        f"""
        CREATE SCHEMA {OWNERSHIP_SCHEMA};
        CREATE TABLE {OWNERSHIP_SCHEMA}.ownership (
            id integer PRIMARY KEY,
            marker text NOT NULL
        );
        INSERT INTO {OWNERSHIP_SCHEMA}.ownership (id, marker)
        VALUES (1, '{token}');
        """,
    )


def _ownership_marker(endpoint: Endpoint) -> str:
    rows = _query(
        endpoint,
        (
            f"SELECT marker FROM {OWNERSHIP_SCHEMA}.ownership "
            "WHERE id = 1;"
        ),
    )
    if len(rows) != 1:
        raise DrillError("target ownership marker is missing")
    return rows[0]


def _alembic_revision(endpoint: Endpoint) -> tuple[str, ...]:
    rows = _query(
        endpoint,
        "SELECT version_num FROM public.alembic_version ORDER BY version_num;",
    )
    if not rows:
        raise DrillError("alembic_version has no recorded revision")
    return tuple(rows)


def _quote_identifier(identifier: str) -> str:
    return '"' + identifier.replace('"', '""') + '"'


def _row_count_fingerprint(endpoint: Endpoint) -> dict[str, object]:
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
    )
    counts: dict[str, int] = {}
    for row in table_rows:
        schema, table = json.loads(row)
        qualified_table = (
            f"{_quote_identifier(schema)}.{_quote_identifier(table)}"
        )
        result = _query(endpoint, f"SELECT count(*) FROM {qualified_table};")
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


def _stream_dump_to_target(source: Endpoint, target: Endpoint) -> str:
    dump = None
    restore = None
    timed_out = threading.Event()
    timer = None
    try:
        dump = subprocess.Popen(
            [
                "pg_dump",
                *_connection_arguments(source),
                "--format=plain",
                "--encoding=UTF8",
                "--no-owner",
                "--no-privileges",
            ],
            env=_command_environment(source),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
        restore = subprocess.Popen(
            [
                "psql",
                *_connection_arguments(target),
                "--no-psqlrc",
                "--set",
                "ON_ERROR_STOP=1",
                "--single-transaction",
            ],
            env=_command_environment(target),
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

        timer = threading.Timer(_command_timeout_seconds(), stop_on_timeout)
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
        dump_returncode = dump.wait()

        if dump_returncode == 0 and not restore_input_failed:
            checksum.update(SENTINEL_SQL)
            try:
                restore.stdin.write(SENTINEL_SQL)
            except BrokenPipeError:
                restore_input_failed = True
        try:
            restore.stdin.close()
        except BrokenPipeError:
            restore_input_failed = True
        restore_returncode = restore.wait()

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
        for process in (dump, restore):
            if process is not None and process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()


def _create_target(endpoint: Endpoint) -> None:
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
    )


def _drop_target(
    endpoint: Endpoint,
    *,
    expected_oid: str,
    ownership_token: str,
) -> None:
    if _database_identity(endpoint) != endpoint.database:
        raise DrillError("target identity changed before cleanup; refusing to drop")
    if _database_oid(endpoint) != expected_oid:
        raise DrillError("target database OID changed before cleanup; refusing to drop")
    if not secrets.compare_digest(_ownership_marker(endpoint), ownership_token):
        raise DrillError("target ownership marker changed before cleanup; refusing to drop")
    _run_server_tool(
        "dropdb",
        endpoint,
        ["--maintenance-db", "postgres", "--if-exists", endpoint.database],
    )


def run_drill(config: DrillConfig) -> dict[str, object]:
    validate_config(config)
    for tool in ("pg_dump", "psql", "createdb", "dropdb"):
        if shutil.which(tool) is None:
            raise DrillError(f"required PostgreSQL client tool {tool} is unavailable")

    if _database_identity(config.source) != config.source.database:
        raise DrillError("source database identity does not match the explicit source")
    reserved_schemas = (SENTINEL_SCHEMA, OWNERSHIP_SCHEMA)
    for schema in reserved_schemas:
        if _query(
            config.source,
            (
                "SELECT count(*) FROM pg_catalog.pg_namespace "
                f"WHERE nspname = '{schema}';"
            ),
        ) != ["0"]:
            raise DrillError(f"source already contains reserved schema {schema}")
    if _query(
        config.target,
        (
            "SELECT count(*) FROM pg_catalog.pg_database "
            f"WHERE datname = '{config.target.database}';"
        ),
        database="postgres",
    ) != ["0"]:
        raise DrillError("target database already exists; refusing to overwrite it")

    source_revision_before = _alembic_revision(config.source)
    source_fingerprint_before = _row_count_fingerprint(config.source)
    target_created = False
    target_identity_verified = False
    target_oid: str | None = None
    ownership_token = secrets.token_hex(32)
    result: dict[str, object] | None = None
    operation_error: BaseException | None = None

    try:
        _create_target(config.target)
        target_created = True
        if _database_identity(config.target) != config.target.database:
            raise DrillError("target database identity does not match the explicit target")
        target_oid = _database_oid(config.target)
        _create_ownership_marker(config.target, ownership_token)
        target_identity_verified = True

        dump_checksum = _stream_dump_to_target(config.source, config.target)

        source_revision_after = _alembic_revision(config.source)
        source_fingerprint_after = _row_count_fingerprint(config.source)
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
        )
        if sentinel_rows != [SENTINEL_MARKER]:
            raise DrillError("restored sentinel verification failed")

        target_revision = _alembic_revision(config.target)
        target_fingerprint = _row_count_fingerprint(config.target)
        if target_revision != source_revision_before:
            raise DrillError("restored Alembic revision differs from the source")
        if target_fingerprint != source_fingerprint_before:
            raise DrillError(
                "restored row-count or sequence checksum differs from the source"
            )

        result = {
            "status": "passed",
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

    cleanup_error = None
    if target_created and target_identity_verified:
        try:
            assert target_oid is not None
            _drop_target(
                config.target,
                expected_oid=target_oid,
                ownership_token=ownership_token,
            )
        except DrillError as error:
            cleanup_error = error

    if operation_error is not None:
        if cleanup_error is not None:
            if isinstance(operation_error, DrillError):
                raise DrillError(
                    f"{operation_error}; additionally, {cleanup_error}"
                ) from operation_error
            operation_error.add_note(str(cleanup_error))
        raise operation_error
    if cleanup_error is not None:
        raise cleanup_error
    assert result is not None
    return result


def main() -> int:
    try:
        result = run_drill(_parse_arguments())
    except DrillError as error:
        print(f"backup/restore drill failed: {error}", file=os.sys.stderr)
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
