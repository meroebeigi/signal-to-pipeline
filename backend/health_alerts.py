"""Observed health alert lifecycle without substituting historical model predictions."""
from uuid import UUID,uuid5
from psycopg.types.json import Jsonb
from backend import abm,crm,retention,customer_evidence as ce
from backend.auth import Forbidden
from analysis.v2.eligibility import EligibilityError


def signature(evidence):
    context=evidence["context"]
    # Exclude elapsed-day counters so a continuing unchanged signal does not create daily duplicates.
    return abm.fingerprint({"subscription_id":evidence["subscription_id"],"subscription_event_id":evidence["subscription_event_id"],"interaction_id":evidence["interaction_id"],"priority":context["priority"],"reason":context["reason"]})


def candidates(conn,w,b):
    rows=conn.execute("SELECT id FROM stp.subscriptions WHERE workspace_id=%s AND brand_id=%s ORDER BY id",(w,b)).fetchall()
    result=[]
    for row in rows:
        try: sub,account,evidence=retention.snapshot(conn,w,b,row["id"])
        except (Forbidden,EligibilityError,crm.Conflict,crm.Missing): continue
        if evidence["context"]["priority"] in ("high","medium"):
            result.append((sub,account,evidence,signature(evidence)))
    return result


def refresh(dsn,token,w,b):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        ce.lock(conn,w,b,"observed-health-alert-refresh")
        created=0
        for sub,account,evidence,digest in candidates(conn,w,b):
            key=uuid5(sub["id"],digest)
            fields={"workspace_id":w,"brand_id":b,"id":key,"subscription_id":sub["id"],"account_id":account["id"],"source_authorization_id":sub["source_authorization_id"],"signal_sha256":digest,"priority":evidence["context"]["priority"],"evidence":Jsonb(evidence),"created_by":actor}
            prior=conn.execute("SELECT id FROM stp.observed_health_alerts WHERE workspace_id=%s AND brand_id=%s AND subscription_id=%s AND signal_sha256=%s",(w,b,sub["id"],digest)).fetchone()
            if prior: continue
            crm.insert(conn,"observed_health_alerts",fields)
            crm.audit(conn,w,b,actor,"create","observed_health_alerts",key);created+=1
        return {"created":created}


def evidence_allowed(conn,w,b,row):
    crm.source_for(conn,w,b,row["source_authorization_id"])
    ce.account(conn,w,b,row["account_id"])
    evidence=row["evidence"]
    event=crm.one(conn,"subscription_events",w,b,UUID(evidence["subscription_event_id"]))
    if event["subscription_id"]!=row["subscription_id"]: raise Forbidden("Alert evidence unavailable")
    crm.source_for(conn,w,b,event["source_authorization_id"])
    if evidence.get("interaction_id"):
        interaction=crm.one(conn,"activity_events",w,b,UUID(evidence["interaction_id"]))
        if interaction["account_id"]!=row["account_id"]: raise Forbidden("Alert evidence unavailable")
        crm.source_for(conn,w,b,interaction["source_authorization_id"])

def alerts(dsn,token,w,b):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        active={(sub["id"],digest) for sub,_,__,digest in candidates(conn,w,b)}
        rows=conn.execute("""SELECT h.*, a.name AS account_name FROM stp.observed_health_alerts h JOIN stp.accounts a ON (a.workspace_id,a.brand_id,a.id)=(h.workspace_id,h.brand_id,h.account_id)
           WHERE h.workspace_id=%s AND h.brand_id=%s ORDER BY CASE h.state WHEN 'open' THEN 0 WHEN 'reviewed' THEN 1 ELSE 2 END,CASE h.priority WHEN 'high' THEN 0 ELSE 1 END,h.created_at DESC LIMIT 200""",(w,b)).fetchall()
        visible=[]
        for row in rows:
            try:
                evidence_allowed(conn,w,b,row)
            except (Forbidden,EligibilityError,crm.Conflict,crm.Missing): continue
            row["current_signal"]=(row["subscription_id"],row["signal_sha256"]) in active
            visible.append(row)
        return visible


def review(dsn,token,w,b,key,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        abm.reviewer(conn,w,b)
        row=crm.one(conn,"observed_health_alerts",w,b,key,True)
        evidence_allowed(conn,w,b,row)
        if row["state"]==payload.state and row["reason"]==payload.reason: return row
        if row["state"]=="resolved" or row["state"]==payload.state: raise crm.Conflict("Alert review must advance state")
        updated=crm.update(conn,"observed_health_alerts",w,b,key,{"state":payload.state,"reviewed_by":actor,"reviewed_at":ce.now(),"reason":payload.reason})
        crm.audit(conn,w,b,actor,payload.state,"observed_health_alerts",key)
        return updated
