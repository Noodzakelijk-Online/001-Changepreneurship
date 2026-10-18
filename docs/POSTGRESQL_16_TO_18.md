# PostgreSQL 16 to 18 migration

The current Compose stack uses PostgreSQL 18.6. PostgreSQL 16 data is not compatible with PostgreSQL 18 in place. The Compose change preserves the existing `postgres_data` volume and mounts it at `/var/lib/postgresql`: legacy files remain under `/var/lib/postgresql/data/pgdata`, while PostgreSQL 18 initializes under `/var/lib/postgresql/18/docker`.

The startup preflight refuses normal startup while legacy data exists without a verified PostgreSQL 18 restore marker. Application services depend on the database health check, so they remain blocked until the operator finishes the migration. The E2E profile uses a new disposable volume.

## Before updating the checkout

1. Stop application writes and take a custom-format dump while the PostgreSQL 16 container is still running:

   ```sh
   docker compose exec -T postgres sh -ec 'pg_dump -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > changepreneurship.pg16.dump
   ```

2. Confirm the dump is non-empty and copy it outside the repository and host volume. Store it as sensitive data. Keep the existing PostgreSQL 16 volume intact.
3. Checkpoint the current deployment so the previous PostgreSQL 16 Compose file and application image can be restored.

## Initialize and restore PostgreSQL 18

1. Update to the reviewed Compose configuration. Start only PostgreSQL 18 with the one-time allowance to initialize its new data directory beside the untouched PostgreSQL 16 data:

   ```powershell
   $env:ALLOW_EMPTY_POSTGRES18_TARGET = '1'
   docker compose up -d postgres
   Remove-Item Env:ALLOW_EMPTY_POSTGRES18_TARGET
   ```

   Do not start application services yet. The PostgreSQL service can accept operator commands while its health check remains unhealthy and dependent services stay blocked.

2. Recreate the database in the new cluster, then restore the dump:

   ```sh
   docker compose exec -T postgres sh -ec 'dropdb --if-exists -U "$POSTGRES_USER" "$POSTGRES_DB"; createdb -U "$POSTGRES_USER" -T template0 "$POSTGRES_DB"'
   docker compose exec -T postgres sh -ec 'pg_restore --exit-on-error --no-owner -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < changepreneurship.pg16.dump
   ```

3. Recreate any separate application roles and grants from the approved deployment configuration. Verify expected row counts, representative records, roles, grants, sequences, and application reads/writes. Preserve redacted verification evidence.
4. Only after verification, create the marker as root in the PostgreSQL container:

   ```sh
   docker compose exec -T -u 0 postgres sh -ec 'touch "$PGDATA/.changepreneurship-postgres18-migration-complete"'
   ```

5. Confirm PostgreSQL becomes healthy, then start the application services and verify authentication and core workflows.

## Rollback and retention

If initialization, restore, or verification fails, stop the updated stack and remove no volumes. The PostgreSQL 16 files remain in the legacy directory. Revert to the prior application image and PostgreSQL 16 Compose configuration, mounting the same named volume at its original path and using `PGDATA=/var/lib/postgresql/data/pgdata`. Do not point PostgreSQL 16 at the PostgreSQL 18 data directory.

Keep the dump and original PostgreSQL 16 files until the PostgreSQL 18 application has been accepted and a fresh recovery backup has been restore-tested. Never run `docker compose down --volumes` during this migration.
