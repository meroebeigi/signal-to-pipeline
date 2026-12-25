"""Explain saved out-of-fold XGBoost models with exact native TreeSHAP.

Run after lead_scoring_cv.py: python analysis/explain_xgboost.py
The five model/preprocessor pairs are never refit for this analysis.
"""

# Archived 1.x code. Block execution before imports, reads or artifact loading.
if __package__:
    from .v2.eligibility import reject_legacy_pipeline
else:
    from v2.eligibility import reject_legacy_pipeline
reject_legacy_pipeline("explain_xgboost")

from pathlib import Path
import json

import joblib
import numpy as np
import pandas as pd
import xgboost as xgb
from scipy.special import expit
from threadpoolctl import threadpool_limits

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
MODELS = ROOT / "models" / "lead_scoring_cv"
RESULTS = ROOT / "analysis" / "results" / "shap"
FEATURES = ["lead_origin","lead_source","total_visits","total_time_spent_on_website","page_views_per_visit"]
DISPLAY = {
    "lead_origin":"Lead origin", "lead_source":"Lead source",
    "total_visits":"Website visits", "total_time_spent_on_website":"Website time",
    "page_views_per_visit":"Pages per visit",
}
POSITIVE = "#7952ca"
NEGATIVE = "#dca84b"


def group_feature_indices(processor):
    """Derive mapping from fitted ColumnTransformer and actual encoder categories."""
    encoded = processor.get_feature_names_out()
    numeric_names = list(processor.transformers_[0][2])
    categorical_names = list(processor.transformers_[1][2])
    numeric = processor.output_indices_["numeric"]
    categorical = processor.output_indices_["categorical"]
    encoder = processor.named_transformers_["categorical"].named_steps["encode"]
    mapping = {name:[numeric.start+i] for i,name in enumerate(numeric_names)}
    offset = categorical.start
    # Saved encoder has no feature dropping or infrequent category pooling.
    assert encoder.drop is None and encoder.min_frequency is None and encoder.max_categories is None
    for name,categories in zip(categorical_names,encoder.categories_):
        mapping[name]=list(range(offset,offset+len(categories)))
        offset+=len(categories)
    assert offset==categorical.stop
    assert sorted(i for group in mapping.values() for i in group)==list(range(len(encoded)))
    assert set(mapping)==set(FEATURES)
    return mapping,encoded


def explain_fold(frame,fold):
    folder=MODELS/f"fold_{fold}"
    metadata=json.loads((folder/"metadata.json").read_text())
    processor=joblib.load(folder/"preprocessor.joblib")
    model=xgb.XGBClassifier(n_jobs=1)
    model.load_model(folder/"xgboost.json")
    assert metadata["features"]==FEATURES
    x=processor.transform(frame[FEATURES]).astype(np.float32)
    assert x.shape[1]==metadata["input_width"]
    booster=model.get_booster()
    matrix=xgb.DMatrix(x)
    contributions=booster.predict(matrix,pred_contribs=True,approx_contribs=False)
    margin=booster.predict(matrix,output_margin=True).astype(float)
    expected=contributions[:,-1].astype(float)
    encoded=contributions[:,:-1].astype(float)
    assert encoded.shape==x.shape and len(expected)==len(frame)
    probability=model.predict_proba(x)[:,1].astype(float)
    assert np.allclose(probability,frame.XGBoost.to_numpy(),rtol=1e-5,atol=1e-7)
    mapping,encoded_names=group_feature_indices(processor)
    grouped=np.column_stack([encoded[:,mapping[f]].sum(axis=1) for f in FEATURES])
    reconstructed=expected+grouped.sum(axis=1)
    margin_error=np.abs(reconstructed-margin)
    probability_error=np.abs(expit(reconstructed)-probability)
    assert np.max(margin_error)<1e-4 and np.max(probability_error)<1e-5
    output=pd.DataFrame(grouped,columns=[f"shap_{f}" for f in FEATURES])
    output["prospect_id"]=frame.prospect_id.to_numpy()
    output["outer_fold"]=fold
    output["actual"]=frame.actual.to_numpy()
    output["probability"]=probability
    output["baseline_margin"]=expected
    output["prediction_margin"]=margin
    output["reconstructed_margin"]=reconstructed
    output["margin_error"]=margin_error
    output["probability_error"]=probability_error
    output["threshold"]=metadata["thresholds"]["XGBoost"]
    for field in FEATURES:
        output[field]=frame[field].to_numpy()
    encoded_importance=pd.DataFrame({"encoded_feature":encoded_names,
                                     "mean_absolute_shap":np.abs(encoded).mean(axis=0),
                                     "mean_signed_shap":encoded.mean(axis=0)})
    diagnostic={"fold":fold,"records":len(frame),"encoded_features":len(encoded_names),
                "baseline_margin":float(expected[0]),"max_margin_error":float(margin_error.max()),
                "max_probability_error":float(probability_error.max())}
    return output,diagnostic,encoded_importance


def select_examples(reference):
    # Three deterministic reference-fold examples chosen by model scores, never labels.
    ordered=reference.assign(tie_key=pd.util.hash_pandas_object(reference.prospect_id,index=False))
    high=ordered.sort_values(["probability","tie_key"],ascending=[False,True]).iloc[0]
    low=ordered.sort_values(["probability","tie_key"],ascending=[True,True]).iloc[0]
    remaining=ordered.loc[~ordered.prospect_id.isin([high.prospect_id,low.prospect_id])].copy()
    remaining["distance"]=(remaining.probability-remaining.threshold).abs()
    boundary=remaining.sort_values(["distance","tie_key"]).iloc[0]
    return [("High-scoring example",high),("Low-scoring example",low),("Near decision threshold",boundary)]


def main():
    RESULTS.mkdir(parents=True,exist_ok=True)
    data=pd.read_csv(DATA/"lead_model_candidates.csv")
    outcomes=pd.read_csv(DATA/"lead_scoring_cv_oof_predictions.csv")
    joined=data.merge(outcomes,on="prospect_id",validate="one_to_one")
    assert len(joined)==9240 and joined.prospect_id.is_unique
    assert joined.converted.equals(joined.actual)
    groups=pd.util.hash_pandas_object(joined[FEATURES],index=False)
    assert joined.assign(group=groups).groupby("group").outer_fold.nunique().max()==1
    outputs=[];diagnostics=[];encoded_reference=None
    with threadpool_limits(limits=1):
        for fold,part in joined.groupby("outer_fold",sort=True):
            explained,diagnostic,encoded=explain_fold(part.reset_index(drop=True),int(fold))
            outputs.append(explained);diagnostics.append(diagnostic)
            if fold==1:encoded_reference=encoded
    all_explanations=pd.concat(outputs,ignore_index=True)
    all_explanations.to_csv(DATA/"xgboost_oof_shap_explanations.csv",index=False)
    # Grouped SHAP is the sum of signed encoded contributions before absolute value.
    rows=[];fold_rows=[]
    for field in FEATURES:
        v=all_explanations[f"shap_{field}"]
        rows.append({"feature":field,"mean_absolute_shap":v.abs().mean(),
                     "mean_signed_shap":v.mean(),"mean_absolute_fold_sd":v.abs().groupby(all_explanations.outer_fold).mean().std(ddof=1),
                     "positive_share":v.gt(0).mean(),"negative_share":v.lt(0).mean()})
        for fold,group in all_explanations.groupby("outer_fold"):
            value=group[f"shap_{field}"]
            fold_rows.append({"fold":int(fold),"feature":field,"records":len(group),
                              "mean_absolute_shap":value.abs().mean(),"mean_signed_shap":value.mean()})
    importance=pd.DataFrame(rows).sort_values("mean_absolute_shap",ascending=False)
    importance["relative_importance_pct"]=100*importance.mean_absolute_shap/importance.mean_absolute_shap.sum()
    importance.to_csv(RESULTS/"global_feature_importance.csv",index=False,float_format="%.8f")
    pd.DataFrame(fold_rows).to_csv(RESULTS/"fold_feature_importance.csv",index=False,float_format="%.8f")
    encoded_reference.sort_values("mean_absolute_shap",ascending=False).to_csv(
        RESULTS/"reference_fold_encoded_importance.csv",index=False,float_format="%.8f")
    pd.DataFrame(diagnostics).to_csv(RESULTS/"additivity_by_fold.csv",index=False,float_format="%.10f")
    examples=select_examples(all_explanations.loc[all_explanations.outer_fold.eq(1)])
    example_records=[]
    for name,row in examples:
        info={"example":name,"fold":1,"probability":float(row.probability),
              "baseline_margin":float(row.baseline_margin),"baseline_probability":float(expit(row.baseline_margin)),
              "final_margin":float(row.prediction_margin),"threshold":float(row.threshold),
              "predicted_label":int(row.probability>=row.threshold),"observed_label":int(row.actual),
              "grouped_contributions":{field:float(row[f"shap_{field}"]) for field in FEATURES}}
        example_records.append(info)
        render_waterfall(name,row)
    (RESULTS/"example_explanations.json").write_text(json.dumps(example_records,indent=2)+"\n",encoding="utf-8")
    # Row-level IDs and original values remain in the local processed file, not Git.
    summary={"method":"XGBoost native exact TreeSHAP (pred_contribs=True, approx_contribs=False)",
             "scale":"raw binary log-odds","records":len(all_explanations),"folds":5,
             "max_margin_error":float(all_explanations.margin_error.max()),
             "max_probability_error":float(all_explanations.probability_error.max()),
             "global_weighting":"equal weight per held-out record",
             "reference_fold":1,"xgboost_version":xgb.__version__}
    (RESULTS/"summary.json").write_text(json.dumps(summary,indent=2)+"\n",encoding="utf-8")
    render_global(all_explanations,importance,pd.DataFrame(fold_rows))
    print(importance.to_string(index=False))
    print(json.dumps(example_records,indent=2))
    print(json.dumps(summary,indent=2))


def setup_plot():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def render_global(explanations,importance,by_fold):
    plt=setup_plot()
    order=importance.feature.tolist()
    labels=[DISPLAY[f] for f in order]
    fig,ax=plt.subplots(figsize=(8.5,4.6),layout="constrained")
    bars=ax.barh(labels,importance.mean_absolute_shap,color=POSITIVE,height=.62)
    ax.invert_yaxis()
    ax.bar_label(bars,labels=[f"{x:.3f}" for x in importance.mean_absolute_shap],padding=4)
    ax.set(title="Global grouped TreeSHAP importance · 9,240 out-of-fold leads",
           xlabel="Mean absolute contribution (log-odds)",
           xlim=(0,importance.mean_absolute_shap.max()*1.23))
    ax.grid(axis="x",alpha=.22);ax.set_axisbelow(True);ax.spines[["top","right"]].set_visible(False)
    fig.savefig(RESULTS/"global_shap_importance.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8.5,4.9),layout="constrained")
    rng=np.random.default_rng(42)
    sample=explanations.iloc[rng.choice(len(explanations),size=min(1800,len(explanations)),replace=False)]
    for i,feature in enumerate(order):
        values=sample[f"shap_{feature}"].to_numpy()
        jitter=rng.uniform(-.22,.22,len(values))
        ax.scatter(values,i+jitter,c=np.where(values>=0,POSITIVE,NEGATIVE),
                   alpha=.32,s=9,linewidths=0)
    ax.axvline(0,color="#777",linestyle="--",linewidth=1)
    ax.set(title="Grouped SHAP contribution distribution · fixed 1,800-record sample",
           xlabel="Contribution to model log-odds",yticks=range(len(order)),yticklabels=labels)
    ax.invert_yaxis();ax.grid(axis="x",alpha=.15);ax.spines[["top","right"]].set_visible(False)
    ax.scatter([],[],c=POSITIVE,label="Raises score")
    ax.scatter([],[],c=NEGATIVE,label="Lowers score")
    ax.legend(frameon=False,loc="lower right")
    fig.savefig(RESULTS/"global_shap_distribution.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8.5,4.5),layout="constrained")
    for f in order:
        part=by_fold.loc[by_fold.feature.eq(f)]
        ax.plot(part.fold,part.mean_absolute_shap,marker="o",label=DISPLAY[f])
    ax.set(title="Feature importance by held-out outer fold",xlabel="Outer fold",
           ylabel="Mean absolute grouped SHAP (log-odds)",xticks=range(1,6))
    ax.grid(alpha=.22);ax.legend(frameon=False,ncol=2);ax.spines[["top","right"]].set_visible(False)
    fig.savefig(RESULTS/"shap_fold_variability.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8.5,4.8),layout="constrained")
    ax.scatter(sample.total_time_spent_on_website,sample.shap_total_time_spent_on_website,
               s=10,alpha=.27,c=POSITIVE,linewidths=0)
    ax.axhline(0,color="#777",linestyle="--",linewidth=1)
    ax.set(title="Website time and its grouped SHAP contribution",
           xlabel="Recorded website time (seconds)",ylabel="Contribution to model log-odds")
    ax.grid(alpha=.2);ax.spines[["top","right"]].set_visible(False)
    fig.savefig(RESULTS/"website_time_dependence.png",dpi=150,bbox_inches="tight")
    plt.close(fig)


def render_waterfall(name,row):
    plt=setup_plot()
    fields=sorted(FEATURES,key=lambda f:abs(row[f"shap_{f}"]),reverse=True)
    baseline=float(row.baseline_margin)
    values=[float(row[f"shap_{f}"]) for f in fields]
    current=baseline
    labels=["Baseline"]+[DISPLAY[f] for f in fields]+["Final prediction"]
    y=list(range(len(labels)))
    fig,ax=plt.subplots(figsize=(8.6,4.8),layout="constrained")
    ax.scatter([baseline],[0],color="#555",s=45,zorder=3)
    ax.annotate(f"{baseline:+.2f}",(baseline,0),xytext=(0,-13),textcoords="offset points",ha="center")
    for i,value in enumerate(values,start=1):
        next_value=current+value
        color=POSITIVE if value>=0 else NEGATIVE
        ax.barh(i,abs(value),left=min(current,next_value),height=.56,color=color)
        ax.plot([current,current],[i-1+.28,i-.28],color="#aaa",linestyle=":",linewidth=1)
        ax.annotate(f"{value:+.2f}",(next_value,i),xytext=(5 if value>=0 else -5,0),
                    textcoords="offset points",ha="left" if value>=0 else "right",va="center",color="#211d28")
        current=next_value
    ax.scatter([row.prediction_margin],[len(labels)-1],color="#211d28",s=55,zorder=3)
    ax.annotate(f"{row.prediction_margin:+.2f}",(row.prediction_margin,len(labels)-1),
                xytext=(0,12),textcoords="offset points",ha="center")
    ax.set(title=f"{name} · enrollment score {row.probability:.1%}",
           xlabel="Running model margin (log-odds)",yticks=y,yticklabels=labels)
    ax.invert_yaxis();ax.axvline(0,color="#bbb",linestyle="--",linewidth=1)
    ax.grid(axis="x",alpha=.2);ax.set_axisbelow(True);ax.spines[["top","right"]].set_visible(False)
    running=np.r_[baseline,baseline+np.cumsum(values),0.0]
    low,high=float(running.min()),float(running.max())
    padding=max((high-low)*.22,.12)
    ax.set_xlim(low-padding,high+padding)
    ax.margins(y=.15)
    slug={"High-scoring example":"high","Low-scoring example":"low","Near decision threshold":"boundary"}[name]
    fig.savefig(RESULTS/f"shap_waterfall_{slug}.png",dpi=150,bbox_inches="tight")
    plt.close(fig)


if __name__=="__main__":
    main()
