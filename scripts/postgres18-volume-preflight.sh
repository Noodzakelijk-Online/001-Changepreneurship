#!/bin/sh
set -eu

# PostgreSQL 18 uses a new data directory. Keep PostgreSQL 16 files untouched
# under the existing volume and fail closed until the PostgreSQL 18 target has
# been restored, verified, and marked complete.
legacy_pgdata=/var/lib/postgresql/data/pgdata
target_pgdata=${PGDATA:-/var/lib/postgresql/18/docker}
marker="$target_pgdata/.changepreneurship-postgres18-migration-complete"

if [ -f "$legacy_pgdata/PG_VERSION" ]; then
  legacy_version=$(cat "$legacy_pgdata/PG_VERSION")
  if [ "$legacy_version" != 18 ]; then
    target_version=''
    if [ -f "$target_pgdata/PG_VERSION" ]; then
      target_version=$(cat "$target_pgdata/PG_VERSION")
    fi

    if [ "$target_version" = 18 ] && [ -f "$marker" ]; then
      :
    elif [ -z "$target_version" ] && [ "${ALLOW_EMPTY_POSTGRES18_TARGET:-0}" = 1 ]; then
      :
    else
      echo "Legacy PostgreSQL $legacy_version data remains at $legacy_pgdata. Initialize an empty PostgreSQL 18 target only for the documented restore, then verify the restore and create $marker before starting applications." >&2
      exit 78
    fi
  fi
fi

exec /usr/local/bin/docker-entrypoint.sh "$@"
