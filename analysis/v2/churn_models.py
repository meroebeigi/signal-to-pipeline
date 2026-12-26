"""Independent churn research: eligible Iranian benchmark and KKBox readiness evidence."""
from pathlib import Path
import sys
import json
import hashlib

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / ".deps"), str(ROOT)]
from analysis.v2.uci_marketing_models import (fit_predict, split_data, validation_threshold,
                                              metrics, plot_results, GUARD, plt, np, pd, joblib)
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import log_loss
from analysis.v2.eligibility import EligibilityError
from analysis.v2 import uci_marketing_models as prior

OUT = ROOT / "analysis/results/v2/churn-models"
LOCAL = ROOT / "data/processed/churn-research"


def fit_candidates(X, y, categories, train, evaluation):
    predictions, artifacts = fit_predict(X, y, categories, train, evaluation, "Complains")
    transform = artifacts["transformer"]
    forest = RandomForestClassifier(n_estimators=200, min_samples_leaf=4, max_features="sqrt",
                                    random_state=42, n_jobs=2)
    forest.fit(transform.transform(X.iloc[train]), y[train])
    predictions["random_forest"] = forest.predict_proba(transform.transform(X.iloc[evaluation]))[:, 1]
    artifacts["random_forest"] = forest
    return predictions, artifacts


def churn_metrics(y, scores, threshold):
    result = metrics(y, scores, threshold)
    capacity = int(np.ceil(.1 * len(y)))
    boundary = np.sort(scores)[-capacity]
    above, tied = scores > boundary, scores == boundary
    hits = float(y[above].sum() + (capacity - above.sum()) * y[tied].mean())
    result.update(log_loss=log_loss(y, scores), precision_at_10pct=hits/capacity,
                  recall_at_10pct=hits/y.sum(), lift_at_10pct=hits/capacity/y.mean(),
                  expected_churn_in_top_10pct=hits)
    return result


def iranian():
    batch = GUARD.load_training_data("uci_iranian_churn", "telecom_churn_9month")
    X = batch.X.copy()
    y = batch.y.astype(int).to_numpy()
    categories = list(batch.categorical_features)
    train, val, test, folds, groups = split_data(X, y, False)
    cross = []
    for fold, (a, b) in enumerate(folds, 1):
        p, _ = fit_candidates(X, y, categories, a, b)
        for name, score in p.items():
            cross.append({"fold": fold, "model": name, "train_rows": len(a), "validation_rows": len(b),
                          "validation_prevalence": y[b].mean(), **churn_metrics(y[b], score, .5)})
    pd.DataFrame(cross).to_csv(OUT / "iranian_cross_validation.csv", index=False)
    predictions, artifacts = fit_candidates(X, y, categories, train, np.r_[val, test])
    validation, results, test_predictions = [], [], {}
    for model, p in predictions.items():
        vs, ts = p[:len(val)], p[len(val):]
        threshold = validation_threshold(y[val], vs)
        validation.append({"model": model, "threshold": threshold, **churn_metrics(y[val], vs, threshold)})
        results.append({"model": model, "threshold": threshold, **churn_metrics(y[test], ts, threshold)})
        test_predictions[model] = ts
    validation, results = pd.DataFrame(validation), pd.DataFrame(results)
    winner = validation.loc[validation.average_precision.idxmax(), "model"]
    validation.to_csv(OUT / "iranian_validation.csv", index=False)
    results.to_csv(OUT / "iranian_test.csv", index=False)
    # Exact complete-source duplicates are identified locally using the audited input.
    # Retain original partitions; sensitivity removes repeat observations within each partition.
    with GUARD.open_audited_input("uci_iranian_churn", "customers") as stream:
        full = pd.read_csv(stream)
    assert len(full) == len(X) and full[batch.y.name].equals(batch.y)
    keep = ~full.duplicated().to_numpy()
    train_d, val_d, test_d = (part[keep[part]] for part in (train, val, test))
    p, _ = fit_candidates(X, y, categories, train_d, np.r_[val_d, test_d])
    sensitivity = []
    for model, score in p.items():
        threshold = validation_threshold(y[val_d], score[:len(val_d)])
        sensitivity.append({"model": model, "train_rows": len(train_d), "validation_rows": len(val_d),
                            "test_rows": len(test_d), **churn_metrics(y[test_d], score[len(val_d):], threshold)})
    pd.DataFrame(sensitivity).to_csv(OUT / "iranian_duplicate_sensitivity.csv", index=False)
    # Reuse the established precision-recall and calibration figure implementation.
    plot_results("iranian", y[test], test_predictions, results, OUT, [*prior.COLORS, "#D97706"])
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(results.model, results.lift_at_10pct, color="#6941C6")
    ax.axhline(1, color="black", linestyle="--")
    ax.set(title="Telecom retention priority: top 10% lift", ylabel="Lift")
    ax.tick_params(axis="x", rotation=20)
    fig.tight_layout()
    fig.savefig(OUT / "iranian_retention_lift.png", dpi=150)
    plt.close(fig)
    # Validation-derived score bands, applied unchanged to the test population.
    selected_scores = predictions[winner][:len(val)]
    edges = np.unique(np.quantile(selected_scores, [0, .5, .8, .9, 1]))
    bands = pd.cut(test_predictions[winner], bins=np.r_[-np.inf, edges[1:-1], np.inf],
                   include_lowest=True, duplicates="drop")
    profile = pd.DataFrame({"band": bands, "churn": y[test], "score": test_predictions[winner]}).groupby(
        "band", observed=True).agg(records=("churn", "size"), observed_churn=("churn", "mean"),
                                    average_score=("score", "mean")).reset_index()
    profile.to_csv(OUT / "iranian_risk_bands.csv", index=False)
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.bar(range(len(profile)), profile.observed_churn, color="#6941C6")
    ax.plot(range(len(profile)), profile.average_score, "o-", color="#111827", label="Mean predicted risk")
    ax.set(xticks=range(len(profile)), xticklabels=[f"Band {i+1}" for i in range(len(profile))],
           ylabel="Churn fraction", title="Validation-defined risk bands on test")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "iranian_risk_bands.png", dpi=150)
    plt.close(fig)
    artifacts.update(features=list(X), thresholds=dict(zip(validation.model, validation.threshold)),
                     selected_model=winner, input_sha256=batch.input_sha256)
    path = LOCAL / "iranian_churn.joblib"
    joblib.dump(artifacts, path)
    return {"source_id": batch.source_id, "contract_id": batch.contract_id, "input_sha256": batch.input_sha256,
            "features": list(X), "signature_groups": int(len(np.unique(groups))), "cross_partition_overlap": 0,
            "duplicate_rows_removed_in_sensitivity": int((~keep).sum()), "selected_model": winner,
            "selected_test": results.loc[results.model == winner].iloc[0].to_dict(),
            "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "partitions": {name: {"rows": len(part), "churn": int(y[part].sum())}
                           for name, part in [("train", train), ("validation", val), ("test", test)]}}


def kkbox_readiness():
    # The current registry prohibits supervised fitting. Confirm the guard before reporting evidence.
    try:
        GUARD.load_training_data("kkbox", "subscription_churn")
    except EligibilityError as error:
        denial = str(error)
    else:
        raise RuntimeError("KKBox prerequisite status changed; review the training protocol")
    for file in ("train", "train_v2"):
        GUARD.inspect_file("kkbox", file)
    local_audit = ROOT / "data/raw/kkbox/audit"
    candidates = pd.DataFrame(json.loads((local_audit / "candidate_diagnostics.json").read_text()))
    evidence = []
    for cohort, cutoff in [("train", "20170131"), ("train_v2", "20170228")]:
        with GUARD.open_audited_input("kkbox", cohort) as stream:
            labels = pd.read_csv(stream, usecols=["is_churn"]).is_churn
        row = candidates[(candidates.cohort == cohort) & (candidates.history_cutoff.astype(str) == cutoff)].iloc[0]
        evidence.append({"cohort": cohort, "cutoff": cutoff, "labeled_records": len(labels),
                         "churn": int(labels.sum()), "churn_rate": float(labels.mean()),
                         "candidate_matches": int(row.matched_rows),
                         "candidate_coverage": float(row.matched_rows/len(labels))})
    report = pd.DataFrame(evidence)
    report.to_csv(OUT / "kkbox_eligibility.csv", index=False)
    fig, axes = plt.subplots(1, 2, figsize=(8, 3.8))
    axes[0].bar(report.cohort, report.churn_rate * 100, color="#6941C6")
    axes[0].set(title="Observed sponsor labels", ylabel="Churn (%)")
    axes[1].bar(report.cohort, report.candidate_coverage * 100, color="#6941C6")
    axes[1].axhline(100, linestyle="--", color="black")
    axes[1].set(title="Candidate cohort overlap", ylabel="Matched labeled rows (%)", ylim=(0, 105))
    fig.tight_layout()
    fig.savefig(OUT / "kkbox_readiness.png", dpi=150)
    plt.close(fig)
    return {"status": "blocked_before_supervised_training", "guard_denial": denial,
            "requirements": ["Verify exact expiration cohort definition and observed outcome coverage",
                             "Resolve conflicting historical transaction editions and duration anomalies",
                             "Establish a train label maturity date preceding the later prediction cutoff",
                             "Use subscriber-disjoint sensitivity; exclude submission placeholders"],
            "cohorts": evidence}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    LOCAL.mkdir(parents=True, exist_ok=True)
    result = {"iranian": iranian(), "kkbox": kkbox_readiness()}
    (OUT / "summary.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
