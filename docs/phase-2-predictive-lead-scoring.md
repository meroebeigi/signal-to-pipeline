# Phase 2 — Step 3: Predictive lead scoring

## Objective

Compare three ways to rank prospects for likely conversion using the same public X Education dataset. Build an explainable baseline, a classical machine-learning model and a deep-learning model. The observed target is education enrollment, used as an experimental conversion proxy. The fictional B2B SaaS demo continues to use its explicit qualification rules because these records do not contain a validated SaaS MQL-to-SQL target.

## Step 1 — Select inputs and target

The 9,240 leads contain 3,561 conversions (38.54%). We use five conservative snapshot features:

| Feature | Meaning |
|---|---|
| lead_origin | How the lead entered the system |
| lead_source | Acquisition source |
| total_visits | Recorded website visits |
| total_time_spent_on_website | Total time spent in seconds |
| page_views_per_visit | Average page views per visit |

The target is Converted (0 or 1). Prospect IDs and lead numbers are identifiers only. Exclude target, post-outcome or ambiguous fields such as lead quality, tags and final activity, plus sparse profile fields. Account and retail datasets remain separate. Snapshot features lack an explicit observation timestamp, so a leakage-free prospective cutoff cannot be proven.

## Step 2 — Create independent grouped partitions

Using identical candidate feature vectors as group keys prevents the same snapshot profile appearing in multiple partitions, even when its outcome differs. Use StratifiedGroupKFold with five folds, shuffle and seed 42. Fold 0 is test; fold 1 is validation; folds 2–4 are training.

| Partition | Records | Feature groups | Converted | Conversion rate |
|---|---:|---:|---:|---:|
| Train | 5,468 | 4,884 | 2,137 | 39.08% |
| Validation | 1,821 | 1,333 | 712 | 39.10% |
| Test | 1,951 | 324 | 712 | 36.49% |

The split is group-disjoint and row-disjoint, including profiles with missing values. Group size prevents exact 60/20/20 shares. There is no chronological split because timestamps are missing.

## Step 3 — Prepare the models

The two learned models share exactly the same preprocessor trained only on training data:

- Numeric median imputation, log1p transformation and standardization.
- Categorical missing-value replacement with Unknown and one-hot encoding, with unseen categories ignored.
- 25 transformed input columns. Never fit a preprocessor on validation or test records.

The rule baseline uses original values and fixed heuristics without learned imputation. Missing numeric values contribute no points. No segment outputs fitted on all records are fed into these supervised models.

### Model A — rule-based scoring

| Fixed condition | Points |
|---|---:|
| At least three visits | 20 |
| At least 300 seconds on website | 35 |
| At least two page views per visit | 15 |
| Lead origin is Landing Page Submission or Lead Add Form | 15 |
| Lead source is Google, Organic Search, Reference or Referral Sites | 15 |

Total priority points range from 0 to 100. Divide by 100 for ranking metrics. These weights are explicit project hypotheses and are not an estimated probability. The distinct SaaS demo qualification rules from Step 3 remain in the operational specification.

### Model B — logistic regression

A regularized logistic regression learns a linear relationship between the transformed inputs and log-odds of conversion. Train using the library default L2 strength equivalent to C=1 and a maximum 1,000 solver iterations; fixed feature pipeline shared with the MLP. Output is a sigmoid probability estimate. No hyperparameter search is performed.

### Model C — PyTorch MLP

A small multilayer perceptron (MLP) suits tabular features. No timestamped activity sequences are available for a GRU.

```mermaid
flowchart LR
 A["25 numeric / encoded inputs"] --> B["64 neurons · ReLU · dropout 0.15"]
 B --> C["32 neurons · ReLU · dropout 0.10"]
 C --> D["1 logit"]
 D --> E["Sigmoid conversion score"]
```

AdamW optimizer, learning rate 0.001, weight decay 0.0001, binary cross entropy with logits, batch size 128, deterministic seed 42, CPU, up to 60 epochs. Save the epoch with highest validation average precision and stop after ten epochs without improvement. The selected checkpoint was epoch 23, after 33 total epochs.

![PyTorch learning curves](../analysis/results/lead_scoring/mlp_learning_curves.png)

## Step 4 — Select models and classification thresholds on validation

Selection criterion is highest validation average precision (AP), a ranking measure summarizing the precision–recall curve. Thresholds maximize each model's validation F1 score independently. Neither selection uses test labels.

| Model | Validation AP | Validation F1 | Selected threshold |
|---|---:|---:|---:|
| Rule-based | 0.389 | 0.578 | 0.200 (20 points) |
| Logistic regression | 0.488 | 0.570 | 0.023896 |
| PyTorch MLP | 0.846 | 0.787 | 0.423675 |

The MLP is the validation-selected model. The very low logistic threshold reflects the validation F1 operating point and should not be interpreted as a general marketing qualification rule.

## Step 5 — Evaluate untouched test partition

| Model | Accuracy | Precision | Recall | F1 | ROC-AUC | AP | Precision@20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Rule-based | 78.73% | 93.04% | 45.08% | 0.607 | 0.720 | 0.636 | 100% |
| Logistic regression | 78.73% | 93.29% | 44.94% | 0.607 | 0.720 | **0.644** | 100% |
| PyTorch MLP | 75.65% | 96.84% | 34.41% | 0.508 | 0.679 | 0.611 | 100% |

Precision measures the fraction of leads predicted positive that actually converted. Recall measures the fraction of actual conversions found. F1 balances precision and recall. ROC-AUC measures discrimination across thresholds; AP summarizes precision-recall ranking. The test prevalence is 36.49% and is a random-ranking AP reference.

Precision@20 simulates a fixed capacity of twenty follow-ups. All models ranked twenty converted leads first in this split (lift 2.74 relative to test prevalence). Tie-breaking uses hashed prospect IDs independently of target. The rule baseline has 92 tied leads at the cutoff, so its top-20 result depends on the specified tie-break; this small sample cannot establish operational lift.

Brier score (mean squared prediction-probability error) for the learned models: logistic 0.244; MLP 0.203. The rule score is not a probability, so Brier is not calculated. These are descriptive test scores, with no external calibration validation.

![Model comparison](../analysis/results/lead_scoring/model_comparison.png)

![Precision-recall and ROC curves](../analysis/results/lead_scoring/ranking_curves.png)

![Confusion matrices](../analysis/results/lead_scoring/confusion_matrices.png)

## Step 6 — Investigate the validation/test shift

The held-out test contains one identical zero-activity API/Olark Chat profile of 1,602 records (82.11% of test) with 24.22% conversion. The largest validation profile is a 405-record Lead Add Form/Reference group with 92.10% conversion. Group-disjoint evaluation deliberately prevents exposure to identical held-out profiles.

The test ranking favors logistic regression by AP and ROC-AUC (slightly above rule baseline); the rule has marginally higher F1, while MLP has highest precision but misses more converters. The MLP's validation advantage did not generalize to this group-disjoint split. This is a material result for model governance, and the test cannot be reused to select a new production champion.

A post-hoc concentration sensitivity calculation excludes only the largest test profile to inspect concentration, leaving 349 records, with 92.84% prevalence. AP then equals 0.961 (rule), 0.979 (logistic), and 0.977 (MLP). Such high AP is partly explained by the extremely positive subset. The primary metrics remain the full held-out test results. This diagnostic is not model tuning or replacement evaluation.

Recommendation for the next modelling iteration: evaluate all held-out groups using nested group cross-validation and, if available, timestamped and domain-matched CRM outcomes. Maintain the explicit SaaS priority rules for the platform demo, display experimental lead scores independently and require fresh validation before a predictive model drives qualification.

The experiment proves that the pipeline trains and evaluates all three approaches. It does not establish SaaS revenue uplift or predictive performance on real B2B trial accounts.

## Step 7 — Reproduce and connect to the platform

Install the [analysis dependencies](../analysis/requirements.txt) into an environment. CPU PyTorch is sufficient. The run used PyTorch 2.16.0+cpu and scikit-learn 1.10.0.

```bash
python analysis/prepare_and_explore.py
python analysis/lead_scoring.py
```

Saved artifacts:
- [Training code](../analysis/lead_scoring.py) and [notebook](../analysis/lead_scoring.ipynb).
- [Split, validation, held-out results, learning history and figures](../analysis/results/lead_scoring/).
- [Preprocessor, logistic regression, MLP weights and metadata](../models/lead_scoring/). Load only trusted project artifacts, with matching library versions. Reconstruct the MLP using its 25-input architecture; saved weights are a state dictionary.
- Row-level split and test scores under data/processed remain local, excluded from Git.

The Phase 3 backend will surface model version, experimental score, method and appropriate source context in the lead scoring workspace. The demo rule engine controls routing and stage changes.

Validation: training scripts ran, artifacts reloaded and matched saved scores; disjoint group/row sets and total records reconciled. The notebook is an interactive orchestration of the tested scripts.
