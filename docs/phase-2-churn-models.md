# Phase 2, Step 3 — churn prediction and retention intelligence

**Status:** Iranian telecom churn modeling completed. KKBox restricted research readiness assessed; supervised fitting remains conditional on unresolved audited prerequisites. No operational model or outreach is enabled.

## 1. Data and scope

The [Iranian Churn audit](phase-1-iranian-churn-data-audit.md) establishes the publisher's first-nine-month features and month-twelve churn endpoint. The 3,150 observations contain 495 churn labels (15.71%). There are no reliable customer IDs or exact calendar dates. The [KKBox audit](phase-1-kkbox-data-audit.md) establishes the official restricted competition access, source integrity and conditional cohort eligibility. These are unrelated subscription populations and are never combined.

Attribution: *Iranian Churn* [Dataset]. (2020). UCI Machine Learning Repository. [DOI](https://doi.org/10.24432/C5JW3Z), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The preprocessing and evaluation are independent modifications. KKBox Group, [WSDM Cup 2018 churn prediction challenge](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge), subject to the accepted competition rules. Its data and weights remain local, and restricted aggregate evidence is kept in the private project repository.

## 2. Iranian Churn feature preparation

Load the approved telecom_churn_9month projection through the eligibility guard, which verifies the audited CSV fingerprint. Select nine conservative inputs: call failure, complaints, subscription length, charge amount, seconds of use, call frequency, SMS frequency, distinct called numbers, and tariff plan.

Encode complaints, charge code and tariff plan as categorical features. Preserve seven undocumented charge-code 10 values as an explicit category; retain the 120 observations with more distinct called numbers than reported call frequency because the counting semantics are incomplete. Keep negative/invalid corrections out of the workflow. Exclude Status, Customer Value and demographic inputs because their meaning, derivation and timing require separate review. Use train-only one-hot encoding with unknown category handling and numeric scaling. No oversampling or fabricated records are used.

## 3. Evaluation and model development

Group identical approved feature vectors, retain conflicting labels, and use stratified group folds to form train, validation and held-out test sets. The 2,785 signatures are disjoint across the three partitions. This is signature-disjoint validation rather than proven customer-disjoint or chronological validation, given the source limitations.

| Partition | Observations | Churn |
|---|---:|---:|
| Train | 1,884 | 295 |
| Validation | 631 | 99 |
| Held-out test | 635 | 101 |

Use three-fold stratified group cross-validation on development data; all transforms fit within each training fold. Fit final candidates on the training partition with fixed hyperparameters. Select the model with highest validation average precision and select a threshold for each candidate by maximum validation F1. Retain the final test across all candidates. For fold-level metrics use a fixed 0.5 threshold. Models are:

- Constant trained prevalence benchmark.
- Smoothed complaint-history category rule, with aggregate training prevalence fallback.
- Regularized logistic regression.
- Shallow XGBoost, 120 trees, depth 3 and learning rate 0.05.
- PyTorch tabular MLP with two hidden layers of 48 and 16 units, Adam and binary cross-entropy over 15 epochs.
- Random forest with 200 trees, minimum leaf size four and square-root feature sampling.

The rule's smoothing uses fixed statistical prior weight, with no synthetic observations.

## 4. Results

| Model | Average precision | ROC AUC | Brier | Precision | Recall | F1 | Lift at top 10% |
|---|---:|---:|---:|---:|---:|---:|---:|
| Prevalence | 0.159 | 0.500 | 0.134 | 0.159 | 1.000 | 0.274 | 1.00x |
| Smoothed rule | 0.539 | 0.752 | 0.082 | 0.897 | 0.515 | 0.654 | 5.16x |
| Logistic | 0.819 | 0.952 | 0.059 | 0.656 | 0.792 | 0.717 | 5.40x |
| XGBoost | 0.893 | 0.974 | 0.047 | 0.732 | 0.891 | 0.804 | 5.80x |
| PyTorch MLP | 0.794 | 0.951 | 0.062 | 0.736 | 0.663 | 0.698 | 5.60x |
| Random forest | 0.899 | 0.974 | 0.045 | 0.720 | 0.941 | 0.815 | 5.89x |

Random forest is the validation-selected model. On held-out data it achieves 0.899 average precision, 0.974 ROC AUC, 0.045 Brier loss and 0.160 log loss. ROC AUC and AP describe discrimination and ranking, while Brier and log loss assess probabilities. Classification precision, recall and F1 use the validation-derived threshold of 0.264 for the forest.

![Precision recall and calibration](../analysis/results/v2/churn-models/iranian_curves.png)
![Top 10% retention lift](../analysis/results/v2/churn-models/iranian_retention_lift.png)

As a sensitivity experiment, remove 300 exact complete-source repeated observations within the frozen group partitions. Refit preprocessing and each model on the remaining training rows, select thresholds from the remaining validation rows, then evaluate on 572 remaining test observations. The same forest gives AP 0.911 and lift 6.03; duplicate handling does not eliminate its strong ranking in this sample. Its high results require external validation because the dataset is small, identities and timestamps are absent, and the historical population is telecom-specific.

## 5. Retention intelligence

The test capacity of 64 observations (approximately 10% of 635) contains 60 observed churn cases by the selected forest ranking, accounting for exact score ties. Precision at that capacity is 93.75% (5.89 times test prevalence); recall is 59.41% (60 of 101 observed churn). This is an evaluation of prioritization, not an estimate of prevented churn or economic impact.

Define risk bands from selected-model validation score quantiles and apply unchanged to test. These are local benchmark bands, not universal business thresholds.

| Risk band | Test records | Observed churn |
|---|---:|---:|
| Lowest | 299 | 0.33% |
| Lower middle | 204 | 2.45% |
| Upper middle | 66 | 50.00% |
| Highest | 66 | 93.94% |

![Risk band calibration](../analysis/results/v2/churn-models/iranian_risk_bands.png)

A future retention workspace can display source-scoped risk, data cutoff, confidence and a review queue. Examples are a review of reported service problems, account engagement review for lower usage, or a customer success check-in when justified by authorized data. Risk and complaints are associative signals; the source has no intervention assignment, monetary outcome or individual contact information, so retention effectiveness cannot be inferred. No messages are generated or delivered.

## 6. KKBox readiness assessment

The guard still denies subscription_churn fitting. This step verifies both original labeled CSV fingerprints again, reads sponsor labels and combines aggregate counts with the Phase 1 candidate-cohort diagnostic. It does not interpret submission templates as labels.

| Labeled source | Rows | Churn | Rate | Candidate matched | Matched share |
|---|---:|---:|---:|---:|---:|
| train | 992,931 | 63,471 | 6.39% | 856,464 | 86.26% |
| train_v2 | 970,960 | 87,330 | 8.99% | 835,415 | 86.04% |

![KKBox eligibility evidence](../analysis/results/v2/churn-models/kkbox_readiness.png)

The aggregate candidate diagnostic used illustrative January 31 and February 28 prediction cutoffs. The unmatched labeled rows and transaction-edition conflicts prevent asserting that the reconstructed expiry cohort has the sponsor's exact definition and complete label observation. Candidate membership alone is not evidence of correct observation timing. 881,701 subscribers appear in both labeled cohorts. The earlier cohort may require up to 30 days after February expiration to determine renewal, meaning some outcomes may mature after the later February 28 cutoff. The later labels can support a genuinely prospective evaluation only when the training cutoff and available label maturity have been demonstrated; this cannot be assumed from cohort order.

To enable KKBox training, verify the sponsor cohort mapping and follow-up semantics, establish a reproducible as-of feature builder using known pre-cutoff transactions and logs, resolve transaction-edition conflicts, retain same-day distinct events, handle negative and extreme listening duration, preserve unknown engagement, and prove that the training labels were available before the later prediction cutoff. Evaluation must include a subscriber-disjoint sensitivity and ignore every submission placeholder. If the released data cannot establish the temporal conditions, an approved and explicitly retrospective research contract would need separate methodological review before fitting.

Under the current contract, no KKBox model, model-performance chart or retention score is generated. The readiness figures show measured source labels and prior candidate coverage only. The public release status and non-operational restrictions remain unchanged.

## 7. Reproduce and connect to Model Lab

Run from the root with pandas, NumPy, scikit-learn, matplotlib, PyTorch, XGBoost and joblib installed.

    python analysis/v2/churn_models.py

The pipeline creates aggregate validation, test, cross-validation, duplicate sensitivity, priority capacity and risk-band results. It also checks the KKBox guard decision and audited label hashes and reads the prior local KKBox candidate diagnostic. Run the Phase 1 KKBox candidate diagnostic first if that local audit artifact is missing. The trained telecom artifact is saved under ignored data/processed/churn-research. The result summary contains its hash, selected model, source fingerprint and split data. Model serving remains pending the later Model Lab registry review.

See the [aggregate results](../analysis/results/v2/churn-models/) and [summary](../analysis/results/v2/churn-models/summary.json).
