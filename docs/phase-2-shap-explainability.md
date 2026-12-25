# Phase 2 — Step 6: XGBoost SHAP explainability

## Objective

Explain how the completed XGBoost lead-scoring models assign an enrollment score, globally across all 9,240 out-of-fold records and locally for three anonymized held-out examples. Explainability supports review and model governance; it does not change model weights, decision thresholds or customer lifecycle states.

The models were trained on the X Education enrollment proxy. Their explanations describe that model's predictions, not causal buying intent or validated B2B SaaS lead qualification.

## Step 1 — Load the correct fold-specific model

Load each previously saved XGBoost JSON model from models/lead_scoring_cv/fold_N, together with the corresponding fitted preprocessor and metadata. Join the local OOF predictions to the cleaned lead candidates using the unique prospect ID and keep only records from the matching outer test fold. The IDs are used solely for association and deterministic example selection. Each row is explained by a model that did not train on that row or its exact feature-profile group.

No model is retrained. The explanation code verifies the predicted probabilities against all existing OOF scores, and verifies that no feature-profile group spans outer folds.

## Step 2 — Compute exact TreeSHAP values

SHAP expresses a model prediction as a baseline plus feature contributions:

```text
raw log-odds = baseline margin + sum(SHAP contributions)
enrollment score = sigmoid(raw log-odds)
sigmoid(z) = 1 / (1 + exp(-z))
```

XGBoost has a native exact TreeSHAP implementation. The script calls Booster.predict with pred_contribs=True and approx_contribs=False. The final output column is the baseline; the preceding columns are encoded feature contributions. The calculation uses XGBoost's tree-path-based expectations and is on the raw binary margin scale (log-odds). Reference: [XGBoost prediction API](https://xgboost.readthedocs.io/en/stable/python/python_api.html#xgboost.Booster.predict).

The standalone SHAP Python package is not required for this calculation. Matplotlib produces the importance, contribution-distribution, dependence and waterfall plots from the exact native SHAP values.

## Step 3 — Group encoded columns into the original features

The fitted preprocessor has three numerical inputs and two one-hot encoded categorical inputs. Its output width varies by fold because unseen categories are ignored. Read feature names, output slices and encoder categories from the stored preprocessor. Verify that every encoded output column maps exactly once to an original input.

For each record, sum the signed contributions of the one-hot columns belonging to lead_origin or lead_source. The numerical features retain their individual contributions. This preserves additivity. The result is a grouped attribution of an encoded-feature explanation, not a separately recomputed coalition-level Shapley value.

## Step 4 — Global model explanation

For each original feature, calculate mean absolute grouped SHAP over all 9,240 out-of-fold records. Every record has equal weight; fold-level means and sample SD are also available. Relative importance is each mean absolute contribution divided by their sum. It is an attribution share on the margin scale, not explained variance or percentage change in conversion probability.

| Rank | Original feature | Mean absolute SHAP (log-odds) | Relative importance |
|---|---|---:|---:|
| 1 | Recorded website time | 0.920 | 55.92% |
| 2 | Lead origin | 0.410 | 24.91% |
| 3 | Website visits | 0.188 | 11.43% |
| 4 | Lead source | 0.067 | 4.05% |
| 5 | Pages per visit | 0.061 | 3.69% |

![Global grouped importance](../analysis/results/shap/global_shap_importance.png)

Recorded website time is the model family's most influential feature; lead origin is second. Across all folds, time has the largest grouped mean absolute contribution. Its magnitude varies substantially by fold, from approximately 0.42 to 1.15 raw log-odds units, partly reflecting differences in customer feature profiles.

![Variation across outer folds](../analysis/results/shap/shap_fold_variability.png)

The contribution distribution shows both positive and negative directions. The visualization uses a fixed random sample of 1,800 held-out records, with sign represented by color. Jitter is for readability only; the summary table uses all rows.

![Grouped contribution distribution](../analysis/results/shap/global_shap_distribution.png)

The dependence plot suggests that recorded time above roughly 600 seconds often raises model scores in these data. It is an observed model relationship, neither a universal threshold nor evidence that increasing time causes conversion. Other features and differing trained models can change the contribution.

![Website-time dependence](../analysis/results/shap/website_time_dependence.png)

## Step 5 — Individual prediction explanations

Choose the highest score, lowest score and closest remaining score to the saved classification threshold within reference outer fold 1. Selection uses predictions only and is deterministic under ties; actual labels are inspected after selection. Each explanation uses the same fold-specific model, with a baseline margin of -0.4466 (sigmoid 39.02%). This sigmoid of the baseline is not necessarily the mean predicted probability. The fold's inner-validation threshold is 41.30%.

| Example | Enrollment score | Experimental classification | Observed outcome |
|---|---:|---|---|
| High-scoring | 95.54% | Positive | Converted |
| Low-scoring | 5.05% | Negative | Converted (false negative) |
| Near decision threshold | 41.77% | Positive | Converted |

### High-scoring example

Lead origin contributes +2.079 log-odds; website time contributes +1.367; lead source +0.264; visits -0.217; pages per visit +0.018. Combined with the baseline, the final margin is +3.0644, yielding a score of 95.54%.

![High-scoring example](../analysis/results/shap/shap_waterfall_high.png)

### Low-scoring example

Website visits (-1.057) and recorded time (-1.051) account for the strongest downward contributions. The final margin is -2.9342, yielding 5.05%. The lead actually converted. This explanation identifies model behavior, including a false negative, and highlights why ignoring prospects solely for recorded activity is inappropriate.

![Low-scoring example](../analysis/results/shap/shap_waterfall_low.png)

### Near decision threshold

Website time (+0.337) raises the score while lead origin (-0.207), page views and source reduce it; other contributions are small. Final margin -0.3321 corresponds to 41.77%, just above the classification threshold. Near-threshold records are good candidates for review.

![Boundary example](../analysis/results/shap/shap_waterfall_boundary.png)

Colors show the sign of each margin contribution. Bars are inclusive of the cumulative sum; values are log-odds units rather than direct probability percentage-point changes. The example JSON contains derived results and anonymous labels, without source identities or original record fields. Full local explanations are stored separately.

## Step 6 — Verify exact additivity

| Check | Result |
|---|---|
| Unique OOF leads matched | 9,240 of 9,240 |
| Five preprocessor/model pairs matched | Passed |
| Predicted probabilities match saved OOF scores | Passed |
| Every encoded feature maps exactly once | Passed |
| Largest raw-margin reconstruction error | 0.0000026395 |
| Largest probability reconstruction error | 0.0000003346 |

The final score is reconstructed by summing the baseline and signed feature values and applying the sigmoid. The small residuals come from floating-point arithmetic.

## Step 7 — Connect explanations to Model Lab and lead intelligence

- Global model dashboard: show the five grouped importance values, source dataset, model version, fold coverage and variation.
- Per-lead explanation: display the experimental prediction, threshold, baseline, strongest positive/negative SHAP contributions and a readable waterfall.
- AI assistant: provide faithful summaries of recorded contributions and uncertainty. Use approved structured outputs and do not infer missing values or claim causal effects.
- Retain the explicit rules for SaaS MQL qualification and the operational automation engine. Do not apply the education-trained explanation to incompatible B2B records.

The source is observational and lacks timestamped features. SHAP is a model-specific attribution, affected by correlated features, preprocessing and fold composition. It does not establish causal uplift, channel consent or actual commercial value.

## Step 8 — Reproduce

From the repository project root, after running cleaning and nested cross-validation:

```bash
python analysis/explain_xgboost.py
```

The existing analysis dependencies include XGBoost 3.5.0, used here. No new standalone SHAP dependency is needed.

- [Explainability code](../analysis/explain_xgboost.py)
- [Jupyter notebook](../analysis/explain_xgboost.ipynb)
- [Global/fold importance, anonymous examples, additivity results and figures](../analysis/results/shap/)
- Local full explanations: data/processed/xgboost_oof_shap_explanations.csv, excluded from Git along with original identifiers.

Next step: develop an intent classification model, evaluate its classification performance and separate customer-service language from B2B buying-intent scenarios.
