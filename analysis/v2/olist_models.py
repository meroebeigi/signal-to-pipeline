"""Private noncommercial Olist research. Run from repository root with ML dependencies."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
from pathlib import Path
import json
import sys
import hashlib

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".deps"))
sys.path.insert(0, str(ROOT))
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (adjusted_rand_score, average_precision_score, brier_score_loss,
                             precision_recall_curve, roc_auc_score, silhouette_score)
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier
from analysis.v2.eligibility import EligibilityGuard

OUT = ROOT / "analysis/results/v2/olist-models"
LOCAL = ROOT / "data/processed/olist-research"
GUARD = EligibilityGuard(ROOT)
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False,
                     "axes.titleweight": "bold", "font.size": 10})
PURPLE = "#6941C6"
F = ["recency_days", "frequency_orders", "merchandise_value"]


def read(source, file, columns):
    with GUARD.open_audited_input(source, file) as stream:
        return pd.read_csv(stream, usecols=columns)


def save_plot(fig, filename):
    fig.tight_layout()
    fig.savefig(OUT / filename, dpi=150, bbox_inches="tight")
    plt.close(fig)


def segmentation():
    source = "olist_ecommerce"
    cutoff = pd.Timestamp("2018-09-01")
    for contract in ["seller_segmentation", "customer_segmentation"]:
        approved = GUARD.authorize_derived_research(source, contract)
        assert approved["features"] == F and approved["cutoff"] == str(cutoff.date())
    for left, right, key in [("items", "orders", "order_id"),
                             ("items", "sellers", "seller_id"),
                             ("orders", "customers", "customer_id")]:
        GUARD.authorize_relationship((source, left), (source, right), [key])
    items = read(source, "items", ["order_id", "seller_id", "price"])
    orders = read(source, "orders", ["order_id", "customer_id", "order_purchase_timestamp",
                                    "order_delivered_customer_date"])
    customers = read(source, "customers", ["customer_id", "customer_unique_id"])
    sellers = read(source, "sellers", ["seller_id"])
    orders["purchase"] = pd.to_datetime(orders.order_purchase_timestamp)
    orders["delivery"] = pd.to_datetime(orders.order_delivered_customer_date)
    observed = orders[(orders.purchase >= "2017-01-01") & (orders.purchase < cutoff)
                      & (orders.delivery < cutoff) & (orders.delivery >= orders.purchase)]
    tx = items.merge(observed, on="order_id", validate="many_to_one")
    tx = tx.merge(customers, on="customer_id", validate="many_to_one")
    tx = tx.merge(sellers, on="seller_id", validate="many_to_one")
    assert len(tx) == len(items[items.order_id.isin(observed.order_id)])
    assert tx.price.ge(0).all()
    results = {}
    for population, key, total in [("seller", "seller_id", sellers.seller_id.nunique()),
                                    ("customer", "customer_unique_id", customers.customer_unique_id.nunique())]:
        rfm = tx.groupby(key).agg(last=("purchase", "max"), frequency_orders=("order_id", "nunique"),
                                  merchandise_value=("price", "sum"))
        rfm["recency_days"] = (cutoff - rfm["last"]).dt.total_seconds() / 86400
        features = rfm[F]
        scaler = StandardScaler()
        x = scaler.fit_transform(np.log1p(features))
        rng = np.random.default_rng(42)
        sample = rng.choice(len(x), min(3000, len(x)), replace=False)
        candidates, models = [], {}
        for k in range(2, 7):
            model = KMeans(n_clusters=k, n_init=10, random_state=42).fit(x)
            other = KMeans(n_clusters=k, n_init=10, random_state=17).fit(x)
            candidates.append({"k": k, "silhouette": silhouette_score(x[sample], model.labels_[sample]),
                               "seed_stability_ari": adjusted_rand_score(model.labels_, other.labels_),
                               "inertia": model.inertia_})
            models[k] = model
        scores = pd.DataFrame(candidates)
        best = int(scores.loc[scores.silhouette.idxmax(), "k"])
        model = models[best]
        profile = features.assign(cluster=model.labels_).groupby("cluster").agg(
            members=("recency_days", "size"), median_recency=("recency_days", "median"),
            median_orders=("frequency_orders", "median"), median_value=("merchandise_value", "median"))
        profile["share_pct"] = 100 * profile.members / len(features)
        scores.to_csv(OUT / f"{population}_cluster_selection.csv", index=False)
        profile.to_csv(OUT / f"{population}_cluster_profiles.csv")
        joblib.dump({"scaler": scaler, "model": model, "features": F}, LOCAL / f"{population}_kmeans.joblib")
        fig, ax = plt.subplots(figsize=(7, 3.5))
        ax.plot(scores.k, scores.silhouette, "o-", color=PURPLE)
        ax.set(xlabel="Number of clusters", ylabel="Silhouette", title=f"{population.title()} cluster selection")
        save_plot(fig, f"{population}_cluster_selection.png")
        fig, axes = plt.subplots(1, 3, figsize=(10, 4))
        for ax, col, label in zip(axes, ["median_recency", "median_orders", "median_value"],
                                 ["Days since purchase", "Distinct orders", "Item value"]):
            ax.bar(profile.index.astype(str), profile[col], color=PURPLE)
            ax.set(title=label, xlabel="Cluster")
        fig.suptitle(f"{population.title()} segment medians")
        save_plot(fig, f"{population}_cluster_profiles.png")
        results[population] = {"total_source_entities": int(total), "included": len(features),
                               "excluded": int(total-len(features)), "selected_k": best,
                               "silhouette": float(scores.loc[scores.k == best, "silhouette"].iloc[0]),
                               "seed_stability_ari": float(scores.loc[scores.k == best, "seed_stability_ari"].iloc[0])}
    return {"cutoff": str(cutoff.date()), "observation_start": "2017-01-01",
            "item_rows": len(tx), "distinct_orders": int(tx.order_id.nunique()), "populations": results}


def observed_scoring():
    source = "olist_funnel"
    contract = GUARD.authorize_derived_research(source, "observed_record_linkage_90d")
    GUARD.authorize_relationship((source, "mql"), (source, "deals"), ["mql_id"])
    leads = read(source, "mql", ["mql_id", "first_contact_date", "landing_page_id", "origin"])
    deals = read(source, "deals", ["mql_id", "won_date"])
    data = leads.merge(deals, on="mql_id", how="left", validate="one_to_one")
    contact = pd.to_datetime(data.first_contact_date)
    elapsed = pd.to_datetime(data.won_date) - contact
    valid = elapsed.isna() | elapsed.ge(pd.Timedelta(0))
    data = data.loc[valid].copy()
    contact = contact.loc[valid]
    y = (elapsed.loc[valid].notna() & elapsed.loc[valid].le(pd.Timedelta(days=90))).astype(int)
    data["contact_weekday"] = contact.dt.dayofweek.astype(str)
    data["contact_month"] = contact.dt.month.astype(str)
    features = data[contract["features"]].fillna("unknown").astype(str)
    train = contact < "2018-02-01"
    test = contact >= "2018-05-02"
    assert (contact[train] + pd.Timedelta(days=90)).max() < contact[test].min()
    yt, yv = y[train].to_numpy(), y[test].to_numpy()
    a, b = features.loc[train], features.loc[test]
    prevalence = yt.mean()
    # Train-derived smoothed lookup baseline with fallback to overall training rate.
    tables = {}
    for col in ["origin", "landing_page_id"]:
        grouped = a.assign(outcome=yt).groupby(col).outcome.agg(["sum", "count"])
        tables[col] = (grouped["sum"] + 20 * prevalence) / (grouped["count"] + 20)
    prediction = {"prevalence": np.full(len(b), prevalence),
                  "smoothed_rules": np.mean([b[col].map(table).fillna(prevalence)
                                               for col, table in tables.items()], axis=0)}
    encoder = OneHotEncoder(handle_unknown="ignore", sparse_output=False, min_frequency=5)
    x, z = encoder.fit_transform(a), encoder.transform(b)
    logistic = LogisticRegression(max_iter=1000, random_state=42).fit(x, yt)
    boosted = XGBClassifier(n_estimators=100, max_depth=3, learning_rate=.05, random_state=42,
                            n_jobs=2, eval_metric="logloss").fit(x, yt)
    prediction["logistic"] = logistic.predict_proba(z)[:, 1]
    prediction["xgboost"] = boosted.predict_proba(z)[:, 1]
    torch.manual_seed(42)
    torch.set_num_threads(2)
    network = torch.nn.Sequential(torch.nn.Linear(x.shape[1], 32), torch.nn.ReLU(),
                                  torch.nn.Linear(32, 16), torch.nn.ReLU(), torch.nn.Linear(16, 1))
    optimizer = torch.optim.Adam(network.parameters(), lr=.005, weight_decay=.001)
    xx, yy = torch.tensor(x, dtype=torch.float32), torch.tensor(yt, dtype=torch.float32)
    for _ in range(35):
        for batch in torch.randperm(len(xx)).split(128):
            optimizer.zero_grad()
            loss = torch.nn.functional.binary_cross_entropy_with_logits(network(xx[batch]).squeeze(1), yy[batch])
            loss.backward()
            optimizer.step()
    network.eval()
    with torch.no_grad():
        prediction["pytorch_mlp"] = network(torch.tensor(z, dtype=torch.float32)).sigmoid().numpy().ravel()
    joblib.dump({"encoder": encoder, "rules": tables, "prevalence": prevalence,
                 "logistic": logistic, "xgboost": boosted}, LOCAL / "observed_scoring.joblib")
    torch.save(network.state_dict(), LOCAL / "observed_mlp.pt")
    rows = []
    fig, ax = plt.subplots(figsize=(7, 4.5))
    for name, scores in prediction.items():
        limit = int(np.ceil(.2 * len(yv)))
        # Expected precision for ties at the capacity boundary, avoiding arbitrary row ordering.
        boundary = np.sort(scores)[-limit]
        above, tied = scores > boundary, scores == boundary
        expected_hits = yv[above].sum() + (limit - above.sum()) * yv[tied].mean()
        precision = expected_hits / limit
        rows.append({"model": name, "average_precision": average_precision_score(yv, scores),
                     "roc_auc": roc_auc_score(yv, scores), "brier": brier_score_loss(yv, scores),
                     "precision_at_20pct": precision, "lift_at_20pct": precision/yv.mean()})
        p, r, _ = precision_recall_curve(yv, scores)
        ax.plot(r, p, label=name)
    ax.set(xlabel="Recall", ylabel="Precision", title="Observed record-linkage benchmark (May 2018)")
    ax.legend(fontsize=8)
    save_plot(fig, "scoring_precision_recall.png")
    metrics = pd.DataFrame(rows)
    metrics.to_csv(OUT / "scoring_metrics.csv", index=False)
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(metrics.model, metrics.lift_at_20pct, color=PURPLE)
    ax.axhline(1, color="black", linestyle="--")
    ax.set(ylabel="Lift at top 20%", title="Recorded-event ranking")
    ax.tick_params(axis="x", rotation=20)
    save_plot(fig, "scoring_lift.png")
    return {"valid_records": len(data), "recorded_wins_90d": int(y.sum()), "excluded_invalid_elapsed": int((~valid).sum()),
            "training_records": int(train.sum()), "training_recorded_wins": int(yt.sum()),
            "gap_records": int((~train & ~test).sum()), "test_records": int(test.sum()),
            "test_recorded_wins": int(yv.sum()), "capacity": int(np.ceil(.2 * len(yv))),
            "target": "released record linkage; unknown actual disposition for unrecorded outcomes",
            "test_start": str(contact[test].min().date()), "train_end": str(contact[train].max().date())}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    results = {"scope": "private noncommercial research; no operational use",
               "segmentation": segmentation(), "observed_scoring": observed_scoring()}
    results["local_artifact_sha256"] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                                         for p in sorted(LOCAL.iterdir()) if p.is_file()}
    (OUT / "summary.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
