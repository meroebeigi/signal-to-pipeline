"""Apply the reviewed SQL migrations atomically under a database advisory lock."""
import argparse
import hashlib
import os
from pathlib import Path
import re

import psycopg
from psycopg import sql

ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "database/v2"
LOCK = 739104822


def migration_files():
    return sorted(MIGRATIONS.glob("[0-9][0-9][0-9]_*.sql"))


def script_body(path):
    text = path.read_text(encoding="utf-8-sig")
    # The reviewed standalone migrations include explicit outer transaction markers.
    starts = list(re.finditer(r"(?m)^BEGIN;[ \t]*$", text))
    ends = list(re.finditer(r"(?m)^COMMIT;[ \t]*$", text))
    if len(starts) != 1 or len(ends) != 1 or text[ends[0].end():].strip():
        raise ValueError(f"Unexpected transaction wrapper in {path.name}")
    return text[:starts[0].start()] + text[starts[0].end():ends[0].start()]


def fingerprint(path):
    # Normalize line endings for identical Git checkout hashes on Windows and Linux.
    return hashlib.sha256(path.read_text(encoding="utf-8-sig").encode("utf-8")).hexdigest()


def migrate(dsn):
    with psycopg.connect(dsn, connect_timeout=5) as conn:
        with conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
            version = int(conn.execute("SHOW server_version_num").fetchone()[0])
            if version < 160000:
                raise RuntimeError("PostgreSQL 16 or newer is required")
            conn.execute("CREATE SCHEMA IF NOT EXISTS stp_meta")
            conn.execute("REVOKE ALL ON SCHEMA stp_meta FROM PUBLIC")
            conn.execute("""CREATE TABLE IF NOT EXISTS stp_meta.schema_migrations (
                version text PRIMARY KEY, sha256 text NOT NULL,
                applied_at timestamptz NOT NULL DEFAULT now())""")
            ledger = dict(conn.execute("SELECT version,sha256 FROM stp_meta.schema_migrations").fetchall())
            files = migration_files()
            names = {path.name for path in files}
            if set(ledger) - names:
                raise RuntimeError("Database contains unexpected migration versions")
            applied, unchanged = [], []
            missing_seen = False
            for path in files:
                digest = fingerprint(path)
                if path.name in ledger:
                    if missing_seen or ledger[path.name] != digest:
                        raise RuntimeError(f"Migration history mismatch: {path.name}")
                    unchanged.append(path.name)
                    continue
                missing_seen = True
                conn.execute(script_body(path), prepare=False)
                conn.execute("INSERT INTO stp_meta.schema_migrations(version,sha256) VALUES (%s,%s)",
                             (path.name, digest))
                applied.append(path.name)
            conn.execute("GRANT USAGE ON SCHEMA stp_meta TO stp_runtime")
            conn.execute("GRANT SELECT ON stp_meta.schema_migrations TO stp_runtime")
    return {"applied": applied, "unchanged": unchanged}


def provision_runtime(dsn, password):
    if not password or len(password) < 16:
        raise ValueError("Provide a runtime password of at least 16 characters")
    with psycopg.connect(dsn, connect_timeout=5) as conn:
        with conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (LOCK,))
            role = conn.execute("""SELECT rolcanlogin, rolsuper, rolcreatedb, rolcreaterole,
                rolreplication, rolbypassrls, rolinherit FROM pg_roles WHERE rolname='stp_api'""").fetchone()
            if role is None:
                conn.execute(sql.SQL("CREATE ROLE stp_api LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE "
                                     "NOREPLICATION NOBYPASSRLS NOINHERIT PASSWORD {}").format(sql.Literal(password)))
            elif role != (True, False, False, False, False, False, False):
                raise RuntimeError("Existing stp_api role has unsafe privileges")
            roles = conn.execute("""SELECT r.rolname FROM pg_auth_members m
                JOIN pg_roles r ON r.oid=m.roleid JOIN pg_roles u ON u.oid=m.member
                WHERE u.rolname='stp_api'""").fetchall()
            if any(name != "stp_runtime" for (name,) in roles):
                raise RuntimeError("Existing stp_api role has unexpected memberships")
            conn.execute("GRANT stp_runtime TO stp_api WITH INHERIT FALSE, SET TRUE")
            # Explicit runtime provisioning supports controlled password rotation.
            conn.execute(sql.SQL("ALTER ROLE stp_api PASSWORD {}").format(sql.Literal(password)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provision-runtime", action="store_true")
    args = parser.parse_args()
    dsn = os.environ.get("STP_MIGRATION_DATABASE_URL")
    if not dsn:
        parser.error("Set STP_MIGRATION_DATABASE_URL")
    result = migrate(dsn)
    if args.provision_runtime:
        provision_runtime(dsn, os.environ.get("STP_RUNTIME_PASSWORD", ""))
    print(f"Applied: {len(result['applied'])}; already current: {len(result['unchanged'])}")


if __name__ == "__main__":
    main()
