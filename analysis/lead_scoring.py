"""Compare a rule baseline, logistic regression and CPU PyTorch MLP.

Run after prepare_and_explore.py: python analysis/lead_scoring.py
The education enrollment label is a proxy, not a SaaS-qualified lead outcome.
"""

# Archived 1.x code. Block execution before imports, reads or artifact loading.
if __package__:
    from .v2.eligibility import reject_legacy_pipeline
else:
    from v2.eligibility import reject_legacy_pipeline
reject_legacy_pipeline("lead_scoring")

from pathlib import Path
import copy
import hashlib
import json
import random

import joblib
import numpy as np
import pandas as pd
import sklearn
import torch
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, average_precision_score, brier_score_loss,
    confusion_matrix, f1_score, precision_recall_curve, precision_score, recall_score,
    roc_auc_score, roc_curve)
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler
from threadpoolctl import threadpool_limits
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "processed"
RESULTS = ROOT / "analysis" / "results" / "lead_scoring"
MODELS = ROOT / "models" / "lead_scoring"
SEED = 42
CATEGORICAL = ["lead_origin", "lead_source"]
NUMERIC = ["total_visits", "total_time_spent_on_website", "page_views_per_visit"]
FEATURES = CATEGORICAL + NUMERIC
TARGET = "converted"
NAMES = ["Rule-based", "Logistic regression", "PyTorch MLP"]
RULES = {
    "total_visits": {"threshold":3, "points":20},
    "total_time_spent_on_website": {"threshold":300, "points":35},
    "page_views_per_visit": {"threshold":2, "points":15},
    "lead_origin": {"allowed":["Landing Page Submission","Lead Add Form"], "points":15},
    "lead_source": {"allowed":["Google","Organic Search","Reference","Referral Sites"], "points":15},
}
MODEL_VERSION = "1.0"


def split_dataset(frame):
    # Raw candidate features are the grouping key. IDs and outcome never create groups.
    # Equal snapshots, including missingness, stay in the same partition.
    groups = pd.util.hash_pandas_object(frame[FEATURES], index=False).to_numpy()
    y = frame[TARGET].to_numpy()
    folds = list(StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=SEED)
                 .split(frame[FEATURES], y, groups))
    partition = {"test": folds[0][1], "validation": folds[1][1]}
    partition["train"] = np.concatenate([folds[i][1] for i in [2,3,4]])
    for first, second in [("train","validation"),("train","test"),("validation","test")]:
        assert not set(groups[partition[first]]) & set(groups[partition[second]])
        assert not set(partition[first]) & set(partition[second])
    assert len(set(np.concatenate(list(partition.values())))) == len(frame)
    details = []
    for name in ["train","validation","test"]:
        idx = partition[name]
        details.append({"partition":name,"records":len(idx),"groups":len(np.unique(groups[idx])),
                        "converted":int(y[idx].sum()),"conversion_rate_pct":round(y[idx].mean()*100,4)})
        assert len(np.unique(y[idx]))==2
    pd.DataFrame(details).to_csv(RESULTS/"split_summary.csv",index=False)
    assignment = pd.DataFrame({"prospect_id":frame.prospect_id, "partition":""})
    for name,idx in partition.items():
        assignment.loc[idx,"partition"]=name
    assignment.to_csv(DATA/"lead_scoring_split.csv",index=False)
    return partition


def build_preprocessing():
    numerical = Pipeline([
        ("impute",SimpleImputer(strategy="median",add_indicator=False)),
        ("log",FunctionTransformer(np.log1p,validate=True,feature_names_out="one-to-one")),
        ("standardize",StandardScaler()),
    ])
    categories = Pipeline([
        ("impute",SimpleImputer(strategy="constant",fill_value="Unknown")),
        ("encode",OneHotEncoder(handle_unknown="ignore",sparse_output=False)),
    ])
    return ColumnTransformer([("numeric",numerical,NUMERIC),("categorical",categories,CATEGORICAL)],
                             remainder="drop")


def score_rules(frame):
    points=np.zeros(len(frame))
    for field, definition in RULES.items():
        if "threshold" in definition:
            match=frame[field].ge(definition["threshold"]).fillna(False)
        else:
            match=frame[field].isin(definition["allowed"])
        points += definition["points"] * match.to_numpy(dtype=bool)
    return points/100.0


def make_mlp(width):
    return nn.Sequential(nn.Linear(width,64),nn.ReLU(),nn.Dropout(0.15),
                         nn.Linear(64,32),nn.ReLU(),nn.Dropout(0.10),nn.Linear(32,1))


def predict_mlp(model,x):
    model.eval()
    with torch.no_grad():
        return torch.sigmoid(model(torch.as_tensor(x,dtype=torch.float32))).flatten().numpy()


def train_mlp(x_train,y_train,x_val,y_val):
    random.seed(SEED)
    np.random.seed(SEED)
    torch.manual_seed(SEED)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    model=make_mlp(x_train.shape[1])
    optimizer=torch.optim.AdamW(model.parameters(),lr=0.001,weight_decay=0.0001)
    criterion=nn.BCEWithLogitsLoss()
    train=TensorDataset(torch.as_tensor(x_train,dtype=torch.float32),torch.as_tensor(y_train,dtype=torch.float32))
    loader=DataLoader(train,batch_size=128,shuffle=True,generator=torch.Generator().manual_seed(SEED))
    x_validation=torch.as_tensor(x_val,dtype=torch.float32)
    y_validation=torch.as_tensor(y_val,dtype=torch.float32)
    best_ap=-1.0
    best_state=None
    best_epoch=0
    log=[]
    for epoch in range(1,61):
        model.train()
        train_loss=0.0
        for xb,yb in loader:
            optimizer.zero_grad()
            loss=criterion(model(xb).flatten(),yb)
            loss.backward()
            optimizer.step()
            train_loss+=loss.item()*len(yb)
        model.eval()
        with torch.no_grad():
            validation_logits=model(x_validation).flatten()
            validation_loss=criterion(validation_logits,y_validation).item()
            validation_score=torch.sigmoid(validation_logits).numpy()
        ap=average_precision_score(y_val,validation_score)
        log.append({"epoch":epoch,"train_loss":train_loss/len(train),"validation_loss":validation_loss,
                    "validation_average_precision":ap})
        if ap>best_ap+1e-6:
            best_ap=ap
            best_epoch=epoch
            best_state=copy.deepcopy(model.state_dict())
        elif epoch-best_epoch>=10:
            break
    assert best_state is not None
    model.load_state_dict(best_state)
    pd.DataFrame(log).to_csv(RESULTS/"mlp_training_history.csv",index=False)
    return model,best_epoch


def select_threshold(y,score):
    precision,recall,threshold=precision_recall_curve(y,score)
    f=np.divide(2*precision[:-1]*recall[:-1],precision[:-1]+recall[:-1],
                out=np.zeros_like(threshold),where=(precision[:-1]+recall[:-1])>0)
    return float(threshold[np.argmax(f)])


def metrics(y,score,threshold,ids,probability):
    prediction=score>=threshold
    tn,fp,fn,tp=confusion_matrix(y,prediction,labels=[0,1]).ravel()
    # Deterministic target-independent tie break using hashed identifiers only.
    secondary=np.array([hashlib.sha256(str(i).encode()).hexdigest() for i in ids])
    order=np.lexsort((secondary,-score))
    top=order[:20]
    assert len(top)==20
    top_cutoff=score[top[-1]]
    return {"threshold_from_validation":threshold,"accuracy":accuracy_score(y,prediction),
            "precision":precision_score(y,prediction,zero_division=0),"recall":recall_score(y,prediction,zero_division=0),
            "f1":f1_score(y,prediction,zero_division=0),"roc_auc":roc_auc_score(y,score),
            "average_precision":average_precision_score(y,score),
            "precision_at_20":float(y[top].mean()),"converted_at_20":int(y[top].sum()),
            "lift_at_20":float(y[top].mean()/y.mean()),"ties_at_top20_cutoff":int(np.sum(score==top_cutoff)),
            "brier":brier_score_loss(y,score) if probability else None,
            "tn":int(tn),"fp":int(fp),"fn":int(fn),"tp":int(tp)}


def main():
    RESULTS.mkdir(parents=True,exist_ok=True)
    MODELS.mkdir(parents=True,exist_ok=True)
    frame=pd.read_csv(DATA/"lead_model_candidates.csv")
    assert frame.prospect_id.is_unique and set(frame[TARGET])=={0,1}
    assert not frame[NUMERIC].lt(0).any().any()
    partitions=split_dataset(frame)
    train,val,test=(frame.iloc[partitions[p]].copy() for p in ["train","validation","test"])
    x_train,x_val,x_test=(d[FEATURES] for d in [train,val,test])
    y_train,y_val,y_test=(d[TARGET].to_numpy(dtype=int,copy=True) for d in [train,val,test])
    processor=build_preprocessing()
    with threadpool_limits(limits=1):
        xt=processor.fit_transform(x_train).astype(np.float32)
        xv=processor.transform(x_val).astype(np.float32)
        xs=processor.transform(x_test).astype(np.float32)
        logistic=LogisticRegression(max_iter=1000,random_state=SEED)
        logistic.fit(xt,y_train)
        mlp,best_epoch=train_mlp(xt,y_train,xv,y_val)
        val_scores=[score_rules(x_val),logistic.predict_proba(xv)[:,1],predict_mlp(mlp,xv)]
        test_scores=[score_rules(x_test),logistic.predict_proba(xs)[:,1],predict_mlp(mlp,xs)]
    # Select model on validation AP and thresholds on validation F1 before using test outcomes.
    thresholds=[select_threshold(y_val,s) for s in val_scores]
    validation_ap=[average_precision_score(y_val,s) for s in val_scores]
    winner=int(np.argmax(validation_ap))
    val_metrics=pd.DataFrame([{"model":n,**metrics(y_val,s,t,val.prospect_id,i>0)}
        for i,(n,s,t) in enumerate(zip(NAMES,val_scores,thresholds))])
    test_metrics=pd.DataFrame([{"model":n,**metrics(y_test,s,t,test.prospect_id,i>0)}
        for i,(n,s,t) in enumerate(zip(NAMES,test_scores,thresholds))])
    val_metrics.to_csv(RESULTS/"validation_metrics.csv",index=False,float_format="%.6f")
    test_metrics.to_csv(RESULTS/"test_metrics.csv",index=False,float_format="%.6f")
    predictions=pd.DataFrame({"prospect_id":test.prospect_id.to_numpy(),"actual":y_test})
    for name,scores in zip(["rule","logistic","mlp"],test_scores):
        predictions[name+"_score"]=scores
    predictions.to_csv(DATA/"lead_scoring_test_predictions.csv",index=False)
    # Post-hoc diagnostic only: quantify unusual held-out profile concentration.
    group_diagnostics=[]
    for name,part in [("train",train),("validation",val),("test",test)]:
        keys=pd.util.hash_pandas_object(part[FEATURES],index=False)
        largest=keys.value_counts().index[0]
        mask=keys.eq(largest).to_numpy()
        group=part.loc[mask]
        group_diagnostics.append({"partition":name,"largest_profile_records":len(group),
            "partition_share":len(group)/len(part),"largest_profile_conversion_rate":group[TARGET].mean(),
            "lead_origin":group.lead_origin.iloc[0],"lead_source":group.lead_source.iloc[0]})
    pd.DataFrame(group_diagnostics).to_csv(RESULTS/"group_concentration.csv",index=False)
    test_keys=pd.util.hash_pandas_object(test[FEATURES],index=False)
    remaining=test_keys.ne(test_keys.value_counts().index[0]).to_numpy()
    sensitivity=pd.DataFrame([{"model":name,"records":int(remaining.sum()),
        "prevalence":float(y_test[remaining].mean()),
        "average_precision":average_precision_score(y_test[remaining],scores[remaining]),
        "roc_auc":roc_auc_score(y_test[remaining],scores[remaining])}
        for name,scores in zip(NAMES,test_scores)])
    sensitivity.to_csv(RESULTS/"test_sensitivity_without_largest_group.csv",index=False,float_format="%.6f")
    joblib.dump(processor,MODELS/"preprocessor.joblib")
    joblib.dump(logistic,MODELS/"logistic_regression.joblib")
    torch.save(mlp.state_dict(),MODELS/"pytorch_mlp_state.pt")
    metadata={"model_version":MODEL_VERSION,"dataset":"X Education lead conversion (enrollment proxy)",
              "features":FEATURES,"target":TARGET,"seed":SEED,"input_width":int(xt.shape[1]),
              "hidden_widths":[64,32],"dropout":[0.15,0.10],"best_epoch":best_epoch,
              "thresholds":dict(zip(NAMES,thresholds)),"validation_selected_model":NAMES[winner],
              "rule_definitions":RULES,"sklearn_version":sklearn.__version__,
              "torch_version":str(torch.__version__),"test_records":len(test),
              "test_prevalence":float(y_test.mean())}
    (MODELS/"metadata.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
    print(pd.read_csv(RESULTS/"split_summary.csv").to_string(index=False))
    print("Selected on validation average precision:",NAMES[winner],"MLP best epoch",best_epoch)
    print("VALIDATION\n",val_metrics.to_string(index=False))
    print("TEST\n",test_metrics.to_string(index=False))
    plot_results(test_metrics, y_test,test_scores,best_epoch)


def plot_results(table,y,scores,best_epoch):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors=["#9b8cb5","#7952ca","#dca84b"]
    fig,axes=plt.subplots(1,2,figsize=(11,4.7),layout="constrained")
    for color,name,score in zip(colors,NAMES,scores):
        p,r,_=precision_recall_curve(y,score)
        fpr,tpr,_=roc_curve(y,score)
        row=table.loc[table.model.eq(name)].iloc[0]
        axes[0].plot(r,p,color=color,label=f"{name} (AP {row.average_precision:.3f})")
        axes[1].plot(fpr,tpr,color=color,label=f"{name} (AUC {row.roc_auc:.3f})")
    axes[0].axhline(y.mean(),color="#777",linestyle="--",label="Test prevalence")
    axes[0].set(title="Precision–recall",xlabel="Recall",ylabel="Precision",xlim=(0,1),ylim=(0,1.02))
    axes[1].plot([0,1],[0,1],linestyle="--",color="#777",label="Random ranking")
    axes[1].set(title="ROC",xlabel="False positive rate",ylabel="True positive rate",xlim=(0,1),ylim=(0,1.02))
    for axis in axes:
        axis.legend(frameon=False,fontsize=8);axis.grid(alpha=.2)
    fig.suptitle("Held-out lead conversion ranking",fontweight="bold")
    fig.savefig(RESULTS/"ranking_curves.png",dpi=150,bbox_inches="tight")
    plt.close(fig)

    fig,axis=plt.subplots(figsize=(9,4.7),layout="constrained")
    x=np.arange(len(NAMES));width=.24
    for i,(field,label,color) in enumerate([("average_precision","Average precision","#7952ca"),
        ("f1","F1 (validation threshold)","#9b8cb5"),("precision_at_20","Precision@20","#dca84b")]):
        values=table[field]
        bars=axis.bar(x+(i-1)*width,values,width,label=label,color=color)
        axis.bar_label(bars,labels=[f"{v:.2f}" for v in values],padding=3,fontsize=9)
    axis.set(title="Held-out model comparison",xticks=x,xticklabels=NAMES,ylim=(0,1.12),ylabel="Metric (0–1)")
    axis.legend(frameon=False,loc="upper center",ncol=3,fontsize=9)
    axis.grid(axis="y",alpha=.2);axis.set_axisbelow(True)
    fig.savefig(RESULTS/"model_comparison.png",dpi=150,bbox_inches="tight")
    plt.close(fig)

    fig,axes=plt.subplots(1,3,figsize=(10,3.8),layout="constrained")
    max_count=int(table[["tn","fp","fn","tp"]].max().max())
    for axis,row in zip(axes,table.itertuples()):
        matrix=np.array([[row.tn,row.fp],[row.fn,row.tp]])
        axis.imshow(matrix,cmap="Purples",vmin=0,vmax=max_count)
        for i in range(2):
            for j in range(2):
                count=matrix[i,j]
                axis.text(j,i,f"{count:,}",ha="center",va="center",color="white" if count>max_count*.6 else "#222")
        axis.set(title=row.model,xticks=[0,1],xticklabels=["No","Yes"],yticks=[0,1],yticklabels=["No","Yes"],xlabel="Predicted")
    axes[0].set_ylabel("Actual")
    fig.suptitle("Held-out confusion matrices · thresholds selected on validation",fontweight="bold")
    fig.savefig(RESULTS/"confusion_matrices.png",dpi=150,bbox_inches="tight")
    plt.close(fig)

    history=pd.read_csv(RESULTS/"mlp_training_history.csv")
    fig,axes=plt.subplots(1,2,figsize=(10,4),layout="constrained")
    axes[0].plot(history.epoch,history.train_loss,label="Train loss",color="#7952ca")
    axes[0].plot(history.epoch,history.validation_loss,label="Validation loss",color="#dca84b")
    axes[0].set(xlabel="Epoch",ylabel="Binary cross-entropy",title="Training / validation loss")
    axes[1].plot(history.epoch,history.validation_average_precision,color="#7952ca",label="Validation AP")
    axes[1].set(xlabel="Epoch",ylabel="Average precision",title="Validation ranking performance")
    for axis in axes:
        axis.axvline(best_epoch,color="#777",linestyle="--",label=f"Best epoch {best_epoch}")
        axis.grid(alpha=.2);axis.legend(frameon=False,fontsize=9)
    fig.suptitle("PyTorch MLP learning history",fontweight="bold")
    fig.savefig(RESULTS/"mlp_learning_curves.png",dpi=150,bbox_inches="tight")
    plt.close(fig)


if __name__=="__main__":
    main()
