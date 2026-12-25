"""Train source-specific models against observed records; publish aggregate evaluation only."""
import argparse
import hashlib
import platform
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.cluster import KMeans
from sklearn.metrics import (average_precision_score, roc_auc_score, brier_score_loss,
                             precision_score, recall_score, f1_score, silhouette_score, precision_recall_curve,
                             mean_absolute_error)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier
import shap

from .data import ARTIFACTS, REPORTS, approved, read_table, archive_path, sha256, write_json

SEED = 42

def fingerprint(x):
    return pd.util.hash_pandas_object(x, index=False).to_numpy()

def grouped_splits(x, y):
    groups = fingerprint(x)
    folds = list(StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(x, y, groups))
    test, val = folds[0][1], folds[1][1]
    train = np.setdiff1d(np.arange(len(x)), np.r_[test, val])
    assert not set(groups[train]).intersection(groups[val])
    assert not set(groups[train]).intersection(groups[test])
    assert not set(groups[val]).intersection(groups[test])
    return train, val, test

def chronological_splits(x):
    n = len(x)
    return np.arange(int(n*.60)), np.arange(int(n*.60), int(n*.80)), np.arange(int(n*.80), n)

def prepare(dataset):
    if dataset == "iranian-churn":
        df = read_table(dataset, "Customer Churn.csv")
        y = df.pop("Churn").astype(int)
        # Exclude age and potential outcome proxy/status derived value until audited.
        x = df.drop(columns=["Age", "Age Group", "Status", "Customer Value"])
        return x, y, grouped_splits(x, y), "duplicate-feature group-disjoint stratified split", "Churn at month 12; first nine months of features; not a B2B churn forecast."
    if dataset == "online-shoppers":
        df = read_table(dataset, "online_shoppers_intention.csv")
        y = df.pop("Revenue").astype(int)
        x = df.drop(columns=["PageValues"])
        for c in ["OperatingSystems", "Browser", "Region", "TrafficType", "Weekend"]:
            x[c] = x[c].astype(str)
        return x, y, grouped_splits(x, y), "duplicate-feature group-disjoint stratified split", "Observed session purchase, not lead-to-opportunity; no PageValues leakage."
    if dataset == "bank-marketing":
        df = read_table(dataset, "bank-additional.zip::bank-additional/bank-additional-full.csv")
        y = df.pop("y").eq("yes").astype(int)
        # The publisher orders this variant by date. Duration and current campaign count
        # are not known before the last call; personal demographics are not needed.
        x = df.drop(columns=["duration", "campaign", "age", "marital", "education"])
        return x, y, chronological_splits(x), "chronological source row order, 60/20/20", "Term-deposit telephone response; not email campaign performance."
    if dataset == "olist-funnel":
        mql = read_table(dataset, "olist_marketing_qualified_leads_dataset.csv")
        wins = read_table(dataset, "olist_closed_deals_dataset.csv")
        df = mql.merge(wins[["mql_id", "won_date"]], on="mql_id", how="left", validate="one_to_one")
        df["first_contact_date"] = pd.to_datetime(df["first_contact_date"], errors="raise")
        df["won_date"] = pd.to_datetime(df["won_date"], errors="raise")
        # A two-day negative time lag in the source is excluded, not repaired.
        df = df.loc[df.won_date.isna() | (df.won_date >= df.first_contact_date)]
        df = df.sort_values("first_contact_date", kind="stable").reset_index(drop=True)
        y = df.won_date.notna().astype(int)
        x = df[["origin", "landing_page_id"]].copy()
        x["weekday"] = df.first_contact_date.dt.dayofweek.astype(str)
        x["month"] = df.first_contact_date.dt.month.astype(str)
        date = df.first_contact_date
        # Whole dates, never divide simultaneous events over partitions.
        split = (np.flatnonzero(date < "2018-03-01"),
                 np.flatnonzero((date >= "2018-03-01") & (date < "2018-04-01")),
                 np.flatnonzero(date >= "2018-04-01"))
        return x, y, split, "contact dates: before March 2018 / March / April-May", "Recorded linked win versus no recorded won deal in the released sample; absence is not confirmed lost, observation horizons vary."
    raise ValueError(f"No classifier for {dataset}")

def preprocessing(x):
    numeric = list(x.select_dtypes(include=np.number).columns)
    categorical = [c for c in x.columns if c not in numeric]
    return ColumnTransformer([
        ("numeric", Pipeline([("fill", SimpleImputer(strategy="median")), ("scale", StandardScaler())]), numeric),
        ("categorical", Pipeline([("fill", SimpleImputer(strategy="most_frequent")),
                                 ("onehot", OneHotEncoder(handle_unknown="ignore", min_frequency=3, sparse_output=False))]), categorical),
    ], sparse_threshold=0)

def metrics(y, probability):
    pred = probability >= .5
    k = max(1, int(np.ceil(len(y)*.20)))
    top = np.argsort(-probability, kind="stable")[:k]
    base = float(np.mean(y))
    at_k = float(np.mean(np.asarray(y)[top]))
    return {"average_precision": float(average_precision_score(y, probability)),
            "roc_auc": float(roc_auc_score(y, probability)),
            "brier": float(brier_score_loss(y, probability)),
            "precision_at_top_20pct": at_k, "lift_at_top_20pct": at_k/base,
            "precision_at_0_5": float(precision_score(y, pred, zero_division=0)),
            "recall_at_0_5": float(recall_score(y, pred, zero_division=0)),
            "f1_at_0_5": float(f1_score(y, pred, zero_division=0)),
            "positive_rate": base, "rows": int(len(y))}

def shap_summary(pipe, train, test):
    pre = pipe.named_steps["preprocessor"]
    estimator = pipe.named_steps["classifier"]
    # Real background and evaluation rows only. Summaries contain no individual records.
    a = pre.transform(train.sample(n=min(100, len(train)), random_state=SEED))
    b = pre.transform(test.sample(n=min(128, len(test)), random_state=SEED))
    explainer = shap.LinearExplainer(estimator, a) if isinstance(estimator, LogisticRegression) else shap.TreeExplainer(estimator)
    values = np.asarray(explainer(b).values)
    if values.ndim == 3:
        values = values[..., 1]
    ranked = sorted(zip(pre.get_feature_names_out(), np.abs(values).mean(axis=0).tolist()), key=lambda pair: pair[1], reverse=True)
    # Aggregate across samples; positive-class contribution magnitude, not causal evidence.
    return {"method": type(explainer).__name__, "sample_rows": len(b),
            "top_mean_absolute_contributions": [{"feature": str(k), "value": float(v)} for k,v in ranked[:15]]}

def train_classifier(dataset):
    entry = approved(dataset)
    x, y, (train, val, test), split_name, limitations = prepare(dataset)
    for idx in (train, val, test):
        if len(np.unique(y.iloc[idx])) != 2:
            raise ValueError("Both classes must be represented in each partition")
    candidates = {
        "logistic_regression": LogisticRegression(max_iter=1000, random_state=SEED),
        "random_forest": RandomForestClassifier(n_estimators=120, min_samples_leaf=5, n_jobs=2, random_state=SEED),
        "xgboost": XGBClassifier(n_estimators=160, max_depth=4, learning_rate=.05, subsample=.9,
                                 colsample_bytree=.9, n_jobs=2, random_state=SEED, eval_metric="logloss"),
    }
    models, validation = {}, {}
    for name, estimator in candidates.items():
        pipe = Pipeline([("preprocessor", preprocessing(x)), ("classifier", estimator)])
        pipe.fit(x.iloc[train], y.iloc[train])
        validation[name] = metrics(y.iloc[val], pipe.predict_proba(x.iloc[val])[:, 1])
        models[name] = pipe
    winner = max(validation, key=lambda k: validation[k]["average_precision"])
    pipe = models[winner]
    test_probability = pipe.predict_proba(x.iloc[test])[:, 1]
    test_result = metrics(y.iloc[test], test_probability)
    # Choose the review threshold on validation only, then freeze it for evaluation.
    precision, recall, thresholds = precision_recall_curve(y.iloc[val], pipe.predict_proba(x.iloc[val])[:, 1])
    f = 2*precision[:-1]*recall[:-1]/np.maximum(precision[:-1]+recall[:-1], 1e-12)
    review_threshold = float(thresholds[int(np.argmax(f))])
    review = test_probability >= review_threshold
    test_result["validation_selected_threshold"] = review_threshold
    test_result["precision_at_review_threshold"] = float(precision_score(y.iloc[test], review, zero_division=0))
    test_result["recall_at_review_threshold"] = float(recall_score(y.iloc[test], review, zero_division=0))
    test_result["f1_at_review_threshold"] = float(f1_score(y.iloc[test], review, zero_division=0))
    test_result["review_fraction"] = float(np.mean(review))
    target = ARTIFACTS / (dataset + ".joblib")
    target.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"pipeline":pipe,"review_threshold":review_threshold,"feature_columns":list(x.columns),"dataset":dataset}, target)
    summary = {"id": dataset+"-classifier", "dataset": dataset, "workspace": entry["workspace"],
               "model_version":"v2.0", "archive_sha256": sha256(archive_path(dataset)),
               "task":entry["purpose"], "split":split_name, "rows":len(x),
               "partition_rows": {"train":len(train),"validation":len(val),"test":len(test)},
               "selection_metric":"validation average precision", "selected_model":winner,
               "feature_columns": list(x.columns), "validation":validation, "test":test_result,
               "explainability": shap_summary(pipe, x.iloc[train], x.iloc[test]),
               "limitation":limitations, "artifact":str(target.relative_to(ARTIFACTS.parent.parent))}
    print(dataset, winner, "test AP", round(test_result["average_precision"], 4), flush=True)
    return summary

def sales_features():
    orders = read_table("olist-ecommerce", "olist_orders_dataset.csv")
    items = read_table("olist-ecommerce", "olist_order_items_dataset.csv")
    orders = orders.loc[orders.order_status.eq("delivered"), ["order_id","order_purchase_timestamp"]].copy()
    orders["purchase_date"] = pd.to_datetime(orders.pop("order_purchase_timestamp"))
    items = items.merge(orders, on="order_id", how="inner", validate="many_to_one")
    # Dense historical coverage: omit startup and sparse September-October tail.
    return items.loc[(items.purchase_date >= "2017-01-01") & (items.purchase_date < "2018-09-01")].copy()

def segmentation(items):
    cutoff = pd.Timestamp("2018-09-01")
    frame = items.groupby("seller_id").agg(last_purchase=("purchase_date","max"),
                                           order_count=("order_id","nunique"),
                                           merchandise_gmv=("price","sum"))
    rfm = frame.assign(recency_days=(cutoff-frame.last_purchase).dt.days).drop(columns="last_purchase")
    features = ["recency_days", "order_count", "merchandise_gmv"]
    scaler = StandardScaler()
    x = scaler.fit_transform(np.log1p(rfm[features]))
    candidates = {}
    fitted = {}
    for k in range(2,7):
        model = KMeans(n_clusters=k, n_init=10, random_state=SEED).fit(x)
        candidates[str(k)] = float(silhouette_score(x, model.labels_, sample_size=min(len(x),2000), random_state=SEED))
        fitted[str(k)] = model
    selected = max(candidates, key=candidates.get)
    model = fitted[selected]
    rfm = rfm.assign(segment=model.labels_)
    profiles = [{"segment": int(i), "sellers":len(f), **{k:float(v) for k,v in f[features].median().items()}}
                for i,f in rfm.groupby("segment")]
    target = ARTIFACTS / "olist-seller-segmentation.joblib"
    joblib.dump({"scaler":scaler,"model":model,"features":features,"cutoff":str(cutoff.date()),"log1p":True},target)
    return {"id":"olist-seller-segmentation","dataset":"olist-ecommerce","workspace":"olist","model_version":"v2.0",
            "archive_sha256":sha256(archive_path("olist-ecommerce")),"task":"B2B seller RFM segmentation",
            "selected_model":"k-means", "selected_clusters":int(selected),"candidate_silhouette":candidates,"sellers":len(rfm),
            "profiles":profiles,"limitation":"Descriptive seller segmentation, not customer purchase propensity. GMV is item price, not platform revenue.",
            "artifact":str(target.relative_to(ARTIFACTS.parent.parent))}

def forecasting(items):
    # Weekly delivered-order merchandise value, using only complete observed Monday-Sunday weeks.
    series = items.set_index("purchase_date").price.resample("W-SUN").sum()
    series = series.iloc[1:-1]
    frame = pd.DataFrame({"target":series})
    for lag in (1,2,3,4,8,13):
        frame[f"lag_{lag}"]=series.shift(lag)
    frame=frame.dropna()
    x=frame.drop(columns="target"); y=frame.target
    train, val, test=chronological_splits(x)
    ridge=Pipeline([("scale",StandardScaler()),("model",Ridge(alpha=10))]).fit(x.iloc[train],y.iloc[train])
    def preds(idx):
        return {"lag_1_naive":x.iloc[idx].lag_1.to_numpy(),
                "four_week_average":x.iloc[idx][["lag_1","lag_2","lag_3","lag_4"]].mean(axis=1).to_numpy(),
                "ridge_lags":np.clip(ridge.predict(x.iloc[idx]),0,None)}
    def score(p, yi):
        return {"mae_brl":float(mean_absolute_error(yi,p)),"wape":float(np.abs(yi.to_numpy()-p).sum()/np.abs(yi.to_numpy()).sum())}
    val_result={k:score(p,y.iloc[val]) for k,p in preds(val).items()}
    winner=min(val_result,key=lambda k:val_result[k]["mae_brl"])
    test_result=score(preds(test)[winner],y.iloc[test])
    target=ARTIFACTS/"olist-gmv-forecast.joblib"
    joblib.dump({"selected_model":winner,"ridge":ridge,"features":list(x.columns)},target)
    return {"id":"olist-gmv-forecast","dataset":"olist-ecommerce","workspace":"olist","model_version":"v2.0",
            "archive_sha256":sha256(archive_path("olist-ecommerce")),"task":"Weekly merchandise GMV forecast (BRL)",
            "selected_model":winner,"selection_metric":"validation MAE","validation":val_result,"test":test_result,
            "partition_rows":{"train":len(train),"validation":len(val),"test":len(test)},
            "interval":{"first":str(frame.index[0].date()),"last":str(frame.index[-1].date())},
            "limitation":"Retrospective rolling one-step benchmark with observed earlier weeks; delivered-order item GMV is not platform revenue and final delivery status would not be known in real time.",
            "artifact":str(target.relative_to(ARTIFACTS.parent.parent))}

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--datasets", nargs="+", default=["olist-funnel","olist-ecommerce","online-shoppers","iranian-churn","bank-marketing"])
    args=parser.parse_args()
    prior = REPORTS/"model_registry.json"
    registry={}
    if prior.exists():
        import json
        registry={r["id"]:r for r in json.loads(prior.read_text())["models"]}
    for dataset in args.datasets:
        approved(dataset)
        if dataset == "olist-ecommerce":
            items=sales_features()
            output=[segmentation(items),forecasting(items)]
        else:
            output=[train_classifier(dataset)]
        for row in output:
            registry[row["id"]]=row
        write_json(prior,{"policy":"real_observed_data_only","python":platform.python_version(),"scikit_learn":sklearn.__version__,
                          "models":sorted(registry.values(),key=lambda m:m["id"])})
    print("Registry written:",prior,flush=True)

if __name__=="__main__":
    main()
