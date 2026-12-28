"""Tenant-scoped workflow versions, AI generation, reviewed releases and dry-run trace."""
from datetime import datetime,timezone
import json
from psycopg.types.json import Jsonb
from backend import abm,ai_icp,ai_workflow,crm,customer_evidence as ce,outreach,retention,workflow_graph as wg
from backend.auth import Forbidden
from analysis.v2.eligibility import EligibilityError


def now(): return datetime.now(timezone.utc)


def lock(conn,w,b,key):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(f"workflow:{w}:{b}:{key}",))


def stages(conn,w,b):
    return conn.execute("SELECT id,name,lifecycle FROM stp.pipeline_stages WHERE workspace_id=%s AND brand_id=%s ORDER BY ordinal,id",(w,b)).fetchall()


def validate(conn,w,b,raw):
    graph=wg.validate_graph(raw)
    stage_ids={s["id"] for s in stages(conn,w,b)}
    for node in graph.nodes:
        if node.kind=="update_stage" and node.stage_id not in stage_ids: raise Forbidden("Stage is outside the selected brand")
    return graph


def family(conn,w,b,key):
    return conn.execute("SELECT * FROM stp.workflow_versions WHERE workspace_id=%s AND brand_id=%s AND workflow_key=%s ORDER BY version DESC LIMIT 1",(w,b,key)).fetchone()


def save(conn,w,b,actor,key,name,graph,previous=None,run=None):
    raw=graph.model_dump(mode="json")
    lock(conn,w,b,key)
    try: prior=crm.one(conn,"workflow_versions",w,b,key)
    except crm.Missing: prior=None
    if prior:
        if prior["name"]!=name or prior["graph_sha256"]!=abm.fingerprint(raw) or prior["ai_run_id"]!=run: raise crm.Conflict("Request ID already in use")
        if previous is not None:
            parent=crm.one(conn,"workflow_versions",w,b,previous)
            if prior["workflow_key"]!=parent["workflow_key"] or prior["version"]!=parent["version"]+1: raise crm.Conflict("Request ID already in use")
        elif prior["workflow_key"]!=key: raise crm.Conflict("Request ID already in use")
        return prior
    profile=key; version=1
    if previous:
        old=crm.one(conn,"workflow_versions",w,b,previous)
        profile=old["workflow_key"]
        lock(conn,w,b,profile)
        if family(conn,w,b,profile)["id"]!=previous: raise crm.Conflict("Edit the latest workflow version")
        version=old["version"]+1
    fields={"workflow_key":profile,"version":version,"name":name,"graph":raw,"ai_run_id":run}
    crm.command("workflow_version",w,b,actor,fields)
    row=crm.insert(conn,"workflow_versions",{"workspace_id":w,"brand_id":b,"id":key,"created_by":actor,"schema_version":"2.0","graph_sha256":abm.fingerprint(raw),**{**fields,"graph":Jsonb(raw)}})
    crm.audit(conn,w,b,actor,"create","workflow_versions",key)
    return row


def create(dsn,token,w,b,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        return save(conn,w,b,actor,payload.request_id,payload.name,validate(conn,w,b,payload.graph),payload.previous_version_id)


def generate(dsn,token,w,b,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        source=crm.source_for(conn,w,b,payload.source_authorization_id)
        lock(conn,w,b,payload.request_id)
        digest=abm.fingerprint(payload.model_dump(mode="json"))
        try: prior=crm.one(conn,"ai_runs",w,b,payload.request_id)
        except crm.Missing: prior=None
        if prior:
            if prior["purpose"]!="workflow" or prior["input_evidence_ref"]!="request:"+digest: raise crm.Conflict("Request ID already in use")
            return {"status":prior["status"],"version":crm.one(conn,"workflow_versions",w,b,payload.request_id) if prior["status"]=="completed" else None}
        fields={"source_id":source,"source_authorization_id":payload.source_authorization_id,"purpose":"workflow","request_key":str(payload.request_id),"provider":ai_icp.PROVIDER,"model_ref":ai_icp.MODEL,"input_evidence_ref":"request:"+digest}
        crm.command("ai_generation_request",w,b,actor,fields)
        crm.insert(conn,"ai_runs",{"workspace_id":w,"brand_id":b,"id":payload.request_id,"requested_by":actor,"status":"queued",**{k:v for k,v in fields.items() if k!="source_id"}})
        try: graph=validate(conn,w,b,ai_workflow.generate(payload.instruction))
        except (ai_icp.AIError,ValueError,Forbidden):
            crm.update(conn,"ai_runs",w,b,payload.request_id,{"status":"failed","finished_at":now()})
            crm.audit(conn,w,b,actor,"failed","ai_runs",payload.request_id)
            return {"status":"failed","version":None}
        raw=graph.model_dump(mode="json")
        result={"status":"completed","output_ref":"inline:workflow-v1:"+json.dumps(raw,sort_keys=True,ensure_ascii=True,separators=(",",":")),"output_sha256":abm.fingerprint(raw),"finished_at":now()}
        crm.command("ai_generation_result",w,b,actor,{"ai_run_id":payload.request_id,**result})
        crm.update(conn,"ai_runs",w,b,payload.request_id,result)
        row=save(conn,w,b,actor,payload.request_id,payload.name,graph,run=payload.request_id)
        return {"status":"completed","version":row}


def version(conn,w,b,key):
    row=crm.one(conn,"workflow_versions",w,b,key)
    if abm.fingerprint(row["graph"])!=row["graph_sha256"]: raise crm.Conflict("Workflow graph integrity check failed")
    if row["ai_run_id"]:
        run=crm.one(conn,"ai_runs",w,b,row["ai_run_id"])
        crm.source_for(conn,w,b,run["source_authorization_id"])
        if run["purpose"]!="workflow" or run["status"]!="completed" or run["output_sha256"]!=row["graph_sha256"]: raise crm.Conflict("AI graph provenance mismatch")
    return row,validate(conn,w,b,row["graph"])


def versions(dsn,token,w,b):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        return conn.execute("""SELECT v.*,r.decision,r.id AS release_id FROM stp.workflow_versions v LEFT JOIN stp.workflow_releases r
          ON (r.workspace_id,r.brand_id,r.version_id)=(v.workspace_id,v.brand_id,v.id)
          WHERE v.workspace_id=%s AND v.brand_id=%s ORDER BY v.created_at DESC,v.id LIMIT 100""",(w,b)).fetchall()


def configuration(dsn,token,w,b):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        return {"provider":ai_icp.PROVIDER,"model":ai_icp.MODEL,"triggers":wg.TRIGGERS,"channels":wg.CHANNELS,"tasks":wg.TASKS,"condition_fields":wg.FIELD_TYPES,"operators":wg.OPERATORS,"stages":stages(conn,w,b)}


def triggers(dsn,token,w,b):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        rows=conn.execute("""SELECT e.id,e.event_type,e.occurred_at,e.source_authorization_id,e.account_id,a.name AS account_name
           FROM stp.activity_events e JOIN stp.accounts a ON (e.workspace_id,e.brand_id,e.account_id)=(a.workspace_id,a.brand_id,a.id)
           WHERE e.workspace_id=%s AND e.brand_id=%s AND e.event_type=ANY(%s) AND e.occurred_at<=clock_timestamp() AND a.archived_at IS NULL
           ORDER BY e.occurred_at DESC,e.id LIMIT 200""",(w,b,list(wg.TRIGGERS))).fetchall()
        visible=[]
        for row in ce.active_rows(conn,w,b,rows):
            try:
                ce.account(conn,w,b,row["account_id"])
            except (Forbidden,EligibilityError,crm.Conflict,crm.Missing):
                continue
            visible.append(row)
        return visible


def context(conn,w,b,event):
    crm.source_for(conn,w,b,event["source_authorization_id"])
    if event["occurred_at"]>now(): raise crm.Conflict("Trigger event has not occurred")
    account=ce.account(conn,w,b,event["account_id"])
    data={"event_type":event["event_type"],"account.industry":account["industry"],"account.country_code":account["country_code"],"account.employees":account["employees"],"has_contact":False,"has_opportunity":False,"lifecycle":None,"icp_fit":None,"retention_priority":None}
    if event["contact_id"]:
        contact,_,__=outreach.contact_context(conn,w,b,event["contact_id"])
        if contact["account_id"]!=account["id"]: raise Forbidden("Trigger contact mismatch")
        data["has_contact"]=True
        for channel in wg.CHANNELS: data[f"permission.{channel}"]=outreach.permission(conn,w,b,contact["id"],channel)["eligible"]
    if event["opportunity_id"]:
        opportunity=crm.one(conn,"opportunities",w,b,event["opportunity_id"])
        crm.source_for(conn,w,b,opportunity["source_authorization_id"])
        if opportunity["account_id"]!=account["id"]: raise Forbidden("Trigger opportunity mismatch")
        data["has_opportunity"]=True
        data["lifecycle"]=crm.one(conn,"pipeline_stages",w,b,opportunity["stage_id"])["lifecycle"]
    else: data["lifecycle"]=ce.lifecycle(conn,w,b,account["id"])
    profiles=conn.execute("SELECT id FROM stp.icp_versions WHERE workspace_id=%s AND brand_id=%s ORDER BY reviewed_at DESC,id",(w,b)).fetchall()
    for p in profiles:
        try: profile,_=abm.get_profile(conn,w,b,p["id"])
        except (Forbidden,EligibilityError,crm.Missing): continue
        fit=abm.fit(profile["criteria"],account)
        if fit["coverage"]>0: data["icp_fit"]=fit["score"]
        data["icp_version_id"]=str(profile["id"])
        break
    subscriptions=conn.execute("SELECT id FROM stp.subscriptions WHERE workspace_id=%s AND brand_id=%s AND account_id=%s",(w,b,account["id"])).fetchall()
    priorities=[]
    for sub in subscriptions:
        try: _,__,snapshot=retention.snapshot(conn,w,b,sub["id"])
        except (Forbidden,EligibilityError,crm.Conflict,crm.Missing): continue
        priorities.append(snapshot["context"]["priority"])
    if priorities: data["retention_priority"]=min(priorities,key=("high","medium","unknown","low").index)
    return data


def run_view(conn,w,b,key):
    row=crm.one(conn,"workflow_runs",w,b,key)
    steps=conn.execute("SELECT node_key,operation,side_effect,outcome,attempt,recorded_at FROM stp.workflow_steps WHERE workspace_id=%s AND brand_id=%s AND run_id=%s ORDER BY (outcome->>'sequence')::int,node_key",(w,b,key)).fetchall()
    return {**row,"steps":steps}


def dry_run(dsn,token,w,b,key,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        row,graph=version(conn,w,b,key)
        lock(conn,w,b,payload.request_id)
        try: previous=crm.one(conn,"workflow_runs",w,b,payload.request_id)
        except crm.Missing: previous=None
        if previous:
            if previous["version_id"]!=key or previous["trigger_event_id"]!=payload.trigger_event_id or previous["run_mode"]!="dry_run": raise crm.Conflict("Request ID already in use")
            context(conn,w,b,crm.one(conn,"activity_events",w,b,previous["trigger_event_id"]))
            return run_view(conn,w,b,payload.request_id)
        event=crm.one(conn,"activity_events",w,b,payload.trigger_event_id)
        data=context(conn,w,b,event)
        fields={"version_id":key,"release_id":None,"run_mode":"dry_run","trigger_event_id":payload.trigger_event_id,"idempotency_key":str(payload.request_id)}
        crm.command("workflow_run",w,b,actor,fields)
        crm.insert(conn,"workflow_runs",{"workspace_id":w,"brand_id":b,"id":payload.request_id,"requested_by":actor,"state":"running",**fields})
        steps,state=wg.preview(graph,data,{s["id"] for s in stages(conn,w,b)})
        for index,step in enumerate(steps):
            outcome={"sequence":index+1,**step["outcome"]}
            if index==0: outcome["evidence_context"]=data
            fields={"run_id":payload.request_id,"run_mode":"dry_run","node_key":step["node_key"],"attempt":1,"operation":step["operation"],"side_effect":False,"dispatch_id":None,"outcome":outcome}
            crm.command("workflow_step",w,b,actor,fields)
            crm.insert(conn,"workflow_steps",{"workspace_id":w,"brand_id":b,**{**fields,"outcome":Jsonb(outcome)}})
        crm.update(conn,"workflow_runs",w,b,payload.request_id,{"state":state,"finished_at":now()})
        crm.audit(conn,w,b,actor,"dry_run","workflow_runs",payload.request_id)
        return run_view(conn,w,b,payload.request_id)


def runs(dsn,token,w,b,key):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        version(conn,w,b,key)
        rows=conn.execute("SELECT id,trigger_event_id FROM stp.workflow_runs WHERE workspace_id=%s AND brand_id=%s AND version_id=%s ORDER BY created_at DESC,id LIMIT 30",(w,b,key)).fetchall()
        visible=[]
        for row in rows:
            try:
                context(conn,w,b,crm.one(conn,"activity_events",w,b,row["trigger_event_id"]))
            except (Forbidden,EligibilityError,crm.Conflict,crm.Missing):
                continue
            visible.append(run_view(conn,w,b,row["id"]))
        return visible


def current_successful_preview(conn,w,b,key):
    rows=conn.execute("""SELECT id,trigger_event_id FROM stp.workflow_runs
        WHERE workspace_id=%s AND brand_id=%s AND version_id=%s AND run_mode='dry_run' AND state='completed'
        ORDER BY created_at DESC""",(w,b,key)).fetchall()
    for row in rows:
        try:
            current=context(conn,w,b,crm.one(conn,"activity_events",w,b,row["trigger_event_id"]))
        except (Forbidden,EligibilityError,crm.Conflict,crm.Missing):
            continue
        trace=run_view(conn,w,b,row["id"])["steps"]
        if trace and trace[0]["outcome"].get("evidence_context")==current and not any(step["side_effect"] for step in trace):
            return True
    return False

def review(dsn,token,w,b,key,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        abm.reviewer(conn,w,b)
        row,_=version(conn,w,b,key)
        lock(conn,w,b,row["workflow_key"])
        prior=conn.execute("SELECT * FROM stp.workflow_releases WHERE workspace_id=%s AND brand_id=%s AND version_id=%s",(w,b,key)).fetchone()
        if prior:
            if prior["decision"]!=payload.decision: raise crm.Conflict("Release already reviewed; create a new version")
            return prior
        if family(conn,w,b,row["workflow_key"])["id"]!=key: raise crm.Conflict("Only the latest version can be reviewed")
        if payload.decision=="approved" and not current_successful_preview(conn,w,b,key): raise crm.Conflict("Complete a successful dry run with current evidence before release approval")
        fields={"version_id":key,"decision":payload.decision,"reviewed_at":now()}
        crm.command("workflow_release",w,b,actor,fields)
        release=crm.insert(conn,"workflow_releases",{"workspace_id":w,"brand_id":b,"reviewer_id":actor,**fields})
        crm.audit(conn,w,b,actor,"review","workflow_releases",release["id"])
        return release
