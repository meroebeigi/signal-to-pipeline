"""Transparent operational recorded-value scenarios, separate from approved research models."""
from datetime import datetime,timezone
from collections import defaultdict
from backend import crm,dashboard

MIN_MONTHS=12
MAX_MONTHS=36
HORIZON=3
HOLDOUT=3


def shift(month,offset):
    year,number=map(int,month.split("-")); index=year*12+number-1+offset
    return f"{index//12:04d}-{index%12+1:02d}"


def monthly(data,currency,market,as_of):
    cutoff=as_of.strftime("%Y-%m")
    accounts={r["id"] for r in data["accounts"] if market is None or r["country_code"]==market}
    cash=defaultdict(int);booked=defaultdict(int)
    for r in data["revenue"]:
        m=r["occurred_at"].astimezone(timezone.utc).strftime("%Y-%m")
        if r["account_id"] in accounts and r["currency"]==currency and r["kind"] in ("payment","refund") and m<cutoff:
            cash[m]+=r["amount_minor"] if r["kind"]=="payment" else -r["amount_minor"]
    for r in data["opportunities"]:
        if r["account_id"] not in accounts or r["currency"]!=currency or r["outcome"]!="won" or r["closed_at"] is None: continue
        m=r["closed_at"].astimezone(timezone.utc).strftime("%Y-%m")
        if m<cutoff: booked[m]+=r["won_value_minor"]
    return {"net_cash":cash,"booked_won":booked}


def predict(method,history,nonnegative=False):
    if method=="last_observed": value=history[-1]
    elif method=="mean_3": value=sum(history[-3:])/3
    elif method=="seasonal_12": value=history[-12]
    elif method=="linear_trend":
        n=len(history);mean_x=(n-1)/2;mean_y=sum(history)/n
        slope=sum((i-mean_x)*(y-mean_y) for i,y in enumerate(history))/sum((i-mean_x)**2 for i in range(n))
        value=mean_y+slope*(n-mean_x)
    else: raise ValueError("Unknown baseline")
    return round(max(0,value) if nonnegative else value)


def walk(values,method,origins,nonnegative):
    return [{"index":i,"actual":values[i],"estimate":predict(method,values[:i],nonnegative)} for i in origins]


def metrics(rows):
    errors=[abs(r["actual"]-r["estimate"]) for r in rows]
    denominator=sum(abs(r["actual"]) for r in rows)
    return {"mae_minor":round(sum(errors)/len(errors),2),"wape_pct":round(100*sum(errors)/denominator,2) if denominator else None,"points":len(errors)}


def scenario(observed,latest,nonnegative):
    known=sorted(k for k in observed if k<=latest)
    if not known: return {"status":"awaiting_observations","history":[],"forecast":[],"comparison":[],"reason":"No eligible recorded observations in closed months"}
    earliest=max(known[0],shift(latest,-MAX_MONTHS+1))
    months=[];m=earliest
    while m<=latest:
        months.append(m);m=shift(m,1)
    history=[{"month":m,"value_minor":observed.get(m)} for m in months]
    contiguous=[]
    for m in reversed(months):
        if m not in observed: break
        contiguous.append(m)
    contiguous.reverse()
    if len(contiguous)<MIN_MONTHS:
        return {"status":"insufficient_evidence","history":history,"forecast":[],"comparison":[],"reason":"At least 12 consecutive closed months ending last month with authorized observations are required; missing months are unknown","consecutive_months":len(contiguous)}
    values=[observed[m] for m in contiguous]
    development_end=len(values)-HOLDOUT
    methods=["last_observed","mean_3","linear_trend"]
    min_train=6
    if len(values)>=18: methods.append("seasonal_12");min_train=12
    comparison=[]
    for method in methods:
        cv=metrics(walk(values,method,range(min_train,development_end),nonnegative))
        comparison.append({"method":method,"development":cv})
    selected=min(comparison,key=lambda x:(x["development"]["mae_minor"],methods.index(x["method"])))["method"]
    # Holdout is evaluated only after method selection; it is not used to select the method.
    validation=walk(values,selected,range(development_end,len(values)),nonnegative)
    scores=metrics(validation)
    error=max(abs(r["actual"]-r["estimate"]) for r in validation)
    forecast=[];projected=list(values)
    for offset in range(1,HORIZON+1):
        estimate=predict(selected,projected,nonnegative);projected.append(estimate)
        forecast.append({"month":shift(latest,offset),"estimate_minor":estimate,"lower_minor":max(0,estimate-error) if nonnegative else estimate-error,"upper_minor":estimate+error})
    return {"status":"scenario_available","history":history,"forecast":forecast,"comparison":comparison,"selected_method":selected,"holdout_metrics":scores,"holdout":[{"month":contiguous[r["index"]],"actual_minor":r["actual"],"estimate_minor":r["estimate"]} for r in validation],"error_envelope_minor":error,"consecutive_months":len(contiguous),"reason":"Observed-record baseline scenario; the band is the maximum absolute holdout error, not a calibrated prediction interval"}


def report(data,currency,market=None,as_of=None):
    as_of=as_of or datetime.now(timezone.utc);latest=shift(as_of.strftime("%Y-%m"),-1)
    observations=monthly(data,currency,market,as_of)
    return {"currency":currency,"market":market,"as_of":as_of,"latest_closed_month":latest,"source_count":data["source_count"],"available_markets":sorted({a["country_code"] for a in data["accounts"] if a["country_code"]}),"net_cash":scenario(observations["net_cash"],latest,False),"booked_won":scenario(observations["booked_won"],latest,True),"model_status":"No operational churn or revenue prediction is promoted from benchmark research; these are transparent observed-record scenarios."}


def forecasts(dsn,token,w,b,currency,market):
    with crm.scope(dsn,token,w,b) as (conn,_,info):
        return report(dashboard.load(conn,w,b),currency or info["default_currency"],market)
