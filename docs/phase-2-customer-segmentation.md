# Phase 2 — Step 2: Customer segmentation with K-means

## Objective

Group similar prospects so Marketing and Sales can tailor campaigns and review audiences. Fit two independent unsupervised models. The account model describes B2B company size using the Kaggle CRM dataset; the engagement model describes recorded website activity using the X Education lead dataset. The datasets represent different populations and their records are never joined by invented identities.

## Step 1 — Select inputs

| Model | Dataset | Records | Clustering features |
|---|---|---:|---|
| Account size | Cleaned Maven/Kaggle CRM account table | 85 | Number of employees; annual company revenue (millions of USD) |
| Lead engagement | Cleaned Kaggle X Education leads | 9,240 | Total website visits; total time on website in seconds; page views per visit |

Account sector and the education lead conversion label are used only to profile the resulting groups. Company/contact IDs, marketing source, conversion outcomes, suppression flags and deal revenue are excluded from cluster fitting. Account size is fitted at company grain, giving each company equal weight. The separate UCI retail dataset is reserved for an optional supervised benchmark.

## Step 2 — Prepare numerical features

1. Preserve original values and identity columns in local cleaned tables. Check unique IDs, non-negative finite observed feature values and at least one observation for each feature.
2. Fit median imputation. Lead visits and page views each have 137 missing entries; genuine zeros remain zero. Both account features are complete.
3. Apply log1p (log(1 + x)) to reduce skew while supporting zeros.
4. Standardize transformed features to mean zero and unit variance so revenue and activity scales do not dominate merely because of their units.
5. Store fitted transformations with K-means as a reusable scikit-learn Pipeline.

These descriptive models fit all available records. A future supervised model must refit preprocessing/clustering on its training partition before using segment assignments as model features.

## Step 3 — Train and select K-means

K-means assigns each observation to the nearest cluster center in standardized feature space, updates centers to the mean of their assigned points and repeats until the within-cluster distances stabilize.

Compare k=2,3,4,5,6, using 20 initializations with random seed 42. Compute inertia (sum of squared within-cluster distances), silhouette score (separation and cohesion; higher is better) and adjusted Rand index (ARI) across three additional seeds, 7, 19 and 73. Silhouette uses all 85 accounts and the same fixed 2,500-lead sample for every candidate. ARI compares the complete cluster assignments against the seed-42 solution, with 1.0 indicating identical partitions up to label permutation.

Selection rule: maximize silhouette among solutions with every cluster containing at least 5% of the dataset. The minimum size is a project-specific audience-size heuristic. Inertia is shown as an elbow diagnostic, as it generally declines with larger k. These are exploratory in-sample measures, not independent validation or predictive accuracy.

| Model | Selected k | Silhouette | Mean seed ARI | Smallest share |
|---|---:|---:|---:|---:|
| Account size | 3 | 0.541 | 1.000 | 8.24% |
| Lead engagement | 2 | 0.728 | 1.000 | 23.82% |

![Account model selection](../analysis/results/segmentation/account_size_selection.png)

![Lead model selection](../analysis/results/segmentation/lead_engagement_selection.png)

Full candidate metrics: [Account size](../analysis/results/segmentation/account_size_model_selection.csv), [Lead engagement](../analysis/results/segmentation/lead_engagement_model_selection.csv).

## Step 4 — Interpret B2B company-size segments

The clusters are named by the order of the mean standardized cluster centers; each segment is relative to this particular company dataset.

| Segment | Companies | Share | Median employees | Median annual revenue (USD millions) |
|---|---:|---:|---:|---:|
| Smaller accounts | 7 | 8.24% | 142 | 52.50 |
| Mid-sized accounts | 39 | 45.88% | 1,299 | 647.18 |
| Larger accounts | 39 | 45.88% | 6,472 | 2,819.50 |

![Account segments](../analysis/results/segmentation/account_size_composition.png)

![Account PCA projection](../analysis/results/segmentation/account_size_clusters.png)

PCA is for display, not cluster fitting. For the two-dimensional account input, both principal components are shown.

Possible marketing actions (hypotheses to validate):
- Smaller accounts: simpler onboarding materials and self-service product education.
- Mid-sized accounts: targeted industry use cases and team adoption guidance.
- Larger accounts: account-based campaigns, stakeholder-specific materials and tailored product demonstrations.

The dataset represents a fictional historical hardware business and has only seven companies in the smallest segment, so these labels are exploratory and do not establish general SaaS thresholds.

## Step 5 — Interpret lead engagement segments

| Segment | Leads | Share | Median visits | Median website time | Median pages/visit | Observed conversion |
|---|---:|---:|---:|---:|---:|---:|
| Lower recorded engagement | 2,201 | 23.82% | 0 | 0 s | 0 | 41.62% (916) |
| Higher recorded engagement | 7,039 | 76.18% | 4 | 405 s | 3 | 37.58% (2,645) |

![Lead segments](../analysis/results/segmentation/lead_engagement_composition.png)

![Lead PCA projection](../analysis/results/segmentation/lead_engagement_clusters.png)

Many lead observations have identical visit/time/page-view values; 2,189 of the 2,201 lower-activity records show zero visits and overlap in the projection. The silhouette is driven substantially by this activity/no-recorded-activity distinction.

![Observed conversion by segment](../analysis/results/segmentation/lead_conversion_by_segment.png)

Lower recorded engagement has a higher observed enrollment conversion rate than higher engagement (41.62% versus 37.58%). The conversion target did not influence cluster assignment. This is a descriptive, in-sample association and may reflect alternate acquisition paths or incomplete website tracking. Do not equate recorded activity with customer intent. Use both groups for audience personalization and let the separately evaluated conversion model handle prioritization.

Possible campaigns:
- Lower recorded engagement: check source and data completeness; offer introductory or context-appropriate material; test before allocating outreach budget.
- Higher recorded engagement: personalize content around observed interactions and ask about product needs where appropriate.

## Step 6 — Connect to the platform

| Platform feature | Proposed integration |
|---|---|
| Customer Segments | Display versioned account-size/engagement labels, size and aggregate characteristics for the matching data scope |
| Lead management | Retrieve fitted model predictions for compatible source features |
| AI workspace | Include descriptive segment context alongside permitted profile data and approved product facts |
| Automation | Use segment for message selection, subject to eligibility and human review; qualification remains governed by the explicit rule engine |
| Analytics | Display segment distribution and source-specific conversion; never combine independently sourced customers |

The operational fictional SaaS environment currently uses explicit segment tags; its company data may fall outside the training population and its activity fields may not match the education source. Apply fitted models only if schema, units and population compatibility are established. Segment group assignment does not alone trigger MQL.

## Step 7 — Reproduce and reuse

From the repository root, install [analysis dependencies](../analysis/requirements.txt), run the cleaning pipeline if needed, then execute:

```bash
python analysis/prepare_and_explore.py
python analysis/customer_segmentation.py
```

Artifacts:
- [Training code](../analysis/customer_segmentation.py)
- [Jupyter notebook](../analysis/customer_segmentation.ipynb)
- [Aggregate profiles, validation and figures](../analysis/results/segmentation/)
- [Account model](../models/segmentation/account_size_kmeans.joblib) and [lead model](../models/segmentation/lead_engagement_kmeans.joblib)
- Local row-level assignments under data/processed, excluded from Git.

Fitted preprocessing, centroids, feature order, label mapping, model version and scikit-learn version are packaged in each Joblib file. Only load trusted local project artifacts. The training run uses scikit-learn 1.10.0 and fixed random seeds. Recreate models with the same environment for exact serialized artifact compatibility.

Verified: both models load, predict every input row and reproduce saved local assignments; no target or identifier is included in fitting. Counts reconcile to 85 accounts, 9,240 leads and 3,561 education conversions.

Next: define a leakage-conscious supervised train/validation/test protocol and compare lead-scoring baselines with a PyTorch neural network.
