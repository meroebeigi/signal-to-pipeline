"""Tenant-scoped CRM commands. Operational source and SQL authorizations are both required."""
from contextlib import contextmanager
import csv
import io
from datetime import datetime, timezone, timedelta
from uuid import uuid5

from psycopg import errors, sql
from psycopg.types.json import Jsonb
from analysis.v2.eligibility import EligibilityGuard, EligibilityError
from database.v2.contracts import validate_command
from backend.auth import authenticated, Forbidden, normalize_email


class Missing(ValueError):
    pass


class Conflict(ValueError):
    pass


@contextmanager
def scope(dsn, token, workspace, brand, write=False):
    with authenticated(dsn, token, workspace) as (conn, actor):
        row = conn.execute("""SELECT b.id,b.default_currency,stp.workspace_role(b.workspace_id) AS role,
            stp.can_write_brand(b.workspace_id,b.id) AS writable
            FROM stp.brands b JOIN stp.workspaces w ON w.id=b.workspace_id
            WHERE b.workspace_id=%s AND b.id=%s AND b.active AND w.mode='operational'""",
                           (workspace,brand)).fetchone()
        if not row or (write and not row["writable"]):
            raise Forbidden("Workspace or brand unavailable")
        yield conn,actor["user_id"],row


def source_for(conn, workspace, brand, authorization):
    row=conn.execute("""SELECT source_id FROM stp.source_authorizations
        WHERE workspace_id=%s AND brand_id=%s AND id=%s AND mode='operational' AND status='active'
        AND valid_from<=clock_timestamp() AND (valid_until IS NULL OR valid_until>clock_timestamp())""",
        (workspace,brand,authorization)).fetchone()
    if not row:
        raise Forbidden("Active operational source authorization required")
    EligibilityGuard().authorize_source(row["source_id"],"operational")
    return row["source_id"]


def command(kind, workspace, brand, actor, fields):
    trusted={"workspace_id":workspace,"brand_id":brand,"actor_id":actor,"mode":"operational"}
    return validate_command({**trusted,"schema_version":"2.0","kind":kind,**fields},trusted)


def one(conn, table, workspace, brand, key, lock=False):
    query=sql.SQL("SELECT * FROM stp.{} WHERE workspace_id=%s AND brand_id=%s AND id=%s").format(sql.Identifier(table))
    if lock: query+=sql.SQL(" FOR UPDATE")
    row=conn.execute(query,(workspace,brand,key)).fetchone()
    if not row: raise Missing("Record unavailable")
    return row


def insert(conn, table, fields):
    query=sql.SQL("INSERT INTO stp.{} ({}) VALUES ({}) RETURNING *").format(
        sql.Identifier(table),sql.SQL(",").join(map(sql.Identifier,fields)),
        sql.SQL(",").join(sql.Placeholder() for _ in fields))
    return conn.execute(query,tuple(fields.values())).fetchone()


def update(conn, table, workspace, brand, key, fields):
    query=sql.SQL("UPDATE stp.{} SET {} WHERE workspace_id=%s AND brand_id=%s AND id=%s RETURNING *").format(
        sql.Identifier(table),sql.SQL(",").join(sql.SQL("{}=%s").format(sql.Identifier(k)) for k in fields))
    return conn.execute(query,(*fields.values(),workspace,brand,key)).fetchone()


def audit(conn, workspace, brand, actor, action, entity, key):
    conn.execute("""INSERT INTO stp.audit_events(workspace_id,brand_id,actor_id,action,entity_type,entity_ref,details)
        VALUES (%s,%s,%s,%s,%s,%s,%s)""",(workspace,brand,actor,action,entity,str(key),Jsonb({})))


def create_once(conn, table, fields):
    # The caller supplies a request UUID as the record UUID. A retry of the same payload is inert.
    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                 (str(fields["workspace_id"])+":"+str(fields["brand_id"])+":"+str(fields["id"]),))
    try:
        existing=one(conn,table,fields["workspace_id"],fields["brand_id"],fields["id"])
    except Missing:
        return insert(conn,table,fields),True
    if any(existing[k]!=v for k,v in fields.items()):
        raise Conflict("Request ID already exists with different data")
    return existing,False


def list_view(dsn, token, workspace, brand, resource, limit=100, offset=0):
    choices={
        "accounts":"accounts","contacts":"contacts","opportunities":"opportunities",
        "stages":"pipeline_stages","handoffs":"handoffs","activity":"activity_events","history":"stage_history"}
    with scope(dsn,token,workspace,brand) as (conn,_,info):
        if resource=="sources":
            rows=conn.execute("""SELECT id,source_id,purpose,valid_until FROM stp.source_authorizations
                WHERE workspace_id=%s AND brand_id=%s AND mode='operational' AND status='active'
                AND valid_from<=now() AND (valid_until IS NULL OR valid_until>now()) ORDER BY source_id""",(workspace,brand)).fetchall()
            eligible=[]
            for row in rows:
                try: EligibilityGuard().authorize_source(row["source_id"],"operational")
                except EligibilityError: continue
                eligible.append(row)
            return eligible
        if resource=="assignees":
            return conn.execute("SELECT * FROM stp.crm_assignees(%s,%s)",(workspace,brand)).fetchall()
        if resource=="handoffs":
            return conn.execute("""SELECT h.*, COALESCE(e.facts->>'handoff_kind','manual') AS handoff_kind,
                e.facts->>'approved_draft_id' AS approved_draft_id,
                e.facts->>'review_id' AS review_id
                FROM stp.handoffs h JOIN stp.activity_events e ON (e.workspace_id,e.brand_id,e.id)=
                    (h.workspace_id,h.brand_id,h.trigger_event_id)
                WHERE h.workspace_id=%s AND h.brand_id=%s ORDER BY h.assigned_at DESC,h.id LIMIT %s OFFSET %s""",
                (workspace,brand,limit,offset)).fetchall()
        table=choices[resource]
        order={"stages":"ordinal, id","activity":"occurred_at DESC, id","history":"changed_at DESC, id",
               "handoffs":"assigned_at DESC, id"}.get(resource,"created_at DESC, id")
        where=" AND archived_at IS NULL" if resource in ("accounts","contacts") else ""
        query=sql.SQL("SELECT * FROM stp.{} WHERE workspace_id=%s AND brand_id=%s"+where+" ORDER BY "+order+" LIMIT %s OFFSET %s").format(sql.Identifier(table))
        return conn.execute(query,(workspace,brand,limit,offset)).fetchall()


def configure_stage(dsn,token,workspace,brand,payload):
    with scope(dsn,token,workspace,brand,True) as (conn,actor,info):
        if info["role"] not in ("owner","admin"): raise Forbidden("Stage configuration requires workspace administration")
        row,created=create_once(conn,"pipeline_stages",{"workspace_id":workspace,"brand_id":brand,"id":payload.request_id,
             "code":payload.code,"name":payload.name,"lifecycle":payload.lifecycle,"outcome":payload.outcome,"ordinal":payload.ordinal})
        if created: audit(conn,workspace,brand,actor,"create","pipeline_stage",row["id"])
        return row


def save_entity(dsn,token,workspace,brand,entity,payload,record_id=None):
    kind="account_upsert" if entity=="accounts" else "contact_upsert"
    id_field="account_id" if entity=="accounts" else "contact_id"
    with scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        fields=payload.model_dump(exclude={"request_id"})
        authorization=fields.pop("source_authorization_id")
        source=source_for(conn,workspace,brand,authorization)
        if record_id is not None and payload.request_id!=record_id:
            raise Conflict("Record ID differs from request")
        key=record_id or payload.request_id
        checked=command(kind,workspace,brand,actor,{"source_id":source,"source_authorization_id":authorization,
             id_field:key,**fields})
        fields={k:getattr(checked,k) for k in fields}
        if entity=="contacts":
            if fields.get("email"): fields["email"]=normalize_email(fields["email"])
            account=one(conn,"accounts",workspace,brand,fields["account_id"])
            if account["archived_at"]: raise Conflict("Account archived")
        if record_id:
            existing=one(conn,entity,workspace,brand,key,True)
            if existing["archived_at"] or existing["source_authorization_id"]!=authorization:
                raise Conflict("Archived record or immutable source differs")
            if entity=="contacts" and existing["account_id"]!=fields["account_id"]:
                raise Conflict("Contact account is immutable")
            row=update(conn,entity,workspace,brand,key,fields)
            audit(conn,workspace,brand,actor,"update",entity,key)
        else:
            row,created=create_once(conn,entity,{"workspace_id":workspace,"brand_id":brand,"id":key,
                  "source_authorization_id":authorization,**fields})
            if created: audit(conn,workspace,brand,actor,"create",entity,key)
        return row


def open_opportunity(dsn,token,workspace,brand,payload):
    with scope(dsn,token,workspace,brand,True) as (conn,actor,info):
        fields=payload.model_dump(exclude={"request_id"})
        authorization=fields["source_authorization_id"]
        source=source_for(conn,workspace,brand,authorization)
        checked=command("opportunity_open",workspace,brand,actor,{"source_id":source,**fields})
        fields={k:getattr(checked,k) for k in fields}
        stage=one(conn,"pipeline_stages",workspace,brand,fields["stage_id"])
        account=one(conn,"accounts",workspace,brand,fields["account_id"])
        if account["archived_at"] or stage["outcome"]!="open" or fields["currency"]!=info["default_currency"]:
            raise Conflict("Opportunity requires active account, open stage and brand currency")
        if fields.get("contact_id"):
            contact=one(conn,"contacts",workspace,brand,fields["contact_id"])
            if contact["archived_at"] or contact["account_id"]!=fields["account_id"]:
                raise Conflict("Contact unavailable for account")
        row,created=create_once(conn,"opportunities",{"workspace_id":workspace,"brand_id":brand,"id":payload.request_id,
                                             "outcome":"open",**fields})
        if created: audit(conn,workspace,brand,actor,"open","opportunity",row["id"])
        return row


def transition(dsn,token,workspace,brand,key,payload):
    with scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        current=one(conn,"opportunities",workspace,brand,key,True)
        source=source_for(conn,workspace,brand,current["source_authorization_id"])
        target=one(conn,"pipeline_stages",workspace,brand,payload.next_stage_id)
        if current["outcome"]!="open" or current["stage_id"]!=payload.previous_stage_id or target["id"]==current["stage_id"]:
            raise Conflict("Opportunity stage changed or already closed")
        if (target["outcome"]=="won")!=(payload.won_value_minor is not None):
            raise Conflict("Won stage requires a recorded deal value")
        now=datetime.now(timezone.utc)
        event_id=payload.request_id
        command("stage_transition",workspace,brand,actor,{"opportunity_id":key,"event_id":event_id,
             "previous_stage_id":current["stage_id"],"next_stage_id":target["id"],"changed_at":now,"reason":payload.reason})
        event_fields={"source_authorization_id":current["source_authorization_id"],"account_id":current["account_id"],
             "contact_id":current["contact_id"],"opportunity_id":key,"event_type":"stage_transition","external_key":str(event_id),
             "occurred_at":now,"received_at":now,"facts":{"reason":payload.reason}}
        command("activity_event",workspace,brand,actor,{"source_id":source,**event_fields})
        insert(conn,"activity_events",{"workspace_id":workspace,"brand_id":brand,"id":event_id,**{k:v for k,v in event_fields.items() if k!="facts"},"facts":Jsonb(event_fields["facts"])})
        history=insert(conn,"stage_history",{"workspace_id":workspace,"brand_id":brand,"opportunity_id":key,
             "event_id":event_id,"previous_stage_id":current["stage_id"],"next_stage_id":target["id"],
             "actor_id":actor,"changed_at":now,"reason":payload.reason})
        row=update(conn,"opportunities",workspace,brand,key,{"stage_id":target["id"],"outcome":target["outcome"],
             "current_transition_id":history["id"],"closed_at":None if target["outcome"]=="open" else now,
             "won_value_minor":payload.won_value_minor})
        audit(conn,workspace,brand,actor,"transition","opportunity",key)
        return row


def create_handoff_in_scope(conn,workspace,brand,actor,current,source,payload,facts):
    """Persist the trigger event and handoff in the same scoped transaction."""
    if current["outcome"]!="open": raise Conflict("Opportunity closed")
    now=datetime.now(timezone.utc)
    event_fields={"source_authorization_id":current["source_authorization_id"],"account_id":current["account_id"],
      "contact_id":current["contact_id"],"opportunity_id":current["id"],"event_type":"handoff_requested","external_key":str(payload.request_id),
      "occurred_at":now,"received_at":now,"facts":facts}
    command("activity_event",workspace,brand,actor,{"source_id":source,**event_fields})
    event=insert(conn,"activity_events",{"workspace_id":workspace,"brand_id":brand,**{k:v for k,v in event_fields.items() if k!="facts"},"facts":Jsonb(event_fields["facts"])})
    due=now+timedelta(minutes=payload.sla_minutes)
    fields={"opportunity_id":current["id"],"trigger_event_id":event["id"],"assigned_to":payload.assigned_to,
            "team":payload.team,"assigned_at":now,"due_at":due}
    command("handoff_request",workspace,brand,actor,fields)
    row=insert(conn,"handoffs",{"workspace_id":workspace,"brand_id":brand,"id":payload.request_id,"state":"open",**fields})
    audit(conn,workspace,brand,actor,"request","handoff",row["id"])
    return row

def request_handoff(dsn,token,workspace,brand,key,payload):
    with scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        current=one(conn,"opportunities",workspace,brand,key,True)
        source=source_for(conn,workspace,brand,current["source_authorization_id"])
        return create_handoff_in_scope(conn,workspace,brand,actor,current,source,payload,{"team":payload.team})


def decide_handoff(dsn,token,workspace,brand,key,payload):
    with scope(dsn,token,workspace,brand,True) as (conn,actor,info):
        handoff=one(conn,"handoffs",workspace,brand,key,True)
        if handoff["state"]!="open": raise Conflict("Handoff already decided")
        if handoff["assigned_to"]!=actor and info["role"] not in ("owner","admin"):
            raise Forbidden("Only assigned reviewer or workspace administrator may decide")
        opportunity=one(conn,"opportunities",workspace,brand,handoff["opportunity_id"],True)
        source_for(conn,workspace,brand,opportunity["source_authorization_id"])
        if payload.decision=="accepted" and opportunity["outcome"]!="open":
            raise Conflict("Cannot accept a handoff for a closed opportunity")
        if payload.decision=="accepted":
            from backend import reviewed_handoff
            reviewed_handoff.revalidate_for_acceptance(conn,workspace,brand,handoff,opportunity)
        now=datetime.now(timezone.utc)
        command("handoff_decision",workspace,brand,actor,{"handoff_id":key,"decision":payload.decision,"decided_at":now,"reason":payload.reason})
        row=update(conn,"handoffs",workspace,brand,key,{"state":payload.decision,"decided_by":actor,"decided_at":now,"decision_reason":payload.reason})
        if payload.decision=="accepted":
            update(conn,"opportunities",workspace,brand,opportunity["id"],{"owner_id":handoff["assigned_to"]})
        audit(conn,workspace,brand,actor,"decision","handoff",key)
        return row


def import_accounts(dsn,token,workspace,brand,payload):
    """Import a bounded, previously audited CSV; failed batch rolls back in full."""
    with scope(dsn,token,workspace,brand,True) as (conn,actor,_):
        authorization=payload.source_authorization_id
        source=source_for(conn,workspace,brand,authorization)
        guard=EligibilityGuard()
        record=guard.file_record(source,payload.file_id,"operational")
        command("import",workspace,brand,actor,{"source_id":source,"source_authorization_id":authorization,
            "origin":"csv","file_id":payload.file_id,"file_sha256":payload.file_sha256,
            "idempotency_key":str(payload.request_id)})
        if record["bytes"]>5_000_000: raise Conflict("CSV exceeds the 5 MB account import limit")
        conn.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s,0))",
                     (str(workspace)+":"+str(authorization)+":"+str(payload.request_id),))
        prior=conn.execute("""SELECT * FROM stp.import_jobs WHERE workspace_id=%s AND brand_id=%s
            AND source_authorization_id=%s AND idempotency_key=%s""",
            (workspace,brand,authorization,str(payload.request_id))).fetchone()
        if prior:
            if prior["file_id"]!=payload.file_id or prior["file_sha256"]!=payload.file_sha256:
                raise Conflict("Import request ID already belongs to another file")
            return import_summary(conn,workspace,prior["id"])
        with guard.open_audited_input(source,payload.file_id,"operational") as stream:
            raw=stream.read().decode("utf-8-sig")
        reader=csv.DictReader(io.StringIO(raw),delimiter=record["delimiter"])
        permitted={"name","domain","industry","employees","country_code","external_key"}
        if not reader.fieldnames or len(set(reader.fieldnames))!=len(reader.fieldnames) or "name" not in reader.fieldnames or not set(reader.fieldnames).issubset(permitted):
            raise Conflict("CSV requires name and only the documented account columns")
        rows=list(reader)
        if not rows or len(rows)>1000: raise Conflict("CSV requires 1–1,000 account records")
        job=insert(conn,"import_jobs",{"workspace_id":workspace,"brand_id":brand,"source_authorization_id":authorization,
            "source_id":source,"mode":"operational","origin":"csv","file_id":payload.file_id,"file_sha256":payload.file_sha256,
            "idempotency_key":str(payload.request_id),"initiated_by":actor,"status":"running"})
        for number,row in enumerate(rows,2):
            if None in row or any(v is None for v in row.values()): raise Conflict(f"Malformed CSV row {number}")
            fields={k:v.strip() or None for k,v in row.items()}
            if fields.get("employees") is not None:
                try: fields["employees"]=int(fields["employees"])
                except ValueError: raise Conflict(f"Invalid employee count at CSV row {number}") from None
            checked=command("account_upsert",workspace,brand,actor,{"source_id":source,"source_authorization_id":authorization,
                "import_job_id":job["id"],**fields})
            key=uuid5(payload.request_id,str(number))
            account=insert(conn,"accounts",{"workspace_id":workspace,"brand_id":brand,"id":key,
                "source_authorization_id":authorization,"import_job_id":job["id"],
                **{k:getattr(checked,k) for k in fields}})
            insert(conn,"import_rows",{"workspace_id":workspace,"job_id":job["id"],"row_locator":str(number),
                "status":"accepted","record_ref":str(account["id"])})
        conn.execute("UPDATE stp.import_jobs SET status='completed',finished_at=now() WHERE workspace_id=%s AND id=%s",
                     (workspace,job["id"]))
        audit(conn,workspace,brand,actor,"import","accounts",job["id"])
        return import_summary(conn,workspace,job["id"])


def import_summary(conn,workspace,job_id):
    return conn.execute("""SELECT j.id,j.status,j.file_id,count(r.row_locator) AS accepted_rows
        FROM stp.import_jobs j LEFT JOIN stp.import_rows r ON (r.workspace_id,r.job_id)=(j.workspace_id,j.id)
        WHERE j.workspace_id=%s AND j.id=%s GROUP BY j.id,j.workspace_id,j.status,j.file_id""",(workspace,job_id)).fetchone()
