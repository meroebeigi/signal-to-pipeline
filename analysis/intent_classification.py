"""Train a support intent classifier and evaluate a separate B2B routing layer.

Run: python analysis/intent_classification.py
Source instructions are retained locally; aggregate metrics and model artifacts
are shareable without source messages.
"""

# Archived 1.x code. Block execution before imports, reads or artifact loading.
if __package__:
    from .v2.eligibility import reject_legacy_pipeline
else:
    from v2.eligibility import reject_legacy_pipeline
reject_legacy_pipeline("intent_classification")

from pathlib import Path
import hashlib
import json
import re
import unicodedata

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score,classification_report,confusion_matrix,
                             f1_score,precision_score,recall_score)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import FeatureUnion, Pipeline
from threadpoolctl import threadpool_limits

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"data"/"raw"/"support-intent"/"intent.csv"
SCENARIOS=ROOT/"data"/"demo"/"b2b_intent_scenarios.csv"
PROCESSED=ROOT/"data"/"processed"
RESULTS=ROOT/"analysis"/"results"/"intent"
MODELS=ROOT/"models"/"intent"
SEED=42
MODEL_VERSION="1.0"
REVIEW_TARGET=0.90
MIN_CONFIDENCE=0.50
TEMPLATE_FILLERS=set("a an the i me my mine you your yours we us our ours would could can please kindly help assistance need want like have has had to for of on in at with from about regarding how where what when is are am be do does did this that it its which tell know get give some any".split())
B2B_LABELS=["demo_request","pricing_question","product_research","support","renewal_cancellation","unknown"]
B2B_PATTERNS={
    "demo_request":[r"\b(demo|demonstration|walkthrough)\b",r"\b(guided|product|hands-on)\s+tour\b",r"\blive session\b"],
    "pricing_question":[r"\b(price|pricing|quote|discount|cost|fees|budget)\b",r"\bcharge per\b"],
    "product_research":[r"\b(integrat\w*|features|api|capabilities|certifications)\b",r"\bhow does\b",r"\bconnect to\b",r"\bplatform support\b"],
    "support":[r"\b(log in|login|password|error|failed|blocked|cannot access|troubleshoot|broken|fix this issue|stopped syncing)\b"],
    "renewal_cancellation":[r"\b(renew\w*|cancel\w*|downgrad\w*|terminat\w*)\b",r"\bextend\b.*\bcontract\b",r"\bcontract expires\b"],
}


def normalize(text):
    text=unicodedata.normalize("NFKC",str(text)).casefold()
    # Mask placeholder values while retaining their type (e.g. Order Number).
    text=re.sub(r"\{\{\s*(.*?)\s*\}\}",lambda m:" placeholder_"+re.sub(r"[^a-z0-9]+","_",m.group(1)).strip("_")+" ",text)
    text=re.sub(r"[^\w\s]"," ",text)
    return " ".join(text.split())


def template_signature(normalized):
    # Coarse template grouping: ignore common politeness/function words and
    # order of remaining terms. This catches many reordered templates but is
    # not a guarantee of semantic paraphrase separation.
    tokens=[token for token in normalized.split() if token not in TEMPLATE_FILLERS]
    return " ".join(sorted(set(tokens))) if tokens else normalized


def prepare_source():
    source=pd.read_csv(SOURCE)
    assert source[["instruction","intent"]].notna().all().all()
    frame=source[["instruction","intent"]].copy()
    frame["normalized"]=frame.instruction.map(normalize)
    frame["template_group"]=frame.normalized.map(template_signature)
    assert frame.normalized.ne("").all()
    normalized_conflicts=frame.groupby("normalized").intent.nunique()
    conflicts=normalized_conflicts[normalized_conflicts.gt(1)].index
    # Remove ambiguous normalized duplicate instructions and retain one row
    # per identical normalized instruction/label. Template groups with
    # different labels are kept together rather than silently removed.
    ambiguous=frame.normalized.isin(conflicts)
    cleaned=frame.loc[~ambiguous].drop_duplicates(["normalized","intent"]).reset_index(drop=True)
    split_groups=cleaned.template_group.to_numpy()
    target=cleaned.intent.to_numpy()
    folds=list(StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=SEED).split(cleaned,target,split_groups))
    indices={"test":folds[0][1],"validation":folds[1][1],"train":np.concatenate([folds[i][1] for i in [2,3,4]])}
    groups_by_partition={name:set(split_groups[idx]) for name,idx in indices.items()}
    for a,b in [("train","validation"),("train","test"),("validation","test")]:
        assert not groups_by_partition[a]&groups_by_partition[b]
    assert len(set(np.concatenate(list(indices.values()))))==len(cleaned)
    labels=sorted(cleaned.intent.unique())
    for idx in indices.values():
        assert sorted(cleaned.iloc[idx].intent.unique())==labels
    cleaned["partition"]=""
    for name,idx in indices.items():
        cleaned.loc[idx,"partition"]=name
    cleaned.to_csv(PROCESSED/"support_intent_clean.csv",index=False)
    audit={
        "source_rows":len(source),"exact_duplicate_instructions":int(source.instruction.duplicated().sum()),
        "normalized_conflicting_texts":len(conflicts),"conflicting_rows_removed":int(ambiguous.sum()),
        "duplicates_removed_after_normalization":int((~ambiguous).sum()-len(cleaned)),
        "cleaned_unique_instructions":len(cleaned),"intent_classes":len(labels),
        "template_groups":int(cleaned.template_group.nunique()),
        "multi_label_template_groups":int(cleaned.groupby("template_group").intent.nunique().gt(1).sum()),
        "largest_template_group":int(cleaned.template_group.value_counts().max()),
        "source_sha256":hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    }
    split_summary=pd.DataFrame([{"partition":name,"records":len(idx),
        "template_groups":int(cleaned.iloc[idx].template_group.nunique()),
        "classes":int(cleaned.iloc[idx].intent.nunique())} for name,idx in indices.items()])
    split_summary.to_csv(RESULTS/"split_summary.csv",index=False)
    (RESULTS/"data_audit.json").write_text(json.dumps(audit,indent=2)+"\n",encoding="utf-8")
    return cleaned,indices,labels,audit


def make_classifier(mixed):
    word=TfidfVectorizer(ngram_range=(1,2),min_df=2,sublinear_tf=True,max_features=30000)
    vectorizer=FeatureUnion([("word",word),
        ("character",TfidfVectorizer(analyzer="char",ngram_range=(3,5),min_df=3,
                                    sublinear_tf=True,max_features=35000))],
        transformer_weights={"word":1.0,"character":0.65}) if mixed else word
    return Pipeline([("tfidf",vectorizer),("classifier",LogisticRegression(max_iter=500,random_state=SEED))])


def evaluate(model,text,y):
    pred=model.predict(text)
    return {"accuracy":accuracy_score(y,pred),"macro_precision":precision_score(y,pred,average="macro",zero_division=0),
            "macro_recall":recall_score(y,pred,average="macro",zero_division=0),
            "macro_f1":f1_score(y,pred,average="macro",zero_division=0),
            "weighted_f1":f1_score(y,pred,average="weighted",zero_division=0)}


def threshold_table(model,text,y):
    probabilities=model.predict_proba(text)
    index=probabilities.argmax(axis=1)
    confidence=probabilities[np.arange(len(y)),index]
    labels=model.classes_[index]
    rows=[]
    for threshold in np.arange(0.0,1.0,.05):
        accepted=confidence>=threshold
        rows.append({"threshold":float(round(threshold,2)),"accepted":int(accepted.sum()),
                     "coverage":float(accepted.mean()),
                     "accepted_accuracy":float((labels[accepted]==y[accepted]).mean()) if accepted.any() else np.nan})
    return pd.DataFrame(rows)


def pick_threshold(table):
    eligible=table.loc[table.threshold>=MIN_CONFIDENCE]
    qualified=eligible.loc[(eligible.accepted_accuracy>=REVIEW_TARGET)&(eligible.coverage>=.50)]
    if not qualified.empty:
        return float(qualified.sort_values(["coverage","threshold"],ascending=[False,True]).iloc[0].threshold),True
    # Conservative fallback: maximum accepted accuracy among >=50% coverage,
    # then highest coverage. Report explicitly that the validation goal failed.
    candidates=eligible.loc[eligible.coverage>=.50]
    if candidates.empty:
        candidates=eligible.loc[eligible.accepted>0]
    if candidates.empty:
        return 1.0,False
    candidate=candidates.sort_values(["accepted_accuracy","coverage"],ascending=False).iloc[0]
    return float(candidate.threshold),False


def route_b2b(message):
    text=unicodedata.normalize("NFKC",str(message)).casefold()
    matched={intent:[pattern for pattern in patterns if re.search(pattern,text)] for intent,patterns in B2B_PATTERNS.items()}
    matched={name:matches for name,matches in matched.items() if matches}
    if len(matched)==1:
        intent=next(iter(matched))
        return intent,"single explicit phrase family; review",list(matched)
    if len(matched)>1:
        return "unknown","multiple competing intent families; review",list(matched)
    return "unknown","no explicit phrase family; review",[]


def evaluate_b2b(model,threshold):
    cases=pd.read_csv(SCENARIOS)
    assert set(cases.expected_intent)==set(B2B_LABELS)
    normalized=cases.message.map(normalize)
    proba=model.predict_proba(normalized)
    top=proba.argmax(axis=1)
    cases["support_model_label"]=model.classes_[top]
    cases["support_model_confidence"]=proba[np.arange(len(cases)),top]
    cases["support_benchmark_accepted"]=cases.support_model_confidence.ge(threshold)
    routed=[route_b2b(message) for message in cases.message]
    cases["predicted_route"]=[r[0] for r in routed]
    cases["decision_reason"]=[r[1] for r in routed]
    cases["matched_intent_families"]=[",".join(r[2]) for r in routed]
    cases["review_required"]=True
    cases.to_csv(RESULTS/"b2b_scenario_results.csv",index=False,float_format="%.6f")
    details=classification_report(cases.expected_intent,cases.predicted_route,labels=B2B_LABELS,output_dict=True,zero_division=0)
    report=pd.DataFrame(details).transpose().iloc[:len(B2B_LABELS)]
    report.to_csv(RESULTS/"b2b_per_class.csv")
    summary={"records":len(cases),"accuracy":accuracy_score(cases.expected_intent,cases.predicted_route),
             "macro_f1":f1_score(cases.expected_intent,cases.predicted_route,average="macro",zero_division=0),
             "unknown_predictions":int(cases.predicted_route.eq("unknown").sum()),
             "support_benchmark_accepted_on_b2b":int(cases.support_benchmark_accepted.sum()),
             "review_required":int(cases.review_required.sum())}
    return cases,report,summary


def main():
    for path in [PROCESSED,RESULTS,MODELS]:path.mkdir(parents=True,exist_ok=True)
    frame,indices,labels,audit=prepare_source()
    train,val,test=(frame.iloc[indices[name]] for name in ["train","validation","test"])
    models={}
    results=[]
    with threadpool_limits(limits=1):
        for name,mixed in [("Word TF-IDF + logistic regression",False),("Word + character TF-IDF + logistic regression",True)]:
            model=make_classifier(mixed)
            model.fit(train.normalized,train.intent)
            models[name]=model
            val_metrics=evaluate(model,val.normalized,val.intent)
            results.append({"model":name,"partition":"validation",**val_metrics})
            print("Validation",name,val_metrics,flush=True)
        chosen=max(results,key=lambda row:row["macro_f1"])["model"]
        model=models[chosen]
        for name,trained in models.items():
            results.append({"model":name,"partition":"test",**evaluate(trained,test.normalized,test.intent)})
        comparison=pd.DataFrame(results)
        comparison.to_csv(RESULTS/"model_comparison.csv",index=False,float_format="%.8f")
        table=threshold_table(model,val.normalized,val.intent.to_numpy())
        threshold,target_met=pick_threshold(table)
        table.to_csv(RESULTS/"validation_confidence_thresholds.csv",index=False,float_format="%.8f")
        probabilities=model.predict_proba(test.normalized)
        top=probabilities.argmax(axis=1)
        predicted=model.classes_[top]
        confidence=probabilities[np.arange(len(test)),top]
        accepted=confidence>=threshold
        selected_report=classification_report(test.intent,predicted,labels=labels,output_dict=True,zero_division=0)
        per_class=pd.DataFrame(selected_report).transpose().loc[labels]
        per_class.to_csv(RESULTS/"support_test_per_class.csv",float_format="%.8f")
        matrix=confusion_matrix(test.intent,predicted,labels=labels)
        pd.DataFrame(matrix,index=labels,columns=labels).to_csv(RESULTS/"support_confusion_matrix.csv")
        local=pd.DataFrame({"normalized":test.normalized.to_numpy(),"actual":test.intent.to_numpy(),
                            "predicted":predicted,"confidence":confidence,"review":~accepted})
        local.to_csv(PROCESSED/"support_intent_test_predictions.csv",index=False)
        cases,b2b_report,b2b_summary=evaluate_b2b(model,threshold)
    metadata={"model_version":MODEL_VERSION,"dataset":"Bitext customer support intent (hybrid synthetic)",
              "input":"instruction text only","classes":labels,"normalization":"NFKC, casefold, placeholder type, punctuation and whitespace",
              "selected_model":chosen,"validation_target_accuracy":REVIEW_TARGET,"minimum_confidence_floor":MIN_CONFIDENCE,"validation_target_met":target_met,
              "confidence_threshold":threshold,"test_records":len(test),
              "test_coverage":float(accepted.mean()),
              "test_accepted_accuracy":float((predicted[accepted]==test.intent.to_numpy()[accepted]).mean()) if accepted.any() else None,
              "test_review_records":int((~accepted).sum()),
              "b2b_router":"transparent phrase rules; all B2B outputs require review",
              "b2b_patterns":B2B_PATTERNS,"sklearn_version":sklearn.__version__,
              "source_sha256":audit["source_sha256"]}
    joblib.dump(model,MODELS/"support_intent_classifier.joblib")
    (MODELS/"metadata.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
    (RESULTS/"b2b_summary.json").write_text(json.dumps(b2b_summary,indent=2)+"\n",encoding="utf-8")
    render_results(comparison,per_class,matrix,labels,table,threshold,cases,b2b_report)
    print("Selected:",chosen,flush=True)
    print(comparison.to_string(index=False),flush=True)
    print(json.dumps(metadata,indent=2),flush=True)
    print(json.dumps(b2b_summary,indent=2),flush=True)


def render_results(comparison,per_class,matrix,labels,confidence_table,threshold,cases,b2b_report):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    purple="#7952ca";gold="#dca84b"
    fig,ax=plt.subplots(figsize=(8,4.6),layout="constrained")
    test=comparison.loc[comparison.partition.eq("test")]
    x=np.arange(len(test));width=.28
    for i,(field,label,color) in enumerate([("accuracy","Accuracy",purple),("macro_f1","Macro F1",gold)]):
        values=test[field].to_numpy()
        bars=ax.bar(x+(i-.5)*width,values,width,label=label,color=color)
        ax.bar_label(bars,labels=[f"{v:.3f}" for v in values],padding=4)
    ax.set(title="Held-out support intent classifier comparison",xticks=x,
           xticklabels=["Word TF-IDF","Word + character TF-IDF"],ylabel="Metric (0–1)",ylim=(0,1.12))
    ax.legend(frameon=False,loc="upper center",ncol=2);ax.grid(axis="y",alpha=.22);ax.set_axisbelow(True)
    fig.savefig(RESULTS/"intent_model_comparison.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    ordered=per_class.sort_values("f1-score")
    fig,ax=plt.subplots(figsize=(9,8.5),layout="constrained")
    bars=ax.barh(ordered.index.str.replace("_"," ",regex=False),ordered["f1-score"],color=purple,height=.65)
    ax.bar_label(bars,labels=[f"{v:.2f}" for v in ordered["f1-score"]],padding=3,fontsize=8)
    ax.set(title="Support intent · per-class held-out F1",xlabel="F1 score",xlim=(0,1.12))
    ax.grid(axis="x",alpha=.22);ax.set_axisbelow(True)
    fig.savefig(RESULTS/"support_per_class_f1.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    normalized=matrix/np.maximum(matrix.sum(axis=1,keepdims=True),1)
    fig,ax=plt.subplots(figsize=(12,11),layout="constrained")
    image=ax.imshow(normalized,cmap="Purples",vmin=0,vmax=1)
    ax.set(title="Support intent · row-normalized test confusion matrix",xlabel="Predicted intent",ylabel="Actual intent",
           xticks=range(len(labels)),xticklabels=[s.replace("_"," ") for s in labels],
           yticks=range(len(labels)),yticklabels=[s.replace("_"," ") for s in labels])
    ax.tick_params(axis="x",labelrotation=90,labelsize=8);ax.tick_params(axis="y",labelsize=8)
    fig.colorbar(image,ax=ax,label="Share of actual intent")
    fig.savefig(RESULTS/"support_confusion_matrix.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,4.6),layout="constrained")
    ax.plot(confidence_table.threshold,confidence_table.coverage,label="Accepted coverage",color=purple)
    ax.plot(confidence_table.threshold,confidence_table.accepted_accuracy,label="Accepted accuracy",color=gold)
    ax.axvline(threshold,color="#777",linestyle="--",label=f"Selected threshold {threshold:.2f}")
    ax.axhline(REVIEW_TARGET,color="#999",linestyle=":",label="Validation accuracy target")
    ax.set(title="Validation confidence threshold trade-off",xlabel="Maximum predicted class probability",
           ylabel="Share (0–1)",ylim=(0,1.05),xlim=(0,1))
    ax.grid(alpha=.22);ax.legend(frameon=False,fontsize=9)
    fig.savefig(RESULTS/"confidence_review_tradeoff.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,ax=plt.subplots(figsize=(7,5.6),layout="constrained")
    b2b_matrix=confusion_matrix(cases.expected_intent,cases.predicted_route,labels=B2B_LABELS)
    image=ax.imshow(b2b_matrix,cmap="Purples")
    for i in range(len(B2B_LABELS)):
        for j in range(len(B2B_LABELS)):
            ax.text(j,i,str(b2b_matrix[i,j]),ha="center",va="center",color="white" if b2b_matrix[i,j]>=5 else "#222")
    ax.set(title="Illustrative B2B routing scenarios · count",xlabel="Predicted route",ylabel="Expected route",
           xticks=range(len(B2B_LABELS)),xticklabels=[s.replace("_"," ") for s in B2B_LABELS],
           yticks=range(len(B2B_LABELS)),yticklabels=[s.replace("_"," ") for s in B2B_LABELS])
    ax.tick_params(axis="x",labelrotation=45)
    fig.savefig(RESULTS/"b2b_scenario_confusion.png",dpi=150,bbox_inches="tight")
    plt.close(fig)

if __name__=="__main__":
    main()
