"""Run API unit checks and optional native PostgreSQL integration checks."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

import psycopg
from fastapi.testclient import TestClient

from backend.main import create_app
from backend.database import runtime_connection, DatabaseUnavailable, readiness
from backend.migrate import migrate, migration_files

ROOT = Path(__file__).resolve().parents[1]
OWNER_DSN = os.environ.get("STP_MIGRATION_DATABASE_URL")
API_DSN = os.environ.get("STP_DATABASE_URL")


class FoundationApiTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(""))

    def test_liveness_without_database(self):
        response = self.client.get("/health/live")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok", "service": "signal-to-pipeline"})

    def test_readiness_fails_closed_without_database(self):
        for route in ["/health/ready", "/api/v2/research/sources"]:
            response = self.client.get(route)
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json()["detail"], "Database unavailable or migrations incomplete")

    def test_contract_schema_is_the_reviewed_contract(self):
        response = self.client.get("/api/v2/contracts/schema")
        self.assertEqual(response.status_code, 200)
        source = json.loads((ROOT / "database/v2/data-contracts-v2.schema.json").read_text())
        self.assertEqual(response.json(), source)

    def test_openapi_and_no_unprotected_write_routes(self):
        document = self.client.get("/openapi.json").json()
        self.assertEqual(document["info"]["version"], "2.0.0")
        foundation = {"/health/live", "/health/ready", "/api/v2/research/sources", "/api/v2/contracts/schema"}
        self.assertTrue(foundation.issubset(document["paths"]))
        for route in foundation:
            self.assertEqual(self.client.post(route, json={}).status_code, 405)
        self.assertEqual(self.client.post("/api/v2/auth/logout").status_code, 401)


@unittest.skipUnless(OWNER_DSN and API_DSN, "Native PostgreSQL integration DSNs not configured")
class NativePostgresTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(create_app(API_DSN))

    def test_native_migrations_are_idempotent(self):
        result = migrate(OWNER_DSN)
        self.assertEqual(result["applied"], [])
        self.assertEqual(result["unchanged"], [p.name for p in migration_files()])

    def test_native_schema_and_security_structure(self):
        with psycopg.connect(OWNER_DSN) as conn:
            tables, rls = conn.execute("""SELECT count(*), count(*) FILTER (WHERE c.relrowsecurity)
                FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace
                WHERE n.nspname='stp' AND c.relkind='r'""").fetchone()
            policies = conn.execute("SELECT count(*) FROM pg_policies WHERE schemaname='stp'").fetchone()[0]
            self.assertEqual((tables, rls, policies), (59, 50, 119))
            self.assertEqual(conn.execute("SELECT count(*) FROM stp.source_catalog").fetchone()[0], 8)
            self.assertEqual(conn.execute("SELECT count(*) FROM stp.source_files").fetchone()[0], 26)
            self.assertEqual(conn.execute("SELECT count(*) FROM stp.feature_contracts").fetchone()[0], 4)

    def test_native_ready_and_database_backed_catalog(self):
        response = self.client.get("/health/ready")
        self.assertEqual(response.status_code, 200, response.text)
        self.assertEqual(response.json()["migration_count"], len(migration_files()))
        self.assertGreaterEqual(response.json()["server_version"], 160000)
        sources = self.client.get("/api/v2/research/sources")
        self.assertEqual(sources.status_code, 200, sources.text)
        ids = {row["source_id"] for row in sources.json()}
        self.assertEqual(ids, {"olist_funnel", "olist_ecommerce", "uci_online_shoppers",
                              "uci_iranian_churn", "uci_bank_marketing", "kkbox",
                              "cfpb_complaint_text", "uci_sms_spam"})
        self.assertTrue(all(row["mode"] == "benchmark" for row in sources.json()))

    def test_owner_credentials_are_rejected_by_api(self):
        response = TestClient(create_app(OWNER_DSN)).get("/health/ready")
        self.assertEqual(response.status_code, 503)

    def test_runtime_cannot_write_source_catalog(self):
        with self.assertRaises(DatabaseUnavailable):
            with runtime_connection(API_DSN) as conn:
                conn.execute("UPDATE stp.source_catalog SET publisher = publisher WHERE false")

    def test_runtime_cannot_read_private_directory(self):
        with self.assertRaises(DatabaseUnavailable):
            with runtime_connection(API_DSN) as conn:
                conn.execute("SELECT identity_subject FROM stp.app_users")

    def test_migration_transaction_rolls_back_on_failure(self):
        with tempfile.TemporaryDirectory(dir=ROOT / "tests") as directory:
            probe = Path(directory) / "009_rollback_probe.sql"
            probe.write_text("BEGIN;\nCREATE TABLE stp_meta.phase3_probe (id integer);\nSELECT 1/0;\nCOMMIT;\n")
            files = migration_files()
            with patch("backend.migrate.migration_files", return_value=[*files, probe]):
                with self.assertRaises(psycopg.errors.DivisionByZero):
                    migrate(OWNER_DSN)
        with psycopg.connect(OWNER_DSN) as conn:
            self.assertIsNone(conn.execute("SELECT to_regclass('stp_meta.phase3_probe')").fetchone()[0])
            self.assertEqual(conn.execute("SELECT count(*) FROM stp_meta.schema_migrations").fetchone()[0], len(migration_files()))

    def test_rls_scope_isolation_on_native_postgres(self):
        # Structural authorization probes only, in a rolled-back transaction. No fixture is persisted.
        org, actor, other, workspace_a, workspace_b = [uuid4() for _ in range(5)]
        with psycopg.connect(OWNER_DSN) as conn:
            try:
                conn.execute("INSERT INTO stp.organizations(id,name) VALUES (%s,'test probe')", (org,))
                for uid in (actor, other):
                    conn.execute("INSERT INTO stp.app_users(id,identity_subject) VALUES (%s,%s)", (uid, str(uid)))
                for work, member in [(workspace_a, actor), (workspace_b, other)]:
                    conn.execute("""INSERT INTO stp.workspaces(id,organization_id,name,mode,context_key)
                        VALUES (%s,%s,%s,'benchmark','olist')""", (work, org, str(work)))
                    conn.execute("INSERT INTO stp.workspace_members(workspace_id,user_id,role) VALUES (%s,%s,'viewer')",
                                 (work, member))
                conn.execute("SET LOCAL ROLE stp_runtime")
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.workspaces").fetchone()[0], 0)
                conn.execute("SELECT set_config('stp.workspace_id',%s,true), set_config('stp.actor_id',%s,true)",
                             (str(workspace_a), str(actor)))
                self.assertEqual(conn.execute("SELECT id FROM stp.workspaces").fetchall(), [(workspace_a,)])
                conn.execute("SELECT set_config('stp.workspace_id',%s,true)", (str(workspace_b),))
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.workspaces").fetchone()[0], 0)
            finally:
                conn.rollback()
        with psycopg.connect(OWNER_DSN) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM stp.organizations WHERE id=%s", (org,)).fetchone()[0], 0)


if __name__ == "__main__":
    unittest.main()
