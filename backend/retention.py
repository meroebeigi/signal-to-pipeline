"""Descriptive customer health prioritization and reviewed AI retention tasks."""
from datetime import timedelta
from uuid import UUID
import json
from psycopg.types.json import Jsonb
from backend import abm, ai_icp, ai_retention, crm, customer_evidence as ce
from backend.auth import Forbidden
from analysis.v2.eligibility import EligibilityError


def signals(state,age_days,interaction_days):
    if state in ("cancelled","expired"):
        return {"priority":"high","reason":"Recorded subscription ended","allowed_actions":["review_exit_reason","assess_reactivation"]}
    if state=="paused": return {"priority":"high","reason":"Recorded subscription paused","allowed_actions":["investigate_pause","review_customer_needs"]}
    if state=="trial" and age_days>=14: return {"priority":"medium","reason":"Trial age is at least 14 days","allowed_actions":["check_onboarding","review_trial_goals"]}
    if interaction_days is None: return {"priority":"unknown","reason":"No authorized recorded interaction","allowed_actions":["verify_customer_history","review_customer_needs"]}
    if interaction_days>=30: return {"priority":"medium","reason":"Last recorded interaction is at least 30 days old","allowed_actions":["schedule_check_in","review_customer_needs"]}
    return {"priority":"low","reason":"Recent recorded interaction","allowed_actions":["schedule_check_in","review_customer_needs"]}


def snapshot(conn,w,b,key):
    sub=crm.one(conn,"subscriptions",w,b,key)
    account=ce.account(conn,w,b,sub["account_id"])
    crm.source_for(conn,w,b,sub["source_authorization_id"])
    if sub["started_at"]>ce.now(): raise crm.Conflict("Subscription observation is in the future")
    events=conn.execute("""SELECT id,event_type,occurred_at,source_authorization_id FROM stp.subscription_events WHERE workspace_id=%s AND brand_id=%s AND subscription_id=%s AND occurred_at<=clock_timestamp() ORDER BY occurred_at DESC,id""",(w,b,key)).fetchall()
    observed=ce.active_rows(conn,w,b,events)
    if not observed: raise crm.Conflict("Authorized subscription observation required")
    latest=observed[0]
    if ce.EVENT_STATES.get(latest["event_type"]) not in (None,sub["state"]): raise crm.Conflict("Subscription state lacks compatible evidence")
    events=conn.execute("""SELECT id,event_type,occurred_at,source_authorization_id FROM stp.activity_events WHERE workspace_id=%s AND brand_id=%s AND account_id=%s AND event_type=ANY(%s) AND occurred_at<=clock_timestamp() ORDER BY occurred_at DESC,id""",(w,b,sub["account_id"],list(ce.INTERACTIONS))).fetchall()
    interactions=ce.active_rows(conn,w,b,events)
    age=(ce.now()-sub["started_at"]).days
    days=(ce.now()-interactions[0]["occurred_at"]).days if interactions else None
    context={"subscription_state":sub["state"],"subscription_age_days":age,"latest_subscription_event":latest["event_type"],"last_interaction_days":days,"last_interaction_type":interactions[0]["event_type"] if interactions else None,**signals(sub["state"],age,days)}
    evidence={"subscription_id":str(key),"account_id":str(account["id"]),"subscription_event_id":str(latest["id"]),"interaction_id":str(interactions[0]["id"]) if interactions else None,"context":context}
    return sub,account,evidence


def health(dsn,token,w,b):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        rows=conn.execute("SELECT id FROM stp.subscriptions WHERE workspace_id=%s AND brand_id=%s ORDER BY id",(w,b)).fetchall()
        results=[]
        for row in rows:
            try: sub,account,evidence=snapshot(conn,w,b,row["id"])
            except (Forbidden,EligibilityError,crm.Conflict,crm.Missing): continue
            results.append({"subscription_id":sub["id"],"account_id":account["id"],"name":account["name"],"external_key":sub["external_key"],"source_authorization_id":sub["source_authorization_id"],"started_at":sub["started_at"],**evidence["context"]})
        order={"high":0,"medium":1,"unknown":2,"low":3}
        return sorted(results,key=lambda r:(order[r["priority"]],str(r["subscription_id"])))[:200]


def artifact(row):
    if row["purpose"]!="retention" or row["status"]!="completed" or not row["output_ref"].startswith("inline:retention-v1:"): raise crm.Conflict("Completed retention recommendation required")
    data=json.loads(row["output_ref"].removeprefix("inline:retention-v1:"))
    if abm.fingerprint(data)!=row["output_sha256"]: raise crm.Conflict("Recommendation evidence integrity check failed")
    return data


def generate(dsn,token,w,b,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        sub,account,evidence=snapshot(conn,w,b,payload.subscription_id)
        source=crm.source_for(conn,w,b,sub["source_authorization_id"])
        ce.lock(conn,w,b,payload.request_id)
        request_hash=abm.fingerprint(payload.model_dump(mode="json"))
        try: previous=crm.one(conn,"ai_runs",w,b,payload.request_id)
        except crm.Missing: previous=None
        if previous:
            if previous["purpose"]!="retention" or not previous["input_evidence_ref"].startswith("request:"+request_hash+":"): raise crm.Conflict("Request ID already in use")
            return {"id":previous["id"],"status":previous["status"],"recommendation":artifact(previous) if previous["status"]=="completed" else None}
        fields={"source_id":source,"source_authorization_id":sub["source_authorization_id"],"purpose":"retention","request_key":str(payload.request_id),"provider":ai_icp.PROVIDER,"model_ref":ai_icp.MODEL,"input_evidence_ref":"request:"+request_hash+":"+abm.fingerprint(evidence)}
        crm.command("ai_generation_request",w,b,actor,fields)
        crm.insert(conn,"ai_runs",{"workspace_id":w,"brand_id":b,"id":payload.request_id,"requested_by":actor,"status":"queued",**{k:v for k,v in fields.items() if k!="source_id"}})
        try: suggestion=ai_retention.validate(ai_retention.generate(evidence["context"]),evidence["context"])
        except ai_icp.AIError:
            crm.update(conn,"ai_runs",w,b,payload.request_id,{"status":"failed","finished_at":ce.now()})
            crm.audit(conn,w,b,actor,"failed","ai_runs",payload.request_id)
            return {"id":payload.request_id,"status":"failed","recommendation":None}
        data={"evidence":evidence,"suggestion":suggestion}
        fields={"status":"completed","output_ref":"inline:retention-v1:"+json.dumps(data,sort_keys=True,ensure_ascii=True,separators=(",",":")),"output_sha256":abm.fingerprint(data),"finished_at":ce.now()}
        crm.command("ai_generation_result",w,b,actor,{"ai_run_id":payload.request_id,**fields})
        crm.update(conn,"ai_runs",w,b,payload.request_id,fields)
        crm.audit(conn,w,b,actor,"completed","ai_runs",payload.request_id)
        return {"id":payload.request_id,"status":"completed","recommendation":data}


def existing_review(conn,w,b,key):
    row=conn.execute("SELECT id,actor_id,occurred_at,details FROM stp.audit_events WHERE workspace_id=%s AND brand_id=%s AND entity_type='retention_review' AND entity_ref=%s ORDER BY occurred_at,id LIMIT 1",(w,b,str(key))).fetchone()
    if row and row["details"].get("task_id"):
        row["task"]=conn.execute("SELECT id,state,due_at,assigned_to FROM stp.tasks WHERE workspace_id=%s AND brand_id=%s AND id=%s",(w,b,UUID(row["details"]["task_id"]))).fetchone()
    return row


def suggestions(dsn,token,w,b):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        rows=conn.execute("SELECT * FROM stp.ai_runs WHERE workspace_id=%s AND brand_id=%s AND purpose='retention' ORDER BY created_at DESC LIMIT 100",(w,b)).fetchall()
        return [{"id":row["id"],"status":row["status"],"recommendation":artifact(row) if row["status"]=="completed" else None,"review":existing_review(conn,w,b,row["id"])} for row in rows]


def review(dsn,token,w,b,key,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        abm.reviewer(conn,w,b)
        ce.lock(conn,w,b,key)
        run=crm.one(conn,"ai_runs",w,b,key)
        data=artifact(run)
        prior=existing_review(conn,w,b,key)
        if prior:
            if prior["details"]["decision"]!=payload.decision or prior["details"]["reason"]!=payload.reason: raise crm.Conflict("Review already recorded")
            return prior
        task=None
        if payload.decision=="approved":
            crm.source_for(conn,w,b,run["source_authorization_id"])
            subscription=UUID(data["evidence"]["subscription_id"])
            ce.lock(conn,w,b,subscription)
            ce.lock(conn,w,b,UUID(data["evidence"]["account_id"]))
            sub,account,evidence=snapshot(conn,w,b,subscription)
            if abm.fingerprint(evidence)!=abm.fingerprint(data["evidence"]): raise crm.Conflict("Customer evidence changed; generate a new recommendation")
            recommendation=data["suggestion"]
            task=crm.insert(conn,"tasks",{"workspace_id":w,"brand_id":b,"id":key,"account_id":account["id"],"assigned_to":actor,"kind":"retention:"+recommendation["action"],"state":"open","due_at":ce.now()+timedelta(days=recommendation["due_days"]),"idempotency_key":"retention:"+str(key)})
        details={"decision":payload.decision,"reason":payload.reason,"task_id":str(task["id"]) if task else None,"output_sha256":run["output_sha256"]}
        return crm.insert(conn,"audit_events",{"workspace_id":w,"brand_id":b,"actor_id":actor,"action":"review","entity_type":"retention_review","entity_ref":str(key),"details":Jsonb(details)})
