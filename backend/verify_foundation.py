"""Verify foundation, native schema and the running loopback API; write aggregate evidence."""
import json
import os
from pathlib import Path
import unittest

import httpx
import psycopg

from backend.migrate import migration_files, fingerprint

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "analysis/results/v2/api-foundation/verification.json"


def main():
    owner = os.environ.get("STP_MIGRATION_DATABASE_URL")
    runtime = os.environ.get("STP_DATABASE_URL")
    if not owner or not runtime:
        raise RuntimeError("Both native database DSNs are required")
    suite = unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    if not result.wasSuccessful() or result.skipped:
        raise RuntimeError("Full integration verification did not pass")
    with psycopg.connect(owner) as conn:
        version = conn.execute("SHOW server_version").fetchone()[0]
        tables, rls = conn.execute("""SELECT count(*), count(*) FILTER (WHERE c.relrowsecurity)
            FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
            WHERE n.nspname='stp' AND c.relkind='r'""").fetchone()
        policies = conn.execute("SELECT count(*) FROM pg_policies WHERE schemaname='stp'").fetchone()[0]
        counts = {name: conn.execute(f"SELECT count(*) FROM stp.{name}").fetchone()[0]
                  for name in ("source_catalog", "source_files", "feature_contracts", "organizations", "accounts")}
    endpoints = {}
    base = "http://127.0.0.1:8000"
    with httpx.Client(base_url=base, timeout=8) as client:
        for route in ["/health/live", "/health/ready", "/api/v2/research/sources",
                      "/api/v2/contracts/schema", "/docs", "/openapi.json"]:
            response = client.get(route)
            response.raise_for_status()
            endpoints[route] = response.status_code
        ready = client.get("/health/ready").json()
        catalog_rows = len(client.get("/api/v2/research/sources").json())
        assert ready["migration_count"] == len(migration_files()) and catalog_rows == counts["source_catalog"]
    report = {"database": {"engine": "PostgreSQL", "version": version, "tables": tables,
                           "rls_tables": rls, "policies": policies, "row_counts": counts},
              "migrations": [{"version": p.name, "sha256": fingerprint(p)} for p in migration_files()],
              "tests": {"passed": result.testsRun, "failures": len(result.failures),
                        "errors": len(result.errors), "skipped": len(result.skipped)},
              "http_smoke": endpoints, "ready": ready, "catalog_rows": catalog_rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Verified native database, test suite and live API; aggregate evidence written.")


if __name__ == "__main__":
    main()
