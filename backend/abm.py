"""Evidence-backed ICP approval and explainable account-based marketing ranking."""
from collections import Counter
import re
from datetime import datetime, timezone
import hashlib
import json
from uuid import uuid5
from psycopg.types.json import Jsonb
from backend import ai_icp, crm
from backend.auth import Forbidden

MIN_COUNT=3
FIELDS=("industries","countries","employee_bands")


def fingerprint(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=True,separators=(",",":")).encode()).hexdigest()


def band(value):
    if value is None: return None
    return next(label for bound,label in zip((50,200,1000,float("inf")),ai_icp.BUCKETS) if value<bound)


def categories(row):
    industry=row.get("industry")
    if industry and (len(industry)>100 or not re.fullmatch(r"[\w][\w &/(),.\-]{0,99}",industry,re.UNICODE) or ".com" in industry.casefold()): industry=None
    return {"industries":industry,"countries":row.get("country_code"),"employee_bands":band(row.get("employees"))}


def aggregate(rows):
    counters={field:Counter() for field in FIELDS}
    for row in rows:
        for field,value in categories(row).items():
            if value: counters[field][value]+=1
    return {"won_accounts":len(rows),**{field:{k:v for k,v in sorted(counters[field].items()) if v>=MIN_COUNT} for field in FIELDS}}


def fit(criteria,row):
    values=categories(row)
    active=[field for field in FIELDS if criteria.get(field)]
    details=[{"field":field,"value":values[field],"status":"unknown" if values[field] is None else "match" if values[field] in criteria[field] else "mismatch"} for field in active]
    score=round(100*sum(d["status"]=="match" for d in details)/len(active)) if active else 0
    coverage=round(100*sum(d["status"]!="unknown" for d in details)/len(active)) if active else 0
    recommendation="Review missing firmographics" if coverage<100 else "Prioritize account research" if score>=67 else "Review strategic fit before outreach"
    return {"score":score,"coverage":coverage,"details":details,"recommendation":recommendation}


def reviewer(conn,workspace,brand):
    if not conn.execute("SELECT stp.can_review_brand(%s,%s) AS permitted",(workspace,brand)).fetchone()["permitted"]:
        raise Forbidden("Human brand reviewer required")


def lock(conn,workspace,brand,key):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(f"icp:{workspace}:{brand}:{key}",))


def get_profile(conn,workspace,brand,key):
    profile=crm.one(conn,"icp_versions",workspace,brand,key)
    run=crm.one(conn,"ai_runs",workspace,brand,profile["ai_run_id"])
    crm.source_for(conn,workspace,brand,run["source_authorization_id"])
    return profile,run


def artifact(run):
    if run["purpose"]!="icp" or run["status"]!="completed" or not run["output_ref"].startswith("inline:icp-v1:"):
        raise crm.Conflict("Completed ICP suggestion required")
    body=json.loads(run["output_ref"].removeprefix("inline:icp-v1:"))
    if fingerprint(body)!=run["output_sha256"]: raise crm.Conflict("ICP output integrity check failed")
    return body


def generate(dsn,token,workspace,brand,payload):
    with crm.scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        source=crm.source_for(conn,workspace,brand,payload.source_authorization_id)
        lock(conn,workspace,brand,payload.request_id)
        try: prior=crm.one(conn,"ai_runs",workspace,brand,payload.request_id)
        except crm.Missing: prior=None
        if prior:
            if prior["source_authorization_id"]!=payload.source_authorization_id or prior["purpose"]!="icp": raise crm.Conflict("Request ID already in use")
            return {"id":prior["id"],"status":prior["status"],"draft":artifact(prior) if prior["status"]=="completed" else None}
        rows=conn.execute("""SELECT a.industry,a.employees,a.country_code FROM stp.accounts a
            WHERE a.workspace_id=%s AND a.brand_id=%s AND a.source_authorization_id=%s AND a.archived_at IS NULL
            AND EXISTS (SELECT 1 FROM stp.opportunities o WHERE o.workspace_id=a.workspace_id AND o.brand_id=a.brand_id
            AND o.account_id=a.id AND o.source_authorization_id=a.source_authorization_id AND o.outcome='won')""",(workspace,brand,payload.source_authorization_id)).fetchall()
        evidence=aggregate(rows)
        if evidence["won_accounts"]<MIN_COUNT or not any(evidence[field] for field in FIELDS):
            raise crm.Conflict("Insufficient approved won-account evidence for ICP generation")
        input_ref="sha256:"+fingerprint(evidence)
        request={"source_id":source,"source_authorization_id":payload.source_authorization_id,"purpose":"icp","request_key":str(payload.request_id),"provider":ai_icp.PROVIDER,"model_ref":ai_icp.MODEL,"input_evidence_ref":input_ref}
        crm.command("ai_generation_request",workspace,brand,actor,request)
        base={"workspace_id":workspace,"brand_id":brand,"id":payload.request_id,"requested_by":actor,**{k:v for k,v in request.items() if k!="source_id"}}
        crm.insert(conn,"ai_runs",{**base,"status":"queued"})
        try:
            suggestion=ai_icp.validate(ai_icp.generate(evidence),evidence)
        except ai_icp.AIError:
            crm.update(conn,"ai_runs",workspace,brand,payload.request_id,{"status":"failed","finished_at":datetime.now(timezone.utc)})
            crm.audit(conn,workspace,brand,actor,"failed","ai_runs",payload.request_id)
            return {"id":payload.request_id,"status":"failed","draft":None}
        body={"evidence":evidence,"criteria":suggestion}
        output_ref="inline:icp-v1:"+json.dumps(body,sort_keys=True,ensure_ascii=True,separators=(",",":"))
        result={"status":"completed","output_ref":output_ref,"output_sha256":fingerprint(body),"finished_at":datetime.now(timezone.utc)}
        crm.command("ai_generation_result",workspace,brand,actor,{"ai_run_id":payload.request_id,**result})
        crm.update(conn,"ai_runs",workspace,brand,payload.request_id,result)
        crm.audit(conn,workspace,brand,actor,"completed","ai_runs",payload.request_id)
        return {"id":payload.request_id,"status":"completed","draft":body}


def configuration(dsn,token,workspace,brand):
    with crm.scope(dsn,token,workspace,brand):
        return {"provider":ai_icp.PROVIDER,"model":ai_icp.MODEL,"minimum_won_accounts":MIN_COUNT}

def drafts(dsn,token,workspace,brand):
    with crm.scope(dsn,token,workspace,brand) as (conn,_,__):
        rows=conn.execute("SELECT * FROM stp.ai_runs WHERE workspace_id=%s AND brand_id=%s AND purpose='icp' ORDER BY created_at DESC LIMIT 50",(workspace,brand)).fetchall()
        return [{"id":r["id"],"status":r["status"],"provider":r["provider"],"model":r["model_ref"],"draft":artifact(r) if r["status"]=="completed" else None} for r in rows]


def approve(dsn,token,workspace,brand,run_id,payload):
    with crm.scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        reviewer(conn,workspace,brand)
        run=crm.one(conn,"ai_runs",workspace,brand,run_id)
        crm.source_for(conn,workspace,brand,run["source_authorization_id"])
        body=artifact(run)
        lock(conn,workspace,brand,run_id)
        existing=conn.execute("SELECT * FROM stp.icp_versions WHERE workspace_id=%s AND brand_id=%s AND ai_run_id=%s",(workspace,brand,run_id)).fetchone()
        if existing: return existing
        profile_key=payload.profile_key or run_id
        lock(conn,workspace,brand,profile_key)
        version=conn.execute("SELECT COALESCE(MAX(version),0)+1 AS version FROM stp.icp_versions WHERE workspace_id=%s AND brand_id=%s AND profile_key=%s",(workspace,brand,profile_key)).fetchone()["version"]
        if payload.profile_key is not None and version==1: raise crm.Missing("Profile family unavailable")
        fields={"profile_key":profile_key,"version":version,"criteria":body["criteria"],"evidence_ref":"sha256:"+run["output_sha256"],"reviewed_at":datetime.now(timezone.utc),"ai_run_id":run_id}
        crm.command("icp_review",workspace,brand,actor,fields)
        row=crm.insert(conn,"icp_versions",{"workspace_id":workspace,"brand_id":brand,"id":run_id,"reviewed_by":actor,**{**fields,"criteria":Jsonb(fields["criteria"])}})
        crm.audit(conn,workspace,brand,actor,"approve","icp_versions",row["id"])
        return row


def profiles(dsn,token,workspace,brand):
    with crm.scope(dsn,token,workspace,brand) as (conn,_,__):
        return conn.execute("SELECT * FROM stp.icp_versions WHERE workspace_id=%s AND brand_id=%s ORDER BY reviewed_at DESC LIMIT 100",(workspace,brand)).fetchall()


def rank(dsn,token,workspace,brand,key):
    with crm.scope(dsn,token,workspace,brand) as (conn,_,__):
        profile,run=get_profile(conn,workspace,brand,key)
        rows=conn.execute("""SELECT a.id,a.name,a.industry,a.employees,a.country_code,a.source_authorization_id,
            t.id AS target_id,t.status AS target_status FROM stp.accounts a LEFT JOIN stp.abm_targets t
            ON (t.workspace_id,t.brand_id,t.account_id,t.icp_version_id)=(a.workspace_id,a.brand_id,a.id,%s)
            WHERE a.workspace_id=%s AND a.brand_id=%s AND a.archived_at IS NULL AND NOT EXISTS
            (SELECT 1 FROM stp.opportunities o WHERE o.workspace_id=a.workspace_id AND o.brand_id=a.brand_id AND o.account_id=a.id AND o.outcome='won')""",(key,workspace,brand)).fetchall()
        results=[]
        from analysis.v2.eligibility import EligibilityError
        for row in rows:
            try: crm.source_for(conn,workspace,brand,row["source_authorization_id"])
            except (Forbidden,EligibilityError): continue
            results.append({"account_id":row["id"],"name":row["name"],"target_id":row["target_id"],"target_status":row["target_status"],**fit(profile["criteria"],row)})
        return sorted(results,key=lambda r:(-r["score"],-r["coverage"],str(r["account_id"])))[:200]


def decide(dsn,token,workspace,brand,key,payload):
    with crm.scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        reviewer(conn,workspace,brand)
        profile,run=get_profile(conn,workspace,brand,key)
        account=crm.one(conn,"accounts",workspace,brand,payload.account_id,True)
        crm.source_for(conn,workspace,brand,account["source_authorization_id"])
        if account["archived_at"]: raise crm.Conflict("Account archived")
        if conn.execute("SELECT 1 FROM stp.opportunities WHERE workspace_id=%s AND brand_id=%s AND account_id=%s AND outcome='won'",(workspace,brand,payload.account_id)).fetchone(): raise crm.Conflict("Account is already a recorded customer")
        score=fit(profile["criteria"],account)
        snapshot={"profile":str(key),"account":str(payload.account_id),"fit":score}
        evidence="inline:abm-v1:"+fingerprint(snapshot)+":"+json.dumps(snapshot,sort_keys=True,ensure_ascii=True,separators=(",",":"))
        reviewed=datetime.now(timezone.utc)
        fields={"icp_version_id":key,"account_id":payload.account_id,"decision":payload.decision,"rationale":payload.rationale,"evidence_ref":evidence,"reviewed_at":reviewed}
        crm.command("abm_target_review",workspace,brand,actor,fields)
        target=uuid5(key,str(payload.account_id))
        lock(conn,workspace,brand,target)
        values={"status":payload.decision,"rationale":payload.rationale,"evidence_ref":evidence,"reviewed_by":actor,"reviewed_at":reviewed}
        try: crm.one(conn,"abm_targets",workspace,brand,target)
        except crm.Missing: result=crm.insert(conn,"abm_targets",{"workspace_id":workspace,"brand_id":brand,"id":target,"icp_version_id":key,"account_id":payload.account_id,**values})
        else: result=crm.update(conn,"abm_targets",workspace,brand,target,values)
        crm.audit(conn,workspace,brand,actor,"review","abm_targets",target)
        return result
