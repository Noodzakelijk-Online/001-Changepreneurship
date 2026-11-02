# PostgreSQL 16 to 18.6 migration

The canonical Compose and CI runtime now target the current stable PostgreSQL
18.6 image. PostgreSQL 19 is still a release candidate and is not the stable
runtime target. The PostgreSQL 18 Docker image also moved `PGDATA` to
`/var/lib/postgresql/18/docker` and its volume root to `/var/lib/postgresql`.
See the [PostgreSQL 18.6 release notes](https://www.postgresql.org/docs/release/18.6/)
and the [official Postgres image documentation](https://hub.docker.com/_/postgres).

## Data safety boundary

PostgreSQL 18 must not start against the PostgreSQL 16 data directory. Compose
keeps the existing `postgres_data` volume mounted only by the opt-in
`postgres16-source` service and creates a separate `postgres18_data` target.
The application waits for the target health check, which remains unhealthy
until `.changepreneurship-postgres18-ready` is created inside the target data
directory. Do not remove the PostgreSQL 16 volume during this migration.

Do not run `docker compose down --volumes`, `docker volume prune`, or a cleanup
command that removes `postgres_data`. The profile source must never run while
the former PostgreSQL 16 container is still using that volume.

## Migration procedure

1. Schedule downtime and take a fresh encrypted backup outside the application
   host. Verify the backup with the existing isolated PostgreSQL restore drill.
   Keep any dump file owner-only and outside the checkout; it can contain
   founder records.
2. Stop the old stack without deleting named volumes:

   ```powershell
   docker compose down
   ```

3. Start the preserved PostgreSQL 16 data volume in the explicit source
   profile, then start the PostgreSQL 18.6 target. Keep application services
   stopped while copying data:

   ```powershell
   docker compose --profile postgres16-migration up -d postgres16-source
   docker compose up -d postgres
   docker compose ps postgres16-source postgres
   ```

4. Confirm both database identities and inspect the source roles and installed
   extensions. The command below uses the PostgreSQL 18.6 client to dump the
   configured application database from the 16 source and restore it into the
   separately initialized 18 target. It deliberately omits source ownership
   and ACL statements so restored objects belong to the configured application
   owner. If the application relies on additional database roles or custom
   extensions, stop and adapt the restore plan before running it.

   ```powershell
   docker compose exec -T postgres sh -ec 'export PGPASSWORD="$POSTGRES_PASSWORD"; pg_dump --host postgres16-source --username "$POSTGRES_USER" --format=custom --no-owner --no-acl --dbname "$POSTGRES_DB" --file=/tmp/changepreneurship.pg16.dump'
   docker compose exec -T postgres sh -ec 'pg_restore --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --clean --if-exists --no-owner --no-acl --exit-on-error --single-transaction /tmp/changepreneurship.pg16.dump'
   ```

5. Before allowing the application to start, compare source and target table
   counts and sequence state, confirm the Alembic revision, confirm expected
   extensions, and run the application's read-only database readiness checks.
   Record the result with the change ticket. An empty target is not proof of a
   successful migration.
6. Only after the restore checks pass, mark the target ready and start the
   application stack:

   ```powershell
   docker compose exec -T -u postgres postgres sh -ec 'touch "$PGDATA/.changepreneurship-postgres18-ready"'
   docker compose up -d
   docker compose ps
   ```

7. Remove the temporary dump from the target container after the external
   verified backup and restore evidence are retained:

   ```powershell
   docker compose exec -T postgres rm -f /tmp/changepreneurship.pg16.dump
   ```

8. Keep the PostgreSQL 16 volume and verified backup until post-cutover
   application checks and the agreed retention period are complete. Rollback
   after new writes requires reconciling those writes; do not simply switch the
   application back to the old cluster.

## Fresh local installation

For a deliberately empty local development stack, start PostgreSQL 18.6 and
confirm that no existing `postgres_data` volume contains data that needs to be
preserved. Then create the readiness marker as shown in step 6 so the backend
can apply its schema migrations. Existing installs must follow the migration
procedure above.

## Verification boundary

Changing the Compose and CI pins does not migrate a remote PostgreSQL service
or prove that Hetzner has accepted a cutover. The deployment operator must
rehearse the restore against an isolated target, preserve the old source, and
record production cutover and rollback evidence separately.
