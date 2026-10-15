# PostgreSQL 16 to 18 migration

The production Compose database keeps the existing `postgres_data` named volume
and mounts its root at `/var/lib/postgresql`, the PostgreSQL 18 image's volume
root. PostgreSQL 18 stores its cluster under `/var/lib/postgresql/18/docker`.
The old Compose cluster, stored at the volume-relative path `pgdata`, appears
at `/var/lib/postgresql/pgdata` after the mount point changes. It remains in
that volume and is never removed by this change.

The production service runs `scripts/postgres18-volume-preflight.sh` before the
official image entrypoint. If it finds the old PostgreSQL 16 cluster and no
PostgreSQL 18 cluster, it stops before initialization unless the operator
explicitly opts in. This prevents an empty PG18 cluster from appearing beside
the still-unmigrated PG16 data and being mistaken for a completed migration.

## Operator procedure

1. Schedule a maintenance window and confirm the Hetzner host, Compose project,
   named volume, database name, and rollback owner. Do not run this procedure
   against a live or unidentified host.
2. Stop application writers and take a PostgreSQL 16 logical backup using the
   existing recovery procedure. Record the backup path and SHA-256, and verify
   it by listing and restoring it into a separate disposable PostgreSQL 18
   database. Keep the original `postgres_data` volume untouched.
3. Set `POSTGRES_ALLOW_NEW_CLUSTER_WITH_LEGACY_DATA=true` only for the first
   PostgreSQL 18 initialization. Start the database service, confirm its
   reported major version is 18, and restore the verified backup. Restore
   roles and database ownership as documented by the recovery procedure.
4. Run the documented database and application acceptance gates against the
   restored cluster. Confirm row counts and required application invariants
   before directing any production writer to PostgreSQL 18.
5. Once the target cluster exists at `/var/lib/postgresql/18/docker`, remove
   the temporary override and restart the service. The preflight permits the
   existing target cluster while preserving the original PG16 directory for
   rollback. Do not delete the old directory or volume until a separately
   approved retention period has elapsed and backups are verified.
6. If any validation fails, stop PostgreSQL 18 and restore service using the
   preserved PostgreSQL 16 cluster and the recorded rollback steps. Do not
   point PostgreSQL 16 at the PostgreSQL 18 data directory.

This repository change only prepares a guarded migration path. It does not
perform the backup, restore, production cutover, or Hetzner acceptance.
