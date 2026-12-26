"""Operator-only registration for a reviewed operational provider source."""
import argparse
import os
from uuid import UUID
import psycopg
from psycopg.types.json import Jsonb
from analysis.v2.eligibility import EligibilityGuard
from backend.providers import KEYS
from backend.provision import user_id


def register(conn,workspace,brand,authorization,provider,account,admin):
    actor=user_id(conn,admin)
    row=conn.execute("""SELECT a.source_id FROM stp.source_authorizations a
        JOIN stp.workspace_members m ON m.workspace_id=a.workspace_id AND m.user_id=%s AND m.active
        WHERE a.workspace_id=%s AND a.brand_id=%s AND a.id=%s AND a.status='active' AND a.mode='operational'
        AND a.valid_from<=now() AND (a.valid_until IS NULL OR a.valid_until>now()) AND m.role IN ('owner','admin')""",(actor,workspace,brand,authorization)).fetchone()
    if not row: raise ValueError("An active source authorization and administrator are required")
    EligibilityGuard().authorize_source(row[0],"operational")
    if not os.environ.get(KEYS[provider]): raise ValueError("Provider environment credential required")
    scopes=["company_search"] if provider=="apollo" else ["company_enrichment"]
    return conn.execute("""INSERT INTO stp.integration_connections(workspace_id,brand_id,source_authorization_id,provider,external_account_ref,credential_ref,scopes,status)
        VALUES (%s,%s,%s,%s,%s,%s,%s,'active') RETURNING id""",(workspace,brand,authorization,provider,account,KEYS[provider],Jsonb(scopes))).fetchone()[0]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for key in ("workspace","brand","authorization"): parser.add_argument("--"+key,type=UUID,required=True)
    parser.add_argument("--provider",choices=KEYS,required=True)
    parser.add_argument("--account",required=True)
    parser.add_argument("--admin",required=True)
    args=parser.parse_args()
    with psycopg.connect(os.environ["STP_MIGRATION_DATABASE_URL"]) as conn:
        print("Registered connection",register(conn,args.workspace,args.brand,args.authorization,args.provider,args.account,args.admin))

if __name__=="__main__": main()
