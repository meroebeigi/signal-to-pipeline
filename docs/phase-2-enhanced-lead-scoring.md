# Phase 2 — Step 5: Enhanced lead scoring with XGBoost and nested grouped cross-validation

## Objective

Extend the three-model lead scoring experiment with gradient-boosted decision trees (XGBoost). Compare all four approaches on identical group-disjoint outer folds, with preprocessing, model tuning and classification thresholds derived only from each outer training set. Quantify performance variation instead of depending on a single split.

The source is the existing X Education dataset (9,240 leads, 3,561 enrollments). Features are lead origin, lead source, total website visits, recorded time, and page views per visit. Conversion is an education enrollment proxy, not a SaaS-qualified lead target. Step 3 has already observed this dataset, so the new cross-validation is an improved exploratory evaluation and not an independent fresh test.

## Step 1 — Group identical feature snapshots

Keep exact candidate-feature profiles together, including missingness. The group hash does not include lead identifiers or outcome. Construct five stratified group folds with seed 42. Every row appears in one outer test fold, and no identical feature group appears in both train and test for the same fit. The five fold profiles differ substantially because a group of 1,602 zero-activity records cannot be separated.

| Outer fold | Training rows | Test rows | Test conversions | Largest test group |
|---|---:|---:|---:|---:|
| 1 | 7,289 | 1,951 | 712 | 1,602 (82.1%) |
| 2 | 7,419 | 1,821 | 712 | 405 (22.2%) |
| 3 | 7,417 | 1,823 | 712 | 119 (6.5%) |
| 4 | 7,418 | 1,822 | 712 | 27 (1.5%) |
| 5 | 7,417 | 1,823 | 713 | 29 (1.6%) |

![Test fold group concentration](../analysis/results/lead_scoring_cv/cv_group_concentration.png)

## Step 2 — Nested evaluation protocol

For each of the five outer folds:

1. Hold out that fold and divide the remaining training records into three new stratified, group-disjoint inner folds using seed 42 plus outer fold number.
2. Fit median imputation, log1p, standardization and one-hot encoding separately inside each inner training set. Transform only its matching inner validation set. The same representation is used by logistic regression, MLP and XGBoost; rules use original values.
3. Generate complete inner out-of-fold predictions for each model and each XGBoost configuration. Learn MLP epoch count through inner early stopping; choose the median best epoch across the three inner fits.
4. Choose XGBoost configuration by maximum mean inner AP. Choose each family's classification threshold by maximum F1 on its pooled inner out-of-fold scores. Separately select the family with the highest mean inner AP.
5. Refit preprocessing and each model family on the full outer training set, with the selected XGBoost configuration and fixed MLP epoch count. Evaluate the four models on the untouched outer test records using inner-selected thresholds.

```mermaid
flowchart TD
  A["Education lead snapshots"] --> B["5 group-disjoint outer folds"]
  B --> C["Outer training records"]
  B --> D["Outer test records"]
  C --> E["3 group-disjoint inner folds"]
  E --> F["Fit preprocessing, tune XGBoost, MLP epochs"]
  F --> G["Select thresholds and family using inner predictions"]
  G --> H["Refit each family on outer training"]
  H --> I["Evaluate on outer test"]
  D --> I
  I --> J["Macro mean, sample SD and per-fold metrics"]
```

All models use the same outer tests. No outer test outcome participates in preprocessing, model fit, hyperparameter selection, early stopping or threshold selection for that fold. Current dataset has no event timestamps for prospective validation.

## Step 3 — Four model approaches

| Approach | Configuration |
|---|---|
| Rule-based | Reuse the Step 3 five-condition 0–100 priority points model |
| Logistic regression | Regularized logistic regression; default L2 strength equivalent to C=1, max 1,000 solver iterations |
| PyTorch MLP | Reuse 64/32 hidden layers, ReLU, dropout, AdamW and BCE-with-logits; early stop inner training by AP, then refit median selected epochs |
| XGBoost | CPU histogram tree boosting, logistic objective, learning rate 0.05, subsample and column sample 0.9, L2 regularization 1.0, minimum child weight 5 |

XGBoost builds successive decision trees which correct loss gradients from the current ensemble. Compare two configurations in each inner split:

| Configuration | Max depth | Trees |
|---|---:|---:|
| Shallow | 3 | 150 |
| Deeper | 5 | 250 |

The shallow model won inner selection in folds 1–4 and the deeper model won in fold 5. The selected MLP epoch counts were 34, 36, 7, 14 and 14 respectively.

## Step 4 — Outer evaluation

Metrics are the unweighted macro mean across five outer folds. SD is the sample standard deviation of five fold scores, indicating variation, not a confidence interval. AP summarizes precision-recall ranking. The threshold-independent ROC-AUC measures discrimination. F1, precision, recall and accuracy use the thresholds selected inside each outer training set.

| Model | Accuracy | Precision | Recall | F1 mean ± SD | ROC-AUC mean ± SD | AP mean ± SD | Precision@20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule-based | 47.79% | 47.99% | 73.20% | .519 ± .100 | .620 ± .128 | .518 ± .089 | 71% |
| Logistic regression | 61.67% | 58.63% | 67.53% | .559 ± .100 | .714 ± .132 | .638 ± .089 | 94% |
| PyTorch MLP | 78.35% | 75.75% | 70.40% | .699 ± .108 | .802 ± .079 | .730 ± .081 | **97%** |
| XGBoost | **78.55%** | 75.51% | 71.86% | **.704 ± .111** | .802 ± .097 | **.735 ± .100** | 96% |

![Model comparison](../analysis/results/lead_scoring_cv/cv_model_comparison.png)

The three learned models have mean Brier errors .216 (logistic), .166 (MLP) and .159 (XGBoost). Lower is better on probability estimates. Rule points are not probabilities, so no Brier score is assigned.

Precision@20 represents twenty follow-up slots per outer fold. Across the five folds, the rule baseline found 71, logistic regression 94, MLP 97 and XGBoost 96 conversions in the 100 selected slots. These are retrospective rankings; actual sales lift would require intervention data. Ties use a deterministic target-independent hash of prospect IDs.

## Step 5 — Interpret fold variability and model selection

![Average precision by outer fold](../analysis/results/lead_scoring_cv/cv_ap_by_fold.png)

XGBoost had the highest macro mean AP and F1, with MLP close behind. The AP difference between them is only .005, far smaller than either model's fold SD. They have nearly identical mean ROC-AUC. MLP found one more eventual converter over the five top-20 queues; these differences do not establish a general performance advantage.

Fold 1 is the same held-out feature group that dominated the prior Step 3 experiment; it remains a concentration stress test, not a new independent dataset. Here logistic regression AP is .644, MLP .608 and XGBoost .581. The boosted tree outperformed MLP on folds 2, 3 and 4; MLP was slightly stronger on fold 5. Both have higher AP than logistic on four of five folds, but neither leads in fold 1. More varied and time-stamped B2B SaaS data will be needed to establish transferability.

The independent inner-family selection chose XGBoost in outer folds 1 and 3, and MLP in folds 2, 4 and 5. Evaluating that selection procedure gives macro mean AP .729 ± .095 and F1 .697. This is separate from retrospectively ranking the family-level outer scores.

## Step 6 — Model governance and next integration

For Step 6, explain the fold-specific XGBoost model using SHAP on its matching outer test records. It is the strongest mean-AP family in this exploratory comparison, and tree explanations support global and per-record analysis. Keep the MLP and logistic challengers alongside it. No operational SaaS model champion is established: the existing demo rules still control qualification and all scores from this education dataset remain experimental.

Fold-specific saved artifacts contain a shared training-fitted preprocessor, logistic regression, PyTorch weights, XGBoost native JSON and metadata with feature order, thresholds, selected hyperparameters and version. Do not mix preprocessing and models from different folds. For general future training use a fresh, domain-compatible evaluation dataset and compare calibration/operating-point stability.

## Step 7 — Reproduce, validate and share

Install [analysis dependencies](../analysis/requirements.txt); run:

```bash
python analysis/prepare_and_explore.py
python analysis/lead_scoring_cv.py
```

The run used scikit-learn 1.10.0, PyTorch 2.16.0+cpu and XGBoost 3.5.0. All model artifacts are CPU-compatible in matching library versions.

- [Training code](../analysis/lead_scoring_cv.py)
- [Jupyter notebook](../analysis/lead_scoring_cv.ipynb)
- [Outer evaluation and visualizations](../analysis/results/lead_scoring_cv/)
- [Versioned fold model artifacts](../models/lead_scoring_cv/)
- Local OOF scores in data/processed/lead_scoring_cv_oof_predictions.csv, excluded from Git along with the source record identifiers.

Validation: each of the 9,240 records appears in exactly one outer test fold and all identical feature groups remain together; the four model families produce 20 fold evaluations. Each saved preprocessing/model combination reproduces its matching OOF predictions. The notebook orchestrates the executed Python scripts.

Next step: SHAP global and local feature explanations, with additive-contribution and underlying-model checks.
