"""Fit independent descriptive K-means customer segmentation models.

Run: python analysis/customer_segmentation.py
Input: cleaned source CSVs from prepare_and_explore.py.
"""

# Archived 1.x code. Block execution before imports, reads or artifact loading.
if __package__:
    from .v2.eligibility import reject_legacy_pipeline
else:
    from v2.eligibility import reject_legacy_pipeline
reject_legacy_pipeline("customer_segmentation")

from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.metrics import adjusted_rand_score, silhouette_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
RESULTS = ROOT / "analysis" / "results" / "segmentation"
MODELS = ROOT / "models" / "segmentation"
SEED = 42
CANDIDATES = range(2, 7)
MIN_SHARE = 0.05
LEAD_FEATURES = ["total_visits", "total_time_spent_on_website", "page_views_per_visit"]
ACCOUNT_FEATURES = ["employees", "revenue"]


def preprocessing():
    return Pipeline([
        ("impute", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("log", FunctionTransformer(np.log1p, validate=True, feature_names_out="one-to-one")),
        ("scale", StandardScaler()),
    ])


def evaluate(x):
    """Compare k on the same deterministic silhouette sample and full-data stability."""
    rng = np.random.default_rng(SEED)
    sample = rng.choice(len(x), size=min(2500, len(x)), replace=False)
    rows = []
    for k in CANDIDATES:
        model = KMeans(n_clusters=k, n_init=20, random_state=SEED)
        labels = model.fit_predict(x)
        counts = np.bincount(labels, minlength=k)
        if len(np.unique(labels)) != k:
            raise ValueError(f"K-means returned fewer than {k} clusters")
        repeated = [KMeans(n_clusters=k, n_init=20, random_state=seed).fit_predict(x)
                    for seed in [7, 19, 73]]
        stability = float(np.mean([adjusted_rand_score(labels, other) for other in repeated]))
        rows.append({"k":k, "inertia":float(model.inertia_),
                     "silhouette":float(silhouette_score(x[sample], labels[sample])),
                     "minimum_cluster_share":float(counts.min()/len(x)),
                     "mean_seed_ari":stability})
    return pd.DataFrame(rows)


def choose_k(metrics):
    """Maximum silhouette subject to every segment representing at least 5%."""
    eligible = metrics[metrics.minimum_cluster_share >= MIN_SHARE]
    if eligible.empty:
        raise ValueError("No candidate has sufficiently sized segments.")
    return int(eligible.sort_values(["silhouette", "k"], ascending=[False, True]).iloc[0].k)


def fit_segmentation(frame, fields, name, key, label_names):
    features = frame[fields]
    if features.lt(0).any().any() or np.isinf(features.to_numpy(dtype=float)).any():
        raise ValueError("Expected non-negative numeric features.")
    if features.isna().all(axis=0).any():
        raise ValueError("Each feature must have observed values.")
    prep = preprocessing()
    x = prep.fit_transform(features)
    evaluation = evaluate(x)
    k = choose_k(evaluation)
    evaluation["selected"] = evaluation.k.eq(k)
    evaluation.to_csv(RESULTS / f"{name}_model_selection.csv",index=False,float_format="%.6f")
    model = KMeans(n_clusters=k, n_init=20, random_state=SEED)
    labels = model.fit_predict(x)
    # Stable ordered labels based on mean standardized center values.
    rank = np.argsort(model.cluster_centers_.mean(axis=1),kind="stable")
    mapping = {int(cluster):label_names[k][i] for i,cluster in enumerate(rank)}
    assignments = frame.copy()
    assignments["segment"] = pd.Series(labels,index=frame.index).map(mapping)
    assignments["cluster_id"] = labels
    assert assignments.segment.notna().all()
    assignments[[key,"cluster_id","segment"]].to_csv(DATA / f"{name}_segment_assignments.csv",index=False)
    medians = assignments.groupby("segment")[fields].median().rename(columns={f:f"median_{f}" for f in fields})
    profiles = assignments.groupby("segment").size().rename("records").to_frame().join(medians)
    profiles["share_pct"] = (100*profiles.records/len(frame)).round(2)
    if name=="lead_engagement":
        profiles["converted"] = assignments.groupby("segment").converted.sum()
        profiles["conversion_rate_pct"] = (100*profiles.converted/profiles.records).round(2)
        profiles["zero_visits"] = assignments.groupby("segment").total_visits.apply(lambda s:s.eq(0).sum())
    else:
        profiles["dominant_sector"] = assignments.groupby("segment").sector.agg(lambda s:s.mode().iloc[0])
    profiles = profiles.reindex([mapping[int(cluster)] for cluster in rank])
    profiles.to_csv(RESULTS / f"{name}_profiles.csv")
    pipeline = Pipeline([("preprocessing",prep),("kmeans",model)])
    joblib.dump({"pipeline":pipeline,"mapping":mapping,"features":fields,"sklearn_version":sklearn.__version__,
                 "model_version":"1.0","dataset":name},MODELS/f"{name}_kmeans.joblib")
    predicted = pipeline.predict(features)
    assert np.array_equal(predicted,labels)
    # PCA is for visualization only; model is fitted in full preprocessed space.
    coords = PCA(n_components=2).fit_transform(x)
    plot_data = pd.DataFrame({"component_1":coords[:,0],"component_2":coords[:,1],"segment":assignments.segment})
    return evaluation, profiles, plot_data, k


def main():
    RESULTS.mkdir(parents=True,exist_ok=True)
    MODELS.mkdir(parents=True,exist_ok=True)
    accounts = pd.read_csv(DATA/"crm_accounts_clean.csv")
    leads = pd.read_csv(DATA/"lead_model_candidates.csv")
    assert accounts.account.is_unique and leads.prospect_id.is_unique
    account_labels = {
        2:["Smaller accounts","Larger accounts"],
        3:["Smaller accounts","Mid-sized accounts","Larger accounts"],
        4:["Smallest accounts","Lower-mid accounts","Upper-mid accounts","Largest accounts"],
        5:["Smallest accounts","Small accounts","Mid-sized accounts","Large accounts","Largest accounts"],
        6:["Size tier 1","Size tier 2","Size tier 3","Size tier 4","Size tier 5","Size tier 6"]
    }
    lead_labels = {
        2:["Lower recorded engagement","Higher recorded engagement"],
        3:["Lower recorded engagement","Moderate recorded engagement","Higher recorded engagement"],
        4:["Engagement tier 1","Engagement tier 2","Engagement tier 3","Engagement tier 4"],
        5:[f"Engagement tier {i}" for i in range(1,6)],
        6:[f"Engagement tier {i}" for i in range(1,7)]
    }
    with threadpool_limits(limits=1):
        outcomes = {
            "account_size":fit_segmentation(accounts,ACCOUNT_FEATURES,"account_size","account",account_labels),
            "lead_engagement":fit_segmentation(leads,LEAD_FEATURES,"lead_engagement","prospect_id",lead_labels)
        }
    summary = {}
    for name,(evaluation,profiles,coords,k) in outcomes.items():
        print(f"\n{name}: selected k={k}\n",evaluation.to_string(index=False), "\n",profiles.to_string())
        selected=evaluation.loc[evaluation.selected].iloc[0]
        summary[name]={"k":k,"records":int(profiles.records.sum()),
                       "silhouette":float(selected.silhouette),"mean_seed_ari":float(selected.mean_seed_ari),
                       "minimum_cluster_share":float(selected.minimum_cluster_share)}
        render_figures(name,evaluation,profiles,coords)
    (RESULTS/"summary.json").write_text(json.dumps({"seed":SEED,"minimum_cluster_share":MIN_SHARE,
        "scikit_learn_version":sklearn.__version__,"models":summary},indent=2)+"\n",encoding="utf-8")


def render_figures(name,evaluation,profiles,coords):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors=["#8a6bd1","#5937ac","#dca84b","#3e8991","#9e6d91","#4c597a"]
    if name=="lead_engagement":
        colors=["#dca84b","#5937ac"]
    title = "B2B account size" if name=="account_size" else "Lead engagement"
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    for axis,metric,label in [(axes[0],"inertia","Inertia"),(axes[1],"silhouette","Silhouette score")]:
        axis.plot(evaluation.k,evaluation[metric],marker="o",color="#5937ac")
        chosen=evaluation.loc[evaluation.selected]
        axis.scatter(chosen.k,chosen[metric],s=90,color="#dca84b",zorder=3,label="Selected k")
        axis.set(xlabel="Number of clusters (k)",ylabel=label,xticks=list(CANDIDATES))
        axis.grid(alpha=.22);axis.legend(frameon=False)
        axis.spines[["top","right"]].set_visible(False)
    fig.suptitle(title+" — cluster selection",fontweight="bold")
    fig.savefig(RESULTS/f"{name}_selection.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,axis=plt.subplots(figsize=(8,5),layout="constrained")
    for color,segment in zip(colors,profiles.index):
        group=coords.loc[coords.segment.eq(segment)]
        axis.scatter(group.component_1,group.component_2,s=20 if name=="account_size" else 9,
                     alpha=.8 if name=="account_size" else .28,color=color,label=f"{segment} (n={len(group):,})")
    axis.set(title=title+" — 2D PCA projection",xlabel="Principal component 1",ylabel="Principal component 2")
    axis.grid(alpha=.15);axis.legend(frameon=False)
    if name=="lead_engagement":
        axis.text(.01,.01,"Coincident observations overlap; most zero-visit records share one point.",transform=axis.transAxes,fontsize=8,color="#5b5365")
    axis.spines[["top","right"]].set_visible(False)
    fig.savefig(RESULTS/f"{name}_clusters.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,axis=plt.subplots(figsize=(8,4.4),layout="constrained")
    bars=axis.barh(profiles.index,profiles.share_pct,color=colors[:len(profiles)],height=.6)
    axis.invert_yaxis()
    axis.bar_label(bars,labels=[f"{n:,} ({v:.1f}%)" for n,v in zip(profiles.records,profiles.share_pct)],padding=4)
    axis.set(title=title+" — segment composition",xlabel="Share of records (%)",xlim=(0,max(profiles.share_pct)*1.3))
    axis.grid(axis="x",alpha=.22);axis.set_axisbelow(True)
    axis.spines[["top","right"]].set_visible(False)
    fig.savefig(RESULTS/f"{name}_composition.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    if name=="lead_engagement":
        fig,axis=plt.subplots(figsize=(8,4.4),layout="constrained")
        bars=axis.barh(profiles.index,profiles.conversion_rate_pct,color=colors[:len(profiles)],height=.6)
        axis.invert_yaxis()
        axis.bar_label(bars,labels=[f"{v:.1f}%" for v in profiles.conversion_rate_pct],padding=4)
        axis.set(title="Observed enrollment conversion by engagement segment",xlabel="Conversion rate (%)",xlim=(0,100))
        axis.grid(axis="x",alpha=.22);axis.set_axisbelow(True)
        axis.spines[["top","right"]].set_visible(False)
        fig.savefig(RESULTS/"lead_conversion_by_segment.png",dpi=150,bbox_inches="tight")
        plt.close(fig)

if __name__=="__main__":
    main()
