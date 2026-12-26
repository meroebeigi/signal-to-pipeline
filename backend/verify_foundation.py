"""Verify foundation, native schema and the running loopback API; write aggregate evidence."""
import argparse
import json
import os
from pathlib import Path
import unittest

import httpx
import psycopg

from backend.migrate import migration_files, fingerprint

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "analysis/results/v2/api-foundation/verification.json"


def main(include_auth=False,include_crm=False,include_models=False):
    include_crm=include_crm or include_models
    include_auth=include_auth or include_crm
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
        if include_auth:
            for name in ("auth_credentials","auth_sessions","workspaces","brands"):
                counts[name]=conn.execute(f"SELECT count(*) FROM stp.{name}").fetchone()[0]
        if include_crm:
            for name in ("contacts","opportunities","pipeline_stages","handoffs","import_jobs","audit_events"):
                counts[name]=conn.execute(f"SELECT count(*) FROM stp.{name}").fetchone()[0]
        if include_models:
            for name in ("research_prediction_runs","model_versions","predictions","feature_snapshots"):
                counts[name]=conn.execute(f"SELECT count(*) FROM stp.{name}").fetchone()[0]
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
        if include_auth:
            for route in ["/api/v2/auth/me","/api/v2/workspaces"]:
                response=client.get(route)
                assert response.status_code==401
                endpoints[route]=response.status_code
            response=client.post("/api/v2/auth/login",json={"email":"verification-probe@example.test","password":"invalid-probe-password"})
            assert response.status_code==401
            endpoints["POST /api/v2/auth/login (unknown user)"]=response.status_code
        if include_crm:
            from uuid import uuid4
            route=f"/api/v2/workspaces/{uuid4()}/brands/{uuid4()}/crm/accounts"
            response=client.get(route)
            assert response.status_code==401
            endpoints["GET CRM accounts (unauthenticated)"]=response.status_code
            for route in ["/crm/","/crm/app.js","/crm/style.css"]:
                response=client.get(route); response.raise_for_status(); endpoints[route]=response.status_code
        if include_models:
            route=f"/api/v2/workspaces/{uuid4()}/model-lab/experiments"
            response=client.get(route); assert response.status_code==401
            endpoints["GET Model Lab catalog (unauthenticated)"]=response.status_code
            for route in ["/model-lab/","/model-lab/app.js","/model-lab/style.css"]:
                response=client.get(route); response.raise_for_status(); endpoints[route]=response.status_code
    report = {"database": {"engine": "PostgreSQL", "version": version, "tables": tables,
                           "rls_tables": rls, "policies": policies, "row_counts": counts},
              "migrations": [{"version": p.name, "sha256": fingerprint(p)} for p in migration_files()],
              "tests": {"passed": result.testsRun, "failures": len(result.failures),
                        "errors": len(result.errors), "skipped": len(result.skipped)},
              "http_smoke": endpoints, "ready": ready, "catalog_rows": catalog_rows}
    output=ROOT/"analysis/results/v2/model-serving/verification.json" if include_models else (ROOT/"analysis/results/v2/crm-pipeline/verification.json" if include_crm else (ROOT/"analysis/results/v2/auth-workspaces/verification.json" if include_auth else OUT))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Verified native database, test suite and live API; aggregate evidence written.")


if __name__ == "__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auth",action="store_true",help="Verify protected routes and write Phase 3 Step 2 evidence")
    parser.add_argument("--crm",action="store_true",help="Verify CRM and write Phase 3 Step 3 evidence")
    parser.add_argument("--models",action="store_true",help="Verify integrated Model Lab and research predictions")
    args=parser.parse_args()
    main(args.auth,args.crm,args.models)
