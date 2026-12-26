"""Evaluate audited independent UCI marketing benchmarks; no operational use."""
import os
os.environ.setdefault("OMP_NUM_THREADS", "2")
from pathlib import Path
import sys
import json
import hashlib

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / ".deps"), str(ROOT)]
import joblib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import torch
from sklearn.calibration import calibration_curve
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (average_precision_score, roc_auc_score, brier_score_loss,
                             precision_recall_curve, precision_score, recall_score, f1_score)
from sklearn.model_selection import StratifiedGroupKFold, TimeSeriesSplit
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier
from analysis.v2.eligibility import EligibilityGuard

OUT = ROOT / "analysis/results/v2/uci-marketing-models"
LOCAL = ROOT / "data/processed/uci-marketing-research"
GUARD = EligibilityGuard(ROOT)
SEED = 42
plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
COLORS = ["#9CA3AF", "#A78BFA", "#6941C6", "#312E81", "#111827"]


def split_data(X, y, chronological):
    index = np.arange(len(y))
    if chronological:
        end = int(.6 * len(y))
        dev_end = int(.8 * len(y))
        train, val, test = index[:end], index[end:dev_end], index[dev_end:]
        folds = [(a, b) for a, b in TimeSeriesSplit(n_splits=3).split(index[:dev_end])]
        return train, val, test, folds, None
    groups = pd.util.hash_pandas_object(X, index=False).to_numpy()
    dev, test = next(StratifiedGroupKFold(5, shuffle=True, random_state=SEED).split(X, y, groups))
    train_local, val_local = next(StratifiedGroupKFold(4, shuffle=True, random_state=SEED).split(
        X.iloc[dev], y[dev], groups[dev]))
    train, val = dev[train_local], dev[val_local]
    folds = [(dev[a], dev[b]) for a, b in StratifiedGroupKFold(3, shuffle=True, random_state=SEED).split(
        X.iloc[dev], y[dev], groups[dev])]
    for a, b in [(train, val), (train, test), (val, test), *folds]:
        assert not set(groups[a]).intersection(groups[b])
    return train, val, test, folds, groups


def fit_predict(X, y, categories, train, prediction_index, rule_column):
    numeric = [col for col in X if col not in categories]
    transformer = ColumnTransformer([
        ("numeric", StandardScaler(), numeric),
        ("categorical", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categories)],
        sparse_threshold=0)
    a = transformer.fit_transform(X.iloc[train]).astype(np.float32)
    b = transformer.transform(X.iloc[prediction_index]).astype(np.float32)
    labels = y[train]
    prevalence = float(labels.mean())
    lookup = X.iloc[train].assign(label=labels).groupby(rule_column).label.agg(["sum", "count"])
    rules = (lookup["sum"] + 20 * prevalence) / (lookup["count"] + 20)
    lr = LogisticRegression(max_iter=600, random_state=SEED).fit(a, labels)
    xgb = XGBClassifier(n_estimators=120, max_depth=3, learning_rate=.05, n_jobs=2,
                        random_state=SEED, eval_metric="logloss").fit(a, labels)
    torch.manual_seed(SEED)
    torch.set_num_threads(2)
    net = torch.nn.Sequential(torch.nn.Linear(a.shape[1], 48), torch.nn.ReLU(),
                              torch.nn.Linear(48, 16), torch.nn.ReLU(), torch.nn.Linear(16, 1))
    optimizer = torch.optim.Adam(net.parameters(), lr=.002, weight_decay=.001)
    xx, yy = torch.tensor(a), torch.tensor(labels, dtype=torch.float32)
    for _ in range(15):
        for batch in torch.randperm(len(a)).split(256):
            optimizer.zero_grad()
            loss = torch.nn.functional.binary_cross_entropy_with_logits(net(xx[batch]).squeeze(1), yy[batch])
            loss.backward()
            optimizer.step()
    net.eval()
    with torch.no_grad():
        neural = net(torch.tensor(b)).sigmoid().numpy().ravel()
    predictions = {
        "prevalence": np.full(len(b), prevalence),
        "smoothed_rule": X.iloc[prediction_index][rule_column].map(rules).fillna(prevalence).to_numpy(),
        "logistic": lr.predict_proba(b)[:, 1], "xgboost": xgb.predict_proba(b)[:, 1],
        "pytorch_mlp": neural}
    artifacts = {"transformer": transformer, "rules": rules, "rule_column": rule_column,
                 "prevalence": prevalence, "logistic": lr, "xgboost": xgb,
                 "mlp": net.state_dict(), "mlp_input_dim": a.shape[1]}
    return predictions, artifacts


def metrics(y, score, threshold):
    k = int(np.ceil(.2 * len(y)))
    boundary = np.sort(score)[-k]
    above, tied = score > boundary, score == boundary
    precision_at_k = float((y[above].sum() + (k - above.sum()) * y[tied].mean()) / k)
    predicted = score >= threshold
    return {"average_precision": average_precision_score(y, score), "roc_auc": roc_auc_score(y, score),
            "brier": brier_score_loss(y, score), "precision": precision_score(y, predicted, zero_division=0),
            "recall": recall_score(y, predicted, zero_division=0), "f1": f1_score(y, predicted, zero_division=0),
            "precision_at_20pct": precision_at_k, "lift_at_20pct": precision_at_k / y.mean()}


def validation_threshold(y, score):
    p, r, thresholds = precision_recall_curve(y, score)
    f = 2 * p[:-1] * r[:-1] / np.maximum(p[:-1] + r[:-1], 1e-12)
    return float(thresholds[int(np.argmax(f))])


def plot_results(name, y, predictions, results, output_dir=OUT, colors=COLORS):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4))
    for (model, score), color in zip(predictions.items(), colors):
        p, r, _ = precision_recall_curve(y, score)
        axes[0].plot(r, p, color=color, label=model)
        observed, predicted = calibration_curve(y, score, n_bins=8, strategy="quantile")
        axes[1].plot(predicted, observed, "o-", color=color)
    axes[0].set(xlabel="Recall", ylabel="Precision", title="Precision–recall")
    axes[1].plot([0, 1], [0, 1], "--", color="#999999")
    axes[1].set(xlabel="Mean predicted probability", ylabel="Observed fraction", title="Calibration")
    axes[0].legend(fontsize=8)
    fig.suptitle(name.replace("_", " ").title())
    fig.tight_layout()
    fig.savefig(output_dir / f"{name}_curves.png", dpi=150)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 3.8))
    ax.bar(results.model, results.lift_at_20pct, color=colors)
    ax.axhline(1, color="black", linestyle="--")
    ax.set(title="Observed response lift at top 20%", ylabel="Lift")
    ax.tick_params(axis="x", rotation=20)
    fig.tight_layout()
    fig.savefig(output_dir / f"{name}_lift.png", dpi=150)
    plt.close(fig)


def evaluate(name, batch, positive, rule_column, chronological=False, restricted=False):
    X = batch.X.copy()
    y = (batch.y == positive).astype(int).to_numpy()
    categories = list(batch.categorical_features)
    if restricted:
        X = X[["pdays", "previous", "poutcome"]]
        categories = ["poutcome"]
    train, val, test, folds, groups = split_data(X, y, chronological)
    fold_rows = []
    for fold, (a, b) in enumerate(folds, 1):
        p, _ = fit_predict(X, y, categories, a, b, rule_column)
        for model, score in p.items():
            fold_rows.append({"fold": fold, "model": model, "train_rows": len(a), "validation_rows": len(b),
                              "train_prevalence": y[a].mean(), "prevalence": y[b].mean(),
                              **metrics(y[b], score, .5)})
    pd.DataFrame(fold_rows).to_csv(OUT / f"{name}_cross_validation.csv", index=False)
    validation, artifacts = fit_predict(X, y, categories, train, np.r_[val, test], rule_column)
    rows, val_rows, test_predictions = [], [], {}
    for model, scores in validation.items():
        vs, ts = scores[:len(val)], scores[len(val):]
        threshold = validation_threshold(y[val], vs)
        val_rows.append({"model": model, "threshold": threshold, **metrics(y[val], vs, threshold)})
        rows.append({"model": model, "threshold": threshold, **metrics(y[test], ts, threshold)})
        test_predictions[model] = ts
    val_table, table = pd.DataFrame(val_rows), pd.DataFrame(rows)
    winner = val_table.loc[val_table.average_precision.idxmax(), "model"]
    val_table.to_csv(OUT / f"{name}_validation.csv", index=False)
    table.to_csv(OUT / f"{name}_test.csv", index=False)
    plot_results(name, y[test], test_predictions, table)
    artifacts["features"] = list(X.columns)
    artifacts["thresholds"] = dict(zip(val_table.model, val_table.threshold))
    artifacts["source_sha256"] = batch.input_sha256
    artifacts["contract_id"] = batch.contract_id
    path = LOCAL / f"{name}.joblib"
    joblib.dump(artifacts, path)
    result = {"source_id": batch.source_id, "contract_id": batch.contract_id, "features": list(X.columns),
              "input_sha256": batch.input_sha256, "selection": "maximum validation average precision",
              "selected_model": winner, "selected_test": table.loc[table.model == winner].iloc[0].to_dict(),
              "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
              "partitions": {key: {"rows": len(part), "positive": int(y[part].sum()),
                                    "prevalence": float(y[part].mean())}
                             for key, part in [("train", train), ("validation", val), ("test", test)]}}
    if groups is not None:
        result["signature_groups"] = int(len(np.unique(groups)))
        result["cross_partition_signature_overlap"] = 0
    else:
        signatures = pd.util.hash_pandas_object(X, index=False).to_numpy()
        novel = ~np.isin(signatures[test], signatures[np.r_[train, val]])
        result["novel_test_rows"] = int(novel.sum())
        if np.unique(y[test][novel]).size == 2:
            pd.DataFrame([{"model": model, **metrics(y[test][novel], score[novel],
                         float(val_table.loc[val_table.model == model, "threshold"].iloc[0]))}
                          for model, score in test_predictions.items()]).to_csv(
                              OUT / f"{name}_novel_signature_test.csv", index=False)
    return result


def month_sensitivity(batch):
    X = batch.X.copy()
    y = batch.y.astype(int).to_numpy()
    # Month labels have no year or reliable chronology; this is a distribution-shift check.
    rows = []
    for month in ["May", "Nov"]:
        train = np.flatnonzero(X.Month != month)
        test = np.flatnonzero(X.Month == month)
        if not len(test):
            raise ValueError(f"Month absent: {month}")
        p, _ = fit_predict(X, y, list(batch.categorical_features), train, test, "VisitorType")
        for model, scores in p.items():
            rows.append({"held_out_month": month, "model": model, "train_rows": len(train),
                         "test_rows": len(test), "test_prevalence": y[test].mean(),
                         **metrics(y[test], scores, .5)})
    pd.DataFrame(rows).to_csv(OUT / "shoppers_arrival_month_sensitivity.csv", index=False)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    bank = GUARD.load_training_data("uci_bank_marketing", "campaign_response_pre_contact")
    arrival = GUARD.load_training_data("uci_online_shoppers", "purchase_arrival_context")
    session = GUARD.load_training_data("uci_online_shoppers", "purchase_session_summary")
    summary = {}
    for name, batch, positive, rule, chronological, restricted in [
        ("bank_pre_contact", bank, "yes", "poutcome", True, False),
        ("bank_history_only", bank, "yes", "poutcome", True, True),
        ("shoppers_arrival", arrival, True, "VisitorType", False, False),
        ("shoppers_session_summary", session, True, "VisitorType", False, False)]:
        summary[name] = evaluate(name, batch, positive, rule, chronological, restricted)
        print(name, summary[name]["selected_model"], flush=True)
    month_sensitivity(arrival)
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
