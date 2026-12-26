"""Authorized CRM activity and subscription evidence for follow-up and retention."""
from datetime import datetime, timezone
from psycopg.types.json import Jsonb
from backend import crm, abm
from backend.auth import Forbidden
from analysis.v2.eligibility import EligibilityError

INTERACTIONS=("meeting_held","email_reply","call_completed","support_request","check_in_completed","outreach_recorded")
EVENT_STATES={"trial_started":"trial","activated":"active","renewed":"active","paused":"paused","cancelled":"cancelled","expired":"expired","reactivated":"active","plan_changed":None}


def now(): return datetime.now(timezone.utc)


def lock(conn,w,b,key):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(f"customer:{w}:{b}:{key}",))


def account(conn,w,b,key):
    row=crm.one(conn,"accounts",w,b,key)
    if row["archived_at"]: raise crm.Conflict("Account archived")
    crm.source_for(conn,w,b,row["source_authorization_id"])
    return row


def active_rows(conn,w,b,rows):
    approved=[]
    for row in rows:
        try: crm.source_for(conn,w,b,row["source_authorization_id"])
        except (Forbidden,EligibilityError): continue
        approved.append(row)
    return approved


def contact_event(conn,w,b,contact,account_id,event_id):
    row=crm.one(conn,"activity_events",w,b,event_id)
    if row["contact_id"]!=contact or row["account_id"]!=account_id or row["event_type"] not in INTERACTIONS or row["occurred_at"]>now():
        raise Forbidden("An observed interaction for this contact is required")
    crm.source_for(conn,w,b,row["source_authorization_id"])
    return row


def lifecycle(conn,w,b,account_id):
    rows=conn.execute("""SELECT o.source_authorization_id,s.lifecycle,o.id FROM stp.opportunities o JOIN stp.pipeline_stages s
       ON (s.workspace_id,s.brand_id,s.id)=(o.workspace_id,o.brand_id,o.stage_id)
       WHERE o.workspace_id=%s AND o.brand_id=%s AND o.account_id=%s ORDER BY o.created_at DESC,o.id""",(w,b,account_id)).fetchall()
    rows=active_rows(conn,w,b,rows)
    return rows[0]["lifecycle"] if rows else None


def record_activity(dsn,token,w,b,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        account(conn,w,b,payload.account_id)
        lock(conn,w,b,payload.account_id)
        contact=crm.one(conn,"contacts",w,b,payload.contact_id)
        if contact["account_id"]!=payload.account_id or contact["archived_at"]: raise Forbidden("Contact unavailable for account")
        crm.source_for(conn,w,b,contact["source_authorization_id"])
        source=crm.source_for(conn,w,b,payload.source_authorization_id)
        if payload.occurred_at>now(): raise crm.Conflict("Interaction timestamp cannot be in the future")
        fields={"source_authorization_id":payload.source_authorization_id,"account_id":payload.account_id,"contact_id":payload.contact_id,"opportunity_id":None,"external_key":str(payload.request_id),"event_type":payload.event_type,"occurred_at":payload.occurred_at,"facts":{"evidence_ref":payload.evidence_ref}}
        received=now()
        crm.command("activity_event",w,b,actor,{"source_id":source,"received_at":received,**fields})
        lock(conn,w,b,payload.request_id)
        try: prior=crm.one(conn,"activity_events",w,b,payload.request_id)
        except crm.Missing: prior=None
        if prior:
            if any(prior[k]!=v for k,v in fields.items()): raise crm.Conflict("Request ID already in use")
            return prior
        result=crm.insert(conn,"activity_events",{"workspace_id":w,"brand_id":b,"id":payload.request_id,"received_at":received,**{**fields,"facts":Jsonb(fields["facts"])}})
        crm.audit(conn,w,b,actor,"record","activity_events",result["id"])
        return result


def interactions(dsn,token,w,b,contact):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        row=crm.one(conn,"contacts",w,b,contact)
        account(conn,w,b,row["account_id"])
        crm.source_for(conn,w,b,row["source_authorization_id"])
        rows=conn.execute("""SELECT id,event_type,occurred_at,source_authorization_id FROM stp.activity_events WHERE workspace_id=%s AND brand_id=%s
            AND contact_id=%s AND event_type=ANY(%s) AND occurred_at<=clock_timestamp() ORDER BY occurred_at DESC,id LIMIT 100""",(w,b,contact,list(INTERACTIONS))).fetchall()
        return active_rows(conn,w,b,rows)


def record_subscription(dsn,token,w,b,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        abm.reviewer(conn,w,b)
        account(conn,w,b,payload.account_id)
        source=crm.source_for(conn,w,b,payload.source_authorization_id)
        if payload.started_at>payload.occurred_at or payload.occurred_at>now(): raise crm.Conflict("Invalid observation chronology")
        state=EVENT_STATES[payload.event_type]
        if state is not None and state!=payload.state: raise crm.Conflict("Subscription event and state disagree")
        key=payload.subscription_id or payload.request_id
        lock(conn,w,b,key)
        request_hash=abm.fingerprint(payload.model_dump(mode="json"))
        try: prior=crm.one(conn,"subscription_events",w,b,payload.request_id)
        except crm.Missing: prior=None
        if prior:
            if prior["subscription_id"]!=key or prior["external_key"]!=request_hash: raise crm.Conflict("Request ID already in use")
            return crm.one(conn,"subscriptions",w,b,key)
        ended=payload.occurred_at if payload.state in ("cancelled","expired") else None
        fields={"account_id":payload.account_id,"source_authorization_id":payload.source_authorization_id,"external_key":payload.external_key,"state":payload.state,"started_at":payload.started_at,"ended_at":ended}
        crm.command("subscription_upsert",w,b,actor,{"source_id":source,**fields})
        if payload.subscription_id:
            old=crm.one(conn,"subscriptions",w,b,key,True)
            if any(old[k]!=fields[k] for k in ("account_id","source_authorization_id","external_key","started_at")): raise crm.Conflict("Subscription identity is immutable")
            if state is None and old["state"]!=payload.state: raise crm.Conflict("Plan changes cannot change subscription state")
            last=conn.execute("SELECT max(occurred_at) AS time FROM stp.subscription_events WHERE workspace_id=%s AND brand_id=%s AND subscription_id=%s",(w,b,key)).fetchone()["time"]
            if last and payload.occurred_at<=last: raise crm.Conflict("Observation must advance subscription history")
            row=crm.update(conn,"subscriptions",w,b,key,{"state":payload.state,"ended_at":ended})
        else:
            if state is None: raise crm.Conflict("Initial subscription requires a state observation")
            row=crm.insert(conn,"subscriptions",{"workspace_id":w,"brand_id":b,"id":key,**fields})
        event={"subscription_id":key,"source_authorization_id":payload.source_authorization_id,"event_type":payload.event_type,"external_key":request_hash,"occurred_at":payload.occurred_at,"received_at":now(),"evidence_ref":payload.evidence_ref}
        crm.command("subscription_event",w,b,actor,{"source_id":source,**event})
        crm.insert(conn,"subscription_events",{"workspace_id":w,"brand_id":b,"id":payload.request_id,**event})
        crm.audit(conn,w,b,actor,"record","subscriptions",key)
        return row
