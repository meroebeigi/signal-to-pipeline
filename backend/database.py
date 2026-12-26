"""Restricted PostgreSQL connection boundary for API requests."""
from contextlib import contextmanager
import os

import psycopg
from psycopg.rows import dict_row
from backend.migrate import migration_files, fingerprint


class DatabaseUnavailable(RuntimeError):
    pass


@contextmanager
def runtime_connection(dsn):
    if not dsn:
        raise DatabaseUnavailable("Database configuration missing")
    try:
        with psycopg.connect(dsn, connect_timeout=4, row_factory=dict_row) as conn:
            with conn.transaction():
                role = conn.execute("""SELECT session_user AS username, rolsuper, rolbypassrls,
                    rolcreatedb, rolcreaterole, rolreplication, rolinherit
                    FROM pg_roles WHERE rolname=session_user""").fetchone()
                if not role or role["username"] != "stp_api" or any(
                    role[key] for key in ["rolsuper", "rolbypassrls", "rolcreatedb",
                                          "rolcreaterole", "rolreplication", "rolinherit"]):
                    raise DatabaseUnavailable("Unsafe runtime database role")
                conn.execute("SET LOCAL ROLE stp_runtime")
                conn.execute("SET LOCAL statement_timeout = '4s'")
                # No authenticated tenant context in Step 1; requests remain limited to catalog metadata.
                yield conn
    except psycopg.Error as error:
        raise DatabaseUnavailable("Database request unavailable") from error


def readiness(dsn):
    with runtime_connection(dsn) as conn:
        expected = {p.name: fingerprint(p) for p in migration_files()}
        rows = conn.execute("SELECT version, sha256 FROM stp_meta.schema_migrations").fetchall()
        found = {row["version"]: row["sha256"] for row in rows}
        if found != expected:
            raise DatabaseUnavailable("Database migration history is outdated")
        server_version = int(conn.execute("SHOW server_version_num").fetchone()["server_version_num"])
        if server_version < 160000:
            raise DatabaseUnavailable("Unsupported database version")
        conn.execute("SELECT source_id FROM stp.source_catalog LIMIT 1").fetchall()
        return {"status": "ready", "database": "postgresql", "server_version": server_version,
                "migration_count": len(expected)}


def read_sources(dsn):
    with runtime_connection(dsn) as conn:
        return conn.execute("""SELECT source_id, mode, context_key, eligibility, publisher, source_uri,
            license_terms FROM stp.source_catalog WHERE mode='benchmark' ORDER BY source_id""").fetchall()


def configured_dsn():
    return os.environ.get("STP_DATABASE_URL")
