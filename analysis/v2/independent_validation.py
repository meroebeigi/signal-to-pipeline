"""Independent research evaluation with a separate validation-only allowlist."""
from contextlib import contextmanager
import hashlib
import io
import json
from pathlib import Path
import zipfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from sklearn.cluster import KMeans
from sklearn.metrics import (adjusted_rand_score, average_precision_score, confusion_matrix,
                             f1_score, roc_auc_score, silhouette_score)
from sklearn.preprocessing import StandardScaler

from analysis.v2.eligibility import EligibilityError, verified_file
from analysis.v2.message_intent_models import normalize, prepare_sms, score
from analysis.v2.olist_forecasting import fit_forecast, metrics
from backend import research_models

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "data/validation-registry-v1.json"
OUT = ROOT / "analysis/results/v2/independent-validation"


@contextmanager
def input_archive(source, contract):
    registry = json.loads(REGISTRY.read_text(encoding="utf-8-sig"))
    entry = registry["sources"].get(source, {})
    if (registry["policy"] != "default_deny_external_research_validation_only"
            or entry.get("status") != "approved_validation_only"
            or entry.get("operational") is not False or entry.get("contract") != contract):
        raise EligibilityError("External validation source or contract denied")
    with verified_file(ROOT / "data", entry, ("raw",)) as stream:
        with zipfile.ZipFile(stream) as archive:
            if archive.testzip() is not None:
                raise EligibilityError("External archive integrity failure")
            yield archive


def unique_external(text, training):
    """Exclude empty texts, conflicting labels, original corpus overlap and repeated signatures."""
    data = text.copy()
    data["text"] = data.content.map(normalize)
    counts = {"source_rows":len(data), "empty":int(data.text.eq("").sum())}
    data = data[data.text.ne("")]
    conflict = data.groupby("text").label.nunique()
    rejected = data.text.isin(conflict[conflict.gt(1)].index)
    counts["conflicting_rows"] = int(rejected.sum())
    data = data[~rejected]
    overlap = data.text.isin(training)
    counts["original_corpus_overlap"] = int(overlap.sum())
    data = data[~overlap]
    counts["duplicate_rows"] = int(data.text.duplicated().sum())
    data = data.drop_duplicates("text")
    counts["evaluation_rows"] = len(data)
    counts["label_counts"] = data.label.value_counts().to_dict()
    return data, counts


def sms_validation():
    parts, _ = prepare_sms()
    original = set(pd.concat(parts).text)
    frames = []
    with input_archive("uci_youtube_spam","sms_spam_cross_channel") as archive:
        members = sorted(name for name in archive.namelist() if name.startswith("Youtube") and name.endswith(".csv"))
        if len(members) != 5:
            raise ValueError("Unexpected YouTube source membership")
        for member in members:
            with archive.open(member) as stream:
                frame = pd.read_csv(stream,usecols=["CONTENT","CLASS"])
            if frame.isna().any().any() or not set(frame.CLASS).issubset({0,1}):
                raise ValueError("Unexpected text or label quality")
            frames.append(pd.DataFrame({"content":frame.CONTENT,"label":frame.CLASS.map({0:"ham",1:"spam"}),
                                        "cohort":member.split("-")[0]}))
    raw = pd.concat(frames,ignore_index=True)
    if len(raw) != 1956 or raw.label.value_counts().to_dict() != {"spam":1005,"ham":951}:
        raise ValueError("Publisher counts differ")
    data,audit = unique_external(raw,original)
    card = next(c for c in research_models.catalog()[0]["experiments"] if c["id"]=="sms")
    bundle = research_models.artifact(card)
    labels = bundle["labels"]
    y = pd.Categorical(data.label,categories=labels).codes
    x = bundle["vectorizer"].transform(data.text)
    latent = bundle["svd"].transform(x).astype(np.float32)
    net = torch.nn.Sequential(torch.nn.Linear(latent.shape[1],128),torch.nn.ReLU(),torch.nn.Dropout(.2),
                              torch.nn.Linear(128,64),torch.nn.ReLU(),torch.nn.Linear(64,len(labels)))
    net.load_state_dict(bundle["pytorch_state"])
    net.eval()
    with torch.no_grad():
        neural = net(torch.tensor(latent)).softmax(dim=1).numpy()
    prevalence = parts[0].label.value_counts().reindex(labels).to_numpy()/len(parts[0])
    candidates = {"majority":np.tile(prevalence,(len(data),1)),
                  "complement_nb":bundle["nb"].predict_proba(x),
                  "tfidf_logistic":bundle["logistic"].predict_proba(x),
                  "pytorch_mlp":neural}
    original_metrics = {row["model"]:row for row in card["metrics"]}
    scores, cohorts = [], []
    for model,p in candidates.items():
        pred = p.argmax(axis=1)
        matrix = confusion_matrix(y,pred,labels=[0,1])
        row = {"model":model,**score(y,p),"roc_auc":roc_auc_score(y,p[:,1]),
               "average_precision":average_precision_score(y,p[:,1]),
               "original_macro_f1":original_metrics[model]["macro_f1"],
               "confusion_matrix":matrix.tolist()}
        scores.append(row)
        for group in sorted(data.cohort.unique()):
            index = data.cohort.eq(group).to_numpy()
            cohorts.append({"model":model,"cohort":group,"rows":int(index.sum()),
                            "macro_f1":f1_score(y[index],pred[index],average="macro",zero_division=0)})
    audit["zero_vector_rows"] = int((x.getnnz(axis=1)==0).sum())
    return {"audit":audit,"artifact_sha256":card["artifact"]["sha256"],"metrics":scores,"cohorts":cohorts,
            "selected_original":card["selected_model"],"mode":"frozen cross-channel transfer"}


def retail_validation():
    with input_archive("uci_online_retail","retail_native_method_reproduction") as archive:
        files = [name for name in archive.namelist() if name.lower().endswith(".xlsx")]
        if len(files)!=1:
            raise ValueError("Unexpected retail workbook membership")
        with archive.open(files[0]) as stream:
            raw = pd.read_excel(io.BytesIO(stream.read()),usecols=["InvoiceNo","StockCode","Description","Quantity","InvoiceDate","UnitPrice","CustomerID","Country"])
    if len(raw)!=541909:
        raise ValueError("Publisher row count differs")
    audit = {"source_rows":len(raw),"missing_customer_id":int(raw.CustomerID.isna().sum()),
             "exact_duplicate_rows_retained":int(raw.duplicated().sum())}
    good = raw.InvoiceDate.notna() & raw.InvoiceNo.notna() & raw.Quantity.gt(0) & raw.UnitPrice.gt(0) & ~raw.InvoiceNo.astype(str).str.startswith("C")
    transactions = raw[good].copy()
    audit["excluded_nonpositive_cancelled_or_missing"] = int((~good).sum())
    audit["positive_sale_rows"] = len(transactions)
    transactions["value"] = transactions.Quantity * transactions.UnitPrice
    # Exclude incomplete final calendar day, then use twelve non-overlapping seven-day holdouts.
    transactions["date"] = pd.to_datetime(transactions.InvoiceDate).dt.normalize()
    start = transactions.date.min()
    end = transactions.date.max()-pd.Timedelta(days=1)
    series = transactions.groupby("date").value.sum().reindex(pd.date_range(start,end),fill_value=0)
    audit["calendar_days"] = len(series)
    audit["calendar_days_without_recorded_positive_sales"] = int(series.eq(0).sum())
    audit["period"] = [str(start.date()),str(end.date())]
    forecast_rows = []
    for fold in range(12):
        cutoff = len(series)-84+fold*7
        train = series.iloc[:cutoff]
        dates, predictions, _ = fit_forecast(train)
        actual = series.iloc[cutoff:cutoff+7]
        if not dates.equals(actual.index) or train.index.max()>=actual.index.min():
            raise ValueError("Forecast leakage")
        for model,pred in predictions.items():
            forecast_rows.append({"fold":fold+1,"model":model,"origin":str(train.index[-1].date()),
                                  "actual":float(actual.sum()),"forecast":float(pred.sum())})
    forecasts = pd.DataFrame(forecast_rows)
    original = pd.read_csv(ROOT / "analysis/results/v2/olist-forecasting/forecast_metrics.csv")
    original = original[(original.period=="test") & (original.grain=="weekly")].set_index("model")
    forecast_metrics = [{"model":model,"original_wape":float(original.loc[model,"wape"]),**metrics(group.actual.to_numpy(),group.forecast.to_numpy())}
                        for model,group in forecasts.groupby("model")]
    # Original Olist customer segmentation uses a different currency and transaction meaning.
    # Reproduce the two-cluster method with external native-pound features, without transferring weights.
    eligible = transactions[(transactions.date<=end)&transactions.CustomerID.notna()].copy()
    rfm = eligible.groupby("CustomerID").agg(last=("InvoiceDate","max"),frequency_orders=("InvoiceNo","nunique"),
                                              merchandise_value=("value","sum"))
    rfm["recency_days"] = ((end+pd.Timedelta(days=1))-rfm["last"]).dt.total_seconds()/86400
    features = rfm[["recency_days","frequency_orders","merchandise_value"]]
    scaled = StandardScaler().fit_transform(np.log1p(features))
    model = KMeans(n_clusters=2,n_init=10,random_state=42).fit(scaled)
    repeat = KMeans(n_clusters=2,n_init=10,random_state=17).fit(scaled)
    sample = np.random.default_rng(42).choice(len(features),min(3000,len(features)),replace=False)
    profiles = features.assign(cluster=model.labels_).groupby("cluster").agg(
        members=("recency_days","size"),median_recency=("recency_days","median"),
        median_orders=("frequency_orders","median"),median_value_gbp=("merchandise_value","median")).reset_index()
    return {"audit":audit,"segmentation":{"rows":len(features),"silhouette":float(silhouette_score(scaled[sample],model.labels_[sample])),
             "seed_stability_ari":float(adjusted_rand_score(model.labels_,repeat.labels_)),"profiles":profiles.to_dict("records")},
            "forecast":{"metrics":forecast_metrics,"weekly":forecast_rows,"currency":"GBP","origins":12},
            "mode":"source-native refit methodology reproduction; no frozen currency-dependent weight transfer"}


def visualize(result):
    OUT.mkdir(parents=True,exist_ok=True)
    fig,axes = plt.subplots(1,2,figsize=(11,4.5))
    sms = pd.DataFrame(result["sms"]["metrics"])
    x = np.arange(len(sms))
    axes[0].bar(x-.18,sms.original_macro_f1,.36,label="Original SMS",color="#a78bfa")
    axes[0].bar(x+.18,sms.macro_f1,.36,label="Independent YouTube",color="#5932b1")
    axes[0].set(xticks=x,xticklabels=["Majority","NB","Logistic","PyTorch"],ylim=(0,1),ylabel="Macro F1",title="Frozen NLP transfer")
    axes[0].legend()
    forecast = pd.DataFrame(result["retail"]["forecast"]["metrics"])
    positions=np.arange(len(forecast))
    axes[1].bar(positions-.18,forecast.original_wape*100,.36,label="Original Olist",color="#a78bfa")
    axes[1].bar(positions+.18,forecast.wape*100,.36,label="Independent UCI",color="#5932b1")
    axes[1].set_xticks(positions,forecast.model)
    axes[1].legend()
    axes[1].set(ylabel="Weekly WAPE (%)",title="Independent retail forecast reproduction")
    axes[1].tick_params(axis="x",rotation=25)
    fig.tight_layout()
    fig.savefig(OUT/"independent-validation.png",dpi=160)
    plt.close(fig)
    fig,ax = plt.subplots(figsize=(6,4))
    p = pd.DataFrame(result["retail"]["segmentation"]["profiles"])
    ax.bar(p.cluster.astype(str),p.members,color=["#9164d6","#3c216e"])
    ax.set(title="Independent retail RFM clusters (refitted)",xlabel="Cluster",ylabel="Customers")
    fig.tight_layout()
    fig.savefig(OUT/"retail-segments.png",dpi=160)
    plt.close(fig)


def main():
    result = {"registry_sha256":hashlib.sha256(REGISTRY.read_bytes()).hexdigest(),
              "sms":sms_validation(),"retail":retail_validation()}
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/"results.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
    visualize(result)
    print(json.dumps({"sms":result["sms"]["metrics"],"retail":result["retail"]["audit"],
                      "segmentation":result["retail"]["segmentation"],"forecast":result["retail"]["forecast"]["metrics"]},indent=2))


if __name__=="__main__":
    main()
