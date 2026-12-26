# Phase 2, Step 2 — UCI conversion and campaign response models

**Status:** Historical independent benchmarks using the audited Bank Marketing and Online Shoppers datasets. Results support research comparison and a future Model Lab. Operational scoring requires separate authorized business data and verified feature availability.

## 1. Data and objectives

| Dataset | Population | Prediction target | Approved contract |
|---|---|---|---|
| Bank Marketing | 45,211 historical Portuguese bank campaign observations | Term-deposit subscription, y=yes | campaign_response_pre_contact |
| Online Shoppers | 12,330 historical retail web sessions | Session ended in purchase, Revenue=True | purchase_arrival_context and purchase_session_summary |

Sources and attribution: Moro, S., Rita, P., & Cortez, P. (2014). *Bank Marketing* [Dataset]. UCI Machine Learning Repository. [DOI](https://doi.org/10.24432/C5K306). Sakar, C. & Kastro, Y. (2018). *Online Shoppers Purchasing Intention Dataset* [Dataset]. UCI Machine Learning Repository. [DOI](https://doi.org/10.24432/C5F88Q). Both sources are published under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The transformations and model evaluations in this project are independent modifications.

The [bank audit](phase-1-bank-marketing-data-audit.md) and [shopper audit](phase-1-online-shoppers-data-audit.md) establish provenance, field timing and evaluation constraints. The pipeline reads each approved feature projection via the eligibility guard, which verifies the original CSV hash. The sources are separate experiments. No raw records, row-level predictions, synthetic data or resampling enter the committed outputs.

## 2. Feature engineering

- **Bank pre-contact:** Eleven approved historical profile and previous campaign fields. Exclude realized call duration, current campaign contacts, last-call channel/day/month. Preserve literal unknown categories and pdays=-1 as a train-scaled numeric sentinel distinct from zero.
- **Bank history-only sensitivity:** Prior days since contact, prior contact count and prior outcome only. This nested subset of the approved projection excludes demographics and financial attributes. It checks dependency on those fields without authorizing a separate serving contract or establishing fairness.
- **Shopper arrival:** Eight approved calendar, visitor and technology/traffic attributes. Categorically encode identifier-like numbers. The publisher does not establish exact as-of availability for every field.
- **Shopper session summary:** The same context plus six page counts and durations. This is retrospective classification, since event timestamps are absent. Exclude PageValues, BounceRates and ExitRates from both experiments because feature availability and outcome-related aggregation are uncertain.

For all candidates, fit one-hot categories and numeric scaling only on each training partition, preserve the original labels and handle unknown categories at inference. The implementation uses regularized models and fixed hyperparameters.

## 3. Evaluation design

Bank uses publisher row order for 60/20/20 train, validation and final test blocks. Three expanding-window folds are performed on the first 80%; exact dates, customer identity and time gaps cannot be established. The bank sensitivity experiment shares these same row splits, with a second test on feature signatures absent from train/validation to investigate repeated profiles.

Shopper data has no reliable time order. Hash the allowed feature vector to group identical signatures, create a stratified group-held-out test, split remaining groups for training and validation, and use three stratified group folds on the development data. Assert no shared signature between partitions or fold train and validation. Identical signatures may represent different visitors with distinct outcomes; all original labels are retained. Because the two shopper contracts define different signature groups, their held-out cohorts differ. A metric difference between them cannot isolate the effect of adding session features. Month-held-out May and November checks are separately reported using arrival attributes, without claiming a time-series split.

Fit model and preprocessing on the training block. Choose the highest validation average precision and choose each candidate's classification threshold by maximum validation F1. The original held-out labels are used only for evaluation. Cross-validation metrics use a fixed 0.5 threshold. Hyperparameters are fixed in the script. The month-shift sensitivity likewise uses a fixed threshold and is descriptive.

## 4. Models

| Method | Implementation |
|---|---|
| Prevalence | Constant training positive rate |
| Smoothed rule | Prior-outcome category (bank) or visitor-type category (shopper), smoothed with 20 pseudo-counts at training prevalence; unknown category falls back to training prevalence |
| Logistic regression | Regularized linear probability classification |
| XGBoost | 120 shallow boosted trees, depth 3, learning rate 0.05 |
| PyTorch MLP | Input layer, 48 and 16 ReLU hidden units, binary output, 15 epochs with Adam and binary cross-entropy |

Pseudo-counts are parameters in the statistical smoothing formula, not generated training observations. Neural models use tabular inputs because neither source contains ordered click/call event sequences.

## 5. Interpret evaluation metrics

Average precision summarizes precision-recall ranking under imbalance. ROC AUC assesses ranking across thresholds. Brier loss assesses probability accuracy (lower is better). Precision, recall and F1 use validation-selected thresholds for the final test. Precision at the top 20% estimates the observed response rate within a fixed follow-up capacity; lift divides this by the test prevalence. Exact ties at the capacity boundary are evaluated by proportional expected allocation. Calibration graphs compare predicted and observed response proportions in quantile bins; small bins and temporal shift limit interpretation.

## 6. Held-out results

| Experiment | Development-selected model | Test rows | Test response | Average precision | ROC AUC | Top 20% lift |
|---|---|---:|---:|---:|---:|---:|
| bank pre contact | pytorch_mlp | 9,043 | 31.58% | 0.421 | 0.623 | 1.42x |
| bank history only | smoothed_rule | 9,043 | 31.58% | 0.468 | 0.645 | 1.82x |
| shoppers arrival | logistic | 2,467 | 15.48% | 0.276 | 0.688 | 1.95x |
| shoppers session summary | xgboost | 2,466 | 15.49% | 0.320 | 0.745 | 2.12x |

### Full candidate comparisons

#### Bank Pre Contact

| Model | AP | ROC AUC | Brier | Precision | Recall | F1 | Lift at 20% |
|---|---:|---:|---:|---:|---:|---:|---:|
| prevalence | 0.316 | 0.500 | 0.287 | 0.316 | 1.000 | 0.480 | 1.00x |
| smoothed_rule | 0.468 | 0.645 | 0.277 | 0.349 | 0.833 | 0.492 | 1.82x |
| logistic | 0.453 | 0.642 | 0.278 | 0.425 | 0.550 | 0.480 | 1.58x |
| xgboost | 0.404 | 0.616 | 0.277 | 0.390 | 0.646 | 0.486 | 1.45x |
| pytorch_mlp | 0.421 | 0.623 | 0.287 | 0.409 | 0.535 | 0.464 | 1.42x |

![Precision-recall and calibration](../analysis/results/v2/uci-marketing-models/bank_pre_contact_curves.png)

![Top-capacity lift](../analysis/results/v2/uci-marketing-models/bank_pre_contact_lift.png)

#### Bank History Only

| Model | AP | ROC AUC | Brier | Precision | Recall | F1 | Lift at 20% |
|---|---:|---:|---:|---:|---:|---:|---:|
| prevalence | 0.316 | 0.500 | 0.287 | 0.316 | 1.000 | 0.480 | 1.00x |
| smoothed_rule | 0.468 | 0.645 | 0.277 | 0.349 | 0.833 | 0.492 | 1.82x |
| logistic | 0.410 | 0.620 | 0.283 | 0.345 | 0.766 | 0.476 | 1.72x |
| xgboost | 0.349 | 0.578 | 0.282 | 0.330 | 0.801 | 0.468 | 1.42x |
| pytorch_mlp | 0.358 | 0.549 | 0.288 | 0.312 | 0.648 | 0.421 | 1.31x |

![Precision-recall and calibration](../analysis/results/v2/uci-marketing-models/bank_history_only_curves.png)

![Top-capacity lift](../analysis/results/v2/uci-marketing-models/bank_history_only_lift.png)

#### Shoppers Arrival

| Model | AP | ROC AUC | Brier | Precision | Recall | F1 | Lift at 20% |
|---|---:|---:|---:|---:|---:|---:|---:|
| prevalence | 0.155 | 0.500 | 0.131 | 0.155 | 1.000 | 0.268 | 1.00x |
| smoothed_rule | 0.176 | 0.544 | 0.130 | 0.155 | 1.000 | 0.268 | 1.38x |
| logistic | 0.276 | 0.688 | 0.123 | 0.258 | 0.571 | 0.356 | 1.95x |
| xgboost | 0.269 | 0.699 | 0.123 | 0.277 | 0.539 | 0.366 | 1.98x |
| pytorch_mlp | 0.284 | 0.701 | 0.122 | 0.276 | 0.545 | 0.367 | 1.99x |

![Precision-recall and calibration](../analysis/results/v2/uci-marketing-models/shoppers_arrival_curves.png)

![Top-capacity lift](../analysis/results/v2/uci-marketing-models/shoppers_arrival_lift.png)

#### Shoppers Session Summary

| Model | AP | ROC AUC | Brier | Precision | Recall | F1 | Lift at 20% |
|---|---:|---:|---:|---:|---:|---:|---:|
| prevalence | 0.155 | 0.500 | 0.131 | 0.155 | 1.000 | 0.268 | 1.00x |
| smoothed_rule | 0.169 | 0.536 | 0.130 | 0.219 | 0.207 | 0.213 | 1.28x |
| logistic | 0.278 | 0.703 | 0.123 | 0.263 | 0.620 | 0.369 | 1.88x |
| xgboost | 0.320 | 0.745 | 0.118 | 0.294 | 0.542 | 0.382 | 2.12x |
| pytorch_mlp | 0.303 | 0.732 | 0.120 | 0.281 | 0.586 | 0.380 | 2.03x |

![Precision-recall and calibration](../analysis/results/v2/uci-marketing-models/shoppers_session_summary_curves.png)

![Top-capacity lift](../analysis/results/v2/uci-marketing-models/shoppers_session_summary_lift.png)

### Findings and limitations

Bank response prevalence increases from 5.04% in training to 11.79% in validation and 31.58% in test. This is a material distribution shift. The validation-selected MLP has test AP 0.421, while the simple prior-outcome rule reaches 0.468 and lift 1.82 on the test. The history-only validation-selected rule yields the same scores because it uses only prior outcome. The full-feature MLP has poor calibration under the shift. Preserve the validation selection and report test comparisons as descriptive evidence; independent future data is needed to choose a different model. Bank feature signatures from the development set recur in 145 full-feature test rows and 6,280 history-only test rows. Separate novel-signature results are saved for both.

Shopper arrival validation selects logistic regression, with test AP 0.276 and top-capacity precision 30.16% (lift 1.95). The MLP has slightly higher test AP, 0.284. XGBoost is selected for retrospective session summary and attains AP 0.320 and lift 2.12. The two shopper splits have zero cross-partition signature overlap. May and November held-out sensitivity shows the logistic arrival model lift falling to 0.81 and 1.23 respectively, demonstrating dependence on the sampled month distribution. This benchmark requires further event-time validation before live use.

Full validation, three-fold cross-validation, bank novel-signature and month-sensitivity results are available beside the test tables. These tables preserve model performance variability and support further review of ranking and calibration.

## 7. Reproduction and platform integration

Run from the root using Python with pandas, NumPy, scikit-learn, matplotlib, XGBoost, PyTorch and joblib installed.

    python analysis/v2/uci_marketing_models.py

Aggregate CSVs and plots are written under [uci-marketing-models](../analysis/results/v2/uci-marketing-models/). The summary contains approved input fingerprints, features, split sizes, selected models and local model artifact hashes. Local fitted estimators, preprocessing, thresholds and neural weights are saved in the ignored data/processed/uci-marketing-research directory. The active application model registry remains unchanged until Phase 2 Model Lab integration and review.

Campaign response and purchase propensity are different targets. Bank results cannot establish incremental campaign impact, and shopper results cannot authorize live intervention. A future benchmark dashboard can surface cohort, outcome, feature contract, split, candidate comparisons, calibration and sensitivity reports. Actual SaaS qualification, consent-aware outreach and marketing ROI require separate operational data, authorization and validation.
