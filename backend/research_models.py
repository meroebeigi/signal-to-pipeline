"""Read-only research model inference on audited, source-native observations."""
from contextlib import contextmanager
from pathlib import Path
import hashlib
import json

import joblib
import numpy as np
import pandas as pd
import torch
import xgboost as xgb
from scipy.special import expit
from analysis.v2.eligibility import EligibilityGuard, EligibilityError, safe_path
from analysis.v2.model_lab import read_olist_funnel, grouped_names, groups_array
from analysis.v2.uci_marketing_models import split_data
from analysis.v2.message_intent_models import prepare_cfpb, prepare_sms
from analysis.v2.olist_forecasting import lag_features

ROOT=Path(__file__).resolve().parents[1]
REGISTRY=ROOT/"models/v2/research-registry.json"



class Incompatible(ValueError):
    pass


@contextmanager
def verified(ref,prefix):
    path=safe_path(ROOT,ref["path"],prefix)
    with path.open("rb") as stream:
        measured=hashlib.file_digest(stream,"sha256").hexdigest()
        if measured!=ref["sha256"]:
            raise Incompatible("Evidence or model artifact fingerprint mismatch")
        stream.seek(0)
        yield stream


def catalog():
    raw=REGISTRY.read_bytes()
    content=json.loads(raw)
    return content,hashlib.sha256(raw).hexdigest()


def validate_card(card):
    if card["status"]!="evaluated" or card["operational"]:
        raise Incompatible("Experiment is blocked or incompatible")
    definition=EligibilityGuard(ROOT).authorize_source(card["source_id"],"benchmark").get("contracts",{}).get(card["contract_id"],{})
    if definition.get("kind")=="derived_research":
        definition=EligibilityGuard(ROOT).authorize_derived_research(card["source_id"],card["contract_id"])
        inputs=definition["inputs"]
    else:
        definition=EligibilityGuard(ROOT).authorize_contract(card["source_id"],card["contract_id"])
        inputs=[definition["input"]]
    digest=hashlib.sha256(json.dumps(definition,sort_keys=True).encode()).hexdigest()
    if digest!=card["contract_sha256"] or not set(card["features"]).issubset(definition["features"]):
        raise Incompatible("Research feature contract changed")
    hashes={name:EligibilityGuard(ROOT).file_record(card["source_id"],name)["sha256"] for name in inputs}
    if hashes!=card["input_fingerprints"]:
        raise Incompatible("Model source fingerprints changed")
    with verified(card["evaluation"],("analysis","results","v2")):
        pass
    return definition


def artifact(card):
    validate_card(card)
    with verified(card["artifact"],("data","processed")) as stream:
        return joblib.load(stream)


def candidates(card):
    if card["status"]!="evaluated":
        return []
    if card["id"].endswith("_segments"):
        return ["kmeans"]
    return [row["model"] for row in card["metrics"] if "model" in row]


def selected(card):
    name=card["selected_model"]
    return "logistic" if card["id"]=="olist_observed_win" else name


def row_at(frame,index):
    if not 0<=index<len(frame):
        raise Incompatible("Sample index is outside the evaluated cohort")
    return frame.iloc[[index]]


def explanation(names,values,base,output,scale):
    values=np.asarray(values,dtype=float)
    if abs(float(base)+values.sum()-float(output))>max(1e-4,abs(float(output))*2e-6):
        raise Incompatible("Prediction attribution did not reconcile")
    return {"method":"Model-specific additive attribution","scale":scale,"baseline":float(base),
            "output":float(output),"contributions":[{"feature":n,"value":float(v)} for n,v in zip(names,values)]}


def explain_tabular(model,estimator,train,test,groups,features):
    if model=="xgboost":
        booster=estimator.get_booster()
        data=xgb.DMatrix(test)
        values=booster.predict(data,pred_contribs=True,approx_contribs=False).astype(float)
        output=booster.predict(data,output_margin=True)[0]
        grouped=groups_array(values[:,:-1],groups,features)[0]
        return explanation(features,grouped,values[0,-1],output,"log_odds")
    if model=="logistic":
        mean=train.mean(axis=0)
        weights=estimator.coef_[0]
        values=(test-mean)*weights
        grouped=groups_array(values,groups,features)[0]
        return explanation(features,grouped,float(estimator.intercept_[0]+mean@weights),
                           estimator.decision_function(test)[0],"log_odds")
    return None


def neural_probability(weights,width,hidden,values):
    layers=[]; previous=width
    for units in hidden:
        layers.extend([torch.nn.Linear(previous,units),torch.nn.ReLU()]); previous=units
    layers.append(torch.nn.Linear(previous,1))
    net=torch.nn.Sequential(*layers)
    net.load_state_dict(weights); net.eval()
    with torch.no_grad():
        return float(net(torch.tensor(values,dtype=torch.float32)).sigmoid().numpy().ravel()[0])


def tabular(card,model,index,bundle):
    features=card["features"]
    if card["id"]=="olist_observed_win":
        train,test,y=read_olist_funnel()
        encoder=bundle["encoder"]
        raw=row_at(test,index)
        a,b=encoder.transform(train),encoder.transform(raw)
        groups=grouped_names(encoder.get_feature_names_out(),features)
        if model=="smoothed_rules":
            probability=float(np.mean([raw[col].map(table).fillna(bundle["prevalence"]).iloc[0]
                                       for col,table in bundle["rules"].items()]))
        elif model=="pytorch_mlp":
            ref=card["additional_artifacts"][0]
            with verified(ref,("data","processed")) as stream:
                weights=torch.load(stream,map_location="cpu",weights_only=True)
            probability=neural_probability(weights,a.shape[1],[32,16],b)
        elif model=="prevalence":
            probability=float(bundle["prevalence"])
        else:
            probability=float(bundle[model].predict_proba(b)[0,1])
        threshold=None
        actual=int(y[index])
    else:
        batch=EligibilityGuard(ROOT).load_training_data(card["source_id"],card["contract_id"])
        X=batch.X[features]
        positive="yes" if card["id"].startswith("bank") else True
        y=(batch.y==positive).astype(int).to_numpy()
        if card["id"]=="iranian":
            y=batch.y.astype(int).to_numpy()
        tr,_,te,_,_=split_data(X,y,card["id"].startswith("bank"))
        if len(te)!=card["partition"]["test"]["rows"]:
            raise Incompatible("Evaluation cohort size differs")
        raw=row_at(X.iloc[te],index)
        encoder=bundle["transformer"]
        a=encoder.transform(X.iloc[tr]).astype(np.float32)
        b=encoder.transform(raw).astype(np.float32)
        groups=grouped_names(encoder.get_feature_names_out(),features)
        if model=="prevalence":
            probability=float(bundle["prevalence"])
        elif model=="smoothed_rule":
            probability=float(raw[bundle["rule_column"]].map(bundle["rules"]).fillna(bundle["prevalence"]).iloc[0])
        elif model=="pytorch_mlp":
            probability=neural_probability(bundle["mlp"],a.shape[1],[48,16],b)
        else:
            probability=float(bundle[model].predict_proba(b)[0,1])
        threshold=float(bundle["thresholds"][model])
        actual=int(y[te[index]])
    result={"kind":"binary_probability","probability":probability,"observed_label":actual,"threshold":threshold}
    if threshold is not None: result["predicted_label"]=int(probability>=threshold)
    attribution=explain_tabular(model,bundle.get(model),a,b,groups,features)
    if attribution: result["explanation"]=attribution
    return result,"original held-out observation",len(test) if card["id"]=="olist_observed_win" else len(te)


def segment(card,index,bundle):
    source=card["source_id"]
    def read(file,cols):
        with EligibilityGuard(ROOT).open_audited_input(source,file) as stream:
            return pd.read_csv(stream,usecols=cols)
    EligibilityGuard(ROOT).authorize_relationship((source,"items"),(source,"orders"),["order_id"])
    population="seller" if card["id"]=="olist_seller_segments" else "customer"
    key="seller_id" if population=="seller" else "customer_unique_id"
    items=read("items",["order_id","seller_id","price"])
    orders=read("orders",["order_id","customer_id","order_purchase_timestamp","order_delivered_customer_date"])
    cutoff=pd.Timestamp(card["partition"]["cutoff"])
    orders["purchase"]=pd.to_datetime(orders.order_purchase_timestamp)
    orders["delivery"]=pd.to_datetime(orders.order_delivered_customer_date)
    observed=orders[(orders.purchase>="2017-01-01")&(orders.purchase<cutoff)&(orders.delivery<cutoff)&(orders.delivery>=orders.purchase)]
    tx=items.merge(observed,on="order_id",validate="many_to_one")
    if population=="seller":
        EligibilityGuard(ROOT).authorize_relationship((source,"items"),(source,"sellers"),["seller_id"])
        tx=tx.merge(read("sellers",["seller_id"]),on="seller_id",validate="many_to_one")
    else:
        EligibilityGuard(ROOT).authorize_relationship((source,"orders"),(source,"customers"),["customer_id"])
        tx=tx.merge(read("customers",["customer_id","customer_unique_id"]),on="customer_id",validate="many_to_one")
    frame=tx.groupby(key).agg(last=("purchase","max"),frequency_orders=("order_id","nunique"),merchandise_value=("price","sum"))
    frame["recency_days"]=(cutoff-frame["last"]).dt.total_seconds()/86400
    if len(frame)!=card["partition"]["included"]: raise Incompatible("Segment cohort changed")
    data=row_at(frame[card["features"]],index)
    x=bundle["scaler"].transform(np.log1p(data))
    model=bundle["model"]
    cluster=int(model.predict(x)[0])
    distances=model.transform(x)[0]
    return {"kind":"cluster","cluster":cluster,"centroid_distance":float(distances[cluster])},"original descriptive RFM cohort",len(frame)


def text_prediction(card,model,index,bundle):
    parts,_=(prepare_cfpb() if card["id"]=="cfpb" else prepare_sms())
    train,_,test=parts
    row=row_at(test,index)
    v=bundle["vectorizer"]
    x=v.transform(row.text)
    labels=bundle["labels"]
    if model=="majority":
        counts=train.label.value_counts()
        p=np.array([counts.get(label,0) for label in labels],dtype=float)/len(train)
    elif model=="pytorch_mlp":
        z=bundle["svd"].transform(x).astype(np.float32)
        net=torch.nn.Sequential(torch.nn.Linear(z.shape[1],128),torch.nn.ReLU(),torch.nn.Dropout(.2),
                                torch.nn.Linear(128,64),torch.nn.ReLU(),torch.nn.Linear(64,len(labels)))
        net.load_state_dict(bundle["pytorch_state"]); net.eval()
        with torch.no_grad(): p=net(torch.tensor(z)).softmax(dim=1).numpy()[0]
    else:
        estimator=bundle["logistic" if model=="tfidf_logistic" else "nb"]
        p=estimator.predict_proba(x)[0]
    order=np.argsort(p)[::-1]
    result={"kind":"text_classification","predicted_label":labels[order[0]],"probability":float(p[order[0]]),
            "observed_label":str(row.label.iloc[0]),"top_labels":[{"label":labels[i],"probability":float(p[i])} for i in order[:3]]}
    # Vocabulary terms and the original message are deliberately excluded from serving.
    return result,"original held-out message (text withheld)",len(test)


def forecast(card,model,index,bundle):
    if index!=0: raise Incompatible("Forecast accepts only the evaluated final-origin configuration")
    EligibilityGuard(ROOT).inspect_file(card["source_id"],"items"); EligibilityGuard(ROOT).inspect_file(card["source_id"],"orders")
    state=bundle["holt_winters"]
    dates=pd.date_range(pd.Timestamp(bundle["as_of"])+pd.Timedelta(days=1),periods=7)
    values=bundle["last_28_days"].tolist()
    if model=="seasonal_naive":
        predictions=values[-7:]
    elif model=="holt_winters":
        predictions=[max(0,state["level"]+state["trend"]*sum(state["damping"]**j for j in range(1,h+1))+
                    state["seasonal"][(state["training_days"]+h-1)%7]) for h in range(1,8)]
    else:
        predictions=[]
        if model=="pytorch_mlp":
            net=torch.nn.Sequential(torch.nn.Linear(len(bundle["features"]),32),torch.nn.ReLU(),torch.nn.Linear(32,16),
                                    torch.nn.ReLU(),torch.nn.Linear(16,1))
            net.load_state_dict(bundle["pytorch_state"]); net.eval()
        for date in dates:
            row=lag_features(values,date)
            row[-1]=state["training_days"]+len(predictions)
            if model=="xgboost": val=float(bundle["xgboost"].predict(row[None,:])[0])
            else:
                with torch.no_grad():
                    normalized=net(torch.tensor(bundle["xscale"].transform(row[None,:]),dtype=torch.float32)).numpy()
                val=float(bundle["yscale"].inverse_transform(normalized)[0,0])
            predictions.append(max(0,val)); values.append(predictions[-1])
    radius=bundle["interval_radius"][model]
    total=float(sum(predictions))
    return ({"kind":"forecast","as_of":bundle["as_of"],"weekly_total":total,
            "lower_80":max(0,total-radius),"upper_80":total+radius,
            "daily":[{"date":str(date.date()),"value":float(v)} for date,v in zip(dates,predictions)]},
           "unscored historical final-origin forecast",1)


def predict(card,model,index):
    if model not in candidates(card): raise Incompatible("Model is not evaluated for this experiment")
    bundle=artifact(card)
    if card["id"].endswith("_segments"): return segment(card,index,bundle)
    if card["id"] in ("cfpb","sms"): return text_prediction(card,model,index,bundle)
    if card["id"]=="olist_forecast": return forecast(card,model,index,bundle)
    return tabular(card,model,index,bundle)


def local_explanation(card,key):
    validate_card(card)
    item=next((x for x in card["explanations"] if x["id"]==key),None)
    if not item: raise Incompatible("Explanation is not registered")
    content,_=catalog()
    entry=content["local_explanations"]
    with verified({"path":entry["file"],"sha256":entry["sha256"]},("data","processed","model-lab")) as stream:
        cases=json.load(stream).get(key)
    if not cases: raise Incompatible("Private examples unavailable")
    if card["id"] in ("cfpb","sms"):
        # Keep vocabulary terms private even when accessing the web application.
        for case in cases["examples"]:
            for index,contribution in enumerate(case["contributions"]):
                contribution["feature"]=f"Token contribution {index+1}"
    return cases
