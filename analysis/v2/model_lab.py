"""Build the reviewed, research-only Model Lab catalog and SHAP evidence."""
import os
os.environ.setdefault("OMP_NUM_THREADS","2")
from pathlib import Path
import sys
import hashlib
import json

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/".deps"),str(ROOT)]
import numpy as np
import pandas as pd
import joblib
import torch
import xgboost as xgb
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.special import expit
from sklearn.metrics import average_precision_score, roc_auc_score, accuracy_score
from analysis.v2.eligibility import EligibilityGuard, EligibilityError
from analysis.v2.uci_marketing_models import split_data
from analysis.v2.message_intent_models import prepare_cfpb, prepare_sms

GUARD=EligibilityGuard(ROOT)
RESULTS=ROOT/"analysis/results/v2"
OUT=RESULTS/"model-lab"
LOCAL=ROOT/"data/processed/model-lab"
CATALOG=ROOT/"models/v2/research-registry.json"
SEED=42
plt.rcParams.update({"axes.spines.top":False,"axes.spines.right":False,"font.size":10})


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verified_artifact(relative, expected):
    path=ROOT/"data/processed"/relative
    if not path.is_file():
        raise FileNotFoundError(f"Local trained artifact missing: {relative}")
    with path.open("rb") as stream:
        measured=hashlib.file_digest(stream,"sha256").hexdigest()
        if measured!=expected:
            raise EligibilityError(f"Model artifact fingerprint mismatch: {relative}")
        stream.seek(0)
        return joblib.load(stream)


def evidence(path):
    path=RESULTS/path
    return {"path":path.relative_to(ROOT).as_posix(),"sha256":sha(path)}


def table(path):
    return json.loads(pd.read_csv(RESULTS/path).to_json(orient="records"))


def add_card(cards, *, id, title, source, contract, target, chosen, metrics, partition, artifact_path,
             artifact_hash, report, chart, notes, features=None, status="evaluated"):
    if status=="evaluated":
        definition=GUARD.sources[source]["contracts"][contract]
        if definition.get("kind")=="derived_research":
            definition=GUARD.authorize_derived_research(source,contract)
            inputs=definition["inputs"]
        else:
            definition=GUARD.authorize_contract(source,contract)
            inputs=[definition["input"]]
        allowed=definition["features"]
        if features is None:
            features=allowed
        if not set(features).issubset(allowed):
            raise EligibilityError("Out-of-contract model features")
        fingerprints={file:GUARD.file_record(source,file)["sha256"] for file in inputs}
        path=ROOT/"data/processed"/artifact_path
        if sha(path)!=artifact_hash:
            raise EligibilityError(f"Artifact mismatch for {id}")
        artifact={"path":path.relative_to(ROOT).as_posix(),"sha256":artifact_hash,"local_only":True}
        contract_fingerprint=hashlib.sha256(json.dumps(definition,sort_keys=True).encode()).hexdigest()
    else:
        fingerprints={}; artifact=None; contract_fingerprint=None
    card={"id":id,"version":"2.0-research-1","title":title,"source_id":source,"contract_id":contract,
          "source_url":GUARD.sources[source]["source"],"license":GUARD.sources[source]["publisher_license"],
          "target":target,"status":status,"mode":"private research benchmark","operational":False,
          "features":features or [],"input_fingerprints":fingerprints,"contract_sha256":contract_fingerprint,
          "split_policy":definition.get("split_policy",definition.get("constraints")) if status=="evaluated" else None,
          "selected_model":chosen,"partition":partition,"artifact":artifact,
          "evaluation":evidence(report),"chart":evidence(chart),"metrics":metrics,
          "limitations":notes,"explanations":[]}
    cards[id]=card
    return card


def grouped_names(encoded_names,features):
    groups=[]
    for encoded in encoded_names:
        clean=encoded.split("__",1)[-1]
        matches=[name for name in features if clean==name or clean.startswith(name+"_")]
        if not matches:
            raise ValueError(f"Cannot map encoded field {encoded}")
        groups.append(max(matches,key=len))
    return groups


def groups_array(contributions,encoded_groups,features):
    return np.column_stack([contributions[:,np.array(encoded_groups)==name].sum(axis=1) for name in features])


def check_additivity(base,contributions,output):
    error=float(np.max(np.abs(base+contributions.sum(axis=1)-output)))
    tolerance=max(1e-4,float(np.max(np.abs(output)))*2e-6)
    if error>tolerance:
        raise ValueError(f"Additivity failed: {error}")
    return error


def record_explanation(card, model, method, features, values, output, base, probabilities,
                       scope, local, private_names=None, outcome_labels=None, score_kind="probability"):
    """Write aggregate only; individual signed contributions stay in ignored local data."""
    error=check_additivity(np.asarray(base),values,np.asarray(output))
    key=card["id"]+"_"+model
    importance=np.abs(values).mean(axis=0)
    order=np.argsort(importance)[::-1]
    plot_order=order[:min(12,len(order))]
    global_frame=pd.DataFrame({"feature":np.asarray(features)[order],"mean_absolute_shap":importance[order]})
    global_frame.to_csv(OUT/f"{key}_global.csv",index=False)
    fig,ax=plt.subplots(figsize=(8,4.7))
    ax.barh(np.asarray(features)[plot_order][::-1],importance[plot_order][::-1],color="#6941C6")
    ax.set(title=f"{card['title']} • {model}",xlabel="Mean absolute contribution")
    fig.tight_layout(); fig.savefig(OUT/f"{key}_global.png",dpi=150); plt.close(fig)
    # Choose low, median and high confidence examples; no identifiers or source values.
    rank=np.argsort(probabilities)
    examples=[]
    for label,index in zip(["Low","Median","High"],[rank[0],rank[len(rank)//2],rank[-1]]):
        signed=values[index]; ordered=np.argsort(np.abs(signed))[::-1]
        top=ordered[:min(8,len(ordered))]
        names=private_names if private_names is not None else features
        entries=[{"feature":str(names[j]),"contribution":float(signed[j])} for j in top]
        if len(ordered)>len(top):
            entries.append({"feature":"Remaining features","contribution":float(signed[ordered[len(top):]].sum())})
        case={"label":label,"baseline":float(np.asarray(base)[index]),"output":float(output[index]),
              "probability":float(probabilities[index]),"score_kind":score_kind,"contributions":entries}
        if outcome_labels is not None:
            case["predicted_label"]=str(outcome_labels[index])
        examples.append(case)
        fig,ax=plt.subplots(figsize=(8,4.5))
        v=[entry["contribution"] for entry in entries]
        ax.barh([entry["feature"] for entry in entries][::-1],v[::-1],
                color=["#6941C6" if x>=0 else "#334155" for x in v[::-1]])
        ax.axvline(0,color="black",linewidth=.7)
        ax.set(title=f"{model}: {label.lower()} example • output {case['output']:.3f}",
               xlabel="Signed SHAP contribution")
        fig.tight_layout(); fig.savefig(LOCAL/f"{key}_{label.lower()}.png",dpi=150); plt.close(fig)
    local[key]={"method":method,"examples":examples}
    card["explanations"].append({"id":key,"model":model,"method":method,"scope":scope,
        "rows":len(values),"max_additivity_error":error,"global":evidence(f"model-lab/{key}_global.csv"),
        "chart":evidence(f"model-lab/{key}_global.png"),
        "individual":"Local-only anonymized contributions; no source rows or identities in GitHub"})
    print(key,"additivity",error,"rows",len(values),flush=True)


def tree_explain(card,model,train,test,ytest,encoded_groups,features,expected,local):
    booster=model.get_booster()
    data=xgb.DMatrix(test)
    raw=booster.predict(data,output_margin=True).astype(float)
    native=booster.predict(data,pred_contribs=True,approx_contribs=False).astype(float)
    probabilities=model.predict_proba(test)[:,1]
    if abs(average_precision_score(ytest,probabilities)-expected["average_precision"])>1e-6:
        raise ValueError(f"Held-out prediction metric did not match {card['id']}")
    if abs(roc_auc_score(ytest,probabilities)-expected["roc_auc"])>1e-6:
        raise ValueError("Held-out ROC AUC does not match stored benchmark")
    if np.max(np.abs(expit(raw)-probabilities))>1e-6:
        raise ValueError("Raw margin/probability mismatch")
    values=groups_array(native[:,:-1],encoded_groups,features)
    record_explanation(card,"xgboost","Exact native TreeSHAP, raw log-odds",
                       features,values,raw,native[:,-1],probabilities,"All original held-out observations",local)


def linear_explain(card,model,train,test,ytest,encoded_groups,features,expected,local,evaluated_probabilities=None):
    mean=train.mean(axis=0)
    weights=model.coef_[0]
    values=(test-mean)*weights
    output=model.decision_function(test)
    base=np.full(len(test),float(model.intercept_[0]+mean@weights))
    probabilities=model.predict_proba(test)[:,1]
    if evaluated_probabilities is not None:
        if np.max(np.abs(probabilities-evaluated_probabilities))>1e-6:
            raise ValueError("Reconstructed linear probabilities differ")
        probabilities=evaluated_probabilities
    if abs(average_precision_score(ytest,probabilities)-expected["average_precision"])>1e-6:
        raise ValueError("Linear held-out prediction metric mismatch")
    grouped=groups_array(values,encoded_groups,features)
    record_explanation(card,"logistic","Exact interventional linear SHAP, training-mean baseline, log-odds",
                       features,grouped,output,base,probabilities,"All original held-out observations",local)


def permutation_explain(card,name,predict,train,test,ytest,encoded_groups,features,expected,local,margin=False):
    """Approximate group Shapley values by averaging complete feature permutations over training references."""
    rng=np.random.default_rng(SEED)
    full=predict(test)
    probabilities=expit(full) if margin else full
    if abs(average_precision_score(ytest,probabilities)-expected["average_precision"])>1e-6:
        raise ValueError("Selected model did not reproduce held-out AP")
    selected=rng.choice(len(test),min(64,len(test)),replace=False)
    rows=test[selected]
    references=train[rng.choice(len(train),min(6,len(train)),replace=False)]
    groups=[np.flatnonzero(np.asarray(encoded_groups)==feature) for feature in features]
    contribution=np.zeros((len(rows),len(features)))
    baselines=np.zeros(len(rows))
    count=20
    # Vectorized evaluations per complete path; each path telescopes exactly.
    for _ in range(count):
        ref=references[rng.integers(len(references))]
        previous=np.tile(ref,(len(rows),1))
        previous_score=predict(previous)
        baselines+=previous_score
        for group in rng.permutation(len(features)):
            current=previous.copy()
            current[:,groups[group]]=rows[:,groups[group]]
            current_score=predict(current)
            contribution[:,group]+=current_score-previous_score
            previous,previous_score=current,current_score
    contribution/=count; baselines/=count
    record_explanation(card,name,"Permutation-estimated grouped Shapley, "+("log-odds" if margin else "probability"),
        features,contribution,full[selected],baselines,probabilities[selected],
        "64 seeded held-out observations; 20 permutations; six sampled training references; approximate",local)


def read_olist_funnel():
    source="olist_funnel"
    GUARD.authorize_derived_research(source,"observed_record_linkage_90d")
    GUARD.authorize_relationship((source,"mql"),(source,"deals"),["mql_id"])
    with GUARD.open_audited_input(source,"mql") as stream:
        leads=pd.read_csv(stream,usecols=["mql_id","first_contact_date","landing_page_id","origin"])
    with GUARD.open_audited_input(source,"deals") as stream:
        deals=pd.read_csv(stream,usecols=["mql_id","won_date"])
    frame=leads.merge(deals,on="mql_id",how="left",validate="one_to_one")
    dates=pd.to_datetime(frame.first_contact_date)
    elapsed=pd.to_datetime(frame.won_date)-dates
    valid=elapsed.isna()|elapsed.ge(pd.Timedelta(0))
    frame=frame.loc[valid].copy(); dates=dates[valid]; elapsed=elapsed[valid]
    frame["contact_weekday"]=dates.dt.dayofweek.astype(str)
    frame["contact_month"]=dates.dt.month.astype(str)
    cols=GUARD.sources[source]["contracts"]["observed_record_linkage_90d"]["features"]
    frame=frame[cols].fillna("unknown").astype(str)
    y=(elapsed.notna()&elapsed.le(pd.Timedelta(days=90))).astype(int)
    return frame.loc[dates<"2018-02-01"],frame.loc[dates>="2018-05-02"],y.loc[dates>="2018-05-02"].to_numpy()


def build_olist(cards,local):
    base="olist-models"; summary=load_json(RESULTS/base/"summary.json")
    for pop in ["seller","customer"]:
        stats=summary["segmentation"]["populations"][pop]
        path=f"olist-research/{pop}_kmeans.joblib"
        add_card(cards,id=f"olist_{pop}_segments",title=f"Olist {pop} segments",source="olist_ecommerce",
                 contract=f"{pop}_segmentation",target="RFM clusters",chosen="kmeans",metrics=[stats],
                 partition={"included":stats["included"],"cutoff":summary["segmentation"]["cutoff"]},
                 artifact_path=path,artifact_hash=summary["local_artifact_sha256"][f"{pop}_kmeans.joblib"],
                 report=f"{base}/{pop}_cluster_profiles.csv",chart=f"{base}/{pop}_cluster_profiles.png",
                 notes="Descriptive marketplace segmentation; cluster profiles and silhouette, no supervised probability or SHAP.")
    report=f"{base}/scoring_metrics.csv"; rows=table(report)
    card=add_card(cards,id="olist_observed_win",title="Olist observed-win ranking",source="olist_funnel",
         contract="observed_record_linkage_90d",target="Recorded win link within 90 days",chosen="logistic (research capacity candidate)",
         metrics=rows,partition=summary["observed_scoring"],artifact_path="olist-research/observed_scoring.joblib",
         artifact_hash=summary["local_artifact_sha256"]["observed_scoring.joblib"],report=report,
         chart=f"{base}/scoring_lift.png",notes="Observed release record linkage; unknown actual disposition. True conversion remains deferred.")
    supplemental=ROOT/"data/processed/olist-research/observed_mlp.pt"
    if sha(supplemental)!=summary["local_artifact_sha256"]["observed_mlp.pt"]:
        raise EligibilityError("Olist MLP artifact fingerprint mismatch")
    card["additional_artifacts"]=[{"model":"pytorch_mlp","path":supplemental.relative_to(ROOT).as_posix(),
                                   "sha256":sha(supplemental),"local_only":True}]
    a,b,y=read_olist_funnel()
    artifact=verified_artifact("olist-research/observed_scoring.joblib",card["artifact"]["sha256"])
    encoder=artifact["encoder"]
    train,test=encoder.transform(a),encoder.transform(b)
    features=list(a.columns); encoded=grouped_names(encoder.get_feature_names_out(),features)
    by_model={r["model"]:r for r in rows}
    tree_explain(card,artifact["xgboost"],train,test,y,encoded,features,by_model["xgboost"],local)
    linear_explain(card,artifact["logistic"],train,test,y,encoded,features,by_model["logistic"],local)


def build_tabular(cards,local):
    summary=load_json(RESULTS/"uci-marketing-models/summary.json")
    configs=[(name,s,"uci-marketing-models",f"uci-marketing-research/{name}.joblib") for name,s in summary.items()]
    churn=load_json(RESULTS/"churn-models/summary.json")
    configs.append(("iranian",churn["iranian"],"churn-models","churn-research/iranian_churn.joblib"))
    titles={"bank_pre_contact":"Bank campaign response","bank_history_only":"Bank campaign history sensitivity",
            "shoppers_arrival":"Shopper arrival conversion","shoppers_session_summary":"Shopper session summary",
            "iranian":"Iranian telecom churn"}
    for name,s,base,path in configs:
        batch=GUARD.load_training_data(s["source_id"],s["contract_id"])
        X=batch.X[s["features"]]
        positive="yes" if name.startswith("bank") else True
        y=(batch.y==positive).astype(int).to_numpy()
        if name=="iranian": y=batch.y.astype(int).to_numpy()
        train,val,test,_,_=split_data(X,y,name.startswith("bank"))
        assert len(test)==s["partitions"]["test"]["rows"]
        report=f"{base}/{name}_test.csv"; rows=table(report); models={r["model"]:r for r in rows}
        card=add_card(cards,id=name,title=titles[name],source=s["source_id"],contract=s["contract_id"],
             target="Term deposit response" if name.startswith("bank") else ("Observed session purchase" if name.startswith("shoppers") else "Month-12 telecom churn"),chosen=s["selected_model"],metrics=rows,partition=s["partitions"],
             artifact_path=path,artifact_hash=s["artifact_sha256"],report=report,chart=f"{base}/{name}_curves.png",
             notes=batch.constraints+" Historical source-specific prediction; no operational use.",features=s["features"])
        artifact=verified_artifact(path,s["artifact_sha256"])
        transformer=artifact["transformer"]
        a=transformer.transform(X.iloc[train]).astype(np.float32)
        b=transformer.transform(X.iloc[test]).astype(np.float32)
        encoded=grouped_names(transformer.get_feature_names_out(),s["features"])
        tree_explain(card,artifact["xgboost"],a,b,y[test],encoded,s["features"],models["xgboost"],local)
        if s["selected_model"]=="logistic":
            evaluated=transformer.transform(X.iloc[np.r_[val,test]]).astype(np.float32)
            probabilities=artifact["logistic"].predict_proba(evaluated)[:,1][len(val):]
            linear_explain(card,artifact["logistic"],a,b,y[test],encoded,s["features"],models["logistic"],local,probabilities)
        elif s["selected_model"]=="random_forest":
            permutation_explain(card,"random_forest",lambda z:artifact["random_forest"].predict_proba(z)[:,1],
                 a,b,y[test],encoded,s["features"],models["random_forest"],local)
        elif s["selected_model"]=="pytorch_mlp":
            net=torch.nn.Sequential(torch.nn.Linear(a.shape[1],48),torch.nn.ReLU(),
                    torch.nn.Linear(48,16),torch.nn.ReLU(),torch.nn.Linear(16,1))
            net.load_state_dict(artifact["mlp"]); net.eval(); torch.set_num_threads(2)
            def predict(z):
                with torch.no_grad(): return net(torch.tensor(z,dtype=torch.float32)).numpy().ravel().astype(float)
            permutation_explain(card,"pytorch_mlp",predict,a,b,y[test],encoded,s["features"],models["pytorch_mlp"],local,True)
        elif s["selected_model"]=="smoothed_rule":
            feature=artifact["rule_column"]
            def rule(frame):
                return frame[feature].map(artifact["rules"]).fillna(artifact["prevalence"]).to_numpy()
            baseline=float(rule(X.iloc[train]).mean())
            prediction=rule(X.iloc[test])
            if abs(average_precision_score(y[test],prediction)-models["smoothed_rule"]["average_precision"])>1e-7:
                raise ValueError("Rule test AP mismatch")
            contributions=np.zeros((len(test),len(s["features"])))
            contributions[:,s["features"].index(feature)]=prediction-baseline
            record_explanation(card,"smoothed_rule","Exact single-feature interventional Shapley, probability",
                 s["features"],contributions,prediction,np.full(len(test),baseline),prediction,
                 "All original held-out observations; reference is the mean training rule score",local)
    blocked=churn["kkbox"]
    try:
        GUARD.authorize_contract("kkbox","subscription_churn")
    except EligibilityError:
        pass
    else:
        raise EligibilityError("KKBox audit status changed; review catalog")
    add_card(cards,id="kkbox",title="KKBox subscription churn",source="kkbox",contract="subscription_churn",
        target="Subscription churn",chosen=None,metrics=blocked["cohorts"],partition={"status":"conditional"},
        artifact_path=None,artifact_hash=None,report="churn-models/kkbox_eligibility.csv",chart="churn-models/kkbox_readiness.png",
        notes=blocked["guard_denial"],status="blocked")


def text_explain(card,artifact,parts,local):
    train,_,test=parts
    v=artifact["vectorizer"]; model=artifact["logistic"]
    labels=artifact["labels"]
    all_scores=model.predict_proba(v.transform(test.text))
    expected=next(r for r in card["metrics"] if r["model"]=="tfidf_logistic")
    y=pd.Categorical(test.label,categories=labels).codes
    if abs(accuracy_score(y,all_scores.argmax(axis=1))-expected["accuracy"])>1e-7:
        raise ValueError("NLP test predictions did not reproduce")
    rng=np.random.default_rng(SEED)
    idx=rng.choice(len(test),min(128,len(test)),replace=False)
    X=v.transform(test.text.iloc[idx]).toarray()
    mean=np.asarray(v.transform(train.text).mean(axis=0)).ravel()
    predicted=all_scores[idx].argmax(axis=1)
    if len(labels)==2:
        signs=np.where(predicted==1,1,-1)
        weights=model.coef_[0][None,:]*signs[:,None]
        intercept=model.intercept_[0]*signs
        output=model.decision_function(X)*signs
    else:
        weights=model.coef_[predicted]
        intercept=model.intercept_[predicted]
        output=model.decision_function(X)[np.arange(len(X)),predicted]
    values=(X-mean)*weights
    base=intercept+weights@mean
    # Public aggregate token indices are intentionally opaque; local plot labels show model vocabulary terms only.
    vocab=v.get_feature_names_out()
    ids=[f"Token feature {j+1}" for j in range(len(vocab))]
    record_explanation(card,"tfidf_logistic","Exact interventional linear SHAP; predicted-class raw score",
        ids,values,output,base,all_scores[idx,predicted],
        "128 seeded held-out observations; class-specific linear scores",local,private_names=vocab,
        outcome_labels=np.asarray(labels)[predicted])


def build_text_forecast(cards,local):
    sms=load_json(RESULTS/"message-intent/summary.json")
    for name,source,contract,prepare in [
        ("cfpb","cfpb_complaint_text","credit_card_issue_text",prepare_cfpb),
        ("sms","uci_sms_spam","sms_spam_text",prepare_sms)]:
        s=sms[name]; report=f"message-intent/{name}_test.csv"; path=f"message-intent/{name}_models.joblib"
        card=add_card(cards,id=name,title="CFPB complaint intent" if name=="cfpb" else "SMS message screening",
             source=source,contract=contract,target="Source-native message label",chosen=s["selected_model"],
             metrics=table(report),partition=s["partitions"],artifact_path=path,artifact_hash=s["artifact_sha256"],
             report=report,chart=f"message-intent/{name}_model_comparison.png",
             notes="Historical text labels; no SaaS buying-intent or consent inference. Token identifiers in committed evidence are opaque.")
        artifact=verified_artifact(path,s["artifact_sha256"])
        parts,_=prepare()
        text_explain(card,artifact,parts,local)
    f=load_json(RESULTS/"olist-forecasting/summary.json")
    card=add_card(cards,id="olist_forecast",title="Olist merchandise forecast",source="olist_ecommerce",
        contract="merchandise_forecasting",target="Daily merchandise value",chosen=f["selected_model"],
        metrics=f["test_weekly"],partition={"development_origins":12,"test_origins":12,"horizon_days":7},
        artifact_path="olist-forecasting/forecast_models.joblib",artifact_hash=f["artifact_sha256"],
        report="olist-forecasting/forecast_metrics.csv",chart="olist-forecasting/weekly_forecast.png",
        notes="Holt-Winters selected; evaluated rolling forecasts and interval coverage are shown. XGBoost is explained on the unscored final-origin forecast. Merchandise is not accounting revenue.")
    from analysis.v2.olist_forecasting import lag_features
    artifact=verified_artifact("olist-forecasting/forecast_models.joblib",f["artifact_sha256"])
    forecast=pd.read_csv(RESULTS/"olist-forecasting/unscored_next_week_forecast.csv")
    history=artifact["last_28_days"].tolist()
    rows=[]
    for date, prediction in zip(pd.to_datetime(forecast.date),forecast.xgboost):
        row=lag_features(history,date)
        row[-1]=artifact["holt_winters"]["training_days"]+len(rows)
        rows.append(row)
        history.append(prediction)
    X=np.asarray(rows)
    data=xgb.DMatrix(X)
    booster=artifact["xgboost"].get_booster()
    margin=booster.predict(data,output_margin=True).astype(float)
    native=booster.predict(data,pred_contribs=True,approx_contribs=False).astype(float)
    if not np.allclose(np.maximum(margin,0),forecast.xgboost,rtol=1e-5,atol=.25):
        raise ValueError("Final-origin forecast explanation differs from the original recursive forecast")
    # Forecast units are large; reconcile within float32 additive precision relative to outcome.
    record_explanation(card,"xgboost","Exact native TreeSHAP, merchandise-value units",artifact["features"],
        native[:,:-1],margin,native[:,-1],margin,"Seven unscored, recursive final-origin forecast steps; no historical test-performance claim",
        local,score_kind="forecast_value")


def main():
    OUT.mkdir(parents=True,exist_ok=True); LOCAL.mkdir(parents=True,exist_ok=True)
    cards={}; local={}
    build_olist(cards,local)
    build_tabular(cards,local)
    build_text_forecast(cards,local)
    path=LOCAL/"individual_explanations.json"
    path.write_text(json.dumps(local,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    catalog={"version":"2.0-research-1","scope":"Private read-only research evidence; no serving or operational scoring",
             "local_explanations":{"file":path.relative_to(ROOT).as_posix(),"sha256":sha(path)},
             "experiments":list(cards.values())}
    text=json.dumps(catalog,indent=2,ensure_ascii=True,allow_nan=False)
    CATALOG.write_text(text+"\n",encoding="utf-8")
    (ROOT/"prototype/model-lab-data.js").write_text("window.MODEL_LAB_CATALOG = "+text+";\n",encoding="utf-8")
    print("Model Lab catalog:",len(cards),"experiments,",sum(len(c["explanations"]) for c in cards.values()),"explanations",flush=True)


if __name__=="__main__":
    main()
