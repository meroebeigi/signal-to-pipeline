"""Private Olist merchandise-value forecasting and commercial research."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
from pathlib import Path
import sys
import json
import hashlib

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / ".deps"), str(ROOT)]
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from scipy.optimize import minimize
from sklearn.preprocessing import StandardScaler
from xgboost import XGBRegressor
from analysis.v2.eligibility import EligibilityGuard

OUT = ROOT / "analysis/results/v2/olist-forecasting"
LOCAL = ROOT / "data/processed/olist-forecasting"
GUARD = EligibilityGuard(ROOT)
SOURCE = "olist_ecommerce"
CONTRACT = "merchandise_forecasting"
FEATURES = ["lag_1", "lag_7", "lag_14", "lag_28", "mean_7", "mean_28",
            "weekday_sin", "weekday_cos", "time_index"]
MODELS = ["seasonal_naive", "holt_winters", "xgboost", "pytorch_mlp"]
COLORS = ["#9CA3AF", "#A78BFA", "#6941C6", "#111827"]
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10})


def read(file, cols):
    with GUARD.open_audited_input(SOURCE, file) as stream:
        return pd.read_csv(stream, usecols=cols)


def prepare():
    contract = GUARD.authorize_derived_research(SOURCE, CONTRACT)
    assert contract["features"] == FEATURES and contract["horizon_days"] == 7
    GUARD.authorize_relationship((SOURCE, "items"), (SOURCE, "orders"), ["order_id"])
    orders = read("orders", ["order_id", "order_purchase_timestamp"])
    items = read("items", ["order_id", "order_item_id", "seller_id", "price", "freight_value"])
    assert orders.order_id.is_unique and not items.duplicated(["order_id", "order_item_id"]).any()
    assert items[["price", "freight_value"]].notna().all().all()
    assert items[["price", "freight_value"]].ge(0).all().all()
    orders["date"] = pd.to_datetime(orders.order_purchase_timestamp, errors="raise").dt.normalize()
    joined = items.merge(orders[["order_id", "date"]], on="order_id", validate="many_to_one")
    assert len(joined) == len(items)
    start, end = pd.Timestamp(contract["observation_start"]), pd.Timestamp(contract["observation_end"])
    tx = joined[joined.date.between(start, end)].copy()
    ords = orders[orders.date.between(start, end)].copy()
    days = pd.date_range(start, end, freq="D")
    daily_items = tx.groupby("date").agg(merchandise_value=("price", "sum"),
        freight_value=("freight_value", "sum"), item_rows=("order_item_id", "size"),
        orders_with_items=("order_id", "nunique"), active_sellers=("seller_id", "nunique"))
    daily = daily_items.join(ords.groupby("date").order_id.nunique().rename("recorded_orders")).reindex(days)
    if daily.isna().any().any() or (daily.orders_with_items <= 0).any():
        raise ValueError("Missing daily observed item coverage; review historical contract before fitting")
    daily.index.name = "date"
    daily["item_order_coverage"] = daily.orders_with_items / daily.recorded_orders
    daily["average_item_order_value"] = daily.merchandise_value / daily.orders_with_items
    daily.to_csv(OUT / "daily_commercial_metrics.csv")
    tx["month"] = tx.date.dt.to_period("M")
    ords["month"] = ords.date.dt.to_period("M")
    monthly = tx.groupby("month").agg(merchandise_value=("price", "sum"), freight_value=("freight_value", "sum"),
        item_rows=("order_item_id", "size"), orders_with_items=("order_id", "nunique"),
        active_sellers=("seller_id", "nunique")).join(ords.groupby("month").order_id.nunique().rename("recorded_orders"))
    monthly["observed_days"] = daily.groupby(daily.index.to_period("M")).size()
    monthly["calendar_days"] = monthly.index.days_in_month
    monthly["full_calendar_month"] = monthly.observed_days == monthly.calendar_days
    monthly["average_item_order_value"] = monthly.merchandise_value / monthly.orders_with_items
    monthly["item_order_coverage"] = monthly.orders_with_items / monthly.recorded_orders
    monthly["month_over_month_value_growth"] = monthly.merchandise_value.pct_change().where(
        monthly.full_calendar_month & monthly.full_calendar_month.shift(fill_value=False))
    monthly.to_csv(OUT / "monthly_commercial_metrics.csv")
    boundary = joined.groupby("date").agg(item_rows=("order_item_id", "size"), merchandise_value=("price", "sum"))
    boundary = orders.groupby("date").order_id.nunique().rename("recorded_orders").to_frame().join(boundary)
    boundary = boundary.loc["2018-08-20":"2018-09-10"]
    boundary.to_csv(OUT / "late_boundary_coverage.csv")
    return daily, monthly, contract


def lag_features(history, day):
    t = len(history)
    return np.array([history[-1], history[-7], history[-14], history[-28],
                     np.mean(history[-7:]), np.mean(history[-28:]),
                     np.sin(2*np.pi*day.dayofweek/7), np.cos(2*np.pi*day.dayofweek/7), t],
                    dtype=np.float64)


def holt_winters(values):
    """Additive damped seasonal smoothing, optimized on observed training history only."""
    first = values[:14]
    level = float(first[:7].mean())
    trend = float((first[7:].mean() - level)/7)
    seasonal = first[:7] - level
    damping = .98

    def run(params):
        alpha, beta, gamma = params
        l, b, s = level, trend, seasonal.copy()
        errors = []
        for t, actual in enumerate(values[7:], 7):
            i = t % 7
            prediction = l + damping*b + s[i]
            errors.append(actual - prediction)
            last = l
            l = alpha*(actual-s[i]) + (1-alpha)*(l+damping*b)
            b = beta*(l-last) + (1-beta)*damping*b
            s[i] = gamma*(actual-l) + (1-gamma)*s[i]
        return np.mean(np.square(errors)), l, b, s

    result = minimize(lambda params: run(params)[0], [.2, .05, .2], method="L-BFGS-B",
                      bounds=[(.001,.999)]*3)
    if not result.success:
        raise RuntimeError(f"Seasonal smoothing failed: {result.message}")
    _, l, b, s = run(result.x)
    forecast = [l + b*sum(damping**j for j in range(1, h+1)) + s[(len(values)+h-1)%7]
                for h in range(1, 8)]
    return np.maximum(forecast, 0), {"parameters": result.x, "level": l, "trend": b, "seasonal": s,
                                     "damping": damping, "training_days": len(values)}


def fit_forecast(series):
    values = series.to_numpy(dtype=np.float64)
    indices = series.index
    X = np.array([lag_features(values[:i], indices[i]) for i in range(28, len(values))])
    y = values[28:]
    xscale, yscale = StandardScaler(), StandardScaler()
    A = xscale.fit_transform(X).astype(np.float32)
    target = yscale.fit_transform(y[:,None]).ravel().astype(np.float32)
    boosted = XGBRegressor(n_estimators=100, max_depth=3, learning_rate=.05, n_jobs=2,
                           random_state=42, objective="reg:squarederror").fit(X,y)
    torch.manual_seed(42)
    torch.set_num_threads(2)
    net = torch.nn.Sequential(torch.nn.Linear(len(FEATURES),32),torch.nn.ReLU(),
                              torch.nn.Linear(32,16),torch.nn.ReLU(),torch.nn.Linear(16,1))
    optimizer = torch.optim.Adam(net.parameters(),lr=.004,weight_decay=.001)
    xx, yy = torch.tensor(A), torch.tensor(target)
    for _ in range(45):
        for batch in torch.randperm(len(xx)).split(64):
            optimizer.zero_grad()
            loss = torch.nn.functional.mse_loss(net(xx[batch]).squeeze(1),yy[batch])
            loss.backward()
            optimizer.step()
    net.eval()
    dates = pd.date_range(indices[-1]+pd.Timedelta(days=1),periods=7)
    def recursive(kind):
        history = values.tolist()
        predictions = []
        for date in dates:
            row = lag_features(history,date)[None,:]
            if kind == "xgboost":
                value = float(boosted.predict(row)[0])
            else:
                with torch.no_grad():
                    normalized = net(torch.tensor(xscale.transform(row),dtype=torch.float32)).numpy()
                value = float(yscale.inverse_transform(normalized)[0,0])
            value = max(0,value)
            history.append(value)
            predictions.append(value)
        return np.array(predictions)
    ets, ets_state = holt_winters(values)
    predictions = {"seasonal_naive":values[-7:], "holt_winters":ets,
                   "xgboost":recursive("xgboost"), "pytorch_mlp":recursive("pytorch_mlp")}
    artifacts = {"xgboost":boosted, "pytorch_state":net.state_dict(), "features":FEATURES,
                 "xscale":xscale,"yscale":yscale,"holt_winters":ets_state,
                 "last_28_days":values[-28:], "as_of":str(indices[-1].date())}
    return dates,predictions,artifacts


def metrics(actual,prediction):
    err = prediction - actual
    return {"mae":float(np.abs(err).mean()), "rmse":float(np.sqrt(np.mean(err**2))),
            "wape":float(np.abs(err).sum()/actual.sum()),
            "bias_pct":float(err.sum()/actual.sum())}


def evaluate(daily):
    series = daily.merchandise_value
    rows = []
    for fold in range(24):
        cutoff = len(series)-24*7+fold*7
        train = series.iloc[:cutoff]
        dates, preds, _ = fit_forecast(train)
        actual = series.iloc[cutoff:cutoff+7]
        assert dates.equals(actual.index) and train.index.max()<actual.index.min()
        for model, p in preds.items():
            for date, truth, prediction in zip(dates,actual,p):
                rows.append({"period":"development" if fold<12 else "test","fold":fold+1,
                             "origin":str(train.index[-1].date()),"date":str(date.date()),
                             "model":model,"actual":truth,"forecast":float(prediction)})
        print("origin",fold+1,train.index[-1].date(),flush=True)
    daily_predictions = pd.DataFrame(rows)
    weekly = daily_predictions.groupby(["period","fold","origin","model"],as_index=False)[["actual","forecast"]].sum()
    scores = []
    radii = {}
    for model in MODELS:
        dev = weekly[(weekly.period=="development") & (weekly.model==model)]
        absolute_errors = np.sort(np.abs(dev.forecast-dev.actual))
        rank = min(len(absolute_errors),int(np.ceil((len(absolute_errors)+1)*.8)))
        radii[model] = float(absolute_errors[rank-1])
    weekly["radius"] = weekly.model.map(radii)
    weekly["lower_80"] = np.maximum(0,weekly.forecast-weekly.radius)
    weekly["upper_80"] = weekly.forecast+weekly.radius
    weekly["covered"] = (weekly.actual>=weekly.lower_80)&(weekly.actual<=weekly.upper_80)
    for period in ["development","test"]:
        for model in MODELS:
            for grain,frame in [("daily",daily_predictions),("weekly",weekly)]:
                subset = frame[(frame.period==period)&(frame.model==model)]
                record = {"period":period,"model":model,"grain":grain,"n":len(subset),
                          **metrics(subset.actual.to_numpy(),subset.forecast.to_numpy())}
                record["interval_coverage"] = float(subset.covered.mean()) if grain=="weekly" and period=="test" else None
                scores.append(record)
    scores = pd.DataFrame(scores)
    # Sensitivity to the declining archive boundary, retaining the preselected models.
    sensitivity = []
    for model in MODELS:
        subset = weekly[(weekly.period=="test") & (weekly.model==model) & (weekly.fold<24)]
        sensitivity.append({"model":model,"weeks":len(subset),
                            **metrics(subset.actual.to_numpy(),subset.forecast.to_numpy()),
                            "interval_coverage":float(subset.covered.mean())})
    pd.DataFrame(sensitivity).to_csv(OUT/"boundary_sensitivity.csv",index=False)
    development = scores[(scores.period=="development")&(scores.grain=="weekly")]
    winner = development.loc[development.wape.idxmin(),"model"]
    daily_predictions.to_csv(OUT/"rolling_daily_predictions.csv",index=False)
    weekly.to_csv(OUT/"rolling_weekly_predictions.csv",index=False)
    scores.to_csv(OUT/"forecast_metrics.csv",index=False)
    dates,preds,artifacts = fit_forecast(series)
    artifacts["selected_model"]=winner
    artifacts["interval_radius"]=radii
    path = LOCAL/"forecast_models.joblib"
    joblib.dump(artifacts,path)
    next_week = pd.DataFrame({"date":dates,**preds})
    next_week.to_csv(OUT/"unscored_next_week_forecast.csv",index=False)
    return weekly,scores,winner,{"selected_model":winner,"forecast_horizon_days":7,
            "development_origins":12,"test_origins":12,"development_interval_radii":radii,
            "test_weekly":scores[(scores.period=="test")&(scores.grain=="weekly")].to_dict("records"),
            "next_week_forecast_total":float(preds[winner].sum()),
            "next_week_lower_80":max(0,float(preds[winner].sum())-radii[winner]),
            "next_week_upper_80":float(preds[winner].sum())+radii[winner],
            "artifact_sha256":hashlib.sha256(path.read_bytes()).hexdigest()}


def visuals(daily,monthly,weekly,scores,winner):
    fig,ax=plt.subplots(figsize=(11,4))
    ax.plot(daily.index,daily.merchandise_value,color="#C4B5FD",alpha=.7,label="Daily observed value")
    ax.plot(daily.index,daily.merchandise_value.rolling(28).mean(),color="#6941C6",label="Trailing 28-day mean")
    ax.set(title="Recorded marketplace merchandise value",ylabel="Source currency units")
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(OUT/"historical_trend.png",dpi=150)
    plt.close(fig)
    full=monthly[monthly.full_calendar_month]
    fig,axes=plt.subplots(2,1,figsize=(10,6),sharex=True)
    labels=full.index.astype(str)
    axes[0].bar(labels,full.merchandise_value,color="#6941C6")
    axes[0].set(ylabel="Merchandise value",title="Commercial intelligence: full calendar months")
    axes[1].plot(labels,full.average_item_order_value,"o-",color="#111827")
    axes[1].set(ylabel="Average item-order value")
    axes[1].tick_params(axis="x",rotation=45)
    fig.tight_layout()
    fig.savefig(OUT/"commercial_kpis.png",dpi=150)
    plt.close(fig)
    selected=weekly[(weekly.period=="test")&(weekly.model==winner)].copy()
    dates=pd.to_datetime(selected.origin)+pd.Timedelta(days=1)
    fig,ax=plt.subplots(figsize=(10,4))
    ax.fill_between(dates,selected.lower_80,selected.upper_80,alpha=.18,color="#6941C6",label="80% nominal band")
    ax.plot(dates,selected.actual,"o-",color="#111827",label="Observed")
    ax.plot(dates,selected.forecast,"o--",color="#6941C6",label=winner)
    ax.set(title="Held-out rolling seven-day forecasts",ylabel="Weekly merchandise value")
    ax.legend()
    fig.autofmt_xdate()
    fig.tight_layout()
    fig.savefig(OUT/"weekly_forecast.png",dpi=150)
    plt.close(fig)
    results=scores[(scores.period=="test")&(scores.grain=="weekly")]
    fig,ax=plt.subplots(figsize=(8,4))
    ax.bar(results.model,100*results.wape,color=COLORS)
    ax.set(title="Held-out forecast error",ylabel="Weekly WAPE (%)")
    ax.tick_params(axis="x",rotation=20)
    fig.tight_layout()
    fig.savefig(OUT/"model_comparison.png",dpi=150)
    plt.close(fig)


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    LOCAL.mkdir(parents=True,exist_ok=True)
    daily,monthly,contract=prepare()
    weekly,scores,winner,result=evaluate(daily)
    visuals(daily,monthly,weekly,scores,winner)
    result.update(source=SOURCE,contract=CONTRACT,observation_start=str(daily.index[0].date()),
                  observation_end=str(daily.index[-1].date()),observed_days=len(daily),
                  recorded_orders=int(daily.recorded_orders.sum()),orders_with_items=int(daily.orders_with_items.sum()),
                  merchandise_value=float(daily.merchandise_value.sum()),freight_value=float(daily.freight_value.sum()),
                  full_calendar_months=int(monthly.full_calendar_month.sum()),
                  input_sha256={f:GUARD.file_record(SOURCE,f)["sha256"] for f in contract["inputs"]})
    (OUT/"summary.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
