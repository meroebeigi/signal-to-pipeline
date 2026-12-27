"""Evidence-constrained campaign diagnosis, AI suggestions and human-reviewed tasks."""
from datetime import date,timedelta
import json
from uuid import UUID
from backend import abm,ai_campaign,ai_icp,crm,dashboard,customer_evidence as ce
from backend.auth import Forbidden

MIN_ACCOUNTS=5
MIN_WINS=2


def actions(context):
    if context["touchpoints"]==0 and context["first_touch_wins"]==0:
        return {"priority":"evidence_needed","reason":"No recorded campaign touches or wins in this period","allowed_actions":["review_tracking","verify_attribution"]}
    if context["spend_minor"] is None or context["cost_partial"] or context["market_spend_unavailable"] or context["unattributed_wins"]:
        permitted=[]
        if context["spend_minor"] is None or context["cost_partial"] or context["market_spend_unavailable"]: permitted.append("reconcile_spend")
        if context["unattributed_wins"]: permitted.append("verify_attribution")
        return {"priority":"evidence_needed","reason":"Recorded spend or attribution coverage is incomplete","allowed_actions":permitted+["review_tracking"]}
    if context["accounts_touched"]<MIN_ACCOUNTS or context["first_touch_wins"]<MIN_WINS or context["booked_return_pct"] is None:
        return {"priority":"investigate","reason":"Limited observed account or win sample","allowed_actions":["review_sample","review_message","review_targeting"]}
    if context["booked_return_pct"]<0:
        return {"priority":"investigate","reason":"Recorded first-touch booked-return proxy is negative","allowed_actions":["review_budget_allocation","review_message","review_targeting"]}
    return {"priority":"monitor","reason":"Recorded positive or neutral booked-return proxy with minimum observed sample","allowed_actions":["review_budget_allocation","review_message","review_targeting","monitor_results"]}


def campaign_row(report,key):
    return next((r for r in report["campaigns"] if r["campaign_id"]==key),{"touchpoints":0,"accounts_touched":0,"first_touch_wins":0,"booked_value_minor":None,"spend_minor":None,"cost_partial":False,"booked_return_pct":None})


def audience(data,key,start,end,market,as_of):
    lo,hi=dashboard.period_bounds(start,end)
    accounts={r["id"]:r for r in data["accounts"] if market is None or r["country_code"]==market}
    touched={t["account_id"] for t in data["touchpoints"] if t["campaign_id"]==key and t["account_id"] in accounts and lo<=t["occurred_at"]<hi and t["occurred_at"]<=as_of}
    profiles=sorted(data["profiles"],key=lambda p:(p["reviewed_at"],str(p["id"])),reverse=True)
    if not profiles: return {"profile_available":False,"assessed_accounts":0,"high_fit_accounts":None,"approved_target_accounts":None},None
    profile=profiles[0]
    scores=[abm.fit(profile["criteria"],accounts[a]) for a in touched]
    approved={r["account_id"] for r in data["targets"] if r["icp_version_id"]==profile["id"] and r["status"]=="approved"}
    return {"profile_available":True,"assessed_accounts":sum(s["coverage"]>0 for s in scores),"high_fit_accounts":sum(s["coverage"]>0 and s["score"]>=67 for s in scores),"approved_target_accounts":len(touched&approved)},str(profile["id"])


def comparison_reports(data,start,end,currency,market,as_of):
    previous_end=start-timedelta(days=1);previous_start=previous_end-(end-start)
    return dashboard.calculate(data,start,end,currency,market,as_of),dashboard.calculate(data,previous_start,previous_end,currency,market,as_of)

def snapshot_from(data,campaign,start,end,currency,market,as_of,reports=None):
    key=campaign["id"]
    current,previous=reports or comparison_reports(data,start,end,currency,market,as_of)
    row=campaign_row(current,key)
    prior=next((r for r in previous["campaigns"] if r["campaign_id"]==key),None)
    fit,profile_id=audience(data,key,start,end,market,as_of)
    context={"channel":campaign["channel"],"currency":currency,"market":market,"touchpoints":row["touchpoints"],"accounts_touched":row["accounts_touched"],"first_touch_wins":row["first_touch_wins"],"booked_value_minor":row["booked_value_minor"],"spend_minor":row["spend_minor"],"cost_partial":row["cost_partial"],"booked_return_pct":row["booked_return_pct"],"market_spend_unavailable":current["coverage"]["market_spend_unavailable"],"unattributed_wins":current["coverage"]["unattributed_wins"],"audience":fit,
             "prior_period":{k:prior[k] for k in ("touchpoints","accounts_touched","first_touch_wins","booked_value_minor","spend_minor","booked_return_pct")} if prior else None}
    context.update(actions(context))
    return {"campaign_id":str(key),"start":start.isoformat(),"end":end.isoformat(),"currency":currency,"market":market,"profile_id":profile_id,"context":context}


def snapshot(conn,w,b,key,start,end,currency,market):
    campaign=crm.one(conn,"campaigns",w,b,key)
    source=crm.source_for(conn,w,b,campaign["source_authorization_id"])
    data=dashboard.load(conn,w,b)
    if not any(r["id"]==key for r in data["campaigns"]): raise Forbidden("Eligible campaign unavailable")
    return campaign,source,snapshot_from(data,campaign,start,end,currency,market,ce.now())


def overview(dsn,token,w,b,start,end,currency,market):
    with crm.scope(dsn,token,w,b) as (conn,_,info):
        currency=currency or info["default_currency"]
        dashboard.period_bounds(start,end)
        data=dashboard.load(conn,w,b);as_of=ce.now()
        reports=comparison_reports(data,start,end,currency,market,as_of)
        rows=[{"id":c["id"],"name":c["name"],**snapshot_from(data,c,start,end,currency,market,as_of,reports)["context"]} for c in data["campaigns"] if c["created_at"]<=as_of]
        order={"evidence_needed":0,"investigate":1,"monitor":2}
        return {"currency":currency,"market":market,"start":start,"end":end,"source_count":data["source_count"],"available_markets":sorted({a["country_code"] for a in data["accounts"] if a["country_code"]}),"campaigns":sorted(rows,key=lambda x:(order[x["priority"]],str(x["id"])))[:200]}


def artifact(row):
    if row["purpose"]!="campaign_optimization" or row["status"]!="completed" or not row["output_ref"].startswith("inline:campaign-opt-v1:"): raise crm.Conflict("Completed campaign recommendation required")
    data=json.loads(row["output_ref"].removeprefix("inline:campaign-opt-v1:"))
    if abm.fingerprint(data)!=row["output_sha256"]: raise crm.Conflict("Campaign recommendation integrity check failed")
    return data


def generate(dsn,token,w,b,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,info):
        currency=payload.currency or info["default_currency"]
        campaign,source,evidence=snapshot(conn,w,b,payload.campaign_id,payload.start,payload.end,currency,payload.market)
        ce.lock(conn,w,b,payload.request_id)
        request_hash=abm.fingerprint({**payload.model_dump(mode="json"),"currency":currency})
        try: prior=crm.one(conn,"ai_runs",w,b,payload.request_id)
        except crm.Missing: prior=None
        if prior:
            if prior["purpose"]!="campaign_optimization" or not prior["input_evidence_ref"].startswith("request:"+request_hash+":"): raise crm.Conflict("Request ID already in use")
            return {"id":prior["id"],"status":prior["status"],"recommendation":artifact(prior) if prior["status"]=="completed" else None}
        fields={"source_id":source,"source_authorization_id":campaign["source_authorization_id"],"purpose":"campaign_optimization","request_key":str(payload.request_id),"provider":ai_icp.PROVIDER,"model_ref":ai_icp.MODEL,"input_evidence_ref":"request:"+request_hash+":"+abm.fingerprint(evidence)}
        crm.command("ai_generation_request",w,b,actor,fields)
        crm.insert(conn,"ai_runs",{"workspace_id":w,"brand_id":b,"id":payload.request_id,"requested_by":actor,"status":"queued",**{k:v for k,v in fields.items() if k!="source_id"}})
        try: proposal=ai_campaign.validate(ai_campaign.generate(evidence["context"]),evidence["context"])
        except ai_icp.AIError:
            crm.update(conn,"ai_runs",w,b,payload.request_id,{"status":"failed","finished_at":ce.now()})
            crm.audit(conn,w,b,actor,"failed","ai_runs",payload.request_id)
            return {"id":payload.request_id,"status":"failed","recommendation":None}
        data={"evidence":evidence,"suggestion":proposal}
        fields={"status":"completed","output_ref":"inline:campaign-opt-v1:"+json.dumps(data,sort_keys=True,ensure_ascii=True,separators=(",",":")),"output_sha256":abm.fingerprint(data),"finished_at":ce.now()}
        crm.command("ai_generation_result",w,b,actor,{"ai_run_id":payload.request_id,**fields})
        crm.update(conn,"ai_runs",w,b,payload.request_id,fields)
        crm.audit(conn,w,b,actor,"completed","ai_runs",payload.request_id)
        return {"id":payload.request_id,"status":"completed","recommendation":data}


def reviewed(conn,w,b,key):
    return conn.execute("SELECT * FROM stp.campaign_optimization_reviews WHERE workspace_id=%s AND brand_id=%s AND ai_run_id=%s",(w,b,key)).fetchone()


def recommendations(dsn,token,w,b):
    with crm.scope(dsn,token,w,b) as (conn,_,__):
        from analysis.v2.eligibility import EligibilityError
        rows=conn.execute("SELECT * FROM stp.ai_runs WHERE workspace_id=%s AND brand_id=%s AND purpose='campaign_optimization' ORDER BY created_at DESC LIMIT 100",(w,b)).fetchall()
        result=[]
        for row in rows:
            try: crm.source_for(conn,w,b,row["source_authorization_id"])
            except (Forbidden,EligibilityError): continue
            result.append({"id":row["id"],"status":row["status"],"recommendation":artifact(row) if row["status"]=="completed" else None,"review":reviewed(conn,w,b,row["id"])})
        return result


def review(dsn,token,w,b,key,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        abm.reviewer(conn,w,b);ce.lock(conn,w,b,key)
        run=crm.one(conn,"ai_runs",w,b,key);data=artifact(run);evidence=data["evidence"]
        crm.source_for(conn,w,b,run["source_authorization_id"])
        campaign=crm.one(conn,"campaigns",w,b,UUID(evidence["campaign_id"]))
        crm.source_for(conn,w,b,campaign["source_authorization_id"])
        prior=reviewed(conn,w,b,key)
        if prior:
            if prior["decision"]!=payload.decision or prior["reason"]!=payload.reason: raise crm.Conflict("Recommendation already reviewed")
            return prior
        approved=payload.decision=="approved"
        if approved:
            _,__,current=snapshot(conn,w,b,campaign["id"],date.fromisoformat(evidence["start"]),date.fromisoformat(evidence["end"]),evidence["currency"],evidence["market"])
            if abm.fingerprint(current)!=abm.fingerprint(evidence): raise crm.Conflict("Campaign evidence changed; generate a new recommendation")
        reviewed_at=ce.now()
        row=crm.insert(conn,"campaign_optimization_reviews",{"workspace_id":w,"brand_id":b,"id":key,"campaign_id":campaign["id"],"ai_run_id":key,"source_authorization_id":campaign["source_authorization_id"],"decision":payload.decision,"reviewer_id":actor,"reviewed_at":reviewed_at,"reason":payload.reason,"output_sha256":run["output_sha256"],"task_state":"open" if approved else None,"task_due_at":reviewed_at+timedelta(days=data["suggestion"]["due_days"]) if approved else None})
        crm.audit(conn,w,b,actor,"review","campaign_optimization_reviews",key)
        return row


def finish(dsn,token,w,b,key,payload):
    with crm.scope(dsn,token,w,b,True) as (conn,actor,_):
        abm.reviewer(conn,w,b)
        row=crm.one(conn,"campaign_optimization_reviews",w,b,key,True)
        crm.source_for(conn,w,b,row["source_authorization_id"])
        if row["task_state"]==payload.state: return row
        if row["task_state"]!="open": raise crm.Conflict("Only an open campaign task can be finished")
        updated=crm.update(conn,"campaign_optimization_reviews",w,b,key,{"task_state":payload.state,"task_finished_at":ce.now(),"task_finished_by":actor})
        crm.audit(conn,w,b,actor,payload.state,"campaign_optimization_reviews",key)
        return updated
