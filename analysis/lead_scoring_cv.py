"""Nested group-disjoint cross-validation for four lead ranking approaches.

Run after prepare_and_explore.py: python analysis/lead_scoring_cv.py
This is a new cross-validation experiment on the existing education proxy.
"""

# Archived 1.x code. Block execution before imports, reads or artifact loading.
if __package__:
    from .v2.eligibility import reject_legacy_pipeline
else:
    from v2.eligibility import reject_legacy_pipeline
reject_legacy_pipeline("lead_scoring_cv")

from pathlib import Path
import copy
import json
import random

import joblib
import numpy as np
import pandas as pd
import sklearn
import torch
import xgboost
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.model_selection import StratifiedGroupKFold
from threadpoolctl import threadpool_limits
from torch import nn
from torch.utils.data import DataLoader, TensorDataset
from xgboost import XGBClassifier

from lead_scoring import (DATA, FEATURES, TARGET, SEED, RULES, build_preprocessing,
                          score_rules, make_mlp, predict_mlp, select_threshold, metrics)

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "analysis" / "results" / "lead_scoring_cv"
MODELS = ROOT / "models" / "lead_scoring_cv"
NAMES = ["Rule-based", "Logistic regression", "PyTorch MLP", "XGBoost"]
XGB_OPTIONS = {
    "shallow": {"max_depth":3,"n_estimators":150,"learning_rate":0.05},
    "deeper": {"max_depth":5,"n_estimators":250,"learning_rate":0.05},
}
MODEL_VERSION = "2.0"


def group_keys(frame):
    return pd.util.hash_pandas_object(frame[FEATURES],index=False).to_numpy()


def build_xgb(option, seed):
    return XGBClassifier(**XGB_OPTIONS[option], objective="binary:logistic",
                         eval_metric="logloss", tree_method="hist", subsample=0.9,
                         colsample_bytree=0.9, reg_lambda=1.0, min_child_weight=5,
                         n_jobs=1, random_state=seed)


def train_deep(x,y,seed,epochs=60,validation=None):
    """Use inner validation AP for early stopping; refit fixed epochs on outer train."""
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    network=make_mlp(x.shape[1])
    optimizer=torch.optim.AdamW(network.parameters(),lr=0.001,weight_decay=0.0001)
    loss_fn=nn.BCEWithLogitsLoss()
    dataset=TensorDataset(torch.tensor(x,dtype=torch.float32),torch.tensor(y,dtype=torch.float32))
    loader=DataLoader(dataset,batch_size=128,shuffle=True,generator=torch.Generator().manual_seed(seed))
    best_ap=-1.0
    best_epoch=0
    best_state=None
    for epoch in range(1,epochs+1):
        network.train()
        for xb,yb in loader:
            optimizer.zero_grad()
            loss=loss_fn(network(xb).flatten(),yb)
            loss.backward()
            optimizer.step()
        if validation is not None:
            xv,yv=validation
            ap=average_precision_score(yv,predict_mlp(network,xv))
            if ap>best_ap+1e-6:
                best_ap=ap
                best_epoch=epoch
                best_state=copy.deepcopy(network.state_dict())
            elif epoch-best_epoch>=10:
                break
    if validation is not None:
        assert best_state is not None
        network.load_state_dict(best_state)
        return network,best_epoch
    return network,epochs


def inner_tuning(frame, seed):
    """Generate inner OOF predictions and select thresholds without outer test labels."""
    y=frame[TARGET].to_numpy(dtype=int,copy=True)
    groups=group_keys(frame)
    splitter=StratifiedGroupKFold(n_splits=3,shuffle=True,random_state=seed)
    names=NAMES[:3]+list(XGB_OPTIONS)
    scores={name:np.full(len(frame),np.nan) for name in names}
    fold_ap={name:[] for name in names}
    epochs=[]
    for fold,(train_idx,val_idx) in enumerate(splitter.split(frame[FEATURES],y,groups),start=1):
        assert not set(groups[train_idx]) & set(groups[val_idx])
        train=frame.iloc[train_idx][FEATURES]
        val=frame.iloc[val_idx][FEATURES]
        yt=y[train_idx];yv=y[val_idx]
        assert len(np.unique(yt))==2 and len(np.unique(yv))==2
        processor=build_preprocessing()
        tx=processor.fit_transform(train).astype(np.float32)
        vx=processor.transform(val).astype(np.float32)
        logistic=LogisticRegression(max_iter=1000,random_state=seed)
        logistic.fit(tx,yt)
        deep,epoch=train_deep(tx,yt,seed+fold,validation=(vx,yv))
        epochs.append(epoch)
        inner={"Rule-based":score_rules(val),"Logistic regression":logistic.predict_proba(vx)[:,1],
               "PyTorch MLP":predict_mlp(deep,vx)}
        for option in XGB_OPTIONS:
            tree=build_xgb(option,seed+fold)
            tree.fit(tx,yt)
            inner[option]=tree.predict_proba(vx)[:,1]
        for name,value in inner.items():
            assert np.isnan(scores[name][val_idx]).all()
            scores[name][val_idx]=value
            fold_ap[name].append(float(average_precision_score(yv,value)))
    assert all(np.isfinite(v).all() for v in scores.values())
    chosen=max(XGB_OPTIONS,key=lambda name:np.mean(fold_ap[name]))
    scores["XGBoost"]=scores[chosen]
    fold_ap["XGBoost"]=fold_ap[chosen]
    thresholds={name:select_threshold(y,scores[name]) for name in NAMES}
    inner_ap={name:float(np.mean(fold_ap[name])) for name in NAMES}
    selected_family=max(NAMES,key=inner_ap.get)
    return chosen,int(np.median(epochs)),thresholds,inner_ap,selected_family,fold_ap,epochs


def fit_outer(train,test,fold,folder):
    y_train=train[TARGET].to_numpy(dtype=int,copy=True)
    y_test=test[TARGET].to_numpy(dtype=int,copy=True)
    chosen,epochs,thresholds,inner_ap,selected_family,inner_details,inner_epochs=inner_tuning(train,SEED+fold)
    processor=build_preprocessing()
    tx=processor.fit_transform(train[FEATURES]).astype(np.float32)
    sx=processor.transform(test[FEATURES]).astype(np.float32)
    logistic=LogisticRegression(max_iter=1000,random_state=SEED+fold)
    logistic.fit(tx,y_train)
    deep,_=train_deep(tx,y_train,SEED+fold,epochs=epochs)
    tree=build_xgb(chosen,SEED+fold)
    tree.fit(tx,y_train)
    scores={"Rule-based":score_rules(test[FEATURES]),"Logistic regression":logistic.predict_proba(sx)[:,1],
            "PyTorch MLP":predict_mlp(deep,sx),"XGBoost":tree.predict_proba(sx)[:,1]}
    rows=[]
    for name in NAMES:
        row=metrics(y_test,scores[name],thresholds[name],test.prospect_id,name!="Rule-based")
        row.update({"fold":fold,"model":name,"test_records":len(test),
            "test_positive":int(y_test.sum()),"test_prevalence":float(y_test.mean()),
            "inner_mean_ap":inner_ap[name],"inner_selected":name==selected_family})
        rows.append(row)
    folder.mkdir(parents=True,exist_ok=True)
    joblib.dump(processor,folder/"preprocessor.joblib")
    joblib.dump(logistic,folder/"logistic_regression.joblib")
    torch.save(deep.state_dict(),folder/"pytorch_mlp_state.pt")
    tree.save_model(folder/"xgboost.json")
    metadata={"model_version":MODEL_VERSION,"outer_fold":fold,"dataset":"X Education enrollment proxy",
              "seed":SEED+fold,"features":FEATURES,"target":TARGET,"input_width":int(tx.shape[1]),
              "hidden_widths":[64,32],"dropout":[0.15,0.10],"mlp_epochs":epochs,
              "inner_mlp_epochs":inner_epochs,"xgb_option":chosen,"xgb_config":XGB_OPTIONS[chosen],
              "inner_mean_ap":inner_ap,"inner_fold_ap":inner_details,"inner_selected_model":selected_family,
              "thresholds":thresholds,"rule_definitions":RULES,"sklearn_version":sklearn.__version__,
              "torch_version":str(torch.__version__),"xgboost_version":xgboost.__version__}
    (folder/"metadata.json").write_text(json.dumps(metadata,indent=2)+"\n",encoding="utf-8")
    predictions=pd.DataFrame({"prospect_id":test.prospect_id.to_numpy(),"actual":y_test,"outer_fold":fold})
    for name,value in scores.items():
        predictions[name]=value
    return rows,predictions,metadata


def summarize(rows):
    measures=["accuracy","precision","recall","f1","roc_auc","average_precision","precision_at_20","lift_at_20"]
    parts=[]
    for name,group in rows.groupby("model",sort=False):
        result={"model":name,"folds":len(group)}
        for measure in measures:
            result[measure+"_mean"]=float(group[measure].mean())
            result[measure+"_std"]=float(group[measure].std(ddof=1))
        result["converted_at_20_total"]=int(group.converted_at_20.sum())
        result["brier_mean"]=float(group.brier.mean()) if group.brier.notna().any() else None
        parts.append(result)
    return pd.DataFrame(parts)


def main():
    RESULTS.mkdir(parents=True,exist_ok=True)
    MODELS.mkdir(parents=True,exist_ok=True)
    frame=pd.read_csv(DATA/"lead_model_candidates.csv")
    assert frame.prospect_id.is_unique and set(frame[TARGET])=={0,1}
    groups=group_keys(frame)
    y=frame[TARGET].to_numpy()
    splitter=StratifiedGroupKFold(n_splits=5,shuffle=True,random_state=SEED)
    fold_rows=[];oof=[];split_rows=[];configs=[]
    with threadpool_limits(limits=1):
        for fold,(train_idx,test_idx) in enumerate(splitter.split(frame[FEATURES],y,groups),start=1):
            assert not set(groups[train_idx]) & set(groups[test_idx])
            train=frame.iloc[train_idx].reset_index(drop=True)
            test=frame.iloc[test_idx].reset_index(drop=True)
            test_groups=group_keys(test)
            group_counts=pd.Series(test_groups).value_counts()
            split_rows.append({"fold":fold,"train_records":len(train),"test_records":len(test),
                "test_positive":int(test[TARGET].sum()),"test_prevalence":float(test[TARGET].mean()),
                "test_groups":int(len(group_counts)),"largest_group_records":int(group_counts.iloc[0]),
                "largest_group_share":float(group_counts.iloc[0]/len(test))})
            print(f"Outer fold {fold}/5: {len(train):,} train, {len(test):,} test",flush=True)
            rows,predictions,configuration=fit_outer(train,test,fold,MODELS/f"fold_{fold}")
            fold_rows.extend(rows);oof.append(predictions)
            configs.append(configuration)
            print("  Inner-selected:",configuration["inner_selected_model"],"XGB:",configuration["xgb_option"],
                  "MLP epochs:",configuration["mlp_epochs"],flush=True)
    all_rows=pd.DataFrame(fold_rows)
    prediction=pd.concat(oof,ignore_index=True)
    assert len(prediction)==len(frame) and prediction.prospect_id.is_unique
    assert prediction.actual.sum()==frame[TARGET].sum()
    assert len(all_rows)==20
    # Fold-wise macro summaries do not weight a fold by its largest group size.
    summary=summarize(all_rows)
    all_rows.to_csv(RESULTS/"outer_fold_metrics.csv",index=False,float_format="%.8f")
    summary.to_csv(RESULTS/"cv_summary.csv",index=False,float_format="%.8f")
    pd.DataFrame(split_rows).to_csv(RESULTS/"outer_fold_distribution.csv",index=False,float_format="%.8f")
    selected=all_rows.loc[all_rows.inner_selected].copy()
    assert len(selected)==5
    selected.to_csv(RESULTS/"nested_selection_metrics.csv",index=False,float_format="%.8f")
    (RESULTS/"nested_selection_summary.json").write_text(json.dumps({
        "selected_family_by_fold":selected.set_index("fold").model.to_dict(),
        "average_precision_mean":float(selected.average_precision.mean()),
        "average_precision_std":float(selected.average_precision.std(ddof=1)),
        "f1_mean":float(selected.f1.mean())},indent=2)+"\n",encoding="utf-8")
    prediction.to_csv(DATA/"lead_scoring_cv_oof_predictions.csv",index=False)
    # Store selection evidence for SHAP on the fold-specific XGBoost model, never a full-data refit.
    (MODELS/"registry.json").write_text(json.dumps({"model_version":MODEL_VERSION,"scope":"experimental education enrollment",
        "outer_folds":5,"inner_folds":3,"seed":SEED,"features":FEATURES,
        "artifacts_by_fold":[f"fold_{i}" for i in range(1,6)],
        "reference_explanation_fold":1,"explanation_model":"XGBoost",
        "xgb_configurations":XGB_OPTIONS},indent=2)+"\n",encoding="utf-8")
    plot_results(all_rows,summary,pd.DataFrame(split_rows))
    print(summary.to_string(index=False),flush=True)


def plot_results(rows,summary,splits):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    colors=["#9b8cb5","#7952ca","#dca84b","#3f8e98"]
    figures=[
        ("average_precision","Average precision","ap"),
        ("roc_auc","ROC-AUC","roc_auc"),
        ("f1","F1 (inner-selected threshold)","f1"),
        ("precision_at_20","Precision@20","precision_at_20")]
    fig,axes=plt.subplots(2,2,figsize=(11,8),layout="constrained")
    for axis,(field,label,_) in zip(axes.flat,figures):
        means=summary[field+"_mean"].to_numpy()
        std=summary[field+"_std"].to_numpy()
        x=np.arange(len(NAMES))
        axis.bar(x,means,yerr=std,capsize=4,color=colors,alpha=.84)
        for i,name in enumerate(NAMES):
            points=rows.loc[rows.model.eq(name),field].to_numpy()
            axis.scatter(np.full(len(points),i),points,marker="o",facecolor="white",edgecolor="#252032",s=26,zorder=3)
        axis.set(title=label,xticks=x,xticklabels=["Rules","Logistic","MLP","XGBoost"],ylim=(0,1.1))
        axis.grid(axis="y",alpha=.22);axis.set_axisbelow(True)
    fig.suptitle("Nested grouped cross-validation · mean ± sample SD; dots are outer folds",fontweight="bold")
    fig.savefig(RESULTS/"cv_model_comparison.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,axis=plt.subplots(figsize=(9,4.7),layout="constrained")
    for name,color in zip(NAMES,colors):
        subset=rows.loc[rows.model.eq(name)].sort_values("fold")
        axis.plot(subset.fold,subset.average_precision,marker="o",label=name,color=color)
    axis.plot(splits.fold,splits.test_prevalence,linestyle="--",color="#666",label="Fold prevalence")
    axis.set(title="Average precision varies across unseen feature groups",xlabel="Outer fold",ylabel="Average precision",xticks=range(1,6),ylim=(0,1.03))
    axis.grid(alpha=.22);axis.legend(frameon=False,ncol=2)
    fig.savefig(RESULTS/"cv_ap_by_fold.png",dpi=150,bbox_inches="tight")
    plt.close(fig)
    fig,axis=plt.subplots(figsize=(8,4.7),layout="constrained")
    axis.bar(splits.fold,splits.largest_group_share*100,color="#7952ca")
    for fold,share,count in zip(splits.fold,splits.largest_group_share,splits.largest_group_records):
        axis.text(fold,share*100+2,f"{count:,}",ha="center",color="#292033")
    axis.set(title="Largest identical feature profile in each test fold",xlabel="Outer fold",ylabel="Share of test fold (%)",xticks=range(1,6),ylim=(0,100))
    axis.grid(axis="y",alpha=.22);axis.set_axisbelow(True)
    fig.savefig(RESULTS/"cv_group_concentration.png",dpi=150,bbox_inches="tight")
    plt.close(fig)

if __name__=="__main__":
    main()
