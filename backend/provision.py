"""Trusted operator commands for local identity, company and membership provisioning."""
import argparse
import getpass
import os
from uuid import UUID

import psycopg
from analysis.v2.eligibility import EligibilityGuard
from backend.auth import hash_password, normalize_email

ROLES = ("owner", "admin", "marketing", "sales", "partnerships", "revops", "analyst", "viewer", "service")


def create_user(conn, email, password):
    email = normalize_email(email)
    encoded = hash_password(password)
    user = conn.execute("INSERT INTO stp.app_users(identity_subject) VALUES (%s) RETURNING id",
                        ("local:" + email,)).fetchone()[0]
    conn.execute("INSERT INTO stp.auth_credentials(user_id,email,password_hash) VALUES (%s,%s,%s)",
                 (user, email, encoded))
    return user


def user_id(conn, email):
    row = conn.execute("SELECT user_id FROM stp.auth_credentials WHERE email=%s AND active",
                       (normalize_email(email),)).fetchone()
    if row is None:
        raise ValueError("Active local user not found")
    return row[0]


def create_company(conn, company, workspace, owner_email):
    if not company.strip() or not workspace.strip():
        raise ValueError("Company and workspace names are required")
    owner = user_id(conn, owner_email)
    org = conn.execute("INSERT INTO stp.organizations(name) VALUES (%s) RETURNING id", (company.strip(),)).fetchone()[0]
    work = create_workspace(conn, org, workspace, owner)
    return org, work


def create_workspace(conn, organization, name, owner):
    if not name.strip():
        raise ValueError("Workspace name is required")
    work = conn.execute("""INSERT INTO stp.workspaces(organization_id,name,mode,context_key)
        VALUES (%s,%s,'operational','company') RETURNING id""", (organization,name.strip())).fetchone()[0]
    conn.execute("INSERT INTO stp.workspace_members(workspace_id,user_id,role) VALUES (%s,%s,'owner')",
                 (work,owner))
    return work


def create_brand(conn, workspace, name, currency):
    if not name.strip() or len(currency) != 3 or not currency.isascii() or not currency.isalpha():
        raise ValueError("Brand name and three-letter currency required")
    return conn.execute("""INSERT INTO stp.brands(workspace_id,name,default_currency)
        VALUES (%s,%s,%s) RETURNING id""",(workspace,name.strip(),currency.upper())).fetchone()[0]


def grant_membership(conn, workspace, email, role, brand_ids=()):
    if role not in ROLES:
        raise ValueError("Unknown role")
    actor = user_id(conn,email)
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(str(workspace),))
    prior = conn.execute("SELECT role FROM stp.workspace_members WHERE workspace_id=%s AND user_id=%s",
                         (workspace,actor)).fetchone()
    if prior and prior[0]=="owner" and role!="owner":
        raise ValueError("Owner downgrade requires a separate ownership transfer")
    brand_ids=list(dict.fromkeys(brand_ids))
    for brand in brand_ids:
        if conn.execute("SELECT 1 FROM stp.brands WHERE workspace_id=%s AND id=%s AND active",
                        (workspace,brand)).fetchone() is None:
            raise ValueError("Brand does not belong to this workspace or is inactive")
    conn.execute("""INSERT INTO stp.workspace_members(workspace_id,user_id,role,active) VALUES (%s,%s,%s,true)
        ON CONFLICT(workspace_id,user_id) DO UPDATE SET role=EXCLUDED.role,active=true""",(workspace,actor,role))
    conn.execute("DELETE FROM stp.brand_members WHERE workspace_id=%s AND user_id=%s",(workspace,actor))
    for brand in brand_ids:
        conn.execute("INSERT INTO stp.brand_members(workspace_id,brand_id,user_id) VALUES (%s,%s,%s)",
                     (workspace,brand,actor))
    return actor


def deactivate_membership(conn, workspace, email):
    actor=user_id(conn,email)
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(str(workspace),))
    row=conn.execute("SELECT role FROM stp.workspace_members WHERE workspace_id=%s AND user_id=%s",
                     (workspace,actor)).fetchone()
    if row is None or row[0]=="owner":
        raise ValueError("Membership unavailable or protected owner")
    conn.execute("UPDATE stp.workspace_members SET active=false WHERE workspace_id=%s AND user_id=%s",
                 (workspace,actor))


def authorize_operational_source(conn, workspace, brand, source_id, admin_email, purpose, evidence_ref):
    source = EligibilityGuard().authorize_source(source_id, "operational")
    actor = user_id(conn, admin_email)
    membership = conn.execute("""SELECT 1 FROM stp.workspace_members m JOIN stp.brands b ON b.workspace_id=m.workspace_id
        WHERE m.workspace_id=%s AND m.user_id=%s AND m.active AND m.role IN ('owner','admin')
        AND b.id=%s AND b.active""", (workspace,actor,brand)).fetchone()
    if not membership or not purpose.strip() or not evidence_ref.strip():
        raise ValueError("Brand administrator, purpose and documented evidence required")
    if source.get("join_context")!="company":
        raise ValueError("Approved operational source must use company context")
    conn.execute("""INSERT INTO stp.source_catalog(source_id,mode,context_key,eligibility,publisher,source_uri,license_terms,audit_reference)
        VALUES (%s,'operational','company','approved',%s,%s,%s,%s)
        ON CONFLICT(source_id,mode) DO NOTHING""",
        (source_id,source["publisher"],source["source"],source["publisher_license"],source["audit_document"]))
    for file_id,record in source.get("audited_inputs",{}).items():
        EligibilityGuard().inspect_file(source_id,file_id,"operational")
        conn.execute("""INSERT INTO stp.source_files(source_id,mode,file_id,content_sha256,bytes,storage_ref)
            VALUES (%s,'operational',%s,%s,%s,%s) ON CONFLICT DO NOTHING""",
            (source_id,file_id,record["sha256"],record["bytes"],"data/"+record["path"]))
    return conn.execute("""INSERT INTO stp.source_authorizations(workspace_id,brand_id,mode,context_key,source_id,
        status,purpose,evidence_ref,authorized_by,valid_from)
        VALUES (%s,%s,'operational','company',%s,'active',%s,%s,%s,now()) RETURNING id""",
        (workspace,brand,source_id,purpose.strip(),evidence_ref.strip(),actor)).fetchone()[0]


def create_benchmark_workspace(conn, organization, name, owner, source_id):
    EligibilityGuard().authorize_source(source_id,"benchmark")
    context=conn.execute("SELECT context_key FROM stp.source_catalog WHERE source_id=%s AND mode='benchmark' AND eligibility='approved'",(source_id,)).fetchone()
    if not context or not name.strip():
        raise ValueError("Reviewed source and workspace name required")
    work=conn.execute("""INSERT INTO stp.workspaces(organization_id,name,mode,context_key)
        VALUES (%s,%s,'benchmark',%s) RETURNING id""",(organization,name.strip(),context[0])).fetchone()[0]
    conn.execute("INSERT INTO stp.workspace_members(workspace_id,user_id,role) VALUES (%s,%s,'owner')",(work,owner))
    return work


def authorize_benchmark(conn,workspace,source_id,admin_email,purpose,evidence_ref):
    EligibilityGuard().authorize_source(source_id,"benchmark")
    actor=user_id(conn,admin_email)
    row=conn.execute("""SELECT w.context_key FROM stp.workspaces w
        JOIN stp.workspace_members m ON m.workspace_id=w.id AND m.user_id=%s AND m.active
        JOIN stp.source_catalog c ON c.context_key=w.context_key AND c.mode='benchmark' AND c.source_id=%s AND c.eligibility='approved'
        WHERE w.id=%s AND w.mode='benchmark' AND m.role IN ('owner','admin')""",(actor,source_id,workspace)).fetchone()
    if not row or not purpose.strip() or not evidence_ref.strip():
        raise ValueError("Compatible benchmark workspace, administrator and documented research authorization required")
    return conn.execute("""INSERT INTO stp.source_authorizations(workspace_id,mode,context_key,source_id,status,purpose,evidence_ref,authorized_by,valid_from)
        VALUES (%s,'benchmark',%s,%s,'active',%s,%s,%s,now()) RETURNING id""",
        (workspace,row[0],source_id,purpose.strip(),evidence_ref.strip(),actor)).fetchone()[0]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    sub=parser.add_subparsers(dest="command",required=True)
    create=sub.add_parser("create-user"); create.add_argument("--email",required=True)
    company=sub.add_parser("create-company"); company.add_argument("--company",required=True)
    company.add_argument("--workspace",required=True); company.add_argument("--owner-email",required=True)
    workspace=sub.add_parser("create-workspace"); workspace.add_argument("--organization-id",type=UUID,required=True)
    workspace.add_argument("--name",required=True); workspace.add_argument("--owner-email",required=True)
    brand=sub.add_parser("create-brand"); brand.add_argument("--workspace-id",type=UUID,required=True)
    brand.add_argument("--name",required=True); brand.add_argument("--currency",required=True)
    grant=sub.add_parser("grant"); grant.add_argument("--workspace-id",type=UUID,required=True)
    grant.add_argument("--email",required=True); grant.add_argument("--role",choices=ROLES,required=True)
    grant.add_argument("--brand-id",type=UUID,action="append",default=[])
    revoke=sub.add_parser("deactivate"); revoke.add_argument("--workspace-id",type=UUID,required=True)
    revoke.add_argument("--email",required=True)
    source=sub.add_parser("authorize-source")
    source.add_argument("--workspace-id",type=UUID,required=True)
    source.add_argument("--brand-id",type=UUID,required=True)
    source.add_argument("--source-id",required=True)
    source.add_argument("--admin-email",required=True)
    source.add_argument("--purpose",required=True)
    source.add_argument("--evidence-ref",required=True)
    benchmark=sub.add_parser("create-benchmark-workspace")
    benchmark.add_argument("--organization-id",type=UUID,required=True)
    benchmark.add_argument("--name",required=True)
    benchmark.add_argument("--owner-email",required=True)
    benchmark.add_argument("--source-id",required=True)
    approve=sub.add_parser("authorize-benchmark")
    approve.add_argument("--workspace-id",type=UUID,required=True)
    approve.add_argument("--source-id",required=True)
    approve.add_argument("--admin-email",required=True)
    approve.add_argument("--purpose",required=True)
    approve.add_argument("--evidence-ref",required=True)
    args=parser.parse_args()
    dsn=os.environ.get("STP_MIGRATION_DATABASE_URL")
    if not dsn: parser.error("Set the operator database connection")
    with psycopg.connect(dsn) as conn:
        if args.command=="create-user":
            password=getpass.getpass("Password: ")
            if password!=getpass.getpass("Confirm password: "):
                parser.error("Passwords do not match")
            print("Created user",create_user(conn,args.email,password))
        elif args.command=="create-company":
            org,work=create_company(conn,args.company,args.workspace,args.owner_email)
            print("Created organization",org,"workspace",work)
        elif args.command=="create-workspace":
            print("Created workspace",create_workspace(conn,args.organization_id,args.name,user_id(conn,args.owner_email)))
        elif args.command=="create-brand":
            print("Created brand",create_brand(conn,args.workspace_id,args.name,args.currency))
        elif args.command=="grant":
            grant_membership(conn,args.workspace_id,args.email,args.role,args.brand_id)
            print("Membership updated")
        elif args.command=="authorize-source":
            print("Created source authorization",authorize_operational_source(conn,args.workspace_id,args.brand_id,
                args.source_id,args.admin_email,args.purpose,args.evidence_ref))
        elif args.command=="create-benchmark-workspace":
            print("Created benchmark workspace",create_benchmark_workspace(conn,args.organization_id,args.name,user_id(conn,args.owner_email),args.source_id))
        elif args.command=="authorize-benchmark":
            print("Created benchmark authorization",authorize_benchmark(conn,args.workspace_id,args.source_id,args.admin_email,args.purpose,args.evidence_ref))
        elif args.command=="deactivate":
            deactivate_membership(conn,args.workspace_id,args.email)
            print("Membership deactivated")


if __name__=="__main__":
    main()
