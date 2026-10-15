#!/bin/sh
set -eu

legacy_cluster=/var/lib/postgresql/pgdata/PG_VERSION
target_cluster="${PGDATA:-/var/lib/postgresql/18/docker}/PG_VERSION"

# PostgreSQL 18 uses a versioned data directory. The old nested cluster stays
# inside the same named volume after its root is mounted at /var/lib/postgresql.
# Never silently initialize an empty PG18 cluster beside it without an explicit
# operator decision after a verified backup.
if [ ! -f "$target_cluster" ] && [ -f "$legacy_cluster" ] \
  && [ "${POSTGRES_ALLOW_NEW_CLUSTER_WITH_LEGACY_DATA:-false}" != "true" ]; then
  echo "PostgreSQL 16 data remains at $legacy_cluster; refusing to initialize a separate PostgreSQL 18 cluster." >&2
  echo "Verify a backup and migration plan, then explicitly set POSTGRES_ALLOW_NEW_CLUSTER_WITH_LEGACY_DATA=true for initialization." >&2
  exit 1
fi

exec /usr/local/bin/docker-entrypoint.sh postgres
