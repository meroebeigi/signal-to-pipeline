"""Trusted operator commands for local identity, company and membership provisioning."""
import argparse
import getpass
import os
from uuid import UUID

import psycopg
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
        elif args.command=="deactivate":
            deactivate_membership(conn,args.workspace_id,args.email)
            print("Membership deactivated")


if __name__=="__main__":
    main()
