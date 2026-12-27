"""Read-only, default-deny compatibility verification for research and operational evidence."""
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

from psycopg import sql
from analysis.v2.eligibility import EligibilityGuard, EligibilityError
from backend import abm, auth, crm, dashboard, outreach, workflows, research_models as research

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "analysis/results/v2/compatibility/registry-verification.json"
REGISTRIES = ("data/dataset-registry-v2.json", "models/v2/research-registry.json", "models/v2/registry.json")
EXPECTED_ERRORS = (EligibilityError, research.Incompatible, OSError, ValueError, KeyError, TypeError)
FACTS = {"accounts":"accounts", "contacts":"contacts", "opportunities":"opportunities",
         "activity_events":"activity", "subscriptions":"subscriptions", "subscription_events":"subscription_events",
         "campaigns":"campaigns", "touchpoints":"touchpoints", "partners":"partners",
         "revenue_events":"revenue", "campaign_spend":"spend"}
OTHER = ("integration_connections", "provider_events", "permission_events", "import_jobs",
         "observed_health_alerts", "campaign_optimization_reviews")


def fingerprints():
    return {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest() for name in REGISTRIES}


def contract_digest(definition):
    return hashlib.sha256(json.dumps(definition, sort_keys=True).encode()).hexdigest()


def verify_registry():
    """Operator-only local check: read hashes, never expose rows or deserialize artifacts."""
    before = fingerprints()
    guard = EligibilityGuard(ROOT)
    sources, experiments = [], []
    for name, source in guard.sources.items():
        modes = source.get("allowed_modes", [])
        row = {"source_id": name, "status": source["status"], "modes": modes, "files_verified": 0,
               "contracts_verified": 0, "contracts_deferred": 0, "state": "withheld"}
        for mode in modes:
            try:
                guard.authorize_source(name, mode)
                for file_id in source.get("audited_inputs", {}):
                    guard.inspect_file(name, file_id, mode)
                    row["files_verified"] += 1
                for contract_id, definition in source.get("contracts", {}).items():
                    if not definition.get("enabled"):
                        row["contracts_deferred"] += 1
                        continue
                    if definition.get("kind") == "derived_research":
                        guard.authorize_derived_research(name, contract_id)
                    else:
                        guard.authorize_contract(name, contract_id, mode)
                    row["contracts_verified"] += 1
                row["state"] = "verified"
            except EXPECTED_ERRORS:
                row["state"] = "failed"
                break
        sources.append(row)
    catalog, _ = research.catalog()
    for card in catalog["experiments"]:
        row = {"experiment_id": card["id"], "source_id": card["source_id"], "state": "withheld", "references_verified": 0}
        if card["status"] == "evaluated":
            try:
                research.validate_card(card)
                refs = [(card["artifact"], ("data", "processed")),
                        (card["evaluation"], ("analysis", "results", "v2")),
                        (card["chart"], ("analysis", "results", "v2"))]
                refs.extend((ref, ("data", "processed")) for ref in card.get("additional_artifacts", []))
                for explanation in card.get("explanations", []):
                    refs.extend((explanation[key], ("analysis", "results", "v2")) for key in ("global", "chart"))
                for ref, prefix in refs:
                    with research.verified(ref, prefix):
                        pass
                    row["references_verified"] += 1
                row["state"] = "verified"
            except EXPECTED_ERRORS:
                row["state"] = "failed"
        experiments.append(row)
    local_state = "failed"
    try:
        local = catalog["local_explanations"]
        with research.verified({"path":local["file"], "sha256":local["sha256"]}, ("data", "processed")):
            pass
        local_state = "verified"
    except EXPECTED_ERRORS:
        pass
    operational = []
    for model in json.loads((ROOT / REGISTRIES[2]).read_text(encoding="utf-8"))["models"]:
        if model.get("mode") != "operational":
            continue
        row = {"state":"withheld"}
        if model.get("status") == "approved":
            try:
                with guard.open_model(model["id"], model["source_id"], model["contract_id"], "operational"):
                    pass
                row["state"] = "verified"
            except EXPECTED_ERRORS:
                row["state"] = "failed"
        operational.append(row)
    if fingerprints() != before:
        raise RuntimeError("Registry changed during verification; rerun")
    failed = sum(r["state"] == "failed" for r in sources + experiments + operational) + (local_state == "failed")
    return {"verified_at":datetime.now(timezone.utc).isoformat(), "fingerprints":before,
            "state":"failed" if failed else "verified", "sources":sources, "experiments":experiments,
            "local_explanations":local_state, "operational_models":operational,
            "summary":{"source_verified":sum(r["state"]=="verified" for r in sources),
                       "source_withheld":sum(r["state"]=="withheld" for r in sources),
                       "files_verified":sum(r["files_verified"] for r in sources),
                       "contracts_verified":sum(r["contracts_verified"] for r in sources),
                       "experiment_verified":sum(r["state"]=="verified" for r in experiments),
                       "experiment_withheld":sum(r["state"]=="withheld" for r in experiments),
                       "references_verified":sum(r["references_verified"] for r in experiments)+(local_state=="verified"),
                       "operational_models_verified":sum(r["state"]=="verified" for r in operational),
                       "failures":failed}}


def registry_report():
    try:
        report = json.loads(REPORT.read_text(encoding="utf-8"))
        if report["fingerprints"] == fingerprints():
            return report
    except EXPECTED_ERRORS:
        pass
    return {"state":"verification_required", "summary":{}, "sources":[], "experiments":[]}


def contract_for(guard, row):
    definition = guard.authorize_contract(row["source_id"], row["contract_id"], "operational")
    if row["mode"] != "operational" or row["schema_sha256"] != contract_digest(definition):
        raise EligibilityError("Operational contract mismatch")
    return definition


def snapshot_valid(guard, row):
    definition = contract_for(guard, row)
    return (set(row["feature_values"]) == set(definition["features"])
            and row["observed_through"] <= row["cutoff_at"])


def model_valid(guard, row):
    contract_for(guard, row)
    if row["status"] != "approved":
        return False
    model = guard.model_record(row["registry_model_id"], row["source_id"], row["contract_id"], "operational")
    if (model.get("version") != row["model_version"] or model["artifact"]["sha256"] != row["artifact_sha256"]
            or model["evaluation"]["sha256"] != row["evaluation_sha256"]):
        return False
    with guard.open_model(row["registry_model_id"], row["source_id"], row["contract_id"], "operational"):
        pass
    return True


def ai_valid(row):
    versions = {"icp":"icp-v1", "outreach":"outreach-v1", "retention":"retention-v1",
                "workflow":"workflow-v1", "campaign_optimization":"campaign-opt-v1"}
    prefix = "inline:" + versions.get(row["purpose"], "unsupported") + ":"
    value = row.get("output_ref") or ""
    if row["status"] != "completed" or not value.startswith(prefix):
        return False
    return abm.fingerprint(json.loads(value[len(prefix):])) == row["output_sha256"]


def brand_report(dsn, access, workspace, brand):
    with crm.scope(dsn, access, workspace, brand) as (conn, _, _):
        guard = EligibilityGuard()
        grants = conn.execute("""SELECT id,source_id FROM stp.source_authorizations
            WHERE workspace_id=%s AND brand_id=%s""", (workspace,brand)).fetchall()
        allowed = set()
        for grant in grants:
            try:
                crm.source_for(conn,workspace,brand,grant["id"])
                allowed.add(grant["id"])
            except (auth.Forbidden, EligibilityError):
                continue

        def read(table):
            return conn.execute(sql.SQL("SELECT * FROM stp.{} WHERE workspace_id=%s AND brand_id=%s").format(
                sql.Identifier(table)), (workspace,brand)).fetchall()

        def counts(table, rows, valid):
            return {"domain":table, "total":len(rows), "compatible":valid, "withheld":len(rows)-valid}

        def check(table, validator):
            rows = read(table)
            passed = {}
            for row in rows:
                if row["source_authorization_id"] not in allowed:
                    continue
                try:
                    if validator(row):
                        passed[row["id"]] = row
                except EXPECTED_ERRORS:
                    continue
            domains.append(counts(table, rows, len(passed)))
            return passed

        facts = dashboard.load(conn,workspace,brand)
        domains = []
        for table, key in FACTS.items():
            rows = read(table)
            domains.append(counts(table,rows,len(facts[key])))
        for table in OTHER:
            rows = read(table)
            domains.append(counts(table,rows,sum(r["source_authorization_id"] in allowed for r in rows)))
        snapshots = check("feature_snapshots",lambda row:snapshot_valid(guard,row))
        models = check("model_versions",lambda row:model_valid(guard,row))
        def prediction_valid(row):
            snapshot = snapshots.get(row["snapshot_id"])
            return (snapshot is not None and row["model_version_id"] in models
                    and row["predicted_at"] >= snapshot["cutoff_at"]
                    and row["target_name"] == contract_for(guard,row)["target"])
        predictions = check("predictions",prediction_valid)
        for table in ("health_alerts","forecast_points"):
            rows = read(table)
            domains.append(counts(table,rows,sum(r["prediction_id"] in predictions for r in rows)))
        ai_runs = check("ai_runs",ai_valid)
        contact_ids = {row["id"] for row in facts["contacts"]}
        campaign_ids = {row["id"] for row in facts["campaigns"]}
        drafts = read("outreach_drafts")
        compatible_drafts = 0
        for row in drafts:
            if row["contact_id"] not in contact_ids or (row["campaign_id"] and row["campaign_id"] not in campaign_ids):
                continue
            if row["ai_run_id"]:
                run = ai_runs.get(row["ai_run_id"])
                if not run or run["purpose"] != "outreach":
                    continue
                artifact = json.loads(run["output_ref"].split(":",2)[2])
                if artifact.get("body") != row["body"]:
                    continue
            try:
                outreach.require_permission(conn,workspace,brand,row["contact_id"],row["channel"])
                compatible_drafts += 1
            except (auth.Forbidden, crm.Missing, crm.Conflict, EligibilityError):
                continue
        domains.append(counts("outreach_drafts",drafts,compatible_drafts))
        versions = read("workflow_versions")
        compatible_versions = set()
        for row in versions:
            try:
                workflows.validate(conn,workspace,brand,row["graph"])
                if row["graph_sha256"] != abm.fingerprint(row["graph"]):
                    continue
                if row["ai_run_id"] and (row["ai_run_id"] not in ai_runs or ai_runs[row["ai_run_id"]]["purpose"] != "workflow"):
                    continue
                compatible_versions.add(row["id"])
            except (auth.Forbidden, ValueError, EligibilityError):
                continue
        domains.append(counts("workflow_versions",versions,len(compatible_versions)))
        runs = read("workflow_runs")
        event_ids = {row["id"] for row in facts["activity"]}
        unsafe_runs = {row["run_id"] for row in read("workflow_steps")
                       if row["side_effect"] or row["dispatch_id"] is not None}
        domains.append(counts("workflow_runs",runs,sum(row["version_id"] in compatible_versions
            and row["trigger_event_id"] in event_ids and row["run_mode"] == "dry_run"
            and row["id"] not in unsafe_runs for row in runs)))
        return {"registry":registry_report(), "authorizations":{"total":len(grants),"active":len(allowed),"withheld":len(grants)-len(allowed)},
                "domains":domains, "state":"awaiting_source" if not allowed else "review_required" if any(r["withheld"] for r in domains) else "compatible",
                "operational_prediction_count":len(predictions)}


if __name__ == "__main__":
    report = verify_registry()
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report["summary"],indent=2))
    raise SystemExit(report["state"] != "verified")
