"""Provision an isolated local portfolio owner and approved research workspaces."""
import json
import os
from pathlib import Path
import secrets

import psycopg
from psycopg.conninfo import conninfo_to_dict
from backend import auth, provision

ROOT=Path(__file__).resolve().parents[1]
CREDENTIALS=ROOT/"data/processed/local-portfolio/credentials.json"
EMAIL="portfolio@localhost.test"
ORG="Signal to Pipeline local portfolio"
OPERATIONAL="Local CRM — awaiting authorized data"
BRAND="Local review"
RESEARCH={
    "Olist marketplace research":["olist_funnel","olist_ecommerce"],
    "Bank campaign research":["uci_bank_marketing"],
    "Shopper conversion research":["uci_online_shoppers"],
    "Telecom churn research":["uci_iranian_churn"],
    "KKBox restricted readiness":["kkbox"],
    "Consumer complaint research":["cfpb_complaint_text"],
    "SMS screening research":["uci_sms_spam"]
}


def require_loopback_dsn(dsn):
    if not dsn:
        raise ValueError("A local database connection is required")
    parsed=conninfo_to_dict(dsn)
    loopback={"127.0.0.1","localhost","::1"}
    if parsed.get("host") not in loopback or (parsed.get("hostaddr") and parsed["hostaddr"] not in loopback):
        raise ValueError("A loopback database connection is required")
    return dsn


def local_dsn():
    return require_loopback_dsn(os.environ.get("STP_MIGRATION_DATABASE_URL"))


def credentials(conn):
    existing=conn.execute("SELECT user_id,password_hash,active FROM stp.auth_credentials WHERE email=%s",(EMAIL,)).fetchone()
    if CREDENTIALS.exists():
        private=json.loads(CREDENTIALS.read_text(encoding="utf-8"))
        if private.get("email")!=EMAIL or not isinstance(private.get("password"),str):
            raise ValueError("Local portfolio credential file is invalid")
        if existing and (not existing[2] or not auth.verify_password(private["password"],existing[1])):
            raise ValueError("Existing local portfolio credentials differ; no account was changed")
    else:
        if existing:
            raise ValueError("Existing local portfolio account has no matching local credential file")
        CREDENTIALS.parent.mkdir(parents=True,exist_ok=True)
        private={"email":EMAIL,"password":secrets.token_urlsafe(27)}
        fd=os.open(CREDENTIALS,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,"w",encoding="utf-8") as file:
            json.dump(private,file,indent=2)
            file.write("\n")
    return existing[0] if existing else provision.create_user(conn,EMAIL,private["password"])


def workspace(conn,user,organization,name):
    return conn.execute("""SELECT w.id FROM stp.workspaces w JOIN stp.workspace_members m ON m.workspace_id=w.id
        WHERE w.organization_id=%s AND w.name=%s AND m.user_id=%s AND m.role='owner' AND m.active""",
        (organization,name,user)).fetchone()


def setup():
    with psycopg.connect(local_dsn()) as conn:
        conn.execute("SELECT pg_advisory_xact_lock(hashtext('stp-local-portfolio'))")
        user=credentials(conn)
        current=conn.execute("""SELECT w.organization_id,w.id FROM stp.workspaces w
            JOIN stp.organizations o ON o.id=w.organization_id JOIN stp.workspace_members m ON m.workspace_id=w.id
            WHERE o.name=%s AND w.name=%s AND m.user_id=%s AND m.role='owner' AND m.active""",(ORG,OPERATIONAL,user)).fetchone()
        organization,operational=current or provision.create_company(conn,ORG,OPERATIONAL,EMAIL)
        if not conn.execute("SELECT 1 FROM stp.brands WHERE workspace_id=%s AND name=%s",(operational,BRAND)).fetchone():
            provision.create_brand(conn,operational,BRAND,"EUR")
        for name,sources in RESEARCH.items():
            existing=workspace(conn,user,organization,name)
            work=existing[0] if existing else provision.create_benchmark_workspace(conn,organization,name,user,sources[0])
            for source in sources:
                # A previous revocation remains effective; reruns never reinstate it.
                grant=conn.execute("SELECT 1 FROM stp.source_authorizations WHERE workspace_id=%s AND source_id=%s AND mode='benchmark'",(work,source)).fetchone()
                if not grant:
                    provision.authorize_benchmark(conn,work,source,EMAIL,"Private local educational portfolio research",
                                                  "Reviewed source registry and audit documentation")
        counts=conn.execute("""SELECT count(*) FILTER(WHERE mode='benchmark'),count(*) FILTER(WHERE mode='operational')
            FROM stp.workspaces WHERE organization_id=%s""",(organization,)).fetchone()
        return {"benchmark_workspaces":counts[0],"operational_workspaces":counts[1],
                "credentials_file":str(CREDENTIALS.relative_to(ROOT))}


if __name__=="__main__":
    print(json.dumps(setup(),indent=2))
