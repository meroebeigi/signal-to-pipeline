"""Native CRM workflow probes in a disposable database; no operational source becomes eligible."""
import os
import unittest
import hashlib
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from fastapi.testclient import TestClient
from analysis.v2.eligibility import EligibilityGuard, EligibilityError
from backend.main import create_app
from backend.migrate import migrate
from backend.provision import create_user, create_company, create_brand, grant_membership, authorize_operational_source

OWNER=os.environ.get("STP_MIGRATION_DATABASE_URL")
RUNTIME=os.environ.get("STP_DATABASE_URL")
PW="structural-test-password-2026"
TEST_SOURCE="structural_crm_test"
original=EligibilityGuard.authorize_source
TEST_INPUTS={}


def temporary_source(self,source_id,mode="benchmark"):
    # The only substitute is a structural authorization in the isolated test database.
    if source_id==TEST_SOURCE and mode=="operational":
        return {"id":TEST_SOURCE,"join_context":"company","publisher":"Structural test",
                "source":"https://example.test","publisher_license":"test-only","audit_document":"../docs/phase-1-eligibility-guard.md","audited_inputs":TEST_INPUTS}
    return original(self,source_id,mode)


class CRMUnitTests(unittest.TestCase):
    def test_interface_and_unauthenticated_routes(self):
        client=TestClient(create_app(""))
        w,b=uuid4(),uuid4(); root=f"/api/v2/workspaces/{w}/brands/{b}/crm"
        self.assertEqual(client.get("/crm/").status_code,200)
        self.assertEqual(client.get(root+"/accounts").status_code,401)
        self.assertEqual(client.get(root+"/stages").status_code,401)


@unittest.skipUnless(OWNER and RUNTIME,"Native PostgreSQL integration DSNs not configured")
class CRMIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.name="stp_crm_test_"+uuid4().hex
        admin=conninfo_to_dict(OWNER); admin["dbname"]="postgres"; cls.admin=make_conninfo(**admin)
        with psycopg.connect(cls.admin,autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cls.name)))
        owner=conninfo_to_dict(OWNER); owner["dbname"]=cls.name; cls.owner=make_conninfo(**owner)
        runtime=conninfo_to_dict(RUNTIME); runtime["dbname"]=cls.name; cls.runtime=make_conninfo(**runtime)
        try:
            root=Path(__file__).resolve().parents[1]
            cls.temp=tempfile.TemporaryDirectory(dir=root/"data/raw")
            for file_id,content in {"accounts":"name,domain,employees\nStructural CSV A,csv-a.example.test,5\nStructural CSV B,csv-b.example.test,7\n",
                                    "invalid":"name,domain,employees\nStructural invalid first,invalid-first.example.test,2\nStructural invalid second,invalid-second.example.test,invalid\n"}.items():
                file=Path(cls.temp.name)/(file_id+".csv")
                # Literal line breaks in test CSV, never retained in the operational dataset.
                file.write_text(content,encoding="utf-8")
                raw=file.read_bytes()
                TEST_INPUTS[file_id]={"path":file.relative_to(root/"data").as_posix(),"sha256":hashlib.sha256(raw).hexdigest(),
                                      "bytes":len(raw),"delimiter":","}
            migrate(cls.owner)
            with psycopg.connect(cls.owner) as conn:
                cls.members={}
                for role in ("owner","sales","viewer","other","marketing"):
                    cls.members[role]=create_user(conn,f"{role}@example.test",PW)
                _,cls.work=create_company(conn,"Structural A","Workspace A","owner@example.test")
                _,cls.other_work=create_company(conn,"Structural B","Workspace B","other@example.test")
                cls.brand=create_brand(conn,cls.work,"Brand A","EUR")
                cls.other_brand=create_brand(conn,cls.work,"Brand A2","EUR")
                cls.foreign_brand=create_brand(conn,cls.other_work,"Brand B","EUR")
                for role in ("sales","viewer","marketing"):
                    grant_membership(conn,cls.work,f"{role}@example.test",role,[cls.brand])
                with patch.object(EligibilityGuard,"authorize_source",temporary_source):
                    cls.source=authorize_operational_source(conn,cls.work,cls.brand,TEST_SOURCE,"owner@example.test","structural test","isolated audit probe")
            cls.client=TestClient(create_app(cls.runtime))
            cls.root=f"/api/v2/workspaces/{cls.work}/brands/{cls.brand}/crm"
        except BaseException:
            cls.tearDownClass(); raise

    @classmethod
    def tearDownClass(cls):
        if cls.name.startswith("stp_crm_test_") and len(cls.name)==len("stp_crm_test_")+32:
            with psycopg.connect(cls.admin,autocommit=True) as conn:
                conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(cls.name)))
        if hasattr(cls,"temp"): cls.temp.cleanup()
        TEST_INPUTS.clear()

    def test_00_compatibility_monitor(self):
        owner=self.login("owner")
        endpoint=self.root.removesuffix("/crm")+"/compatibility"
        self.assertEqual(self.client.get(endpoint).status_code,401)
        self.assertEqual(self.client.get(endpoint,headers=self.login("other")).status_code,403)
        denied=self.client.get(endpoint,headers=owner)
        self.assertEqual(denied.status_code,200,denied.text)
        self.assertEqual(denied.json()["authorizations"]["active"],0)
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            report=self.client.get(endpoint,headers=owner)
            self.assertEqual(report.status_code,200,report.text)
            self.assertGreaterEqual(report.json()["authorizations"]["active"],1)
            self.assertEqual(report.json()["operational_prediction_count"],0)
            self.assertEqual(report.headers["cache-control"],"no-store")
        self.assertEqual(self.client.get(endpoint,headers=owner).json()["state"],"awaiting_source")

    def test_00_mcp_crm_and_workflow(self):
        from backend import ai_workflow
        from test_mcp_protocol import call
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"MCP test","EUR")
                for role in ("sales","viewer"):
                    grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","MCP test","isolated test")
                account=conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name) VALUES (%s,%s,%s,'MCP company') RETURNING id",(self.work,brand,source)).fetchone()[0]
            args={"workspace_id":str(self.work),"brand_id":str(brand)}
            owner=self.login("owner"); viewer=self.login("viewer"); foreign=self.login("other")
            owner["MCP-Protocol-Version"]="2025-11-25"; viewer["MCP-Protocol-Version"]="2025-11-25"; foreign["MCP-Protocol-Version"]="2025-11-25"
            for tool,parameters in [
                ("list_workspaces",{}),("list_brands",{"workspace_id":str(self.work)}),
                ("crm_list_sources",args),("compatibility_report",args),("customer_health",args),
                ("revenue_forecast",args),("workflow_configuration",args),("workflow_triggers",args),
                ("campaign_overview",{**args,"start":"2018-01-01","end":"2018-12-31"})]:
                self.assertFalse(call(self.client,owner,tool,parameters)["isError"],tool)
            result=call(self.client,owner,"crm_search_accounts",{**args,"query":"MCP"})
            self.assertEqual(result["structuredContent"]["data"][0]["id"],str(account))
            self.assertTrue(call(self.client,foreign,"crm_search_accounts",args)["isError"])
            result=call(self.client,owner,"revenue_dashboard",{**args,"start":"2018-01-01","end":"2018-12-31"})
            self.assertFalse(result["isError"])
            self.assertTrue(call(self.client,owner,"model_list",{"workspace_id":str(self.work)})["isError"])
            generation={**args,"request_id":str(uuid4()),"source_authorization_id":str(source),"name":"MCP draft",
                        "instruction":"Prepare an internal follow-up workflow","confirm_instruction_transfer":True}
            graph={"nodes":[{"id":"start","kind":"trigger","event_type":"meeting_held"},{"id":"end","kind":"end"}],
                   "edges":[{"source":"start","target":"end"}]}
            with patch.object(ai_workflow,"generate",return_value=graph) as generate:
                self.assertTrue(call(self.client,viewer,"workflow_generate_draft",generation)["isError"])
                self.assertTrue(call(self.client,owner,"workflow_generate_draft",{**generation,"confirm_instruction_transfer":False})["isError"])
                generate.assert_not_called()
                first=call(self.client,owner,"workflow_generate_draft",generation)
                self.assertFalse(first["isError"],first)
                self.assertEqual(first["structuredContent"]["data"]["status"],"completed")
                second=call(self.client,owner,"workflow_generate_draft",generation)
                self.assertEqual(second["structuredContent"],first["structuredContent"])
                self.assertEqual(generate.call_count,1)
            from datetime import datetime,timezone,timedelta
            with psycopg.connect(self.owner) as conn:
                contact=conn.execute("INSERT INTO stp.contacts(workspace_id,brand_id,source_authorization_id,account_id,name) VALUES (%s,%s,%s,%s,'MCP structural contact') RETURNING id",(self.work,brand,source,account)).fetchone()[0]
            trigger={"request_id":str(uuid4()),"source_authorization_id":str(source),"account_id":str(account),
                     "contact_id":str(contact),"event_type":"meeting_held","occurred_at":(datetime.now(timezone.utc)-timedelta(days=1)).isoformat(),
                     "evidence_ref":"isolated MCP trigger"}
            base=f"/api/v2/workspaces/{self.work}/brands/{brand}"
            self.assertEqual(self.client.post(base+"/customer-success/interactions",json=trigger,headers=owner).status_code,200)
            run_args={**args,"version_id":generation["request_id"],"request_id":str(uuid4()),"trigger_event_id":trigger["request_id"]}
            preview=call(self.client,owner,"workflow_dry_run",run_args)
            self.assertFalse(preview["isError"],preview)
            self.assertTrue(all(not step["side_effect"] for step in preview["structuredContent"]["data"]["steps"]))
            history=call(self.client,owner,"workflow_run_history",{**args,"version_id":generation["request_id"]})
            self.assertEqual(len(history["structuredContent"]["data"]),1)
            with psycopg.connect(self.owner) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.workflow_releases WHERE workspace_id=%s AND brand_id=%s",(self.work,brand)).fetchone()[0],0)
                conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(source,))
            self.assertEqual(call(self.client,owner,"crm_search_accounts",args)["structuredContent"]["data"],[])
            self.assertEqual(call(self.client,owner,"workflow_triggers",args)["structuredContent"]["data"],[])
            self.assertTrue(call(self.client,owner,"workflow_generate_draft",generation)["isError"])

    def test_00_provider_crm_flow(self):
        from backend import providers
        from backend.register_provider import register
        with patch.object(EligibilityGuard,"authorize_source",temporary_source), patch.dict(os.environ,{"APOLLO_API_KEY":"structural","CLAY_API_KEY":"structural"}):
            with psycopg.connect(self.owner) as conn:
                provider_brand=create_brand(conn,self.work,"Provider test","EUR")
                for role in ("sales","viewer"): grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,provider_brand])
                provider_source=authorize_operational_source(conn,self.work,provider_brand,TEST_SOURCE,"owner@example.test","provider test","isolated test")
                apollo=register(conn,self.work,provider_brand,provider_source,"apollo","test-apollo","owner@example.test")
                clay=register(conn,self.work,provider_brand,provider_source,"clay","test-clay","owner@example.test")
            headers=self.login("sales")
            root=f"/api/v2/workspaces/{self.work}/brands/{provider_brand}/integrations"
            body={"request_id":str(uuid4()),"connection_id":str(apollo),"name":"Structural","limit":1}
            self.assertEqual(self.client.post(root+"/discover",json=body).status_code,401)
            with patch.object(providers,"discover",return_value=[("org-a",{"name":"Provider structural","primary_domain":"provider.example.test"})]) as search:
                self.assertEqual(self.client.post(root+"/discover",json=body,headers=self.login("viewer")).status_code,403)
                result=self.client.post(root+"/discover",json=body,headers=headers)
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(self.client.post(root+"/discover",json=body,headers=headers).status_code,200)
                self.assertEqual(search.call_count,1)
            candidate=result.json()[0]["id"]
            linked=self.client.post(root+f"/candidates/{candidate}/review",json={"accept":True},headers=headers)
            self.assertEqual(linked.status_code,200,linked.text)
            account=linked.json()["account_id"]
            job={"request_id":str(uuid4()),"connection_id":str(clay),"account_id":account}
            with patch.object(providers,"start_clay",return_value="run_1") as start:
                self.assertEqual(self.client.post(root+"/enrich",json=job,headers=headers).status_code,200)
                self.assertEqual(self.client.post(root+"/enrich",json=job,headers=headers).status_code,200)
                self.assertEqual(start.call_count,1)
            job["run_id"]="run_1"
            with patch.object(providers,"clay_result",return_value={"domain":"provider.example.test","name":"Provider structural"}) as poll:
                response=self.client.post(root+"/enrich",json=job,headers=headers)
                self.assertEqual(response.status_code,200,response.text)
                self.assertEqual(response.json()["evidence"]["match_status"],"candidate")
                self.assertEqual(self.client.post(root+"/enrich",json=job,headers=headers).status_code,200)
                self.assertEqual(poll.call_count,1)
            fault={**body,"request_id":str(uuid4())}
            with patch.object(providers,"discover",side_effect=providers.ProviderError("Provider transport unavailable")):
                failed=self.client.post(root+"/discover",json=fault,headers=headers)
                self.assertEqual(failed.status_code,502)
            with psycopg.connect(self.owner) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.provider_events WHERE id=%s",(fault["request_id"],)).fetchone()[0],0)
            wrong={**job,"request_id":str(uuid4()),"run_id":"unrelated_run"}
            with patch.object(providers,"clay_result") as poll:
                self.assertIn(self.client.post(root+"/enrich",json=wrong,headers=headers).status_code,(403,404))
                poll.assert_not_called()
            with psycopg.connect(self.owner) as conn:
                conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(provider_source,))
            with patch.object(providers,"discover") as search:
                self.assertEqual(self.client.post(root+"/discover",json=body,headers=headers).status_code,403)
                search.assert_not_called()
            self.assertEqual(self.client.post(root+f"/candidates/{candidate}/review",json={"accept":True},headers=headers).status_code,403)

    def test_00_abm_flow(self):
        from backend import ai_icp
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"ABM structural","EUR")
                for role in ("sales","viewer"): grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","ABM test","isolated test")
                stage=conn.execute("INSERT INTO stp.pipeline_stages(workspace_id,brand_id,code,name,lifecycle,outcome,ordinal) VALUES (%s,%s,'won','Won','customer','won',1) RETURNING id",(self.work,brand)).fetchone()[0]
                accounts=[]
                for i in range(4):
                    account=conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name,industry,employees,country_code) VALUES (%s,%s,%s,%s,'Software',90,'DK') RETURNING id",(self.work,brand,source,f"ABM structural {i}")).fetchone()[0]
                    accounts.append(account)
                    if i<3:
                        conn.execute("INSERT INTO stp.opportunities(workspace_id,brand_id,source_authorization_id,account_id,stage_id,outcome,currency,won_value_minor,closed_at) VALUES (%s,%s,%s,%s,%s,'won','EUR',50,now())",(self.work,brand,source,account,stage))
            root=f"/api/v2/workspaces/{self.work}/brands/{brand}/abm"
            sales=self.login("sales"); viewer=self.login("viewer")
            body={"request_id":str(uuid4()),"source_authorization_id":str(source),"confirm_aggregate_transfer":True}
            suggestion={"industries":["Software"],"countries":["DK"],"employee_bands":["50-199"],"rationale":"Observed cohort.","strategy":"Research accounts."}
            self.assertEqual(self.client.post(root+"/drafts",json=body).status_code,401)
            with patch.object(ai_icp,"generate",return_value=suggestion) as generator:
                self.assertEqual(self.client.post(root+"/drafts",json=body,headers=viewer).status_code,403)
                result=self.client.post(root+"/drafts",json=body,headers=sales)
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(result.json()["status"],"completed",result.text)
                self.assertEqual(generator.call_args.args[0]["won_accounts"],3)
                self.assertEqual(self.client.post(root+"/drafts",json=body,headers=sales).status_code,200)
                self.assertEqual(generator.call_count,1)
                from test_mcp_protocol import call
                mcp_headers={**sales,"MCP-Protocol-Version":"2025-11-25"}
                via_mcp=call(self.client,mcp_headers,"icp_generate_draft",{"workspace_id":str(self.work),"brand_id":str(brand),**body})
                self.assertFalse(via_mcp["isError"],via_mcp)
                self.assertEqual(via_mcp["structuredContent"]["data"]["status"],"completed")
                self.assertEqual(generator.call_count,1)
            draft=result.json()["id"]
            self.assertEqual(self.client.post(root+f"/drafts/{draft}/approve",json={},headers=viewer).status_code,403)
            approved=self.client.post(root+f"/drafts/{draft}/approve",json={},headers=sales)
            self.assertEqual(approved.status_code,200,approved.text)
            profile=approved.json()["id"]
            ranked=self.client.get(root+f"/profiles/{profile}/rank",headers=sales)
            self.assertEqual(ranked.status_code,200,ranked.text)
            self.assertEqual([(r["account_id"],r["score"]) for r in ranked.json()],[(str(accounts[-1]),100)])
            decision={"account_id":str(accounts[-1]),"decision":"approved","rationale":"Reviewed structural fit"}
            self.assertEqual(self.client.post(root+f"/profiles/{profile}/targets",json=decision,headers=viewer).status_code,403)
            reviewed=self.client.post(root+f"/profiles/{profile}/targets",json=decision,headers=sales)
            self.assertEqual(reviewed.status_code,200,reviewed.text)
            self.assertEqual(reviewed.json()["status"],"approved")
            self.assertTrue(reviewed.json()["evidence_ref"].startswith("inline:abm-v1:"))
            self.assertEqual(self.client.post(root+"/drafts",json={**body,"confirm_aggregate_transfer":False},headers=sales).status_code,422)
            failure={**body,"request_id":str(uuid4())}
            with patch.object(ai_icp,"generate",side_effect=ai_icp.AIError("Unavailable")):
                failed=self.client.post(root+"/drafts",json=failure,headers=sales)
                self.assertEqual(failed.status_code,200,failed.text)
                self.assertEqual(failed.json()["status"],"failed")
                self.assertEqual(self.client.post(root+f"/drafts/{failure['request_id']}/approve",json={},headers=sales).status_code,409)
            revision={**body,"request_id":str(uuid4())}
            with patch.object(ai_icp,"generate",return_value=suggestion):
                self.assertEqual(self.client.post(root+"/drafts",json=revision,headers=sales).status_code,200)
            revised=self.client.post(root+f"/drafts/{revision['request_id']}/approve",json={"profile_key":approved.json()["profile_key"]},headers=sales)
            self.assertEqual(revised.status_code,200,revised.text)
            self.assertEqual(revised.json()["version"],2)

    def test_00_outreach_flow(self):
        from backend import ai_outreach,ai_icp
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"Outreach structural","EUR")
                for role in ("sales","viewer"): grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","outreach test","isolated test")
                account=conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name,industry,employees,country_code) VALUES (%s,%s,%s,'Structural company','Software',90,'DK') RETURNING id",(self.work,brand,source)).fetchone()[0]
                contact=conn.execute("INSERT INTO stp.contacts(workspace_id,brand_id,source_authorization_id,account_id,name,email,job_title) VALUES (%s,%s,%s,%s,'Structural contact','structural@example.test','Marketing Manager') RETURNING id",(self.work,brand,source,account)).fetchone()[0]
            root=f"/api/v2/workspaces/{self.work}/brands/{brand}/outreach"
            sales=self.login("sales"); viewer=self.login("viewer")
            body={"request_id":str(uuid4()),"contact_id":str(contact),"channel":"email","tone":"professional","language":"English","objective":"introduction","confirm_context_transfer":True}
            self.assertEqual(self.client.post(root+"/drafts",json=body).status_code,401)
            self.assertEqual(self.client.post(root+"/drafts",json=body,headers=sales).status_code,409)
            self.assertEqual(self.client.get(root+f"/permissions/{contact}",headers=sales).json()["email"]["state"],"unknown")
            permission={"request_id":str(uuid4()),"contact_id":str(contact),"channel":"email","source_authorization_id":str(source),"state":"eligible","evidence_ref":"structural authorization record"}
            self.assertEqual(self.client.post(root+"/permissions",json=permission,headers=viewer).status_code,403)
            self.assertEqual(self.client.post(root+"/permissions",json=permission,headers=sales).status_code,200)
            self.assertEqual(self.client.post(root+"/permissions",json=permission,headers=sales).status_code,200)
            self.assertEqual(self.client.post(root+"/drafts",json=body,headers=viewer).status_code,403)
            self.assertEqual(self.client.post(root+"/drafts",json={**body,"confirm_context_transfer":False},headers=sales).status_code,422)
            model_copy={"subject":"A question for {{COMPANY}}","message":"Hello {{CONTACT}}, may we connect? {{SENDER}}"}
            with patch.object(ai_outreach,"generate",return_value=model_copy) as generator:
                first=self.client.post(root+"/drafts",json=body,headers=sales)
                self.assertEqual(first.status_code,200,first.text)
                self.assertEqual(first.json()["status"],"completed",first.text)
                self.assertNotIn("Structural contact",str(generator.call_args.args[0]))
                self.assertNotIn("structural@example.test",str(generator.call_args.args[0]))
                self.assertEqual(self.client.post(root+"/drafts",json=body,headers=sales).status_code,200)
                self.assertEqual(generator.call_count,1)
                from test_mcp_protocol import call
                mcp_headers={**sales,"MCP-Protocol-Version":"2025-11-25"}
                via_mcp=call(self.client,mcp_headers,"outreach_generate_draft",{"workspace_id":str(self.work),"brand_id":str(brand),**body})
                self.assertFalse(via_mcp["isError"],via_mcp)
                self.assertEqual(via_mcp["structuredContent"]["data"]["status"],"completed")
                self.assertEqual(generator.call_count,1)
            key=first.json()["draft"]["id"]
            self.assertIn("Structural contact",first.json()["draft"]["body"])
            review={"decision":"approved","reason":"Reviewed structural copy"}
            self.assertEqual(self.client.post(root+f"/drafts/{key}/review",json=review,headers=sales).status_code,409)
            edited=self.client.post(root+f"/drafts/{key}/edit",json={"request_id":str(uuid4()),"body":"Subject: A question\n\nHello Structural contact, may we connect? Marketing Team"},headers=sales)
            self.assertEqual(edited.status_code,200,edited.text)
            revision=edited.json()["id"]
            self.assertEqual(edited.json()["revision"],2)
            self.assertEqual(self.client.post(root+f"/drafts/{key}/review",json={"decision":"rejected","reason":"Old"},headers=sales).status_code,409)
            self.assertEqual(self.client.post(root+f"/drafts/{revision}/review",json=review,headers=viewer).status_code,403)
            approved=self.client.post(root+f"/drafts/{revision}/review",json=review,headers=sales)
            self.assertEqual(approved.status_code,200,approved.text)
            self.assertEqual(approved.json()["decision"],"approved")
            # Regeneration keeps the immutable history and requires its own review.
            with patch.object(ai_outreach,"generate",return_value=model_copy):
                generated=self.client.post(root+"/drafts",json={**body,"request_id":str(uuid4()),"previous_draft_id":revision},headers=sales)
                self.assertEqual(generated.status_code,200,generated.text)
                self.assertEqual(generated.json()["draft"]["revision"],3)
            third=generated.json()["draft"]["id"]
            rejected=self.client.post(root+f"/drafts/{third}/review",json={"decision":"rejected","reason":"Revise tone"},headers=sales)
            self.assertEqual(rejected.status_code,200,rejected.text)
            self.assertEqual(rejected.json()["decision"],"rejected")
            queue=self.client.get(root+"/queue",headers=sales).json()
            self.assertEqual({d["queue_status"] for d in queue},{"rejected","superseded"})
            for channel in ("linkedin","whatsapp","call"):
                self.assertEqual(self.client.post(root+"/permissions",json={**permission,"request_id":str(uuid4()),"channel":channel},headers=sales).status_code,200)
                with patch.object(ai_outreach,"generate",return_value={"subject":"","message":"Hello {{CONTACT}}, may we connect?"}):
                    result=self.client.post(root+"/drafts",json={**body,"request_id":str(uuid4()),"channel":channel},headers=sales)
                    self.assertEqual(result.status_code,200,result.text)
                    self.assertEqual(result.json()["draft"]["channel"],channel)
            self.assertEqual(self.client.post(root+"/permissions",json={**permission,"request_id":str(uuid4()),"state":"revoked"},headers=sales).status_code,200)
            self.assertEqual(self.client.post(root+"/drafts",json={**body,"request_id":str(uuid4())},headers=sales).status_code,409)
            after=self.client.get(root+"/queue",headers=sales).json()
            self.assertFalse(next(d for d in after if d["id"]==revision)["permission"]["eligible"])
            with patch.object(ai_outreach,"generate",side_effect=ai_icp.AIError("Unavailable")):
                failed=self.client.post(root+"/drafts",json={**body,"request_id":str(uuid4()),"channel":"call"},headers=sales)
                self.assertEqual(failed.status_code,200,failed.text)
                self.assertEqual(failed.json()["status"],"failed")
            with psycopg.connect(self.owner) as conn:
                expired_contact=conn.execute("INSERT INTO stp.contacts(workspace_id,brand_id,source_authorization_id,account_id,name) VALUES (%s,%s,%s,%s,'Expired structural contact') RETURNING id",(self.work,brand,source,account)).fetchone()[0]
                expired=conn.execute("""INSERT INTO stp.permission_events(workspace_id,brand_id,contact_id,source_authorization_id,channel,state,evidence_ref,occurred_at,expires_at)
                    VALUES (%s,%s,%s,%s,'whatsapp','eligible','expired structural evidence',now()-interval '2 days',now()-interval '1 day') RETURNING id""",(self.work,brand,expired_contact,source)).fetchone()[0]
                conn.execute("INSERT INTO stp.channel_permissions(workspace_id,brand_id,contact_id,channel,current_event_id,state) VALUES (%s,%s,%s,'whatsapp',%s,'eligible')",(self.work,brand,expired_contact,expired))
            expired_state=self.client.get(root+f"/permissions/{expired_contact}",headers=sales).json()["whatsapp"]
            self.assertEqual(expired_state["state"],"eligible")
            self.assertFalse(expired_state["eligible"])
            self.assertEqual(self.client.post(root+"/drafts",json={**body,"request_id":str(uuid4()),"contact_id":str(expired_contact),"channel":"whatsapp"},headers=sales).status_code,409)
            with psycopg.connect(self.owner) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.outreach_dispatches WHERE workspace_id=%s AND brand_id=%s",(self.work,brand)).fetchone()[0],0)

    def test_00_reviewed_handoff_flow(self):
        # Disposable DB structural records and controlled authorization only.
        # No model training, provider call, dispatch, or real company contact occurs.
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"Reviewed handoff structural","EUR")
                for role in ("sales","viewer"):
                    grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","reviewed handoff test","isolated test")
                account=conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name) VALUES (%s,%s,%s,'Structural account') RETURNING id",(self.work,brand,source)).fetchone()[0]
                contact=conn.execute("INSERT INTO stp.contacts(workspace_id,brand_id,source_authorization_id,account_id,name) VALUES (%s,%s,%s,%s,'Structural contact') RETURNING id",(self.work,brand,source,account)).fetchone()[0]
                different=conn.execute("INSERT INTO stp.contacts(workspace_id,brand_id,source_authorization_id,account_id,name) VALUES (%s,%s,%s,%s,'Different structural contact') RETURNING id",(self.work,brand,source,account)).fetchone()[0]

                def draft(conn):
                    return conn.execute("""INSERT INTO stp.outreach_drafts(workspace_id,brand_id,draft_group,revision,contact_id,channel,body,
                         supporting_evidence_ref,author_kind,created_by) VALUES (%s,%s,%s,1,%s,'email',%s,'structural-only','human',%s) RETURNING id""",
                         (self.work,brand,uuid4(),contact,"Subject: Structural review\n\nHello, may we connect? Marketing Team",self.members["owner"])).fetchone()[0]
                first,second=draft(conn),draft(conn)
            base=f"/api/v2/workspaces/{self.work}/brands/{brand}"
            root=base+"/crm"; outbound=base+"/outreach"
            owner,sales,viewer=self.login("owner"),self.login("sales"),self.login("viewer")
            stage=self.client.post(root+"/stages",headers=owner,json={"request_id":str(uuid4()),"code":"lead","name":"Lead","lifecycle":"lead","outcome":"open","ordinal":1})
            self.assertEqual(stage.status_code,201,stage.text)
            def opportunity(contact_id):
                result=self.client.post(root+"/opportunities",headers=owner,json={"request_id":str(uuid4()),
                    "source_authorization_id":str(source),"account_id":str(account),"contact_id":str(contact_id),
                    "stage_id":stage.json()["id"],"currency":"EUR"})
                self.assertEqual(result.status_code,201,result.text)
                return result.json()["id"]
            first_opportunity=opportunity(contact); other_opportunity=opportunity(contact)
            wrong_opportunity=opportunity(different)
            def endpoint(opp):
                return root+f"/opportunities/{opp}/reviewed-handoffs"
            permission={"request_id":str(uuid4()),"contact_id":str(contact),"channel":"email","state":"eligible",
                "source_authorization_id":str(source),"evidence_ref":"isolated structural permission"}
            self.assertEqual(self.client.post(outbound+"/permissions",headers=sales,json=permission).status_code,200)
            body={"request_id":str(uuid4()),"approved_draft_id":str(first),"confirm_link":True,
                  "assigned_to":str(self.members["sales"]),"team":"sales","sla_minutes":60}
            self.assertEqual(self.client.post(endpoint(first_opportunity),json=body).status_code,401)
            self.assertEqual(self.client.post(endpoint(first_opportunity),headers=sales,json=body).status_code,409)
            review={"decision":"approved","reason":"Structural review only"}
            reviewed=self.client.post(outbound+f"/drafts/{first}/review",headers=sales,json=review)
            self.assertEqual(reviewed.status_code,200,reviewed.text)
            self.assertEqual(self.client.post(endpoint(first_opportunity),headers=viewer,json=body).status_code,403)
            self.assertEqual(self.client.post(endpoint(first_opportunity),headers=sales,json={**body,"confirm_link":False}).status_code,422)
            self.assertEqual(self.client.post(endpoint(wrong_opportunity),headers=sales,json=body).status_code,409)
            requested=self.client.post(endpoint(first_opportunity),headers=sales,json=body)
            self.assertEqual(requested.status_code,201,requested.text)
            handoff=requested.json()
            retry=self.client.post(endpoint(first_opportunity),headers=sales,json=body)
            self.assertEqual(retry.status_code,201,retry.text)
            self.assertEqual(retry.json()["id"],handoff["id"])
            self.assertEqual(self.client.post(endpoint(first_opportunity),headers=sales,json={**body,"sla_minutes":120}).status_code,409)
            self.assertEqual(self.client.post(endpoint(other_opportunity),headers=sales,json={**body,"request_id":str(uuid4())}).status_code,409)
            decision={"decision":"accepted","reason":"Structural acceptance"}
            decision_url=root+f"/handoffs/{handoff['id']}/decision"
            self.assertEqual(self.client.post(decision_url,headers=viewer,json=decision).status_code,403)
            accepted=self.client.post(decision_url,headers=sales,json=decision)
            self.assertEqual(accepted.status_code,200,accepted.text)
            self.assertEqual(accepted.json()["state"],"accepted")
            rows=self.client.get(root+"/handoffs",headers=sales).json()
            self.assertEqual(rows[0]["approved_draft_id"],str(first))
            self.assertEqual(rows[0]["review_id"],reviewed.json()["id"])
            # New draft, same authorized contact: revocation, reissuance and supersession block acceptance.
            self.assertEqual(self.client.post(outbound+f"/drafts/{second}/review",headers=sales,json=review).status_code,200)
            second_body={**body,"request_id":str(uuid4()),"approved_draft_id":str(second)}
            next_handoff=self.client.post(endpoint(other_opportunity),headers=sales,json=second_body)
            self.assertEqual(next_handoff.status_code,201,next_handoff.text)
            next_url=root+f"/handoffs/{next_handoff.json()['id']}/decision"
            self.assertEqual(self.client.post(outbound+"/permissions",headers=sales,
                json={**permission,"request_id":str(uuid4()),"state":"revoked"}).status_code,200)
            self.assertEqual(self.client.post(next_url,headers=sales,json=decision).status_code,409)
            self.assertEqual(self.client.post(outbound+"/permissions",headers=sales,
                json={**permission,"request_id":str(uuid4())}).status_code,200)
            self.assertEqual(self.client.post(next_url,headers=sales,json=decision).status_code,409)
            revised=self.client.post(outbound+f"/drafts/{second}/edit",headers=sales,
                 json={"request_id":str(uuid4()),"body":"Subject: Updated structural review\n\nHello, may we connect? Marketing Team"})
            self.assertEqual(revised.status_code,200,revised.text)
            self.assertEqual(self.client.post(next_url,headers=sales,json=decision).status_code,409)
            self.assertEqual(self.client.post(next_url,headers=sales,json={"decision":"cancelled","reason":"Evidence changed"}).status_code,200)
            with psycopg.connect(self.owner) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.handoffs WHERE workspace_id=%s AND brand_id=%s",(self.work,brand)).fetchone()[0],2)
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.outreach_dispatches WHERE workspace_id=%s AND brand_id=%s",(self.work,brand)).fetchone()[0],0)
                self.assertEqual(conn.execute("SELECT owner_id FROM stp.opportunities WHERE workspace_id=%s AND brand_id=%s AND id=%s",(self.work,brand,first_opportunity)).fetchone()[0],self.members["sales"])

    def test_00_retention_and_followup_flow(self):
        from datetime import datetime,timezone,timedelta
        from backend import ai_retention,ai_outreach,ai_icp
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"Retention structural","EUR")
                for role in ("sales","viewer"): grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","retention test","isolated test")
                account=conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name,industry,employees,country_code) VALUES (%s,%s,%s,'Retention structural account','Software',90,'DK') RETURNING id",(self.work,brand,source)).fetchone()[0]
                contact=conn.execute("INSERT INTO stp.contacts(workspace_id,brand_id,source_authorization_id,account_id,name,email,job_title) VALUES (%s,%s,%s,%s,'Retention structural contact','retention@example.test','Marketing Manager') RETURNING id",(self.work,brand,source,account)).fetchone()[0]
            base=f"/api/v2/workspaces/{self.work}/brands/{brand}"
            root=base+"/customer-success"; outreach=base+"/outreach"
            sales=self.login("sales"); viewer=self.login("viewer")
            now=datetime.now(timezone.utc)
            activity={"request_id":str(uuid4()),"source_authorization_id":str(source),"account_id":str(account),"contact_id":str(contact),"event_type":"meeting_held","occurred_at":(now-timedelta(days=5)).isoformat(),"evidence_ref":"structural meeting reference"}
            self.assertEqual(self.client.post(root+"/interactions",json=activity,headers=viewer).status_code,403)
            self.assertEqual(self.client.post(root+"/interactions",json=activity,headers=sales).status_code,200)
            self.assertEqual(self.client.post(root+"/interactions",json=activity,headers=sales).status_code,200)
            self.assertEqual(len(self.client.get(root+f"/interactions/{contact}",headers=sales).json()),1)
            subscription={"request_id":str(uuid4()),"source_authorization_id":str(source),"account_id":str(account),"external_key":"structural-subscription","state":"paused","event_type":"paused","started_at":(now-timedelta(days=80)).isoformat(),"occurred_at":(now-timedelta(days=1)).isoformat(),"evidence_ref":"structural subscription reference"}
            self.assertEqual(self.client.post(root+"/subscriptions",json=subscription,headers=viewer).status_code,403)
            result=self.client.post(root+"/subscriptions",json=subscription,headers=sales)
            self.assertEqual(result.status_code,200,result.text)
            subscription_id=result.json()["id"]
            self.assertEqual(self.client.post(root+"/subscriptions",json=subscription,headers=sales).status_code,200)
            health=self.client.get(root+"/health",headers=sales)
            self.assertEqual(health.status_code,200,health.text)
            self.assertEqual(health.json()[0]["priority"],"high")
            self.assertEqual(health.json()[0]["last_interaction_days"],5)
            request={"request_id":str(uuid4()),"subscription_id":subscription_id,"confirm_context_transfer":True}
            proposal={"action":"investigate_pause","rationale":"Observed pause.","next_steps":"Review customer needs.","due_days":3}
            self.assertEqual(self.client.post(root+"/recommendations",json=request).status_code,401)
            with patch.object(ai_retention,"generate",return_value=proposal) as model:
                self.assertEqual(self.client.post(root+"/recommendations",json=request,headers=viewer).status_code,403)
                generated=self.client.post(root+"/recommendations",json=request,headers=sales)
                self.assertEqual(generated.status_code,200,generated.text)
                self.assertEqual(generated.json()["status"],"completed",generated.text)
                self.assertNotIn("Retention structural",str(model.call_args.args[0]))
                self.assertEqual(self.client.post(root+"/recommendations",json=request,headers=sales).status_code,200)
                self.assertEqual(model.call_count,1)
                from test_mcp_protocol import call
                mcp_headers={**sales,"MCP-Protocol-Version":"2025-11-25"}
                via_mcp=call(self.client,mcp_headers,"retention_generate_draft",{"workspace_id":str(self.work),"brand_id":str(brand),**request})
                self.assertFalse(via_mcp["isError"],via_mcp)
                self.assertEqual(via_mcp["structuredContent"]["data"]["status"],"completed")
                self.assertEqual(model.call_count,1)
            recommendation=generated.json()["id"]
            review={"decision":"approved","reason":"Reviewed observed pause"}
            self.assertEqual(self.client.post(root+f"/recommendations/{recommendation}/review",json=review,headers=viewer).status_code,403)
            approved=self.client.post(root+f"/recommendations/{recommendation}/review",json=review,headers=sales)
            self.assertEqual(approved.status_code,200,approved.text)
            self.assertEqual(approved.json()["details"]["task_id"],recommendation)
            self.assertEqual(self.client.post(root+f"/recommendations/{recommendation}/review",json=review,headers=sales).status_code,200)
            items=self.client.get(root+"/recommendations",headers=sales).json()
            self.assertEqual(items[0]["review"]["task"]["state"],"open")
            self.assertEqual(self.client.post(root+"/recommendations",json={**request,"request_id":str(uuid4()),"confirm_context_transfer":False},headers=sales).status_code,422)
            with patch.object(ai_retention,"generate",side_effect=ai_icp.AIError("Unavailable")):
                fail=self.client.post(root+"/recommendations",json={**request,"request_id":str(uuid4())},headers=sales)
                self.assertEqual(fail.status_code,200,fail.text)
                self.assertEqual(fail.json()["status"],"failed")
            second={**request,"request_id":str(uuid4())}
            with patch.object(ai_retention,"generate",return_value=proposal):
                result=self.client.post(root+"/recommendations",json=second,headers=sales)
                self.assertEqual(result.status_code,200,result.text)
            changed={**subscription,"request_id":str(uuid4()),"subscription_id":subscription_id,"state":"active","event_type":"reactivated","occurred_at":now.isoformat()}
            change=self.client.post(root+"/subscriptions",json=changed,headers=sales)
            self.assertEqual(change.status_code,200,change.text)
            self.assertEqual(self.client.post(root+f"/recommendations/{second['request_id']}/review",json=review,headers=sales).status_code,409)
            self.assertEqual(self.client.post(root+f"/recommendations/{second['request_id']}/review",json={"decision":"rejected","reason":"State changed"},headers=sales).status_code,200)
            permission={"request_id":str(uuid4()),"contact_id":str(contact),"channel":"email","source_authorization_id":str(source),"state":"eligible","evidence_ref":"structural permission"}
            self.assertEqual(self.client.post(outreach+"/permissions",json=permission,headers=sales).status_code,200)
            draft={"request_id":str(uuid4()),"contact_id":str(contact),"channel":"email","tone":"professional","language":"English","objective":"follow-up","confirm_context_transfer":True}
            self.assertEqual(self.client.post(outreach+"/drafts",json=draft,headers=sales).status_code,409)
            self.assertEqual(self.client.post(outreach+"/drafts",json={**draft,"interaction_id":str(uuid4())},headers=sales).status_code,404)
            draft["interaction_id"]=activity["request_id"]
            with patch.object(ai_outreach,"generate",return_value={"subject":"Following up","message":"Hello {{CONTACT}}, following up on our meeting. May we connect?"}) as model:
                result=self.client.post(outreach+"/drafts",json=draft,headers=sales)
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(result.json()["status"],"completed")
                self.assertEqual(model.call_args.args[0]["recorded_interaction"]["type"],"meeting_held")
                self.assertNotIn("Retention structural contact",str(model.call_args.args[0]))
            with psycopg.connect(self.owner) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.tasks WHERE workspace_id=%s AND brand_id=%s",(self.work,brand)).fetchone()[0],1)
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.outreach_dispatches WHERE workspace_id=%s AND brand_id=%s",(self.work,brand)).fetchone()[0],0)

    def test_00_workflow_studio(self):
        from datetime import datetime,timezone,timedelta
        from backend import ai_workflow,ai_icp
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"Workflow structural","EUR")
                for role in ("sales","viewer"): grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","workflow test","isolated test")
                account=conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name,industry,employees,country_code) VALUES (%s,%s,%s,'Workflow structural account','Software',90,'DK') RETURNING id",(self.work,brand,source)).fetchone()[0]
                contact=conn.execute("INSERT INTO stp.contacts(workspace_id,brand_id,source_authorization_id,account_id,name) VALUES (%s,%s,%s,%s,'Workflow structural contact') RETURNING id",(self.work,brand,source,account)).fetchone()[0]
            base=f"/api/v2/workspaces/{self.work}/brands/{brand}"
            root=base+"/workflows"; sales=self.login("sales"); viewer=self.login("viewer")
            activity={"request_id":str(uuid4()),"source_authorization_id":str(source),"account_id":str(account),"contact_id":str(contact),"event_type":"meeting_held","occurred_at":(datetime.now(timezone.utc)-timedelta(days=1)).isoformat(),"evidence_ref":"structural meeting reference"}
            self.assertEqual(self.client.post(base+"/customer-success/interactions",json=activity,headers=sales).status_code,200)
            graph={"nodes":[{"id":"start","kind":"trigger","event_type":"meeting_held"},{"id":"gate","kind":"condition","field":"permission.email","operator":"eq","value":True},{"id":"draft","kind":"ai_draft","channel":"email"},{"id":"review","kind":"human_approval","review_type":"outreach"},{"id":"task","kind":"create_task","task_kind":"review_data"},{"id":"end","kind":"end"}],"edges":[{"source":"start","target":"gate"},{"source":"gate","target":"draft","branch":"true"},{"source":"gate","target":"task","branch":"false"},{"source":"draft","target":"review"},{"source":"review","target":"end"},{"source":"task","target":"end"}]}
            save={"request_id":str(uuid4()),"name":"Structural follow-up","graph":graph}
            self.assertEqual(self.client.post(root+"/versions",json=save).status_code,401)
            self.assertEqual(self.client.post(root+"/versions",json=save,headers=viewer).status_code,403)
            saved=self.client.post(root+"/versions",json=save,headers=sales)
            self.assertEqual(saved.status_code,200,saved.text)
            key=saved.json()["id"]
            self.assertEqual(self.client.post(root+"/versions",json=save,headers=sales).status_code,200)
            self.assertEqual(self.client.post(root+f"/versions/{key}/review",json={"decision":"approved"},headers=sales).status_code,409)
            request={"request_id":str(uuid4()),"trigger_event_id":activity["request_id"]}
            result=self.client.post(root+f"/versions/{key}/dry-run",json=request,headers=sales)
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual(result.json()["state"],"completed")
            self.assertEqual([s["node_key"] for s in result.json()["steps"]],["start","gate","task","end"])
            self.assertTrue(all(not s["side_effect"] for s in result.json()["steps"]))
            self.assertEqual(self.client.post(root+f"/versions/{key}/dry-run",json=request,headers=sales).status_code,200)
            permission={"request_id":str(uuid4()),"contact_id":str(contact),"channel":"email","source_authorization_id":str(source),"state":"eligible","evidence_ref":"structural permission"}
            self.assertEqual(self.client.post(base+"/outreach/permissions",json=permission,headers=sales).status_code,200)
            self.assertEqual(self.client.post(root+f"/versions/{key}/review",json={"decision":"approved"},headers=sales).status_code,409)
            result=self.client.post(root+f"/versions/{key}/dry-run",json={**request,"request_id":str(uuid4())},headers=sales)
            self.assertEqual(result.status_code,200,result.text)
            self.assertEqual([s["node_key"] for s in result.json()["steps"]],["start","gate","draft","review","end"])
            self.assertEqual(self.client.post(root+f"/versions/{key}/review",json={"decision":"approved"},headers=viewer).status_code,403)
            self.assertEqual(self.client.post(root+f"/versions/{key}/review",json={"decision":"approved"},headers=sales).status_code,200)
            revise={**save,"request_id":str(uuid4()),"previous_version_id":key,"name":"Structural revision"}
            revised=self.client.post(root+"/versions",json=revise,headers=sales)
            self.assertEqual(revised.status_code,200,revised.text)
            self.assertEqual(revised.json()["version"],2)
            self.assertEqual(self.client.post(root+f"/versions/{revised.json()['id']}/review",json={"decision":"approved"},headers=sales).status_code,409)
            ai={"request_id":str(uuid4()),"name":"Generated structural workflow","source_authorization_id":str(source),"instruction":"Design a meeting follow-up workflow","confirm_instruction_transfer":True}
            with patch.object(ai_workflow,"generate",return_value=graph) as model:
                result=self.client.post(root+"/generate",json=ai,headers=sales)
                self.assertEqual(result.status_code,200,result.text)
                self.assertEqual(result.json()["status"],"completed",result.text)
                self.assertEqual(result.json()["version"]["ai_run_id"],ai["request_id"])
                self.assertEqual(model.call_args.args[0],ai["instruction"])
                self.assertEqual(self.client.post(root+"/generate",json=ai,headers=sales).status_code,200)
                self.assertEqual(model.call_count,1)
            with patch.object(ai_workflow,"generate",side_effect=ai_icp.AIError("Unavailable")):
                failure=self.client.post(root+"/generate",json={**ai,"request_id":str(uuid4())},headers=sales)
                self.assertEqual(failure.status_code,200,failure.text)
                self.assertEqual(failure.json()["status"],"failed")
            current={**request,"request_id":str(uuid4())}
            revised_key=revised.json()["id"]
            self.assertEqual(self.client.post(root+f"/versions/{revised_key}/dry-run",json=current,headers=sales).status_code,200)
            with psycopg.connect(self.owner) as conn:
                conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(source,))
            self.assertEqual(self.client.post(root+f"/versions/{revised_key}/dry-run",json=current,headers=sales).status_code,403)
            self.assertEqual(self.client.post(root+f"/versions/{revised_key}/review",json={"decision":"approved"},headers=sales).status_code,409)
            self.assertEqual(self.client.get(root+f"/versions/{revised_key}/runs",headers=sales).json(),[])
            with psycopg.connect(self.owner) as conn:
                for table in ("tasks","outreach_drafts","outreach_dispatches"):
                    self.assertEqual(conn.execute(sql.SQL("SELECT count(*) FROM stp.{} WHERE workspace_id=%s AND brand_id=%s").format(sql.Identifier(table)),(self.work,brand)).fetchone()[0],0)

    def test_00_revenue_dashboard(self):
        from datetime import datetime,timezone,timedelta
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            now=datetime.now(timezone.utc);start=(now-timedelta(days=30)).date();end=now.date()
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"Dashboard structural","EUR")
                grant_membership(conn,self.work,"viewer@example.test","viewer",[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","reporting test","isolated test")
                lead=conn.execute("INSERT INTO stp.pipeline_stages(workspace_id,brand_id,code,name,lifecycle,outcome,ordinal) VALUES (%s,%s,'lead','Lead','lead','open',1) RETURNING id",(self.work,brand)).fetchone()[0]
                won=conn.execute("INSERT INTO stp.pipeline_stages(workspace_id,brand_id,code,name,lifecycle,outcome,ordinal) VALUES (%s,%s,'won','Won','customer','won',2) RETURNING id",(self.work,brand)).fetchone()[0]
                lost=conn.execute("INSERT INTO stp.pipeline_stages(workspace_id,brand_id,code,name,lifecycle,outcome,ordinal) VALUES (%s,%s,'lost','Lost','lost','lost',3) RETURNING id",(self.work,brand)).fetchone()[0]
                accounts=[]
                for name,market in (("A","DK"),("B","DE"),("C","DK")):
                    accounts.append(conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name,country_code,created_at) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id",(self.work,brand,source,name,market,now-timedelta(days=25))).fetchone()[0])
                a,b,c=accounts
                campaign=conn.execute("INSERT INTO stp.campaigns(workspace_id,brand_id,source_authorization_id,name,channel) VALUES (%s,%s,%s,'Structural campaign','web') RETURNING id",(self.work,brand,source)).fetchone()[0]
                partner=conn.execute("INSERT INTO stp.partners(workspace_id,brand_id,source_authorization_id,name) VALUES (%s,%s,%s,'Structural partner') RETURNING id",(self.work,brand,source)).fetchone()[0]
                touch=conn.execute("INSERT INTO stp.touchpoints(workspace_id,brand_id,source_authorization_id,account_id,campaign_id,partner_id,external_key,channel,occurred_at) VALUES (%s,%s,%s,%s,%s,%s,'touch-1','web',%s) RETURNING id",(self.work,brand,source,a,campaign,partner,now-timedelta(days=24))).fetchone()[0]
                conn.execute("INSERT INTO stp.touchpoints(workspace_id,brand_id,source_authorization_id,account_id,campaign_id,external_key,channel,occurred_at) VALUES (%s,%s,%s,%s,%s,'touch-2','web',%s)",(self.work,brand,source,a,campaign,now-timedelta(days=23)))
                ids=[]
                for account,stage,outcome,currency,expected,value,first in ((a,won,"won","EUR",150000,150000,touch),(c,lost,"lost","EUR",40000,None,None),(c,lead,"open","EUR",80000,None,None),(b,won,"won","USD",90000,90000,None)):
                    ids.append(conn.execute("""INSERT INTO stp.opportunities(workspace_id,brand_id,account_id,source_authorization_id,stage_id,outcome,currency,expected_value_minor,won_value_minor,created_at,closed_at,first_touch_id)
                        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id""",(self.work,brand,account,source,stage,outcome,currency,expected,value,now-timedelta(days=20),now-timedelta(days=10) if outcome!="open" else None,first)).fetchone()[0])
                for kind,amount,ext in (("payment",100000,"payment"),("refund",10000,"refund"),("invoice",150000,"invoice")):
                    conn.execute("INSERT INTO stp.revenue_events(workspace_id,brand_id,account_id,opportunity_id,source_authorization_id,external_key,kind,amount_minor,currency,occurred_at,evidence_ref) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'EUR',%s,'structural')",(self.work,brand,a,ids[0],source,ext,kind,amount,now-timedelta(days=5)))
                conn.execute("INSERT INTO stp.campaign_spend(workspace_id,brand_id,campaign_id,source_authorization_id,external_key,period_start,period_end,amount_minor,currency) VALUES (%s,%s,%s,%s,'cost-1',%s,%s,30000,'EUR')",(self.work,brand,campaign,source,start,end))
            root=f"/api/v2/workspaces/{self.work}/brands/{brand}/dashboard"
            query=f"?start={start}&end={end}&currency=EUR"; viewer=self.login("viewer")
            self.assertEqual(self.client.get(root+query).status_code,401)
            result=self.client.get(root+query,headers=viewer)
            self.assertEqual(result.status_code,200,result.text)
            m=result.json()["metrics"]
            self.assertEqual((m["booked_won_minor"],m["net_cash_minor"],m["open_pipeline_minor"]),(150000,90000,80000))
            self.assertEqual((m["win_rate_pct"],m["spend_per_first_win_minor"],m["velocity_minor_per_day"]),(50,30000,7500))
            self.assertEqual(result.json()["campaigns"][0]["accounts_touched"],1)
            self.assertEqual(result.json()["campaigns"][0]["booked_return_pct"],400)
            self.assertEqual(result.json()["partners"][0]["wins"],1)
            dk=self.client.get(root+query+"&market=DK",headers=viewer).json()
            self.assertEqual(dk["metrics"]["new_accounts"],2);self.assertIsNone(dk["metrics"]["observed_spend_minor"])
            compare=self.client.get(f"/api/v2/workspaces/{self.work}/dashboard/brands"+query,headers=viewer)
            self.assertEqual(compare.status_code,200,compare.text)
            self.assertEqual({x["id"] for x in compare.json()},{str(self.brand),str(brand)})
            self.assertEqual(self.client.get(f"/api/v2/workspaces/{self.work}/brands/{self.other_brand}/dashboard"+query,headers=viewer).status_code,403)
            with psycopg.connect(self.owner) as conn:
                conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(source,))
            revoked=self.client.get(root+query,headers=viewer).json()
            self.assertEqual(revoked["state"],"awaiting_source")
            self.assertIsNone(revoked["metrics"]["booked_won_minor"])

    def test_00_observed_alerts_and_forecasts(self):
        from datetime import datetime,timezone,timedelta
        from backend.forecast_scenarios import shift
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            now=datetime.now(timezone.utc);latest=shift(now.strftime("%Y-%m"),-1)
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"Intelligence structural","EUR")
                for role in ("sales","viewer"): grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","intelligence test","isolated test")
                account=conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name,country_code,created_at) VALUES (%s,%s,%s,'Intelligence structural account','DK',%s) RETURNING id",(self.work,brand,source,now-timedelta(days=400))).fetchone()[0]
                sub=conn.execute("INSERT INTO stp.subscriptions(workspace_id,brand_id,account_id,source_authorization_id,external_key,state,started_at) VALUES (%s,%s,%s,%s,'sub-1','paused',%s) RETURNING id",(self.work,brand,account,source,now-timedelta(days=380))).fetchone()[0]
                conn.execute("INSERT INTO stp.subscription_events(workspace_id,brand_id,subscription_id,source_authorization_id,external_key,event_type,occurred_at,evidence_ref) VALUES (%s,%s,%s,%s,'pause-1','paused',%s,'structural')",(self.work,brand,sub,source,now-timedelta(days=3)))
                for i in range(12):
                    month=shift(latest,i-11);observed=datetime.fromisoformat(month+"-15T10:00:00+00:00")
                    conn.execute("INSERT INTO stp.revenue_events(workspace_id,brand_id,account_id,subscription_id,source_authorization_id,external_key,kind,amount_minor,currency,occurred_at,evidence_ref) VALUES (%s,%s,%s,%s,%s,%s,'payment',%s,'EUR',%s,'structural')",(self.work,brand,account,sub,source,f"payment-{i}",100000+i*10000,observed))
            root=f"/api/v2/workspaces/{self.work}/brands/{brand}/intelligence"
            sales=self.login("sales");viewer=self.login("viewer")
            self.assertEqual(self.client.get(root+"/alerts").status_code,401)
            self.assertEqual(self.client.post(root+"/alerts/refresh",headers=viewer).status_code,403)
            refresh=self.client.post(root+"/alerts/refresh",headers=sales)
            self.assertEqual(refresh.status_code,200,refresh.text)
            self.assertEqual(refresh.json()["created"],1)
            self.assertEqual(self.client.post(root+"/alerts/refresh",headers=sales).json()["created"],0)
            alerts=self.client.get(root+"/alerts",headers=viewer)
            self.assertEqual(alerts.status_code,200,alerts.text)
            self.assertEqual(alerts.json()[0]["priority"],"high")
            self.assertTrue(alerts.json()[0]["current_signal"])
            key=alerts.json()[0]["id"]
            review={"state":"reviewed","reason":"Reviewed observed pause"}
            self.assertEqual(self.client.post(root+f"/alerts/{key}/review",json=review,headers=viewer).status_code,403)
            reviewed=self.client.post(root+f"/alerts/{key}/review",json=review,headers=sales)
            self.assertEqual(reviewed.status_code,200,reviewed.text)
            self.assertEqual(reviewed.json()["state"],"reviewed")
            self.assertEqual(self.client.post(root+f"/alerts/{key}/review",json={"state":"resolved","reason":"Reviewed evidence"},headers=sales).status_code,200)
            self.assertEqual(self.client.post(root+f"/alerts/{key}/review",json=review,headers=sales).status_code,409)
            forecast=self.client.get(root+"/forecasts?currency=EUR",headers=viewer)
            self.assertEqual(forecast.status_code,200,forecast.text)
            result=forecast.json()["net_cash"]
            self.assertEqual(result["status"],"scenario_available")
            self.assertEqual(result["selected_method"],"linear_trend")
            self.assertEqual([p["estimate_minor"] for p in result["forecast"]],[220000,230000,240000])
            self.assertEqual(forecast.json()["booked_won"]["status"],"awaiting_observations")
            self.assertEqual(self.client.get(root+"/forecasts?currency=USD",headers=viewer).json()["net_cash"]["status"],"awaiting_observations")
            self.assertEqual(self.client.get(root+"/forecasts?currency=EUR&market=DE",headers=viewer).json()["net_cash"]["status"],"awaiting_observations")
            with psycopg.connect(self.owner) as conn:
                conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(source,))
            self.assertEqual(self.client.get(root+"/alerts",headers=viewer).json(),[])
            self.assertEqual(self.client.get(root+"/forecasts?currency=EUR",headers=viewer).json()["net_cash"]["status"],"awaiting_observations")

    def test_00_campaign_optimization(self):
        from datetime import datetime,timezone,timedelta
        from backend import ai_campaign,ai_icp
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            now=datetime.now(timezone.utc);start=(now-timedelta(days=30)).date();end=now.date()
            with psycopg.connect(self.owner) as conn:
                brand=create_brand(conn,self.work,"Campaign optimization structural","EUR")
                for role in ("sales","viewer"): grant_membership(conn,self.work,f"{role}@example.test",role,[self.brand,brand])
                source=authorize_operational_source(conn,self.work,brand,TEST_SOURCE,"owner@example.test","campaign optimization test","isolated test")
                stage=conn.execute("INSERT INTO stp.pipeline_stages(workspace_id,brand_id,code,name,lifecycle,outcome,ordinal) VALUES (%s,%s,'won','Won','customer','won',1) RETURNING id",(self.work,brand)).fetchone()[0]
                campaign=conn.execute("INSERT INTO stp.campaigns(workspace_id,brand_id,source_authorization_id,name,channel) VALUES (%s,%s,%s,'Structural optimization campaign','web') RETURNING id",(self.work,brand,source)).fetchone()[0]
                for i in range(5):
                    account=conn.execute("INSERT INTO stp.accounts(workspace_id,brand_id,source_authorization_id,name,country_code,created_at) VALUES (%s,%s,%s,%s,'DK',%s) RETURNING id",(self.work,brand,source,f"Structural campaign account {i}",now-timedelta(days=25))).fetchone()[0]
                    touch=conn.execute("INSERT INTO stp.touchpoints(workspace_id,brand_id,source_authorization_id,account_id,campaign_id,external_key,channel,occurred_at) VALUES (%s,%s,%s,%s,%s,%s,'web',%s) RETURNING id",(self.work,brand,source,account,campaign,f"touch-{i}",now-timedelta(days=24))).fetchone()[0]
                    if i<2:
                        conn.execute("""INSERT INTO stp.opportunities(workspace_id,brand_id,account_id,source_authorization_id,stage_id,outcome,currency,won_value_minor,created_at,closed_at,first_touch_id)
                            VALUES (%s,%s,%s,%s,%s,'won','EUR',90000,%s,%s,%s)""",(self.work,brand,account,source,stage,now-timedelta(days=20),now-timedelta(days=10),touch))
                conn.execute("INSERT INTO stp.campaign_spend(workspace_id,brand_id,campaign_id,source_authorization_id,external_key,period_start,period_end,amount_minor,currency) VALUES (%s,%s,%s,%s,'cost-1',%s,%s,200000,'EUR')",(self.work,brand,campaign,source,start,end))
            root=f"/api/v2/workspaces/{self.work}/brands/{brand}/campaign-optimization"
            query=f"?start={start}&end={end}&currency=EUR";sales=self.login("sales");viewer=self.login("viewer")
            self.assertEqual(self.client.get(root+"/overview"+query).status_code,401)
            overview=self.client.get(root+"/overview"+query,headers=viewer)
            self.assertEqual(overview.status_code,200,overview.text)
            row=overview.json()["campaigns"][0]
            self.assertEqual((row["accounts_touched"],row["first_touch_wins"],row["booked_return_pct"]),(5,2,-10))
            self.assertIn("review_budget_allocation",row["allowed_actions"])
            self.assertEqual(self.client.get(root+"/overview"+query+"&market=DK",headers=sales).json()["campaigns"][0]["priority"],"evidence_needed")
            body={"request_id":str(uuid4()),"campaign_id":str(campaign),"start":str(start),"end":str(end),"currency":"EUR","confirm_context_transfer":True}
            output={"action":"review_budget_allocation","rationale":"Recorded booked return proxy is negative.","next_steps":"Review attribution and budget allocation.","due_days":3}
            self.assertEqual(self.client.post(root+"/recommendations",json=body,headers=viewer).status_code,403)
            self.assertEqual(self.client.post(root+"/recommendations",json={**body,"confirm_context_transfer":False},headers=sales).status_code,422)
            with patch.object(ai_campaign,"generate",return_value=output) as model:
                generated=self.client.post(root+"/recommendations",json=body,headers=sales)
                self.assertEqual(generated.status_code,200,generated.text)
                self.assertEqual(generated.json()["status"],"completed",generated.text)
                self.assertNotIn("Structural optimization campaign",str(model.call_args.args[0]))
                self.assertNotIn(str(campaign),str(model.call_args.args[0]))
                self.assertEqual(self.client.post(root+"/recommendations",json=body,headers=sales).status_code,200)
                self.assertEqual(model.call_count,1)
            key=generated.json()["id"]
            decision={"decision":"approved","reason":"Reviewed recorded evidence"}
            self.assertEqual(self.client.post(root+f"/recommendations/{key}/review",json=decision,headers=viewer).status_code,403)
            approved=self.client.post(root+f"/recommendations/{key}/review",json=decision,headers=sales)
            self.assertEqual(approved.status_code,200,approved.text)
            self.assertEqual(approved.json()["task_state"],"open")
            self.assertEqual(self.client.post(root+f"/recommendations/{key}/review",json=decision,headers=sales).status_code,200)
            done=self.client.post(root+f"/recommendations/{key}/finish",json={"state":"completed"},headers=sales)
            self.assertEqual(done.status_code,200,done.text)
            self.assertEqual(done.json()["task_state"],"completed")
            self.assertEqual(self.client.post(root+f"/recommendations/{key}/finish",json={"state":"cancelled"},headers=sales).status_code,409)
            second={**body,"request_id":str(uuid4())}
            with patch.object(ai_campaign,"generate",return_value=output):
                self.assertEqual(self.client.post(root+"/recommendations",json=second,headers=sales).status_code,200)
            with psycopg.connect(self.owner) as conn:
                conn.execute("INSERT INTO stp.campaign_spend(workspace_id,brand_id,campaign_id,source_authorization_id,external_key,period_start,period_end,amount_minor,currency) VALUES (%s,%s,%s,%s,'cost-2',%s,%s,10000,'EUR')",(self.work,brand,campaign,source,start,end))
            self.assertEqual(self.client.post(root+f"/recommendations/{second['request_id']}/review",json=decision,headers=sales).status_code,409)
            rejected=self.client.post(root+f"/recommendations/{second['request_id']}/review",json={"decision":"rejected","reason":"Evidence changed"},headers=sales)
            self.assertEqual(rejected.status_code,200,rejected.text)
            self.assertIsNone(rejected.json()["task_state"])
            with patch.object(ai_campaign,"generate",side_effect=ai_icp.AIError("Unavailable")):
                fail=self.client.post(root+"/recommendations",json={**body,"request_id":str(uuid4())},headers=sales)
                self.assertEqual(fail.status_code,200,fail.text)
                self.assertEqual(fail.json()["status"],"failed")
            with psycopg.connect(self.owner) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.outreach_dispatches WHERE workspace_id=%s AND brand_id=%s",(self.work,brand)).fetchone()[0],0)
                conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(source,))
            self.assertEqual(self.client.get(root+"/recommendations",headers=viewer).json(),[])
            self.assertEqual(self.client.get(root+"/overview"+query,headers=viewer).json()["campaigns"],[])

    def login(self,role):
        result=self.client.post("/api/v2/auth/login",json={"email":f"{role}@example.test","password":PW})
        self.assertEqual(result.status_code,200)
        return {"Authorization":"Bearer "+result.json()["access_token"]}

    def post(self,path,body,headers):
        return self.client.post(self.root+path,json=body,headers=headers)
    def get(self,path,headers):
        return self.client.get(self.root+path,headers=headers)
    def stage(self,headers,code,lifecycle,outcome,ordinal):
        result=self.post("/stages",{"request_id":str(uuid4()),"code":code,"name":code,"lifecycle":lifecycle,"outcome":outcome,"ordinal":ordinal},headers)
        self.assertEqual(result.status_code,201,result.text)
        return result.json()["id"]

    def test_01_policy_and_scope_denials(self):
        owner=self.login("owner"); viewer=self.login("viewer"); marketing=self.login("marketing")
        body={"request_id":str(uuid4()),"source_authorization_id":str(self.source),"name":"Probe account"}
        self.assertEqual(self.post("/accounts",body,owner).status_code,403)
        self.assertEqual(self.get("/sources",owner).json(),[])
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            self.assertEqual(self.post("/accounts",body,viewer).status_code,403)
            self.assertEqual(self.client.get(f"/api/v2/workspaces/{self.other_work}/brands/{self.foreign_brand}/crm/accounts",headers=owner).status_code,403)
            self.assertEqual(self.client.get(f"/api/v2/workspaces/{self.work}/brands/{self.other_brand}/crm/accounts",headers=marketing).status_code,403)
            self.assertEqual(self.post("/stages",{"request_id":str(uuid4()),"code":"forbidden","name":"Forbidden","lifecycle":"lead","outcome":"open","ordinal":0},marketing).status_code,403)
        with psycopg.connect(self.owner) as conn:
            with self.assertRaises(EligibilityError):
                authorize_operational_source(conn,self.work,self.brand,"authorized_company_data","owner@example.test","test","test")

    def test_02_account_contact_pipeline_and_handoff(self):
        owner=self.login("owner"); sales=self.login("sales"); viewer=self.login("viewer")
        with patch.object(EligibilityGuard,"authorize_source",temporary_source):
            self.assertEqual(len(self.get("/sources",owner).json()),1)
            lead=self.stage(owner,"lead","lead","open",1); sql_stage=self.stage(owner,"sql","sql","open",2)
            won=self.stage(owner,"won","customer","won",3)
            acc={"request_id":str(uuid4()),"source_authorization_id":str(self.source),"name":"Structural account","domain":"example.test"}
            res=self.post("/accounts",acc,owner); self.assertEqual(res.status_code,201,res.text); account=res.json()["id"]
            self.assertEqual(self.post("/accounts",acc,owner).json()["id"],account)
            changed={**acc,"name":"Updated structural account"}
            self.assertEqual(self.client.put(self.root+"/accounts/"+account,json=changed,headers=owner).status_code,200)
            duplicate={**acc,"request_id":str(uuid4())}
            self.assertEqual(self.post("/accounts",duplicate,owner).status_code,409)
            contact={"request_id":str(uuid4()),"source_authorization_id":str(self.source),"account_id":account,"name":"Structural contact","email":"probe@example.test"}
            res=self.post("/contacts",contact,owner); self.assertEqual(res.status_code,201,res.text); contact_id=res.json()["id"]
            self.assertEqual(len(self.get("/accounts",viewer).json()),1)
            deal={"request_id":str(uuid4()),"source_authorization_id":str(self.source),"account_id":account,"contact_id":contact_id,
                  "stage_id":lead,"currency":"EUR","expected_value_minor":100}
            res=self.post("/opportunities",deal,owner); self.assertEqual(res.status_code,201,res.text); opportunity=res.json()["id"]
            missing={**deal,"request_id":str(uuid4()),"stage_id":str(uuid4())}
            self.assertEqual(self.post("/opportunities",missing,owner).status_code,404)
            move={"request_id":str(uuid4()),"previous_stage_id":lead,"next_stage_id":sql_stage,"reason":"Structural review"}
            res=self.post(f"/opportunities/{opportunity}/transition",move,owner); self.assertEqual(res.status_code,200,res.text)
            self.assertEqual(res.json()["stage_id"],sql_stage)
            self.assertEqual(self.post(f"/opportunities/{opportunity}/transition",move,owner).status_code,409)
            request={"request_id":str(uuid4()),"assigned_to":str(self.members["sales"]),"team":"sales","sla_minutes":60}
            res=self.post(f"/opportunities/{opportunity}/handoffs",request,owner); self.assertEqual(res.status_code,201,res.text); handoff=res.json()["id"]
            self.assertEqual(self.post(f"/handoffs/{handoff}/decision",{"decision":"accepted","reason":"Structural acceptance"},self.login("marketing")).status_code,403)
            res=self.post(f"/handoffs/{handoff}/decision",{"decision":"accepted","reason":"Structural acceptance"},sales)
            self.assertEqual(res.status_code,200,res.text)
            self.assertEqual(self.get("/opportunities",owner).json()[0]["owner_id"],str(self.members["sales"]))
            close={"request_id":str(uuid4()),"previous_stage_id":sql_stage,"next_stage_id":won,"reason":"Structural closing","won_value_minor":100}
            res=self.post(f"/opportunities/{opportunity}/transition",close,owner)
            self.assertEqual(res.status_code,200,res.text); self.assertEqual(res.json()["outcome"],"won")
            self.assertEqual(len(self.get("/history",owner).json()),2)
            self.assertEqual(len(self.get("/activity",owner).json()),3)
            self.assertEqual(len(self.get("/handoffs",owner).json()),1)
            import_body={"request_id":str(uuid4()),"source_authorization_id":str(self.source),"file_id":"accounts",
                         "file_sha256":TEST_INPUTS["accounts"]["sha256"]}
            result=self.post("/imports/accounts",import_body,owner)
            self.assertEqual(result.status_code,201,result.text)
            self.assertEqual(result.json()["accepted_rows"],2)
            self.assertEqual(self.post("/imports/accounts",import_body,owner).json()["id"],result.json()["id"])
            self.assertEqual(self.post("/imports/accounts",{**import_body,"request_id":str(uuid4()),"file_sha256":"0"*64},owner).status_code,403)
            invalid={**import_body,"request_id":str(uuid4()),"file_id":"invalid","file_sha256":TEST_INPUTS["invalid"]["sha256"]}
            self.assertEqual(self.post("/imports/accounts",invalid,owner).status_code,409)
            self.assertEqual(len(self.get("/accounts",owner).json()),3)
            with psycopg.connect(self.owner) as conn:
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.import_jobs").fetchone()[0],1)
                self.assertEqual(conn.execute("SELECT count(*) FROM stp.opportunities WHERE workspace_id=%s AND brand_id=%s",(self.work,self.brand)).fetchone()[0],1)
                self.assertGreaterEqual(conn.execute("SELECT count(*) FROM stp.audit_events").fetchone()[0],9)
                conn.execute("UPDATE stp.source_authorizations SET status='revoked' WHERE id=%s",(self.source,))
            self.assertEqual(self.get("/sources",owner).json(),[])
            self.assertEqual(self.post("/accounts",{**acc,"request_id":str(uuid4())},owner).status_code,403)


if __name__=="__main__":
    unittest.main()
