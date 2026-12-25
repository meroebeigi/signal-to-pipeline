# Phase 2, Step 1 — Olist segmentation and observed lead scoring

**Status:** Two K-means models and four scoring approaches trained and evaluated using the audited Olist datasets. The scoring benchmark predicts an observed record in the released historical files. True lead conversion remains conditional on outcome-coverage evidence.

## 1. Data access and scope

The [Phase 1 audit](phase-1-olist-data-audit.md) established the provenance, join grain and local file hashes for the [Olist marketplace](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and [Olist marketing funnel](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist). Both sources are restricted to noncommercial research in this project. The researcher uses the original audited files through the eligibility guard. Three named derived research contracts authorize exactly these feature builders. The application training, serving, and database feature catalog continue to reject the derived research contracts. The original 90-day conversion contract remains disabled.

No source data, customer or seller identifiers, predictions for individual records, or trained weights are committed. Aggregate results are stored in the private repository. Local model files are stored under the ignored data/processed/olist-research directory. Public artifact release remains subject to rights review.

## 2. Prepare customer and seller segmentation

Use observed purchases from 2017-01-01 through 2018-08-31 that also have a valid recorded customer delivery before 2018-09-01. The purchase and delivery cutoff prevents later activity from entering the snapshot. Join order items to orders on order_id, then to the unique shopper mapping and seller master using the audited many-to-one relationships. Verify no item multiplication. The result contains 109,811 items across 96,145 orders.

Aggregate separately at seller_id and customer_unique_id grain. A seller is a marketplace business proxy; a shopper is an individual marketplace customer.

| Feature | Definition |
|---|---|
| Recency | Days from latest observed purchase to cutoff |
| Frequency | Number of distinct orders in the observation period |
| Monetary | Sum of item prices in the source currency units; merchandise value only |

The model excludes entities with no qualifying items. These records are outside the observed cohort, and their absence does not establish inactivity. Log1p reduces right skew, StandardScaler puts features on comparable scales, then K-means fits each population separately. Compare k=2 through 6 on a reproducible sample of up to 3,000 entities using silhouette, and check full-cohort assignment consistency across two initialization seeds using adjusted Rand index (ARI). Select the highest sampled silhouette. The clusters describe the snapshot, with no future outcome validation or estimated revenue uplift.

## 3. Segmentation results

| Population | Included | Outside cohort | Selected k | Silhouette | Seed ARI |
|---|---:|---:|---:|---:|---:|
| Sellers | 2,944 | 151 | 2 | 0.408 | 1.000 |
| Shoppers | 93,040 | 3,056 | 2 | 0.714 | 1.000 |

| Segment | Members | Median recency days | Median distinct orders | Median item value |
|---|---:|---:|---:|---:|
| Seller 0 — relatively recent, high-volume | 1,259 | 16.3 | 29 | 4,025 |
| Seller 1 — relatively less recent, lower-volume | 1,685 | 132.6 | 3 | 286 |
| Shopper 0 — mostly one-order | 90,253 | 221.1 | 1 | 86.90 |
| Shopper 1 — repeat/higher-value | 2,787 | 201.0 | 2 | 182.88 |

Seller 0 suggests an account-management or cross-sell hypothesis; Seller 1 suggests a re-engagement hypothesis. Shopper 1 is a repeat-purchase research cohort. The shopper split is highly imbalanced and may largely reflect frequency; silhouette and seed stability alone do not prove commercial usefulness. No cluster is assigned a SaaS lifecycle stage or automatically contacted.

![Seller k selection](../analysis/results/v2/olist-models/seller_cluster_selection.png)
![Seller segment profiles](../analysis/results/v2/olist-models/seller_cluster_profiles.png)
![Shopper k selection](../analysis/results/v2/olist-models/customer_cluster_selection.png)
![Shopper segment profiles](../analysis/results/v2/olist-models/customer_cluster_profiles.png)

## 4. Prepare the observed lead-scoring experiment

The funnel sources contain 8,000 seller acquisition leads. Join marketing leads to closed deals one-to-one on mql_id. Exclude one invalid negative-duration outcome. Define the research label as a recorded win timestamp in the released file between first contact and 90 days inclusive. There are 690 records with this event and 7,309 without it. The latter includes 151 late recorded wins and 7,158 leads with no recorded win. Outcome ascertainment is unverified. Accordingly, the model measures the probability of observing a record in this release, and actual losses, SaaS MQL-to-SQL conversion or prospect qualification cannot be inferred. No commercial score is authorized.

Only first-contact origin, landing page, contact weekday and contact month enter the model. Seller IDs, staff IDs, deal-only firmographics, won dates and post-contact commerce are excluded from predictors. Lead IDs are join keys only. No ecommerce history is merged into funnel scoring. Fit categories and frequency threshold on training only. Unknown categories are ignored by encoding and use the train mean in the lookup baseline.

## 5. Chronological training and evaluation

| Cohort | Contacts | Recorded wins 90d |
|---|---:|---:|
| Train through 2018-01-31 | 3,143 | 142 |
| Temporal gap between cohorts | 3,578 | — |
| Test starting 2018-05-02 | 1,278 | 108 |

Every included training label window closes before the test period. The gap prevents future-outcome overlap and the May cohort simulates a later acquisition period. The sharply different early cohort recording prevalence (4.52% versus 8.45% in test) may reflect release coverage, seasonality or channel shift. Hyperparameters are fixed in the script rather than tuned on test. This is a single temporal test, with no validation or uncertainty estimate; model selection for future use would require multiple mature periods.

The four candidate approaches are a smoothed train-only origin/landing-page rule, regularized logistic regression, shallow XGBoost, and a PyTorch 32/16-unit feed-forward network with binary cross-entropy and Adam. A constant train prevalence serves as the fifth reference. No resampling or artificial records are used. The network architecture is chosen because only static categorical contact context exists.

## 6. Scoring results

| Approach | Average precision | ROC AUC | Brier loss | Precision at top 20% | Lift at top 20% |
|---|---:|---:|---:|---:|---:|
| Constant prevalence | 0.085 | 0.500 | 0.079 | 8.45% | 1.00 |
| Smoothed rule | 0.157 | 0.702 | 0.077 | 18.36% | 2.17 |
| Logistic regression | 0.163 | 0.709 | 0.082 | 19.30% | 2.28 |
| XGBoost | 0.140 | 0.598 | 0.084 | 11.04% | 1.31 |
| PyTorch MLP | 0.178 | 0.676 | 0.081 | 17.58% | 2.08 |

Average precision evaluates recorded-event ranking under imbalance. ROC AUC measures ranking across thresholds. Lower Brier loss indicates more accurate probability estimates on this observed label. Top-20% precision uses 256 test slots, with expected allocation across ties at the score boundary. Lift divides precision by test prevalence. Logistic regression gives the strongest top-capacity ranking and ROC AUC, the MLP gives the highest average precision, and the smoothed rule provides the lowest Brier loss. These results cannot establish actual conversion impact. Logistic regression is the tentative research candidate for a capacity-limited ranking, pending independent evaluation and verified outcome capture.

![Precision recall curves](../analysis/results/v2/olist-models/scoring_precision_recall.png)
![Top capacity lift](../analysis/results/v2/olist-models/scoring_lift.png)

## 7. Reproduce and connect to the platform later

Run from the repository root with pandas, NumPy, scikit-learn, matplotlib, XGBoost, joblib and PyTorch installed.

    python analysis/v2/olist_models.py

The pipeline verifies source inputs, builds restricted derived research features, fits models and writes the aggregate reports. The [summary](../analysis/results/v2/olist-models/summary.json) provides cohort sizes and local artifact hashes. The [scoring table](../analysis/results/v2/olist-models/scoring_metrics.csv) contains full-precision results. Segment profiles and model selection CSVs are in the same results folder.

A later private Model Lab may present aggregate segment profiles and benchmark comparisons, with source, cohort, cutoff and limitations. Operational CRM qualification requires authorized B2B SaaS contact and outcome data, verified label coverage, a separately approved feature contract, calibration and evaluation across multiple periods. Neither the active model registry nor application serving is enabled by this step.
