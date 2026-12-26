"""Native Model Lab verification and real-source artifact inference."""
import copy
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4

import numpy as np
import pandas as pd
import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from fastapi.testclient import TestClient

from backend import research_models as models
from backend.main import create_app
from backend.migrate import migrate
from backend.provision import create_user, create_company, create_benchmark_workspace, authorize_benchmark, grant_membership

OWNER=os.environ.get("STP_MIGRATION_DATABASE_URL")
RUNTIME=os.environ.get("STP_DATABASE_URL")
PW="structural-test-password-2026"


class ResearchAdapterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cards={c["id"]:c for c in models.catalog()[0]["experiments"]}

    def test_selected_model_for_every_evaluated_experiment(self):
        for card in self.cards.values():
            if card["status"]=="blocked": continue
            with self.subTest(card=card["id"]):
                result,scope,count=models.predict(card,models.selected(card),0)
                self.assertGreater(count,0)
                self.assertIn(result["kind"],["binary_probability","text_classification","cluster","forecast"])
                if "probability" in result: self.assertTrue(0<=result["probability"]<=1)
                if "explanation" in result:
                    exp=result["explanation"]
                    self.assertAlmostEqual(exp["baseline"]+sum(x["value"] for x in exp["contributions"]),
                                           exp["output"],delta=1e-4)
                self.assertNotIn("text",result)
                self.assertNotIn("customer_id",result)

    def test_all_alternative_classification_candidates(self):
        for card in self.cards.values():
            if card["status"]!="evaluated" or card["id"].endswith("_segments") or card["id"]=="olist_forecast":
                continue
            for model in models.candidates(card):
                if model==models.selected(card): continue
                with self.subTest(card=card["id"],model=model):
                    result,_,_=models.predict(card,model,1)
                    self.assertTrue(0<=result["probability"]<=1)

    def test_forecast_all_four_candidates_match_recorded_projection(self):
        card=self.cards["olist_forecast"]
        recorded=pd.read_csv(models.ROOT/"analysis/results/v2/olist-forecasting/unscored_next_week_forecast.csv")
        for model in models.candidates(card):
            with self.subTest(model=model):
                result,_,_=models.predict(card,model,0)
                self.assertTrue(np.allclose([d["value"] for d in result["daily"]],recorded[model],atol=.25,rtol=1e-5))

    def test_blocked_unregistered_and_incompatible_contract(self):
        with self.assertRaises(models.Incompatible):
            models.predict(self.cards["kkbox"],"xgboost",0)
        with self.assertRaises(models.Incompatible):
            models.predict(self.cards["iranian"],"unknown",0)
        altered=copy.deepcopy(self.cards["iranian"]); altered["contract_sha256"]="0"*64
        with self.assertRaises(models.Incompatible):
            models.validate_card(altered)
        with self.assertRaises(models.Incompatible):
            models.predict(self.cards["olist_forecast"],"holt_winters",1)

    def test_artifact_tamper_rejected_before_deserialization(self):
        card=copy.deepcopy(self.cards["iranian"])
        with tempfile.TemporaryDirectory(dir=models.ROOT/"data/processed") as temp:
            path=Path(temp)/"tampered.joblib"; path.write_bytes(b"not a trusted model")
            card["artifact"]["path"]=path.relative_to(models.ROOT).as_posix()
            with patch.object(models.joblib,"load") as loader:
                with self.assertRaises(models.Incompatible):
                    models.artifact(card)
                loader.assert_not_called()

    def test_private_examples_reconcile_and_text_terms_hidden(self):
        card=self.cards["cfpb"]
        response=models.local_explanation(card,card["explanations"][0]["id"])
        for example in response["examples"]:
            self.assertAlmostEqual(example["baseline"]+sum(x["contribution"] for x in example["contributions"]),
                                   example["output"],delta=1e-4)
            self.assertTrue(all(x["feature"].startswith("Token contribution") for x in example["contributions"]))


class ModelLabUnitTests(unittest.TestCase):
    def test_interface_and_unauthenticated_access(self):
        client=TestClient(create_app(""))
        root=f"/api/v2/workspaces/{uuid4()}/model-lab"
        self.assertEqual(client.get("/model-lab/").status_code,200)
        self.assertEqual(client.get(root+"/experiments").status_code,401)
        self.assertEqual(client.get(root+"/runs").status_code,401)


@unittest.skipUnless(OWNER and RUNTIME,"Native PostgreSQL integration DSNs not configured")
class ModelLabNativeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.name="stp_research_test_"+uuid4().hex
        params=conninfo_to_dict(OWNER); params["dbname"]="postgres"; cls.admin=make_conninfo(**params)
        with psycopg.connect(cls.admin,autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cls.name)))
        owner=conninfo_to_dict(OWNER); owner["dbname"]=cls.name; cls.owner=make_conninfo(**owner)
        runtime=conninfo_to_dict(RUNTIME); runtime["dbname"]=cls.name; cls.runtime=make_conninfo(**runtime)
        try:
            migrate(cls.owner)
            with psycopg.connect(cls.owner) as conn:
                members={role:create_user(conn,f"{role}@example.test",PW) for role in ["owner","analyst","viewer","other"]}
                org,cls.operational=create_company(conn,"Structural organization","Operational","owner@example.test")
                cls.work=create_benchmark_workspace(conn,org,"Research churn",members["owner"],"uci_iranian_churn")
                cls.foreign=create_benchmark_workspace(conn,org,"Other research",members["other"],"uci_bank_marketing")
                cls.blocked=create_benchmark_workspace(conn,org,"Blocked research",members["owner"],"kkbox")
                cls.authorization=authorize_benchmark(conn,cls.work,"uci_iranian_churn","owner@example.test","Research test","disposable test")
                cls.foreign_auth=authorize_benchmark(conn,cls.foreign,"uci_bank_marketing","other@example.test","Research test","disposable test")
                cls.blocked_auth=authorize_benchmark(conn,cls.blocked,"kkbox","owner@example.test","Research readiness test","disposable test")
                for role in ("analyst","viewer"):
                    grant_membership(conn,cls.work,f"{role}@example.test",role,[])
            cls.client=TestClient(create_app(cls.runtime))
            cls.root=f"/api/v2/workspaces/{cls.work}/model-lab"
        except BaseException:
            cls.tearDownClass(); raise

    @classmethod
    def tearDownClass(cls):
        if cls.name.startswith("stp_research_test_") and len(cls.name)==len("stp_research_test_")+32:
            with psycopg.connect(cls.admin,autocommit=True) as conn:
                conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(cls.name)))

    def login(self,role):
        response=self.client.post("/api/v2/auth/login",json={"email":f"{role}@example.test","password":PW})
        self.assertEqual(response.status_code,200)
        return {"Authorization":"Bearer "+response.json()["access_token"]}

    def test_01_workspace_catalog_and_explanation_permissions(self):
        owner=self.login("owner"); viewer=self.login("viewer")
        result=self.client.get(self.root+"/experiments",headers=viewer)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual([x["id"] for x in result.json()["experiments"]],["iranian"])
        self.assertFalse(result.json()["can_run"])
        self.assertEqual(self.client.get(f"/api/v2/workspaces/{self.foreign}/model-lab/experiments",headers=owner).status_code,403)
        self.assertEqual(self.client.get(f"/api/v2/workspaces/{self.operational}/model-lab/experiments",headers=owner).status_code,403)
        base=self.root+"/experiments/iranian"
        self.assertEqual(self.client.get(base+"/chart",headers=viewer).headers["content-type"],"image/png")
        self.assertEqual(self.client.get(base+"/explanations/iranian_xgboost/chart",headers=viewer).status_code,200)
        result=self.client.get(base+"/explanations/iranian_random_forest/examples",headers=viewer)
        self.assertEqual(result.status_code,200,result.text)
        self.assertEqual(len(result.json()["examples"]),3)
        self.assertEqual(self.client.get(self.root+"/experiments/cfpb/chart",headers=viewer).status_code,403)

    def test_02_prediction_history_and_denials(self):
        analyst=self.login("analyst"); viewer=self.login("viewer"); owner=self.login("owner")
        payload={"request_id":str(uuid4()),"authorization_id":str(self.authorization),"model":"xgboost","sample_index":0}
        url=self.root+"/experiments/iranian/predict"
        self.assertEqual(self.client.post(url,json=payload,headers=viewer).status_code,403)
        wrong={**payload,"authorization_id":str(self.foreign_auth)}
        self.assertEqual(self.client.post(url,json=wrong,headers=analyst).status_code,403)
        wrong_feature={**payload,"features":{"Call Failure":1}}
        self.assertEqual(self.client.post(url,json=wrong_feature,headers=analyst).status_code,422)
        blocked=f"/api/v2/workspaces/{self.blocked}/model-lab/experiments/kkbox/predict"
        self.assertEqual(self.client.post(blocked,json={**payload,"authorization_id":str(self.blocked_auth)},headers=owner).status_code,409)
        result=self.client.post(url,json=payload,headers=analyst)
        self.assertEqual(result.status_code,201,result.text)
        row=result.json()
        self.assertEqual(row["source_id"],"uci_iranian_churn")
        self.assertEqual(row["result"]["kind"],"binary_probability")
        self.assertIn("explanation",row["result"])
        self.assertEqual(self.client.post(url,json=payload,headers=analyst).json()["id"],row["id"])
        self.assertEqual(self.client.post(url,json={**payload,"sample_index":1},headers=analyst).status_code,409)
        self.assertEqual(len(self.client.get(self.root+"/runs",headers=viewer).json()),1)
        with psycopg.connect(self.owner) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM stp.research_prediction_runs").fetchone()[0],1)
            self.assertEqual(conn.execute("SELECT count(*) FROM stp.predictions").fetchone()[0],0)
            conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(self.authorization,))
        self.assertEqual(self.client.get(self.root+"/runs",headers=viewer).json(),[])
        self.assertEqual(self.client.post(url,json={**payload,"request_id":str(uuid4())},headers=analyst).status_code,403)


if __name__=="__main__":
    unittest.main()
