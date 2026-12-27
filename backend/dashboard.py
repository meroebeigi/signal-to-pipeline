"""Marketing and sales reporting over independently eligible operational fact grains."""
from collections import Counter, defaultdict
from datetime import datetime, time, timedelta, timezone
from psycopg import sql
from backend import abm, auth, crm, retention, customer_evidence as ce
from analysis.v2.eligibility import EligibilityError


def pct(n,d): return round(100*n/d,2) if d else None

def total(values):
    values=list(values)
    return sum(values) if values else None


def period_bounds(start,end):
    if end<start or (end-start).days>366 or end>datetime.now(timezone.utc).date(): raise ValueError("Select a valid reporting period of up to 367 days ending today or earlier")
    return datetime.combine(start,time.min,timezone.utc),datetime.combine(end+timedelta(days=1),time.min,timezone.utc)


def months(start,end):
    month=start.replace(day=1)
    while month<=end:
        yield month.isoformat()[:7]
        month=(month.replace(day=28)+timedelta(days=4)).replace(day=1)


def load(conn,w,b):
    # All source gates are checked once per distinct brand-local authorization. RLS remains active.
    sources=conn.execute("SELECT id FROM stp.source_authorizations WHERE workspace_id=%s AND brand_id=%s AND mode='operational' AND status='active'",(w,b)).fetchall()
    eligible=set()
    for row in sources:
        try: crm.source_for(conn,w,b,row["id"]);eligible.add(row["id"])
        except (auth.Forbidden,EligibilityError): continue
    def read(table):
        return conn.execute(sql.SQL("SELECT * FROM stp.{} WHERE workspace_id=%s AND brand_id=%s").format(sql.Identifier(table)),(w,b)).fetchall()
    def source_rows(table):
        if not eligible: return []
        return conn.execute(sql.SQL("SELECT * FROM stp.{} WHERE workspace_id=%s AND brand_id=%s AND source_authorization_id=ANY(%s)").format(sql.Identifier(table)),(w,b,list(eligible))).fetchall()
    accounts=source_rows("accounts"); account_ids={r["id"] for r in accounts}
    contacts=[r for r in source_rows("contacts") if r["account_id"] in account_ids]; contact_ids={r["id"] for r in contacts}
    campaigns=source_rows("campaigns"); campaign_ids={r["id"] for r in campaigns}
    partners=source_rows("partners");partner_ids={r["id"] for r in partners}
    opportunities=[r for r in source_rows("opportunities") if r["account_id"] in account_ids and (r["contact_id"] is None or r["contact_id"] in contact_ids)];opp_ids={r["id"] for r in opportunities}
    subscriptions=[r for r in source_rows("subscriptions") if r["account_id"] in account_ids];sub_ids={r["id"] for r in subscriptions}
    touches=[r for r in source_rows("touchpoints") if r["account_id"] in account_ids and (r["contact_id"] is None or r["contact_id"] in contact_ids) and (r["campaign_id"] is None or r["campaign_id"] in campaign_ids) and (r["partner_id"] is None or r["partner_id"] in partner_ids)]
    activity=[r for r in source_rows("activity_events") if r["account_id"] in account_ids and (r["contact_id"] is None or r["contact_id"] in contact_ids) and (r["opportunity_id"] is None or r["opportunity_id"] in opp_ids)]
    activity_ids={r["id"] for r in activity}
    revenue=[r for r in source_rows("revenue_events") if r["account_id"] in account_ids and (r["opportunity_id"] is None or r["opportunity_id"] in opp_ids) and (r["subscription_id"] is None or r["subscription_id"] in sub_ids)]
    spend=[r for r in source_rows("campaign_spend") if r["campaign_id"] in campaign_ids]
    subscription_events=[r for r in source_rows("subscription_events") if r["subscription_id"] in sub_ids]
    profiles=[]
    for r in read("icp_versions"):
        if r["ai_run_id"] is None: continue
        try:
            profile,run=abm.get_profile(conn,w,b,r["id"])
            if run["source_authorization_id"] in eligible: profiles.append(profile)
        except (auth.Forbidden,EligibilityError,crm.Missing): continue
    profile_ids={r["id"] for r in profiles}
    all_history=read("stage_history")
    history=[r for r in all_history if r["opportunity_id"] in opp_ids and r["event_id"] in activity_ids]
    incomplete_history={r["opportunity_id"] for r in all_history if r["opportunity_id"] in opp_ids and r["event_id"] not in activity_ids}
    return {"source_count":len(eligible),"accounts":accounts,"contacts":contacts,"opportunities":opportunities,"campaigns":campaigns,"partners":partners,"touchpoints":touches,"revenue":revenue,"spend":spend,"subscriptions":subscriptions,"subscription_events":subscription_events,"activity":activity,"stages":read("pipeline_stages"),"history":history,"incomplete_history":incomplete_history,"profiles":profiles,"targets":[r for r in read("abm_targets") if r["icp_version_id"] in profile_ids and r["account_id"] in account_ids]}


def calculate(data,start,end,currency,market=None,as_of=None):
    lo,hi=period_bounds(start,end);now=as_of or datetime.now(timezone.utc)
    inside=lambda x: lo<=x<hi and x<=now
    accounts={r["id"]:r for r in data["accounts"] if market is None or r["country_code"]==market}
    current={key for key,r in accounts.items() if not r["archived_at"] and r["created_at"]<=now}
    stages={r["id"]:r for r in data["stages"]}
    opportunities=[r for r in data["opportunities"] if r["account_id"] in accounts and r["created_at"]<=now]
    money=[r for r in opportunities if r["currency"]==currency]
    closed=[r for r in money if r["closed_at"] and inside(r["closed_at"])]
    won=[r for r in closed if r["outcome"]=="won"];lost=[r for r in closed if r["outcome"]=="lost"]
    opened=[r for r in money if r["outcome"]=="open" and r["account_id"] in current]
    created=[r for r in money if inside(r["created_at"])]
    cohort_won=[r for r in created if r["outcome"]=="won" and r["closed_at"] and r["closed_at"]<hi and r["closed_at"]<=now]
    new_accounts=[r for r in accounts.values() if inside(r["created_at"])]
    first_won={}
    for o in sorted(opportunities,key=lambda r:(r["closed_at"] or now,str(r["id"]))):
        if o["outcome"]=="won" and o["closed_at"]<=now: first_won.setdefault(o["account_id"],o)
    new_wins=[r for r in first_won.values() if r["currency"]==currency and inside(r["closed_at"])]
    closed_days=[(r["closed_at"]-r["created_at"]).total_seconds()/86400 for r in closed]
    avg_days=round(sum(closed_days)/len(closed_days),2) if closed_days else None
    won_value=total(r["won_value_minor"] for r in won)
    known_values=[r["expected_value_minor"] for r in opened if r["expected_value_minor"] is not None]
    cash=[r for r in data["revenue"] if r["account_id"] in accounts and r["currency"]==currency and r["kind"] in ("payment","refund") and inside(r["occurred_at"])]
    def cash_value(rows): return total(r["amount_minor"] if r["kind"]=="payment" else -r["amount_minor"] for r in rows)
    # Acquisition first-touch uses only one explicitly linked touchpoint per opportunity; no attribution fan-out.
    touchpoints={r["id"]:r for r in data["touchpoints"] if r["account_id"] in accounts and r["occurred_at"]<=now}
    first_touch={}
    for t in sorted(touchpoints.values(),key=lambda r:(r["occurred_at"],str(r["id"]))):
        if t["occurred_at"]<hi and t["occurred_at"]<=now: first_touch.setdefault(t["account_id"],t)
    source_counts=Counter(first_touch[r["id"]]["channel"] if r["id"] in first_touch else "Unattributed" for r in new_accounts)
    campaigns={r["id"]:r for r in data["campaigns"]};partners={r["id"]:r for r in data["partners"]}
    period_touches=[r for r in touchpoints.values() if inside(r["occurred_at"])]
    attributed=defaultdict(list);partner_wins=defaultdict(list);unattributed=[]
    for o in won:
        t=touchpoints.get(o["first_touch_id"])
        if not t or t["occurred_at"]>o["closed_at"]: unattributed.append(o);continue
        if t["campaign_id"]: attributed[t["campaign_id"]].append(o)
        else: unattributed.append(o)
        if t["partner_id"]: partner_wins[t["partner_id"]].append(o)
    costs=[r for r in data["spend"] if r["currency"]==currency and r["period_start"]<=end and r["period_end"]>=start]
    included=[r for r in costs if r["period_start"]>=start and r["period_end"]<=end]
    partial=len(costs)-len(included)
    cost=total(r["amount_minor"] for r in included) if market is None else None
    all_campaign_rows=[]
    for key,c in campaigns.items():
        touches=[r for r in period_touches if r["campaign_id"]==key];wins=attributed[key];spend_total=total(r["amount_minor"] for r in included if r["campaign_id"]==key) if market is None else None
        incomplete=any(r["campaign_id"]==key and r not in included for r in costs)
        if not touches and not wins and spend_total is None: continue
        value=total(r["won_value_minor"] for r in wins)
        all_campaign_rows.append({"campaign_id":key,"name":c["name"],"channel":c["channel"],"touchpoints":len(touches),"accounts_touched":len({r["account_id"] for r in touches}),"first_touch_wins":len(wins),"booked_value_minor":value,"spend_minor":spend_total,"cost_partial":incomplete,"booked_return_pct":pct(value-spend_total,spend_total) if value is not None and spend_total and not incomplete and not unattributed else None})
    # Cohort stage reach is reconstructed only from eligible recorded stage transitions and the immutable initial stage when available.
    history=defaultdict(list)
    for h in data["history"]: history[h["opportunity_id"]].append(h)
    reached=Counter()
    incomplete_cohort=sum(o["id"] in data.get("incomplete_history",set()) for o in created)
    for o in created:
        if o["id"] in data.get("incomplete_history",set()): continue
        events=sorted(history[o["id"]],key=lambda r:(r["changed_at"],str(r["id"])))
        seen=set()
        if events:
            initial=events[0]["previous_stage_id"]
            if initial: seen.add(initial)
            for e in events:
                if e["changed_at"]<hi and e["changed_at"]<=now: seen.add(e["next_stage_id"])
        else: seen.add(o["stage_id"])
        for stage in seen: reached[stage]+=1
    stage_rows=[{"stage":s["name"],"lifecycle":s["lifecycle"],"current_open":sum(o["stage_id"]==s["id"] for o in opened),"cohort_reached":reached[s["id"]],"cohort_reach_pct":pct(reached[s["id"]],len(created)-incomplete_cohort)} for s in sorted(stages.values(),key=lambda s:(s["ordinal"],str(s["id"])))]
    monthly=[]
    for m in months(start,end):
        selected_wins=[o for o in won if o["closed_at"].strftime("%Y-%m")==m]
        selected_cash=[r for r in cash if r["occurred_at"].strftime("%Y-%m")==m]
        monthly.append({"month":m,"booked_value_minor":total(o["won_value_minor"] for o in selected_wins),"net_cash_minor":cash_value(selected_cash),"wins":len(selected_wins),"new_accounts":sum(o["created_at"].strftime("%Y-%m")==m for o in new_accounts)})
    # Current subscription observation and descriptive priority, independent of the selected historic period.
    sub_events=defaultdict(list);interactions=defaultdict(list)
    for e in data["subscription_events"]:
        if e["occurred_at"]<=now: sub_events[e["subscription_id"]].append(e)
    for e in data["activity"]:
        if e["event_type"] in ce.INTERACTIONS and e["occurred_at"]<=now: interactions[e["account_id"]].append(e)
    states=Counter();priorities=Counter();observed_subs=set()
    for sub in data["subscriptions"]:
        if sub["account_id"] not in current or sub["started_at"]>now or not sub_events[sub["id"]]: continue
        latest=max(sub_events[sub["id"]],key=lambda e:(e["occurred_at"],str(e["id"])))
        if ce.EVENT_STATES.get(latest["event_type"]) not in (None,sub["state"]): continue
        observed_subs.add(sub["id"]);states[sub["state"]]+=1
        last=max((e["occurred_at"] for e in interactions[sub["account_id"]]),default=None)
        priorities[retention.signals(sub["state"],(now-sub["started_at"]).days,(now-last).days if last else None)["priority"]]+=1
    exits={e["subscription_id"] for e in data["subscription_events"] if e["subscription_id"] in observed_subs and e["event_type"] in ("cancelled","expired") and inside(e["occurred_at"])}
    profiles=sorted(data["profiles"],key=lambda p:(p["reviewed_at"],str(p["id"])),reverse=True);latest_profiles={}
    for p in profiles: latest_profiles.setdefault(p["profile_key"],p)
    targets=[r for r in data["targets"] if r["account_id"] in current and r["icp_version_id"] in {p["id"] for p in latest_profiles.values()}]
    target_counts=Counter(t["status"] for t in targets);fit_bands=Counter()
    if profiles:
        for key in current-first_won.keys():
            fit=abm.fit(profiles[0]["criteria"],accounts[key]);fit_bands["Unknown" if not fit["coverage"] else "High" if fit["score"]>=67 else "Medium" if fit["score"]>=34 else "Low"]+=1
    metrics={"new_accounts":len(new_accounts),"new_contacts":sum(r["account_id"] in accounts and inside(r["created_at"]) for r in data["contacts"]),"new_customer_accounts":len(new_wins),"created_opportunities":len(created),"open_opportunities":len(opened),"open_known_value_count":len(known_values),"open_pipeline_minor":total(known_values),"closed_won":len(won),"closed_lost":len(lost),"win_rate_pct":pct(len(won),len(closed)),"cohort_win_pct":pct(len(cohort_won),len(created)),"booked_won_minor":won_value,"net_cash_minor":cash_value(cash),"average_closed_days":avg_days,"observed_spend_minor":cost,"spend_per_first_win_minor":round(cost/len(new_wins),2) if cost is not None and new_wins and not partial else None,"velocity_minor_per_day":round(len(opened)*(len(won)/len(closed))*(won_value/len(won))/(sum(closed_days)/len(closed_days)),2) if opened and won and closed_days and sum(closed_days)>0 else None,"recorded_subscription_exits":len(exits),"approved_abm_accounts":len({t["account_id"] for t in targets if t["status"]=="approved"})}
    available=data["source_count"]>0 and any(data[k] for k in ("accounts","opportunities","revenue","spend","subscriptions","touchpoints"))
    state="observed" if available else "awaiting_records" if data["source_count"] else "awaiting_source"
    return {"state":state,"currency":currency,"market":market,"start":start,"end":end,"as_of":now,"source_count":data["source_count"],"available_markets":sorted({a["country_code"] for a in data["accounts"] if a["country_code"]}),"metrics":{k:v if available else None for k,v in metrics.items()},"monthly":monthly if available else [],"pipeline":stage_rows if available else [],"acquisition_sources":[{"channel":k,"accounts":v} for k,v in sorted(source_counts.items())],"campaigns":all_campaign_rows,"partners":[{"name":partners[k]["name"],"wins":len(v),"booked_minor":total(o["won_value_minor"] for o in v)} for k,v in partner_wins.items()],"subscription_states":dict(states),"retention_priorities":dict(priorities),"abm_targets":dict(target_counts),"icp_fit":dict(fit_bands),"coverage":{"partially_overlapping_spend_rows":partial,"market_spend_unavailable":market is not None,"unattributed_wins":len(unattributed),"eligible_account_records":len(accounts),"cash_event_count":len(cash),"observed_subscriptions":len(observed_subs),"cohort_history_unavailable":incomplete_cohort,"first_touch_attributed_wins":len(won)-len(unattributed)}}


def dashboard(dsn,token,w,b,start,end,currency,market):
    with crm.scope(dsn,token,w,b) as (conn,_,info):
        return calculate(load(conn,w,b),start,end,currency or info["default_currency"],market)


def compare_brands(dsn,token,w,start,end,currency,market):
    # Each brand is independently checked by the existing operational scope; no cross-tenant join.
    result=[]
    for brand in auth.brands(dsn,token,w):
        try: data=dashboard(dsn,token,w,brand["id"],start,end,currency,market)
        except auth.Forbidden: continue
        result.append({"id":brand["id"],"name":brand["name"],"state":data["state"],"currency":data["currency"],"metrics":{k:data["metrics"][k] for k in ("new_accounts","closed_won","open_pipeline_minor","booked_won_minor","net_cash_minor")}})
    return result
