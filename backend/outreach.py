"""Channel permission evidence, versioned outreach drafts and human review."""
from datetime import datetime, timezone
import json
import re
from backend import abm, ai_icp, ai_outreach, crm, customer_evidence as ce
from backend.auth import Forbidden
from analysis.v2.eligibility import EligibilityError


def now(): return datetime.now(timezone.utc)


def lock(conn,w,b,key):
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",(f"outreach:{w}:{b}:{key}",))


def contact_context(conn,w,b,contact_id):
    contact=crm.one(conn,"contacts",w,b,contact_id)
    account=crm.one(conn,"accounts",w,b,contact["account_id"])
    if contact["archived_at"] or account["archived_at"]: raise crm.Conflict("Contact or account archived")
    source=crm.source_for(conn,w,b,contact["source_authorization_id"])
    crm.source_for(conn,w,b,account["source_authorization_id"])
    return contact,account,source


def permission(conn,w,b,contact_id,channel):
    row=conn.execute("""SELECT p.state,p.current_event_id,e.source_authorization_id,e.occurred_at,e.expires_at
        FROM stp.channel_permissions p JOIN stp.permission_events e ON (e.workspace_id,e.brand_id,e.id)=(p.workspace_id,p.brand_id,p.current_event_id)
        WHERE p.workspace_id=%s AND p.brand_id=%s AND p.contact_id=%s AND p.channel=%s""",(w,b,contact_id,channel)).fetchone()
    if not row: return {"state":"unknown","eligible":False,"current_event_id":None}
    active=False
    try: crm.source_for(conn,w,b,row["source_authorization_id"]); active=True
    except (Forbidden,EligibilityError): pass
    eligible=active and row["state"]=="eligible" and row["occurred_at"]<=now() and (row["expires_at"] is None or row["expires_at"]>now())
    return {**row,"eligible":eligible}


def require_permission(conn,w,b,contact_id,channel):
    lock(conn,w,b,f"permission:{contact_id}:{channel}")
    state=permission(conn,w,b,contact_id,channel)
    if not state["eligible"]: raise crm.Conflict("Current eligible channel permission required")
    return state


def record_permission(dsn,token,w,b,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        abm.reviewer(conn,w,b)
        contact_context(conn,w,b,payload.contact_id)
        source=crm.source_for(conn,w,b,payload.source_authorization_id)
        lock(conn,w,b,f"permission:{payload.contact_id}:{payload.channel}")
        lock(conn,w,b,payload.request_id)
        fields={"contact_id":payload.contact_id,"channel":payload.channel,"state":payload.state,"source_authorization_id":payload.source_authorization_id,"evidence_ref":payload.evidence_ref,"expires_at":payload.expires_at}
        try: prior=crm.one(conn,"permission_events",w,b,payload.request_id)
        except crm.Missing: prior=None
        if prior:
            if any(prior[k]!=v for k,v in fields.items()): raise crm.Conflict("Request ID already in use")
            return prior
        occurred=now()
        crm.command("permission_event",w,b,actor,{"source_id":source,"occurred_at":occurred,**fields})
        event=crm.insert(conn,"permission_events",{"workspace_id":w,"brand_id":b,"id":payload.request_id,"occurred_at":occurred,**fields})
        conn.execute("""INSERT INTO stp.channel_permissions(workspace_id,brand_id,contact_id,channel,current_event_id,state)
            VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT (workspace_id,brand_id,contact_id,channel)
            DO UPDATE SET current_event_id=excluded.current_event_id,state=excluded.state""",(w,b,payload.contact_id,payload.channel,payload.request_id,payload.state))
        crm.audit(conn,w,b,actor,"record","permission_events",event["id"])
        return event


def safe_label(value):
    if not value or len(value)>100 or not re.fullmatch(r"[\w][\w &/(),.\-]{0,99}",value,re.UNICODE) or re.search(r"\.(com|net|org|io|dk|de)\b",value,re.I): return None
    return value


def context_for(conn,w,b,contact,account,payload):
    context={"channel":payload.channel,"tone":payload.tone,"language":payload.language,"objective":payload.objective,
        "industry":safe_label(account["industry"]),"country":account["country_code"],"employee_band":abm.band(account["employees"]),"job_role":safe_label(contact["job_title"])}
    if payload.objective=="follow-up" and not payload.interaction_id: raise crm.Conflict("Select a recorded contact interaction for follow-up")
    if payload.interaction_id:
        event=ce.contact_event(conn,w,b,contact["id"],account["id"],payload.interaction_id)
        context["recorded_interaction"]={"type":event["event_type"],"days_ago":(now()-event["occurred_at"]).days,"lifecycle":ce.lifecycle(conn,w,b,account["id"])}
    if payload.profile_id:
        profile,_=abm.get_profile(conn,w,b,payload.profile_id)
        target=conn.execute("SELECT id FROM stp.abm_targets WHERE workspace_id=%s AND brand_id=%s AND icp_version_id=%s AND account_id=%s AND status='approved'",(w,b,payload.profile_id,account["id"])).fetchone()
        if not target: raise Forbidden("Approved ABM target required for profile context")
        context["profile_fit"]=abm.fit(profile["criteria"],account)["details"]
    return context


def latest(conn,w,b,group):
    return conn.execute("SELECT * FROM stp.outreach_drafts WHERE workspace_id=%s AND brand_id=%s AND draft_group=%s ORDER BY revision DESC LIMIT 1",(w,b,group)).fetchone()


def revision(conn,w,b,previous,contact,channel,request_id):
    if previous is None: return request_id,1,None
    old=crm.one(conn,"outreach_drafts",w,b,previous)
    lock(conn,w,b,old["draft_group"])
    if old["contact_id"]!=contact or old["channel"]!=channel or latest(conn,w,b,old["draft_group"])["id"]!=old["id"]:
        raise crm.Conflict("Revision must use the latest draft for this contact and channel")
    return old["draft_group"],old["revision"]+1,old["campaign_id"]


def save_draft(conn,w,b,actor,key,group,number,contact,channel,campaign,body,evidence,author,run=None):
    fields={"draft_group":group,"revision":number,"contact_id":contact,"campaign_id":campaign,"channel":channel,"body":body,
        "supporting_evidence_ref":evidence,"author_kind":author,"generator_ref":f"{ai_icp.PROVIDER}:{ai_icp.MODEL}" if run else None,"ai_run_id":run}
    crm.command("outreach_draft",w,b,actor,fields)
    row=crm.insert(conn,"outreach_drafts",{"workspace_id":w,"brand_id":b,"id":key,"created_by":actor,**fields})
    crm.audit(conn,w,b,actor,"create","outreach_drafts",key)
    return row


def generate(dsn,token,w,b,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        contact,account,source=contact_context(conn,w,b,payload.contact_id)
        state=require_permission(conn,w,b,payload.contact_id,payload.channel)
        lock(conn,w,b,payload.request_id)
        request_hash=abm.fingerprint(payload.model_dump(mode="json"))
        try: prior=crm.one(conn,"ai_runs",w,b,payload.request_id)
        except crm.Missing: prior=None
        if prior:
            if prior["purpose"]!="outreach" or not prior["input_evidence_ref"].startswith("request:"+request_hash+":"): raise crm.Conflict("Request ID already in use")
            return {"status":prior["status"],"draft":crm.one(conn,"outreach_drafts",w,b,payload.request_id) if prior["status"]=="completed" else None}
        group,number,campaign=revision(conn,w,b,payload.previous_draft_id,payload.contact_id,payload.channel,payload.request_id)
        context=context_for(conn,w,b,contact,account,payload)
        evidence={"contact_id":str(contact["id"]),"account_id":str(account["id"]),"permission_event_id":str(state["current_event_id"]),"profile_id":str(payload.profile_id) if payload.profile_id else None,"interaction_id":str(payload.interaction_id) if payload.interaction_id else None,"context":context}
        input_ref="request:"+request_hash+":"+abm.fingerprint(evidence)
        request={"source_id":source,"source_authorization_id":contact["source_authorization_id"],"purpose":"outreach","request_key":str(payload.request_id),"provider":ai_icp.PROVIDER,"model_ref":ai_icp.MODEL,"input_evidence_ref":input_ref}
        crm.command("ai_generation_request",w,b,actor,request)
        crm.insert(conn,"ai_runs",{"workspace_id":w,"brand_id":b,"id":payload.request_id,"requested_by":actor,"status":"queued",**{k:v for k,v in request.items() if k!="source_id"}})
        try:
            copy=ai_outreach.generate(context)
            body=ai_outreach.render(copy,payload.channel,contact["name"],account["name"])
        except ai_icp.AIError:
            crm.update(conn,"ai_runs",w,b,payload.request_id,{"status":"failed","finished_at":now()})
            crm.audit(conn,w,b,actor,"failed","ai_runs",payload.request_id)
            return {"status":"failed","draft":None}
        artifact={"copy":copy,"body":body,"evidence":evidence}
        outcome={"status":"completed","output_ref":"inline:outreach-v1:"+json.dumps(artifact,sort_keys=True,ensure_ascii=True,separators=(",",":")),"output_sha256":abm.fingerprint(artifact),"finished_at":now()}
        crm.command("ai_generation_result",w,b,actor,{"ai_run_id":payload.request_id,**outcome})
        crm.update(conn,"ai_runs",w,b,payload.request_id,outcome)
        draft=save_draft(conn,w,b,actor,payload.request_id,group,number,payload.contact_id,payload.channel,campaign,body,input_ref,"ai",payload.request_id)
        return {"status":"completed","draft":draft}


def edit(dsn,token,w,b,key,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        old=crm.one(conn,"outreach_drafts",w,b,key)
        contact_context(conn,w,b,old["contact_id"])
        require_permission(conn,w,b,old["contact_id"],old["channel"])
        lock(conn,w,b,payload.request_id)
        try: normalized=ai_outreach.validate_body(payload.body,old["channel"])
        except ai_icp.AIError as exc: raise crm.Conflict(str(exc)) from None
        try: existing=crm.one(conn,"outreach_drafts",w,b,payload.request_id)
        except crm.Missing: existing=None
        if existing:
            if existing["body"]!=normalized or existing["draft_group"]!=old["draft_group"] or existing["author_kind"]!="human" or existing["supporting_evidence_ref"]!="revision:"+str(key): raise crm.Conflict("Request ID already in use")
            return existing
        group,number,campaign=revision(conn,w,b,key,old["contact_id"],old["channel"],payload.request_id)
        return save_draft(conn,w,b,actor,payload.request_id,group,number,old["contact_id"],old["channel"],campaign,normalized,"revision:"+str(key),"human")


def review(dsn,token,w,b,key,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        abm.reviewer(conn,w,b)
        draft=crm.one(conn,"outreach_drafts",w,b,key)
        if payload.decision=="approved":
            try: ai_outreach.validate_body(draft["body"],draft["channel"])
            except ai_icp.AIError as exc: raise crm.Conflict(str(exc)) from None
            contact_context(conn,w,b,draft["contact_id"])
            require_permission(conn,w,b,draft["contact_id"],draft["channel"])
            if re.search(r"\{\{[^}]*\}\}|\[(?:Sender|Contact|Company) name\]",draft["body"],re.I): raise crm.Conflict("Resolve personalization placeholders before approval")
        lock(conn,w,b,draft["draft_group"])
        if latest(conn,w,b,draft["draft_group"])["id"]!=key: raise crm.Conflict("Only the latest revision can be reviewed")
        prior=conn.execute("SELECT * FROM stp.outreach_reviews WHERE workspace_id=%s AND brand_id=%s AND draft_id=%s",(w,b,key)).fetchone()
        if prior:
            if prior["decision"]!=payload.decision or prior["reason"]!=payload.reason: raise crm.Conflict("Review already recorded; create a revision")
            return prior
        fields={"draft_id":key,"contact_id":draft["contact_id"],"channel":draft["channel"],"decision":payload.decision,"reason":payload.reason,"reviewed_at":now()}
        crm.command("outreach_review",w,b,actor,fields)
        row=crm.insert(conn,"outreach_reviews",{"workspace_id":w,"brand_id":b,"reviewer_id":actor,**fields})
        crm.audit(conn,w,b,actor,"review","outreach_reviews",row["id"])
        return row


def queue(dsn,token,w,b):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        rows=conn.execute("""SELECT d.*,r.decision,r.reason AS review_reason,r.reviewer_id,r.reviewed_at,
            d.revision=(SELECT max(x.revision) FROM stp.outreach_drafts x WHERE x.workspace_id=d.workspace_id AND x.brand_id=d.brand_id AND x.draft_group=d.draft_group) AS latest
            FROM stp.outreach_drafts d LEFT JOIN stp.outreach_reviews r ON (r.workspace_id,r.brand_id,r.draft_id)=(d.workspace_id,d.brand_id,d.id)
            WHERE d.workspace_id=%s AND d.brand_id=%s ORDER BY d.created_at DESC,d.id LIMIT 200""",(w,b)).fetchall()
        for row in rows:
            row["permission"]=permission(conn,w,b,row["contact_id"],row["channel"])
            row["queue_status"]="superseded" if not row["latest"] else row["decision"] or "pending"
        return rows


def permissions(dsn,token,w,b,contact_id):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        crm.one(conn,"contacts",w,b,contact_id)
        return {channel:permission(conn,w,b,contact_id,channel) for channel in ai_outreach.CHANNEL_LIMITS}
