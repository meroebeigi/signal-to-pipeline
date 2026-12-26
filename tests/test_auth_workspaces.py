"""Native authentication integration using a disposable database, never live company data."""
import os
import unittest
from uuid import uuid4

import psycopg
from psycopg import sql
from psycopg.conninfo import conninfo_to_dict, make_conninfo
from fastapi.testclient import TestClient

from backend.auth import hash_password, verify_password, token_hash
from backend.main import create_app
from backend.migrate import migrate
from backend.provision import create_user, create_company, create_workspace, create_brand, grant_membership, deactivate_membership, user_id

OWNER = os.environ.get("STP_MIGRATION_DATABASE_URL")
RUNTIME = os.environ.get("STP_DATABASE_URL")
PASSWORD = "structural-test-password-2026"


class AuthUnitTests(unittest.TestCase):
    def test_password_hash_salted_and_verified(self):
        first, second = hash_password(PASSWORD), hash_password(PASSWORD)
        self.assertNotEqual(first,second)
        self.assertTrue(verify_password(PASSWORD,first))
        self.assertFalse(verify_password("incorrect",first))
        self.assertFalse(verify_password(PASSWORD,"malformed"))

    def test_unauthenticated_routes_and_redacted_validation(self):
        client=TestClient(create_app(""))
        work,brand=uuid4(),uuid4()
        for path in ["/auth/me","/workspaces",f"/workspaces/{work}",f"/workspaces/{work}/brands",
                     f"/workspaces/{work}/brands/{brand}/permissions"]:
            self.assertEqual(client.get("/api/v2"+path).status_code,401)
        value="sensitive-input-this-should-never-appear"
        response=client.post("/api/v2/auth/login",json={"email":"", "password":value})
        self.assertEqual(response.status_code,422)
        self.assertNotIn(value,response.text)


@unittest.skipUnless(OWNER and RUNTIME,"Native PostgreSQL integration DSNs not configured")
class AuthIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.name="stp_auth_test_"+uuid4().hex
        admin=conninfo_to_dict(OWNER); admin["dbname"]="postgres"
        cls.admin=make_conninfo(**admin)
        with psycopg.connect(cls.admin,autocommit=True) as conn:
            conn.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(cls.name)))
        owner=conninfo_to_dict(OWNER); owner["dbname"]=cls.name
        runtime=conninfo_to_dict(RUNTIME); runtime["dbname"]=cls.name
        cls.owner=make_conninfo(**owner); cls.runtime=make_conninfo(**runtime)
        try:
            migrate(cls.owner)
            with psycopg.connect(cls.owner) as conn:
                for role in ["owner","other","admin","marketing","sales","partnerships","revops","analyst","viewer","service","locked","expired","inactive"]:
                    create_user(conn,f"{role}@example.test",PASSWORD)
                cls.org_a,cls.work_a=create_company(conn,"Structural A","Workspace A","owner@example.test")
                cls.org_b,cls.work_b=create_company(conn,"Structural B","Workspace B","other@example.test")
                cls.work_second=create_workspace(conn,cls.org_a,"Second workspace",user_id(conn,"owner@example.test"))
                cls.brand_a=create_brand(conn,cls.work_a,"Brand A","EUR")
                cls.brand_a2=create_brand(conn,cls.work_a,"Brand A2","DKK")
                cls.brand_b=create_brand(conn,cls.work_b,"Brand B","EUR")
                cls.inactive_brand=create_brand(conn,cls.work_a,"Disabled","EUR")
                conn.execute("UPDATE stp.brands SET active=false WHERE workspace_id=%s AND id=%s",(cls.work_a,cls.inactive_brand))
                for role in ["admin","marketing","sales","partnerships","revops","analyst","viewer","service"]:
                    grant_membership(conn,cls.work_a,f"{role}@example.test",role,[cls.brand_a])
                grant_membership(conn,cls.work_b,"marketing@example.test","viewer",[cls.brand_b])
                grant_membership(conn,cls.work_a,"inactive@example.test","viewer",[cls.brand_a])
            cls.client=TestClient(create_app(cls.runtime))
        except BaseException:
            cls.tearDownClass()
            raise

    @classmethod
    def tearDownClass(cls):
        if cls.name.startswith("stp_auth_test_") and len(cls.name)==len("stp_auth_test_")+32:
            with psycopg.connect(cls.admin,autocommit=True) as conn:
                conn.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(sql.Identifier(cls.name)))

    def login(self,role):
        response=self.client.post("/api/v2/auth/login",json={"email":f"{role}@example.test","password":PASSWORD})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.headers["cache-control"],"no-store")
        return {"Authorization":"Bearer "+response.json()["access_token"]}

    def request(self,path,role=None,headers=None):
        return self.client.get("/api/v2"+path,headers=headers or self.login(role))

    def test_login_me_logout_and_forged_token(self):
        headers=self.login("owner")
        response=self.request("/auth/me",headers=headers)
        self.assertEqual(response.json()["email"],"owner@example.test")
        raw=headers["Authorization"][7:]
        with psycopg.connect(self.owner) as conn:
            self.assertEqual(conn.execute("SELECT count(*) FROM stp.auth_sessions WHERE token_hash=%s",(token_hash(raw),)).fetchone()[0],1)
            self.assertEqual(conn.execute("SELECT count(*) FROM stp.auth_sessions WHERE token_hash::text=%s",(raw,)).fetchone()[0],0)
        self.assertEqual(self.client.post("/api/v2/auth/logout",headers=headers).status_code,204)
        self.assertEqual(self.request("/auth/me",headers=headers).status_code,401)
        self.assertEqual(self.request("/auth/me",headers={"Authorization":"Bearer "+"a"*43}).status_code,401)

    def test_generic_login_failure_and_lockout(self):
        for email in ["nonexistent@example.test","locked@example.test"]:
            response=self.client.post("/api/v2/auth/login",json={"email":email,"password":"incorrect"})
            self.assertEqual(response.status_code,401)
            self.assertEqual(response.json(),{"detail":"Invalid credentials or session"})
        for _ in range(4):
            self.assertEqual(self.client.post("/api/v2/auth/login",json={"email":"locked@example.test","password":"incorrect"}).status_code,401)
        self.assertEqual(self.client.post("/api/v2/auth/login",json={"email":"locked@example.test","password":PASSWORD}).status_code,401)
        with psycopg.connect(self.owner) as conn:
            locked=conn.execute("SELECT failed_attempts,locked_until>now() FROM stp.auth_credentials WHERE email='locked@example.test'").fetchone()
            self.assertEqual(locked,(5,True))
            conn.execute("UPDATE stp.auth_credentials SET locked_until=now()-interval '1 minute' WHERE email='locked@example.test'")
        self.login("locked")

    def test_expired_session_and_disabled_account(self):
        headers=self.login("expired")
        with psycopg.connect(self.owner) as conn:
            conn.execute("UPDATE stp.auth_sessions SET created_at=now()-interval '9 hours',expires_at=now()-interval '1 hour' WHERE token_hash=%s",
                         (token_hash(headers["Authorization"][7:]),))
        self.assertEqual(self.request("/auth/me",headers=headers).status_code,401)
        headers=self.login("inactive")
        with psycopg.connect(self.owner) as conn:
            conn.execute("UPDATE stp.auth_credentials SET active=false WHERE email='inactive@example.test'")
        self.assertEqual(self.request("/auth/me",headers=headers).status_code,401)

    def test_multi_company_workspaces_and_identity_isolation(self):
        marketing=self.login("marketing")
        result=self.request("/workspaces",headers=marketing)
        self.assertEqual({row["id"]:row["role"] for row in result.json()},
                         {str(self.work_a):"marketing",str(self.work_b):"viewer"})
        self.assertEqual(self.request(f"/workspaces/{self.work_second}",headers=marketing).status_code,403)
        owner=self.login("owner")
        self.assertEqual({row["id"] for row in self.request("/workspaces",headers=owner).json()},
                         {str(self.work_a),str(self.work_second)})
        spoof={**marketing,"X-Actor-ID":str(self.work_second),"X-Workspace-ID":str(self.work_second)}
        self.assertEqual(self.request(f"/workspaces/{self.work_second}",headers=spoof).status_code,403)

    def test_brand_selection_and_cross_company_denial(self):
        result=self.request(f"/workspaces/{self.work_a}/brands","marketing")
        self.assertEqual({r["id"] for r in result.json()},{str(self.brand_a)})
        for role in ("owner","admin"):
            result=self.request(f"/workspaces/{self.work_a}/brands",role)
            self.assertEqual({r["id"] for r in result.json()},{str(self.brand_a),str(self.brand_a2)})
        self.assertEqual(self.request(f"/workspaces/{self.work_a}/brands/{self.brand_a2}/permissions","marketing").status_code,403)
        self.assertEqual(self.request(f"/workspaces/{self.work_a}/brands/{self.brand_b}/permissions","owner").status_code,403)
        self.assertEqual(self.request(f"/workspaces/{self.work_a}/brands/{self.inactive_brand}/permissions","owner").status_code,403)
        self.assertEqual(self.request(f"/workspaces/{self.work_b}/brands","owner").status_code,403)

    def test_all_role_capabilities_follow_sql_policies(self):
        for role in ["owner","admin","marketing","sales","partnerships","revops","analyst","viewer","service"]:
            with self.subTest(role=role):
                response=self.request(f"/workspaces/{self.work_a}/brands/{self.brand_a}/permissions",role)
                self.assertEqual(response.status_code,200,response.text)
                data=response.json()
                self.assertEqual(data["role"],role)
                self.assertTrue(data["can_read"])
                self.assertEqual(data["can_write"],role not in ("analyst","viewer"))
                self.assertEqual(data["can_review"],role not in ("analyst","viewer","service"))

    def test_membership_revocation_is_immediate(self):
        headers=self.login("partnerships")
        self.assertEqual(self.request(f"/workspaces/{self.work_a}",headers=headers).status_code,200)
        with psycopg.connect(self.owner) as conn:
            deactivate_membership(conn,self.work_a,"partnerships@example.test")
        self.assertEqual(self.request(f"/workspaces/{self.work_a}",headers=headers).status_code,403)
        with psycopg.connect(self.owner) as conn:
            grant_membership(conn,self.work_a,"partnerships@example.test","partnerships",[self.brand_a])

    def test_private_auth_tables_and_invalid_grant_denied(self):
        from backend.database import runtime_connection, DatabaseUnavailable
        with self.assertRaises(DatabaseUnavailable):
            with runtime_connection(self.runtime) as conn:
                conn.execute("SELECT password_hash FROM stp.auth_credentials")
        with psycopg.connect(self.owner) as conn:
            with self.assertRaises(ValueError):
                grant_membership(conn,self.work_a,"marketing@example.test","viewer",[self.brand_b])
            with self.assertRaises(ValueError):
                deactivate_membership(conn,self.work_a,"owner@example.test")
            with self.assertRaises(ValueError):
                grant_membership(conn,self.work_a,"owner@example.test","viewer")


if __name__=="__main__":
    unittest.main()
