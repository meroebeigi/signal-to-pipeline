# Phase 2, Step 6 — SHAP explainability and research Model Lab

**Status:** Completed. The private read-only Model Lab catalog integrates evaluated historical models from the audited Phase 2 benchmarks with source references, feature contracts, evaluation metrics, local artifact fingerprints, global attribution and private individual prediction examples. The existing operational model registry is unchanged until authorized operational data and application serving are approved.

## 1. Inventory, source compatibility and reproducibility

The generator [model_lab.py](../analysis/v2/model_lab.py) reads the documented Phase 2 evaluations and selected model artifacts. It checks each eligible source and contract, compares local artifacts against the recorded SHA-256, and hashes the approved feature contract and aggregate evidence. It recreates the original train and held-out partitions for each explained classification model, using only the original approved features. The explanation runs reproduce the stored average precision and ROC AUC for tree models, average precision for selected tabular alternatives and test accuracy for the two text models. The shopper logistic comparison regenerates predictions in the original combined validation/test batch to reproduce floating-point ties exactly. The final forecast XGBoost explanation reproduces the stored recursive forecasts.

The research registry covers 12 experiment cards and their candidate comparison tables:

| Experiment | Model selected in Phase 2 | Evidence |
|---|---|---|
| Olist seller segmentation | K-means | RFM profiles and silhouette |
| Olist shopper segmentation | K-means | RFM profiles and silhouette |
| Olist observed-win ranking | Logistic research capacity candidate | Native XGBoost and linear SHAP |
| Bank pre-contact response | PyTorch MLP | Native XGBoost and approximate grouped SHAP |
| Bank history-only sensitivity | Smoothed rule | Native XGBoost and single-feature attribution |
| Shopper arrival conversion | Logistic | Native XGBoost and linear SHAP |
| Shopper retrospective session summary | XGBoost | Native TreeSHAP |
| Iranian telecom churn | Random forest | Native XGBoost and approximate grouped SHAP |
| KKBox subscription churn | Blocked | Verified readiness evidence; no trained model |
| Olist merchandise forecasting | Holt-Winters | Rolling forecast and interval evaluation; final-origin XGBoost TreeSHAP |
| CFPB complaint issue routing | TF-IDF Logistic Regression | Predicted-class linear SHAP |
| SMS message screening | TF-IDF Logistic Regression | Predicted-class linear SHAP |

Source references, status, limitations, target, feature set, artifact and contract fingerprints are in the [research registry](../models/v2/research-registry.json). Each model card links to its original evaluation. Alternative scored candidates remain visible. Olist's additional neural artifact has its own local fingerprint. KKBox's source contract is explicitly denied, and the empty [active application model registry](../models/v2/registry.json) preserves the operational default-deny gate.

## 2. SHAP methodology

SHAP contributions express a model output relative to a baseline. Each explanation verifies that baseline plus the sum of contributions equals the model output within the appropriate numerical scale's tolerance.

- **XGBoost:** exact native TreeSHAP through the booster prediction API with exact contribution calculation. Binary classifiers explain raw log-odds and their sigmoid reproduces the predicted probability. Forecasting XGBoost explains regression merchandise-value output. The regression explanation is for seven recursive final-origin forecast steps beyond the observed training contract, with no claimed test score for that final fit. See [XGBoost prediction documentation](https://xgboost.readthedocs.io/en/stable/prediction.html).
- **Logistic regression:** exact interventional linear Shapley values relative to the training mean. Contributions are coefficient multiplied by feature difference from the reference mean. Binary tabular probabilities use log-odds. For text multiclass, explain the predicted class raw logit; for binary text, explain the predicted-class signed log-odds. These raw scores are distinct from predicted class probabilities.
- **Random forest and bank PyTorch MLP:** approximate grouped Shapley values using complete seeded random feature-order permutations. Use 64 seeded held-out rows, 20 permutations drawing from six actual training references. Each path telescopes from its chosen training reference to the explained prediction, and averaging retains additivity. Forest output is probability and MLP output is log-odds. Exact individual Shapley values are not asserted for these estimates.
- **Smoothed history-only rule:** exact single-feature contribution relative to its mean prediction on training observations. Other approved input contributions are zero because they do not enter the rule.

One-hot encoded columns are mapped to their original source feature names and summed within each group. This preserves additivity. Sum the signed encoded feature contributions before averaging absolute grouped contributions. For the neural/forest permutation method, replace each entire group together. Background observations are from the training partition only. No raw identifiers, invented samples, additional source joins, or future observations enter the explanation calculations.

## 3. Global explanation results

The generator writes 14 global importance tables and charts. Exact native attribution covers all original held-out rows for each classifier. Text importance uses a seeded sample of 128 held-out observations; selected predicted classes can vary. The committed token feature indexes are intentionally opaque to avoid disclosing data-bearing vocabulary. Private local examples show the fitted vocabulary terms, with no source messages. Ranking by mean absolute SHAP measures model output attribution, not a causal or commercial effect.

| Example | Leading inputs | Interpretation |
|---|---|---|
| Olist XGBoost observed-win | Contact month, landing page, origin | The recording/acquisition cohort strongly influences released record linkage; actual qualification remains unverified |
| Bank XGBoost pre-contact | Prior campaign outcome, balance, marital status, age | Recorded historical associations with subscription response; substantial calendar drift and privacy/fairness limits |
| Shopper session XGBoost | Product-related duration, month, administrative pages | Retrospective session behavior influences purchase classification; duration is unavailable at session arrival |
| Iranian XGBoost | Seconds of use, call frequency, complaints | Historical customer behavior is associated with later telecom churn |
| Iranian selected Random Forest | Complaints, seconds of use, call failures | Approximate probability attribution for the evaluated selected model |
| Olist forecast XGBoost | Trailing seven-day mean, previous day, time index | Attribution of the unscored final-origin recursive forecast |

![Olist observed-win global TreeSHAP](../analysis/results/v2/model-lab/olist_observed_win_xgboost_global.png)

![Shopper retrospective global TreeSHAP](../analysis/results/v2/model-lab/shoppers_session_summary_xgboost_global.png)

![Iranian selected random forest global SHAP](../analysis/results/v2/model-lab/iranian_random_forest_global.png)

![Olist forecast global TreeSHAP](../analysis/results/v2/model-lab/olist_forecast_xgboost_global.png)

The historical validation scope, method, sample size and maximum additive reconstruction error appear on every attribution card. Model-specific outputs cannot be compared directly across probability, log-odds and merchandise-value scales. K-means segmentation uses descriptive RFM cluster profiles, and Holt-Winters uses its benchmark forecasts and uncertainty band. Neither is presented as a supervised classification SHAP explanation.

## 4. Individual predictions and Model Lab

Three illustrative low, median and high score cases per explanation are selected from the evaluated observations or final-origin forecast (seeded sample for approximate/text methods). Each local case contains the output, baseline, score and signed contributions; top eight features and a remainder reconcile to the complete prediction. Local PNG charts visualize the signed changes. No case identity, source row fields or original message is included in GitHub. The case bundle and individual PNGs remain under the ignored data/processed/model-lab directory, consistent with the earlier Olist restricted research and real-text privacy conditions.

The [Model Lab prototype](../prototype/model-lab.html) is linked from the existing workspace navigation. It includes experiment selection, status, source/contract details, selected models, candidate metric comparisons, original evaluation charts, global explanations and a private individual contribution viewer. The browser verifies the local explanation bundle SHA-256 against the catalog before displaying it. The page can open directly as a local file; select the generated data/processed/model-lab/individual_explanations.json file using the private explanations upload. Processing occurs locally in the browser. The prototype can also load the same file automatically when served on localhost from the repository root. No live prediction endpoint or access to CRM records is created.

## 5. Reproduce

From the repository root, with the original audited sources and trained local artifacts available:

    python analysis/v2/model_lab.py

Dependencies are the existing pandas, NumPy, scipy, scikit-learn, PyTorch, XGBoost, matplotlib and joblib packages. XGBoost computes native TreeSHAP directly, so the standalone SHAP package is unnecessary. The generator produces the research registry, UI data, aggregate [model-lab results](../analysis/results/v2/model-lab/) and local private explanation bundle. Source, artifact and evidence hashes make mismatches explicit. If any required artifact is missing or changed, reconstruct it through the corresponding reviewed Phase 2 pipeline and regenerate the Lab catalog.

The next application phase can implement authenticated tenant-level access, model-version registration and provenance-linked prediction records on the existing database schema. Research evidence alone does not establish operational authorization, consent, uplift, causality or generalization to real SaaS customers.
