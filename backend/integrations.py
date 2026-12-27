"""Brand-scoped provider workflows using the existing evidence tables."""
import hashlib
import json
from datetime import datetime, timezone
from uuid import uuid5
from psycopg.types.json import Jsonb
from backend import crm, providers
from backend.auth import Forbidden


def connection(conn, workspace, brand, key, provider):
    row = crm.one(conn, "integration_connections", workspace, brand, key)
    if row["provider"] != provider or row["status"] != "active" or row["credential_ref"] != providers.KEYS[provider]:
        raise Forbidden("Active provider connection required")
    required = "company_search" if provider == "apollo" else "company_enrichment"
    if required not in row["scopes"]: raise Forbidden("Provider operation scope unavailable")
    crm.source_for(conn, workspace, brand, row["source_authorization_id"])
    return row


def view(dsn, token, workspace, brand, resource):
    with crm.scope(dsn, token, workspace, brand) as (conn, _, info):
        if resource == "connections":
            return conn.execute("SELECT id,provider,status,scopes FROM stp.integration_connections WHERE workspace_id=%s AND brand_id=%s AND provider IN ('apollo','clay')", (workspace,brand)).fetchall()
        table = {"candidates":"prospect_candidates", "enrichments":"enrichment_evidence"}[resource]
        from psycopg import sql
        return conn.execute(sql.SQL("SELECT * FROM stp.{} WHERE workspace_id=%s AND brand_id=%s ORDER BY id LIMIT 200").format(sql.Identifier(table)),(workspace,brand)).fetchall()


def event(conn, workspace, brand, actor, connection, request_id, event_type, payload, reference=None):
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    observed = datetime.now(timezone.utc)
    record = crm.insert(conn, "provider_events", {"workspace_id":workspace,"brand_id":brand,"id":request_id,
        "connection_id":connection["id"],"source_authorization_id":connection["source_authorization_id"],
        "external_event_id":str(request_id),"event_type":event_type,"occurred_at":observed,"received_at":observed,
        "payload_ref":reference or "sha256:"+digest,"payload_sha256":digest})
    crm.audit(conn,workspace,brand,actor,"create","provider_event",request_id)
    return record


def lock(conn, workspace, brand, request_id):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(f"provider:{workspace}:{brand}:{request_id}",))


def discover(dsn, token, workspace, brand, payload):
    with crm.scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        c=connection(conn,workspace,brand,payload.connection_id,"apollo")
        lock(conn,workspace,brand,payload.request_id)
        try: existing=crm.one(conn,"provider_events",workspace,brand,payload.request_id)
        except crm.Missing: existing=None
        query_hash=hashlib.sha256(json.dumps([payload.name,payload.location,payload.limit]).encode()).hexdigest()
        if existing:
            if existing["connection_id"]!=c["id"] or existing["event_type"]!="apollo.discovery" or existing["payload_ref"]!="query:"+query_hash:
                raise crm.Conflict("Request ID already in use")
        else:
            results=providers.discover(payload.name,payload.location,payload.limit)
            event(conn,workspace,brand,actor,c,payload.request_id,"apollo.discovery",results,"query:"+query_hash)
            for key, facts in dict(results).items():
                crm.insert(conn,"prospect_candidates",{"workspace_id":workspace,"brand_id":brand,
                    "id":uuid5(payload.request_id,key),"provider_event_id":payload.request_id,"candidate_key":key,
                    "facts":Jsonb(facts),"status":"discovered"})
        return conn.execute("SELECT * FROM stp.prospect_candidates WHERE workspace_id=%s AND brand_id=%s AND provider_event_id=%s",(workspace,brand,payload.request_id)).fetchall()


def review(dsn,token,workspace,brand,key,payload):
    with crm.scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        row=crm.one(conn,"prospect_candidates",workspace,brand,key,True)
        origin=crm.one(conn,"provider_events",workspace,brand,row["provider_event_id"])
        c=connection(conn,workspace,brand,origin["connection_id"],"apollo")
        if row["status"]=="linked":
            linked=crm.one(conn,"accounts",workspace,brand,row["account_id"])
            crm.source_for(conn,workspace,brand,linked["source_authorization_id"])
            return row
        fields={"status":"rejected","reviewed_by":actor,"reviewed_at":datetime.now(timezone.utc)}
        if payload.accept:
            facts=row["facts"]
            host=providers.domain(facts.get("primary_domain"))
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(f"account:{workspace}:{brand}:{host}",))
            existing=conn.execute("SELECT id,source_authorization_id FROM stp.accounts WHERE workspace_id=%s AND brand_id=%s AND lower(domain)=%s AND archived_at IS NULL",(workspace,brand,host)).fetchone()
            if existing:
                crm.source_for(conn,workspace,brand,existing["source_authorization_id"])
                account_id=existing["id"]
            else:
                account_id=key
                data={"name":facts["name"],"domain":host,"industry":facts.get("industry"),"employees":facts.get("estimated_num_employees"),"country_code":None}
                source=crm.source_for(conn,workspace,brand,c["source_authorization_id"])
                checked=crm.command("account_upsert",workspace,brand,actor,{"source_id":source,"source_authorization_id":c["source_authorization_id"],"account_id":account_id,**data})
                crm.insert(conn,"accounts",{"workspace_id":workspace,"brand_id":brand,"id":account_id,"source_authorization_id":c["source_authorization_id"],**{k:getattr(checked,k) for k in data}})
                crm.audit(conn,workspace,brand,actor,"create","accounts",account_id)
            fields.update(status="linked",account_id=account_id)
        updated=crm.update(conn,"prospect_candidates",workspace,brand,key,fields)
        crm.audit(conn,workspace,brand,actor,"review","prospect_candidates",key)
        return updated


def enrich(dsn,token,workspace,brand,payload):
    # The same request id and run reference must be reused for subsequent polling.
    with crm.scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        c=connection(conn,workspace,brand,payload.connection_id,"clay")
        account=crm.one(conn,"accounts",workspace,brand,payload.account_id)
        if account["archived_at"]: raise crm.Conflict("Account archived")
        crm.source_for(conn,workspace,brand,account["source_authorization_id"])
        host=providers.domain(account["domain"])
        lock(conn,workspace,brand,payload.request_id)
        try: previous=crm.one(conn,"provider_events",workspace,brand,payload.request_id)
        except crm.Missing: previous=None
        if previous:
            if previous["connection_id"]!=c["id"] or previous["event_type"]!="clay.enrichment": raise crm.Conflict("Request ID already in use")
            evidence=conn.execute("SELECT * FROM stp.enrichment_evidence WHERE workspace_id=%s AND brand_id=%s AND provider_event_id=%s",(workspace,brand,payload.request_id)).fetchone()
            if not evidence or evidence["account_id"]!=payload.account_id: raise crm.Conflict("Request ID already in use")
            return {"status":"complete","evidence":evidence}
        if not payload.run_id:
            start_id=uuid5(payload.request_id,"clay-start")
            try: submitted=crm.one(conn,"provider_events",workspace,brand,start_id)
            except crm.Missing: pass
            else:
                run=submitted["payload_ref"].removeprefix("clay:")
                expected=hashlib.sha256(json.dumps([str(payload.account_id),run],sort_keys=True).encode()).hexdigest()
                if submitted["connection_id"]!=c["id"] or submitted["payload_sha256"]!=expected: raise crm.Conflict("Request ID already in use")
                return {"status":"submitted","run_id":run}
            run=providers.start_clay(host)
            # Store a durable submission with the account and run identifiers, before polling.
            start_id=uuid5(payload.request_id,"clay-start")
            event(conn,workspace,brand,actor,c,start_id,"clay.started",[str(payload.account_id),run],"clay:"+run)
            return {"status":"submitted","run_id":run}
        start_id=uuid5(payload.request_id,"clay-start")
        submission=crm.one(conn,"provider_events",workspace,brand,start_id)
        expected=hashlib.sha256(json.dumps([str(payload.account_id),payload.run_id],sort_keys=True).encode()).hexdigest()
        if submission["connection_id"]!=c["id"] or submission["payload_sha256"]!=expected: raise Forbidden("Run reference does not match submission")
        fields=providers.clay_result(payload.run_id,host)
        if fields is None: return {"status":"submitted","run_id":payload.run_id}
        event(conn,workspace,brand,actor,c,payload.request_id,"clay.enrichment",fields)
        row=crm.insert(conn,"enrichment_evidence",{"workspace_id":workspace,"brand_id":brand,"provider_event_id":payload.request_id,"account_id":payload.account_id,"fields":Jsonb(fields),"observed_at":datetime.now(timezone.utc),"match_status":"candidate" if fields else "rejected","evidence_ref":"clay:"+payload.run_id})
        return {"status":"complete","evidence":row}
