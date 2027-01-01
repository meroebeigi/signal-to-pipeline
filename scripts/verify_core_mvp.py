"""Audit the seven-module portfolio demonstration without creating business records.

Default mode checks route definitions and *recorded* verification evidence.
--live additionally tests the loopback application's authenticated read paths.
It never imports records, generates messages, approves drafts, executes workflows,
calls providers or sends outreach. Login/logout are the only POST requests.
"""
import argparse
import ast
import http.client
import json
from pathlib import Path
from uuid import UUID

ROOT = Path(__file__).resolve().parents[1]
CREDENTIALS = ROOT / "data/processed/local-portfolio/credentials.json"
EVIDENCE = ROOT / "analysis/results/v2"
W = "/api/v2/workspaces/{workspace_id}"
B = W + "/brands/{brand_id}"
CRM = B + "/crm"
MODEL = W + "/model-lab"
ABM = B + "/abm"
OUTREACH = B + "/outreach"
FLOW = B + "/workflows"
MODULES = {
    "M1": ("backend/crm_routes.py", [("GET", CRM + "/{resource}"),
        ("POST", CRM + "/imports/accounts"), ("POST", CRM + "/opportunities")]),
    "M2": ("backend/model_routes.py", [("GET", MODEL + "/experiments"),
        ("POST", MODEL + "/experiments/{experiment}/predict")]),
    "M3": ("backend/abm_routes.py", [("GET", ABM + "/profiles"),
        ("GET", ABM + "/profiles/{key}/rank")]),
    "M4": ("backend/outreach_routes.py", [("GET", OUTREACH + "/queue"),
        ("POST", OUTREACH + "/drafts"), ("POST", OUTREACH + "/drafts/{key}/review")]),
    "M5": ("backend/workflow_routes.py", [("GET", FLOW + "/versions"),
        ("POST", FLOW + "/versions/{key}/dry-run"), ("POST", FLOW + "/versions/{key}/review")]),
    "M6": ("backend/dashboard_routes.py", [("GET", B + "/dashboard")]),
    "M7": ("backend/main.py", [("GET", "/prototype/"), ("GET", "/prototype/core-mvp/")]),
}
CROSS_MODULE = {
    "backend/crm_routes.py": [("POST", CRM + "/opportunities/{record_id}/handoffs"),
        ("POST", CRM + "/opportunities/{record_id}/reviewed-handoffs"),
        ("POST", CRM + "/handoffs/{record_id}/decision")],
    "backend/compatibility_routes.py": [("GET", B + "/compatibility")],
    "backend/model_routes.py": [("GET", MODEL + "/runs")],
}
RESEARCH = {"olist_seller_segments", "olist_observed_win"}


class CheckError(RuntimeError):
    pass


def check(condition, message):
    if not condition:
        raise CheckError(message)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def route_definitions(path):
    """Extract literal router prefixes and method decorators without importing app dependencies."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    prefix = ""
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "APIRouter":
            for kw in node.keywords:
                if kw.arg == "prefix" and isinstance(kw.value, ast.Constant):
                    prefix = kw.value.value
    routes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            for decorator in node.decorator_list:
                if (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
                        and isinstance(decorator.func.value, ast.Name) and decorator.func.value.id == "api"
                        and decorator.func.attr in {"get", "post", "put", "patch", "delete"}
                        and decorator.args and isinstance(decorator.args[0], ast.Constant)):
                    routes.add((decorator.func.attr.upper(), prefix + decorator.args[0].value))
    return routes


def verify_contracts(root=ROOT):
    checked = {}
    for module, (filename, expected) in MODULES.items():
        check(set(expected) <= route_definitions(root / filename), f"{module}: missing route contract")
        checked[module] = len(expected)
    for filename, expected in CROSS_MODULE.items():
        check(set(expected) <= route_definitions(root / filename), f"Missing cross-module route in {filename}")
    return checked


def recorded_report(root=ROOT):
    evidence = root / "analysis/results/v2"
    summary = read_json(evidence / "local-delivery/verification-summary.json")
    http = read_json(evidence / "local-delivery/live-http-verification.json")
    platform = read_json(evidence / "public-platform-evaluation/platform-verification.json")
    registry = read_json(root / "models/v2/registry.json")
    tested = summary["full_native_regression"]
    check(tested["passed"] > 0 and tested["failed"] == tested["skipped"] == 0,
          "Recorded native regression did not pass")
    verified = [r for r in http["research_experiments"] if r["state"] == "verified"]
    withheld = [r for r in http["research_experiments"] if r["state"] == "withheld"]
    check(len(verified) == summary["research_experiments_verified"]
          and len(withheld) == summary["research_experiments_withheld"], "Recorded experiment counts disagree")
    check(RESEARCH <= {r["experiment"] for r in verified}, "Core research evidence missing")
    check(all(r["idempotent_replay"] for r in verified), "Recorded research replay missing")
    check(platform["crm_research_grant_denied"] and platform["revoked_source_history_withheld"],
          "Recorded source isolation incomplete")
    check(all(s["foreign_source_chart_denied"] for s in platform["sources"]),
          "Recorded foreign-source denial incomplete")
    check(summary["database"]["operational_accounts"] == http["operational"]["accounts"]
          and summary["database"]["operational_predictions"] == http["operational"]["eligible_predictions"],
          "Recorded operational counts disagree")
    check(http["unauthenticated_mcp"] == 401 and http["logout_verified"], "Recorded authentication evidence missing")
    return {
        "evidence_kind": "recorded_not_rerun",
        "regression_passed": tested["passed"],
        "research_verified": len(verified),
        "research_withheld": len(withheld),
        "benchmark_workspaces": http["workspaces"]["benchmark"],
        "operational_workspaces": http["workspaces"]["operational"],
        "operational_accounts": http["operational"]["accounts"],
        "active_source_grants": http["operational"]["active_source_grants"],
        "operational_predictions": http["operational"]["eligible_predictions"],
        "operational_dashboard": http["operational"]["dashboard_state"],
        "operational_model_registry_entries_current": len(registry["models"]),
        "outreach_dispatches": summary["database"]["outreach_dispatches"],
        "company_pilot_recorded": summary["operational_company_pilot"],
        "mcp_tools_recorded": summary["mcp_tools_discovered"],
        "source_isolation_recorded": "passed",
    }


class LocalClient:
    """Fixed loopback address, no redirects/proxies, no secret or response-body logging."""
    def __init__(self):
        self.token = None

    def request(self, method, path, payload=None, expected=200):
        if method != "GET" and (method, path) not in {
                ("POST", "/api/v2/auth/login"), ("POST", "/api/v2/auth/logout")}:
            raise CheckError("Only read requests and session lifecycle are allowed")
        conn = http.client.HTTPConnection("127.0.0.1", 8000, timeout=30)
        headers = {"Accept": "application/json"}
        if self.token:
            headers["Authorization"] = "Bearer " + self.token
        if payload is not None:
            headers["Content-Type"] = "application/json"
        try:
            conn.request(method, path, json.dumps(payload) if payload is not None else None, headers)
            response = conn.getresponse()
            raw = response.read()
            if response.status != expected:
                raise CheckError(f"Unexpected HTTP {response.status} for {method} {path.split('?')[0]}")
            return json.loads(raw) if raw and "application/json" in response.getheader("Content-Type", "") else None
        finally:
            conn.close()

    def get(self, path, expected=200):
        return self.request("GET", path, expected=expected)


def uuid_path(value):
    return str(UUID(str(value)))


def live_report(client, credentials):
    """Probe the real local UI API using one portfolio operational brand and separate research workspaces."""
    client.get("/api/v2/workspaces", expected=401)
    client.token = client.request("POST", "/api/v2/auth/login", credentials)["access_token"]
    try:
        schema = client.get("/openapi.json")["paths"]
        client.get("/prototype/")
        client.get("/prototype/core-mvp/")
        for filename, expected in list(MODULES.values()) + list(CROSS_MODULE.items()):
            for method, path in expected:
                if path.startswith("/prototype/"):  # HTML entries deliberately excluded from OpenAPI
                    continue
                check(method.lower() in schema.get(path, {}), f"Live contract missing: {method} {path}")
        workspaces = client.get("/api/v2/workspaces")
        research = [w for w in workspaces if w["mode"] == "benchmark"]
        operational = [w for w in workspaces if w["mode"] == "operational"]
        check(len(operational) == 1, "Use a dedicated local portfolio login with one operational workspace")
        work = uuid_path(operational[0]["id"])
        brands = client.get(f"/api/v2/workspaces/{work}/brands")
        check(len(brands) == 1, "Use the dedicated local portfolio workspace with one brand")
        brand = uuid_path(brands[0]["id"])
        base = f"/api/v2/workspaces/{work}/brands/{brand}"
        permission = client.get(base + "/permissions")
        check(permission["can_read"], "Portfolio identity cannot read the brand")
        sources = client.get(base + "/crm/sources")
        accounts = client.get(base + "/crm/accounts?limit=1")
        opportunities = client.get(base + "/crm/opportunities?limit=1")
        handoffs = client.get(base + "/crm/handoffs?limit=1")
        profiles = client.get(base + "/abm/profiles")
        queue = client.get(base + "/outreach/queue")
        versions = client.get(base + "/workflows/versions")
        triggers = client.get(base + "/workflows/triggers")
        compat = client.get(base + "/compatibility")
        dashboard = client.get(base + "/dashboard?start=2018-01-01&end=2018-12-31")
        cards = set()
        for w in research:
            catalog = client.get(f"/api/v2/workspaces/{uuid_path(w['id'])}/model-lab/experiments")
            cards.update(c["id"] for c in catalog["experiments"] if c["status"] == "evaluated")
        check(RESEARCH <= cards, "Required source-native benchmark cards are unavailable")
        active = compat["authorizations"]["active"]
        if active == 0:
            check(not sources and not accounts and not opportunities, "Unexpected operational records without source")
            check(dashboard["state"] == "awaiting_source" and all(v is None for v in dashboard["metrics"].values()),
                  "Dashboard did not withhold unavailable metrics")
            check(compat["operational_prediction_count"] == 0, "Ineligible operational predictions exposed")
        return {
            "evidence_kind": "live_read_only_not_end_to_end_execution",
            "modules": {
                "M1": {"read": "passed", "authorized_source_visible": bool(sources), "account_visible": bool(accounts),
                       "opportunity_visible": bool(opportunities)},
                "M2": {"read": "passed", "seller_segmentation": "source_native_benchmark_available"},
                "M3": {"read": "passed", "observed_win": "source_native_benchmark_available",
                       "reviewed_icp_profiles_visible": bool(profiles),
                       "operational_predictions": compat["operational_prediction_count"]},
                "M4": {"read": "passed", "draft_queue_nonempty": bool(queue), "generated_or_approved": False},
                "M5": {"read": "passed", "workflow_versions_visible": bool(versions),
                       "triggers_visible": bool(triggers), "handoffs_visible": bool(handoffs),
                       "executed": False},
                "M6": {"read": "passed", "dashboard_state": dashboard["state"],
                       "period": "2018-01-01 through 2018-12-31"},
                "M7": {"api": "passed", "guide_http": "passed", "browser_rendering": "not_checked_by_this_command"},
            },
            "evaluated_benchmark_cards_visible": len(cards),
            "operational_source_grants_active": active,
            "operational_end_to_end": "not_run_requires_authorized_pilot_and_human_review",
        }
    finally:
        try:
            client.request("POST", "/api/v2/auth/logout", expected=204)
            client.get("/api/v2/auth/me", expected=401)
        finally:
            client.token = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Probe running loopback portfolio, read-only after login")
    args = parser.parse_args()
    try:
        output = {"module_route_contracts": verify_contracts(), "recorded": recorded_report()}
        if args.live:
            output["live"] = live_report(LocalClient(), read_json(CREDENTIALS))
        print(json.dumps(output, indent=2))
    except (CheckError, OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        # Never print raw responses, exception payloads, identity fields or secrets.
        parser.exit(1, "Core MVP verification failed; check the local evidence, routes and authorized portfolio setup.\n")


if __name__ == "__main__":
    main()
