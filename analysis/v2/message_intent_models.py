"""Research-only NLP on verified CFPB consumer issues and UCI SMS labels."""
import os
os.environ.setdefault("OMP_NUM_THREADS","2")
from pathlib import Path
import sys
import re
import json
import hashlib
import gzip
import zipfile
import unicodedata

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/".deps"),str(ROOT)]
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import joblib
import torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.decomposition import TruncatedSVD
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import ComplementNB
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.metrics import (accuracy_score, f1_score, classification_report, confusion_matrix, log_loss)
from analysis.v2.eligibility import EligibilityGuard

GUARD=EligibilityGuard(ROOT)
OUT=ROOT/"analysis/results/v2/message-intent"
LOCAL=ROOT/"data/processed/message-intent"
SEED=42
plt.rcParams.update({"axes.spines.top":False,"axes.spines.right":False,"font.size":10})


def normalize(text):
    text=unicodedata.normalize("NFKC",str(text)).casefold()
    text=re.sub(r"https?://\S+|www\.\S+"," URL ",text)
    text=re.sub(r"\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b"," EMAIL ",text)
    text=re.sub(r"\b(?:\d[\s().+-]*){7,}\d\b"," NUMBER ",text)
    text=re.sub(r"\d+"," NUMBER ",text)
    text=re.sub(r"\bx{2,}\b"," REDACTED ",text)
    text=re.sub(r"[^a-z\s']"," ",text.casefold())
    return " ".join(text.split())


def prepare_cfpb():
    source,contract="cfpb_complaint_text","credit_card_issue_text"
    GUARD.authorize_derived_research(source,contract)
    cols=["product","issue","date_received","consumer_consent_provided","complaint_id","consumer_complaint_narrative"]
    with GUARD.open_audited_input(source,"complaints") as stream:
        with gzip.GzipFile(fileobj=stream) as compressed:
            data=pd.read_csv(compressed,usecols=cols)
    assert len(data)==117214
    d=data[data["product"]=="Credit card or prepaid card"].copy()
    assert len(d)==11571 and d.complaint_id.is_unique and not d[cols].isna().any().any()
    assert d.consumer_consent_provided.eq("Consent provided").all()
    d["text"]=d.consumer_complaint_narrative.map(normalize)
    d["label"]=d.issue
    d["date"]=pd.to_datetime(d.date_received)
    raw_count=len(d)
    d=d[d.text.str.len()>0].copy()
    duplicate=int(d.text.duplicated().sum())
    conflict=int((d.groupby("text").label.nunique()>1).sum())
    parts=[d[d.date<"2019-07-01"].copy(),
           d[d.date.between("2019-07-01","2019-08-31")].copy(),
           d[d.date>="2019-09-01"].copy()]
    prior=set()
    purged=[]
    for i, part in enumerate(parts):
        keep=~part.text.isin(prior)
        purged.append(int((~keep).sum()))
        parts[i]=part[keep].copy()
        prior.update(parts[i].text)
    counts=parts[0].label.value_counts()
    supported=sorted(counts[counts>=50].index)
    excluded=[]
    for i,part in enumerate(parts):
        keep=part.label.isin(supported)
        excluded.append(int((~keep).sum()))
        parts[i]=part[keep].copy()
    audit={"source_rows":len(data),"scoped_rows":raw_count,"empty_after_normalization":raw_count-len(d),
           "normalized_duplicate_rows":duplicate,"conflicting_signature_groups":conflict,
           "cross_partition_purged":purged,"unsupported_label_rows":excluded,
           "original_labels":int(d.label.nunique()),"supported_labels":supported,
           "partition_dates":[[str(p.date.min().date()),str(p.date.max().date())] for p in parts],
           "source_sha256":GUARD.file_record(source,"complaints")["sha256"]}
    return parts,audit


def prepare_sms():
    source,contract="uci_sms_spam","sms_spam_text"
    GUARD.authorize_derived_research(source,contract)
    with GUARD.open_audited_input(source,"archive") as stream:
        with zipfile.ZipFile(stream) as archive:
            assert archive.testzip() is None
            raw=archive.read("SMSSpamCollection").decode("utf-8").splitlines()
    d=pd.DataFrame([line.split("\t",1) for line in raw],columns=["label","raw"])
    assert len(d)==5574 and set(d.label)=={"ham","spam"} and d.raw.notna().all()
    d["text"]=d.raw.map(normalize)
    count=len(d)
    d=d[d.text.str.len()>0].reset_index(drop=True)
    groups=d.text.to_numpy()
    trainval,test=next(StratifiedGroupKFold(5,shuffle=True,random_state=SEED).split(d,d.label,groups))
    train_local,val_local=next(StratifiedGroupKFold(4,shuffle=True,random_state=SEED).split(
        d.iloc[trainval],d.label.iloc[trainval],groups[trainval]))
    parts=[d.iloc[trainval[train_local]],d.iloc[trainval[val_local]],d.iloc[test]]
    audit={"source_rows":count,"empty_after_normalization":count-len(d),
           "normalized_duplicate_rows":int(d.text.duplicated().sum()),
           "conflicting_signature_groups":int((d.groupby("text").label.nunique()>1).sum()),
           "original_label_counts":d.label.value_counts().to_dict(),
           "source_sha256":GUARD.file_record(source,"archive")["sha256"]}
    return parts,audit


def fit_predict(train,evaluation,labels):
    vectorizer=TfidfVectorizer(ngram_range=(1,2),min_df=2,max_features=24000,sublinear_tf=True,
                                token_pattern=r"(?u)\b\w+\b",dtype=np.float32)
    a=vectorizer.fit_transform(train.text)
    b=vectorizer.transform(evaluation.text)
    y=pd.Categorical(train.label,categories=labels).codes
    prevalence=np.bincount(y,minlength=len(labels))/len(y)
    nb=ComplementNB(alpha=.5).fit(a,y)
    lr=LogisticRegression(max_iter=400,C=4,class_weight="balanced",random_state=SEED).fit(a,y)
    # Dense latent TF-IDF coordinates provide a compact train-only deep-learning input.
    svd=TruncatedSVD(n_components=96,random_state=SEED)
    aa=svd.fit_transform(a).astype(np.float32)
    bb=svd.transform(b).astype(np.float32)
    torch.manual_seed(SEED)
    torch.set_num_threads(2)
    net=torch.nn.Sequential(torch.nn.Linear(aa.shape[1],128),torch.nn.ReLU(),torch.nn.Dropout(.2),
                            torch.nn.Linear(128,64),torch.nn.ReLU(),torch.nn.Linear(64,len(labels)))
    opt=torch.optim.Adam(net.parameters(),lr=.002,weight_decay=.0001)
    xx=torch.tensor(aa); yy=torch.tensor(y.astype(np.int64))
    weights=torch.tensor(1/np.maximum(prevalence,1e-8),dtype=torch.float32)
    weights=weights/weights.mean()
    for _ in range(25):
        net.train()
        for batch in torch.randperm(len(xx)).split(128):
            opt.zero_grad()
            loss=torch.nn.functional.cross_entropy(net(xx[batch]),yy[batch],weight=weights)
            loss.backward()
            opt.step()
    net.eval()
    with torch.no_grad():
        neural=net(torch.tensor(bb)).softmax(dim=1).numpy()
    probabilities={"majority":np.tile(prevalence,(b.shape[0],1)),
                   "complement_nb":nb.predict_proba(b),"tfidf_logistic":lr.predict_proba(b),"pytorch_mlp":neural}
    return probabilities,{"vectorizer":vectorizer,"nb":nb,"logistic":lr,"svd":svd,
                          "pytorch_state":net.state_dict(),"labels":labels,"input_dim":aa.shape[1]}


def score(y,p):
    pred=p.argmax(axis=1)
    k=min(3,p.shape[1])
    top=np.argpartition(p,-k,axis=1)[:,-k:]
    return {"accuracy":accuracy_score(y,pred),"macro_f1":f1_score(y,pred,average="macro",zero_division=0),
            "weighted_f1":f1_score(y,pred,average="weighted",zero_division=0),
            "top3_accuracy":float(np.any(top==y[:,None],axis=1).mean()),
            "log_loss":log_loss(y,p,labels=np.arange(p.shape[1]))}


def selective_threshold(y,p):
    conf=p.max(axis=1)
    correct=p.argmax(axis=1)==y
    eligible=[]
    for threshold in np.linspace(0,1,101):
        accepted=conf>=threshold
        if accepted.sum()>=30 and correct[accepted].mean()>=.8:
            eligible.append((int(accepted.sum()),float(threshold)))
    return max(eligible,key=lambda v:(v[0],-v[1]))[1] if eligible else 1.01


def selection_metrics(y,p,threshold):
    accepted=p.max(axis=1)>=threshold
    return {"threshold":threshold,"accepted":int(accepted.sum()),"coverage":float(accepted.mean()),
            "accepted_accuracy":float((p.argmax(axis=1)[accepted]==y[accepted]).mean()) if accepted.any() else None}


def evaluate(name,parts,audit):
    train,val,test=parts
    labels=sorted(train.label.unique())
    for i in range(len(parts)):
        for j in range(i+1,len(parts)):
            assert not set(parts[i].text).intersection(parts[j].text)
    assert all(set(part.label)==set(labels) for part in parts)
    results,artifacts=fit_predict(train,pd.concat([val,test],ignore_index=True),labels)
    yv=pd.Categorical(val.label,categories=labels).codes
    yt=pd.Categorical(test.label,categories=labels).codes
    validation=[]; testing=[]
    for model,p in results.items():
        validation.append({"model":model,**score(yv,p[:len(val)])})
        testing.append({"model":model,**score(yt,p[len(val):])})
    validation=pd.DataFrame(validation); testing=pd.DataFrame(testing)
    winner=validation.loc[validation.macro_f1.idxmax(),"model"]
    chosen=results[winner]; vp,tp=chosen[:len(val)],chosen[len(val):]
    threshold=selective_threshold(yv,vp)
    validation.to_csv(OUT/f"{name}_validation.csv",index=False)
    testing.to_csv(OUT/f"{name}_test.csv",index=False)
    classification=pd.DataFrame(classification_report(yt,tp.argmax(axis=1),labels=np.arange(len(labels)),
                                 target_names=labels,zero_division=0,output_dict=True)).T
    classification.to_csv(OUT/f"{name}_per_class.csv")
    matrix=confusion_matrix(yt,tp.argmax(axis=1),labels=np.arange(len(labels)))
    pd.DataFrame(matrix,index=labels,columns=labels).to_csv(OUT/f"{name}_confusion.csv")
    distribution=pd.DataFrame({p:frame.label.value_counts() for p,frame in zip(["train","validation","test"],parts)})
    distribution=distribution.reindex(labels).fillna(0).astype(int)
    distribution.to_csv(OUT/f"{name}_class_counts.csv")
    fig,ax=plt.subplots(figsize=(7,4))
    ax.bar(testing.model,testing.macro_f1,color="#6941C6")
    ax.set(title=f"{name.upper()} held-out macro F1",ylabel="Macro F1",ylim=(0,1))
    ax.tick_params(axis="x",rotation=25)
    fig.tight_layout(); fig.savefig(OUT/f"{name}_model_comparison.png",dpi=150); plt.close(fig)
    fig,ax=plt.subplots(figsize=(8,7))
    image=ax.imshow(matrix/np.maximum(matrix.sum(axis=1,keepdims=True),1),cmap="Purples",vmin=0,vmax=1)
    short=[str(i+1) for i in range(len(labels))]
    ax.set(xticks=range(len(labels)),xticklabels=short,yticks=range(len(labels)),yticklabels=short,
           xlabel="Predicted label index",ylabel="Actual label index",title=f"{name.upper()} row-normalized confusion")
    fig.colorbar(image,ax=ax); fig.tight_layout(); fig.savefig(OUT/f"{name}_confusion.png",dpi=150); plt.close(fig)
    pd.DataFrame({"index":range(1,len(labels)+1),"label":labels}).to_csv(OUT/f"{name}_label_key.csv",index=False)
    curves=[]
    for t in np.linspace(0,1,21):
        curves.append({"partition":"validation",**selection_metrics(yv,vp,float(t))})
        curves.append({"partition":"test",**selection_metrics(yt,tp,float(t))})
    curves=pd.DataFrame(curves)
    curves.to_csv(OUT/f"{name}_selective_coverage.csv",index=False)
    fig,ax=plt.subplots(figsize=(7,4))
    for partition,frame in curves.groupby("partition"):
        ax.plot(frame.coverage,frame.accepted_accuracy,"o-",label=partition)
    ax.set(title=f"{name.upper()} confidence-based routing",xlabel="Fraction accepted",ylabel="Accuracy among accepted",ylim=(0,1.05))
    ax.legend(); fig.tight_layout(); fig.savefig(OUT/f"{name}_selective_coverage.png",dpi=150); plt.close(fig)
    artifacts.update(selected_model=winner,threshold=threshold,source_sha256=audit["source_sha256"])
    path=LOCAL/f"{name}_models.joblib"
    joblib.dump(artifacts,path)
    return {**audit,"partitions":{n:len(p) for n,p in zip(["train","validation","test"],parts)},
            "classes":len(labels),"cross_partition_normalized_signature_overlap":0,
            "selected_model":winner,"selected_test":testing.loc[testing.model==winner].iloc[0].to_dict(),
            "validation_selective":selection_metrics(yv,vp,threshold),"test_selective":selection_metrics(yt,tp,threshold),
            "label_index":labels,"artifact_sha256":hashlib.sha256(path.read_bytes()).hexdigest()}


def main():
    OUT.mkdir(parents=True,exist_ok=True)
    LOCAL.mkdir(parents=True,exist_ok=True)
    summary={}
    for name,prepare in [("cfpb",prepare_cfpb),("sms",prepare_sms)]:
        parts,audit=prepare()
        summary[name]=evaluate(name,parts,audit)
        print(name,summary[name]["selected_model"],summary[name]["selected_test"],flush=True)
    (OUT/"summary.json").write_text(json.dumps(summary,indent=2,allow_nan=False)+"\n",encoding="utf-8")


if __name__=="__main__":
    main()

