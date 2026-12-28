"""Native end-to-end public benchmark API evaluation in an isolated database."""
import json
import os
from pathlib import Path
import unittest
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from fastapi.testclient import TestClient

from analysis.v2.eligibility import EligibilityError
from backend.main import create_app
from backend.migrate import migrate
from backend.provision import (create_user, create_company, create_brand, create_benchmark_workspace,
                               authorize_benchmark, authorize_operational_source)

OWNER=os.environ.get("STP_MIGRATION_DATABASE_URL")
RUNTIME=os.environ.get("STP_DATABASE_URL")
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"analysis/results/v2/public-platform-evaluation"
CASES={
    "olist_funnel":["olist_observed_win"],
    "olist_ecommerce":["olist_seller_segments","olist_customer_segments","olist_forecast"],
    "uci_bank_marketing":["bank_pre_contact","bank_history_only"],
    "uci_online_shoppers":["shoppers_arrival","shoppers_session_summary"],
    "uci_iranian_churn":["iranian"]
}


@unittest.skipUnless(OWNER and RUNTIME,"Native PostgreSQL integration DSNs not configured")
class PublicPlatformEvaluation(unittest.TestCase):
    def test_native_public_benchmark_platform(self):
        name="stp_public_eval_"+uuid4().hex
        admin=conninfo_to_dict(OWNER); admin["dbname"]="postgres"; admin=make_conninfo(**admin)
        with psycopg.connect(admin,autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        owner=conninfo_to_dict(OWNER); owner["dbname"]=name; owner=make_conninfo(**owner)
        runtime=conninfo_to_dict(RUNTIME); runtime["dbname"]=name; runtime=make_conninfo(**runtime)
        evidence={"sources":[],"operational_grants_denied":0,"operational_predictions":0}
        try:
            migrate(owner)
            email="public-evaluation@example.test"
            password="public-evaluation-password"
            with psycopg.connect(owner) as conn:
                user=create_user(conn,email,password)
                org,operational=create_company(conn,"Isolated evaluation","Operational boundary",email)
                brand=create_brand(conn,operational,"Boundary check","EUR")
                scopes={}
                for source in CASES:
                    workspace=create_benchmark_workspace(conn,org,source,user,source)
                    grant=authorize_benchmark(conn,workspace,source,email,"Public research evaluation","source audit")
                    scopes[source]=(workspace,grant)
                    with self.assertRaises(EligibilityError):
                        authorize_operational_source(conn,operational,brand,source,email,"denial test","research only")
                    evidence["operational_grants_denied"]+=1
                with self.assertRaises(EligibilityError):
                    authorize_operational_source(conn,operational,brand,"uci_online_retail",email,"denial test","validation only")
                evidence["operational_grants_denied"]+=1
            client=TestClient(create_app(runtime))
            login=client.post("/api/v2/auth/login",json={"email":email,"password":password})
            self.assertEqual(login.status_code,200)
            headers={"Authorization":"Bearer "+login.json()["access_token"]}
            for source,experiments in CASES.items():
                workspace,grant=scopes[source]
                root=f"/api/v2/workspaces/{workspace}/model-lab"
                catalog=client.get(root+"/experiments",headers=headers)
                self.assertEqual(catalog.status_code,200,catalog.text)
                cards={c["id"]:c for c in catalog.json()["experiments"]}
                self.assertEqual(set(cards),set(experiments))
                checks={"source_id":source,"experiments":[]}
                from test_mcp_protocol import call
                mcp_headers={**headers,"MCP-Protocol-Version":"2025-11-25"}
                tools=call(client,mcp_headers,"model_list",{"workspace_id":str(workspace)})
                self.assertEqual({row["id"] for row in tools["structuredContent"]["data"]["experiments"]},set(experiments))
                for experiment in experiments:
                    base=root+"/experiments/"+experiment
                    self.assertEqual(client.get(base+"/chart",headers=headers).status_code,200)
                    payload={"request_id":str(uuid4()),"authorization_id":str(grant),
                             "model":cards[experiment]["default_model"],"sample_index":0}
                    response=client.post(base+"/predict",headers=headers,json=payload)
                    self.assertEqual(response.status_code,201,response.text)
                    self.assertEqual(client.post(base+"/predict",headers=headers,json=payload).status_code,201)
                    self.assertEqual(response.json()["source_id"],source)
                    self.assertIn("kind",response.json()["result"])
                    checks["experiments"].append({"experiment_id":experiment,"model":payload["model"],
                                                   "chart":200,"prediction":201,"idempotent_replay":True})
                    prediction=call(client,mcp_headers,"model_predict",{"workspace_id":str(workspace),"experiment_id":experiment,**payload})
                    self.assertFalse(prediction["isError"],prediction)
                    self.assertEqual(prediction["structuredContent"]["data"]["id"],payload["request_id"])
                    if cards[experiment]["explanations"]:
                        explanation=call(client,mcp_headers,"model_explain",{"workspace_id":str(workspace),"experiment_id":experiment,"explanation_id":cards[experiment]["explanations"][0]["id"]})
                        self.assertFalse(explanation["isError"],explanation)
                history=client.get(root+"/runs",headers=headers)
                self.assertEqual(len(history.json()),len(experiments))
                checks["history_count"]=len(history.json())
                wrong=next(other for other in CASES if other!=source)
                forbidden=client.get(root+"/experiments/"+CASES[wrong][0]+"/chart",headers=headers)
                self.assertEqual(forbidden.status_code,403)
                checks["foreign_source_chart_denied"]=True
                evidence["sources"].append(checks)
            # Brand is operational but public research grants cannot authorize customer records.
            root=f"/api/v2/workspaces/{operational}/brands/{brand}"
            self.assertEqual(client.get(root+"/crm/sources",headers=headers).json(),[])
            grant=next(iter(scopes.values()))[1]
            response=client.post(root+"/crm/accounts",headers=headers,json={"request_id":str(uuid4()),
                "source_authorization_id":str(grant),"name":"Authorization denial probe"})
            self.assertEqual(response.status_code,403)
            evidence["crm_research_grant_denied"]=True
            response=client.get(root+"/dashboard?start=2018-01-01&end=2018-12-31",headers=headers)
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual(response.json()["state"],"awaiting_source")
            self.assertTrue(all(v is None for v in response.json()["metrics"].values()))
            evidence["operational_dashboard_state"]=response.json()["state"]
            report=client.get(root+"/compatibility",headers=headers)
            self.assertEqual(report.status_code,200,report.text)
            self.assertEqual(report.json()["operational_prediction_count"],0)
            with psycopg.connect(owner) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.research_prediction_runs").fetchone()[0],9)
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.predictions").fetchone()[0],0)
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.accounts").fetchone()[0],0)
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.outreach_dispatches").fetchone()[0],0)
                conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(scopes["olist_funnel"][1],))
            workspace,grant=scopes["olist_funnel"]
            self.assertEqual(client.get(f"/api/v2/workspaces/{workspace}/model-lab/runs",headers=headers).json(),[])
            evidence["revoked_source_history_withheld"]=True
            evidence["research_prediction_runs"]=9
            evidence["operational_accounts"]=0
            evidence["outreach_dispatches"]=0
            if os.environ.get("STP_RECORD_PUBLIC_EVALUATION")=="1":
                OUT.mkdir(parents=True,exist_ok=True)
                (OUT/"platform-verification.json").write_text(json.dumps(evidence,indent=2)+"\n",encoding="utf-8")
        finally:
            with psycopg.connect(admin,autocommit=True) as conn:
                conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(name)))
