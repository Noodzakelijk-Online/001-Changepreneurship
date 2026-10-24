"""Pool options compatible with Flask-SQLAlchemy's plain SQLite defaults."""

from sqlalchemy.engine import URL, make_url


def database_engine_options(database_uri: str | URL) -> dict:
    """Keep queue-pool tuning off process-local SQLite memory databases.

    Flask-SQLAlchemy 3.1 chooses StaticPool for these exact URL forms. Named
    SQLite URI databases are deliberately not classified as plain memory:
    their URI flags and shared-cache transaction semantics are different.
    """
    url = make_url(database_uri)
    if url.drivername in {"sqlite", "sqlite+pysqlite"} and url.database in {
        None, "", ":memory:"
    }:
        # Recycling the sole connection would erase the in-memory database.
        return {"pool_recycle": -1, "pool_pre_ping": True}
    return {
        "pool_size": 10,
        "pool_recycle": 300,
        "pool_pre_ping": True,
        "max_overflow": 5,
    }
