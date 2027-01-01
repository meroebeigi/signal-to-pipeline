"""Offline and controlled-response tests for the seven-module verification command.

The responses below are software protocol fixtures, not business or training data.
"""
import unittest
from unittest.mock import patch
from scripts import verify_core_mvp as m


class CoreMvpTests(unittest.TestCase):
    def test_seven_modules_and_cross_module_routes(self):
        self.assertEqual(list(m.verify_contracts()), [f"M{i}" for i in range(1, 8)])

    def test_recorded_evidence_is_not_new_validation(self):
        report = m.recorded_report()
        self.assertEqual(report["evidence_kind"], "recorded_not_rerun")
        self.assertGreater(report["research_verified"], 0)

    def test_no_business_mutation(self):
        with patch("http.client.HTTPConnection") as connection:
            client = m.LocalClient()
            with self.assertRaises(m.CheckError):
                client.request("POST", "/api/v2/workspaces/x/brands/y/outreach/drafts", {})
            with self.assertRaises(m.CheckError):
                client.request("PUT", "/api/v2/workspaces/x/brands/y/crm/accounts/z", {})
            connection.assert_not_called()

    def test_uuid_path_rejects_slash(self):
        with self.assertRaises(ValueError):
            m.uuid_path("../other")

    def test_incomplete_route_contract_fails_closed(self):
        with patch.object(m, "route_definitions", return_value=set()):
            with self.assertRaises(m.CheckError):
                m.verify_contracts()

    def test_recorded_research_isolation_failure(self):
        original = m.read_json
        def read(path):
            result = original(path)
            if path.name == "platform-verification.json":
                result["crm_research_grant_denied"] = False
            return result
        with patch.object(m, "read_json", side_effect=read):
            with self.assertRaises(m.CheckError):
                m.recorded_report()


class ReadPathFixture:
    """Empty operational workspace and benchmark catalog protocol responses only."""
    workspace = "00000000-0000-4000-8000-000000000001"
    benchmark = "00000000-0000-4000-8000-000000000002"
    brand = "00000000-0000-4000-8000-000000000003"

    def __init__(self, conflicting_dashboard=False):
        self.token = None
        self.posts = []
        self.conflicting_dashboard = conflicting_dashboard

    def request(self, method, path, payload=None, expected=200):
        self.posts.append((method, path))
        if path.endswith("/login"):
            return {"access_token": "fixture-session"}
        if path.endswith("/logout"):
            return None
        raise AssertionError("Unexpected write")

    def get(self, path, expected=200):
        if path == "/api/v2/workspaces" and expected == 401 or path == "/api/v2/auth/me":
            return {"detail": "Unauthorized"}
        if path == "/openapi.json":
            paths = {}
            for _, routes in list(m.MODULES.values()) + list(m.CROSS_MODULE.items()):
                for method, route in routes:
                    paths.setdefault(route, {})[method.lower()] = {}
            return {"paths": paths}
        if path.startswith("/prototype/"):
            return None
        if path == "/api/v2/workspaces":
            return [{"id": self.workspace, "mode": "operational"}, {"id": self.benchmark, "mode": "benchmark"}]
        if path.endswith("/brands"):
            return [{"id": self.brand}]
        if path.endswith("/permissions"):
            return {"can_read": True}
        if path.endswith("/compatibility"):
            return {"authorizations": {"active": 0}, "operational_prediction_count": 0}
        if "/dashboard?" in path:
            return {"state": "available" if self.conflicting_dashboard else "awaiting_source", "metrics": {"revenue": None}}
        if path.endswith("/model-lab/experiments"):
            return {"experiments": [{"id": key, "status": "evaluated"} for key in m.RESEARCH]}
        if any(part in path for part in ("/crm/", "/abm/profiles", "/outreach/queue", "/workflows/")):
            return []
        raise AssertionError("Unexpected read")


class LiveReadPathTests(unittest.TestCase):
    def test_read_only_empty_state_and_session_lifecycle(self):
        client = ReadPathFixture()
        report = m.live_report(client, {"email": "unused", "password": "unused"})
        self.assertEqual(list(report["modules"]), [f"M{i}" for i in range(1, 8)])
        self.assertEqual(report["modules"]["M6"]["dashboard_state"], "awaiting_source")
        self.assertFalse(report["modules"]["M4"]["generated_or_approved"])
        self.assertFalse(report["modules"]["M5"]["executed"])
        self.assertIn("not_run", report["operational_end_to_end"])
        self.assertEqual(client.posts, [("POST", "/api/v2/auth/login"), ("POST", "/api/v2/auth/logout")])
        self.assertIsNone(client.token)

    def test_conflicting_empty_state_fails_and_logs_out(self):
        client = ReadPathFixture(conflicting_dashboard=True)
        with self.assertRaises(m.CheckError):
            m.live_report(client, {})
        self.assertEqual(client.posts[-1], ("POST", "/api/v2/auth/logout"))
        self.assertIsNone(client.token)

    def test_guide_accessible_from_workspace_entry(self):
        guide = (m.ROOT / "prototype/core-mvp.html").read_text(encoding="utf-8")
        home = (m.ROOT / "prototype/index.html").read_text(encoding="utf-8")
        self.assertIn("/prototype/core-mvp/", home)
        for i in range(1, 8):
            self.assertIn(f">M{i}</div>", guide)
        self.assertIn("not a live health report", guide)


if __name__ == "__main__":
    unittest.main()
