# Phase 1, Step 2 — UCI Online Shoppers real-data audit

**Status:** Provenance, data quality and eligibility assessment complete. Eligible as an independent historical retail session purchase benchmark. Arrival-context prediction may be evaluated with a group-disjoint protocol. Live session prediction is conditional on event-time data and feature availability. No 2.0 models have been trained.

## 1. Verify the source and license

UCI describes a one-year collection of 12,330 real retail web sessions, sampled so each session corresponds to a different visitor. The published target records whether a session ended with shopping. The dataset was donated on 2018-08-30, and the repository documents 17 input fields and one outcome. Exact collection dates, store identity, visitor IDs, session IDs, transaction IDs and timestamps are absent from this release. The dataset's sampling design is publisher-reported and cannot be independently tested for user uniqueness from the released fields. [Official UCI dataset](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset).

Attribution: Sakar, C. & Kastro, Y. (2018). *Online Shoppers Purchasing Intention Dataset* [Dataset]. UCI Machine Learning Repository. [DOI 10.24432/C5F88Q](https://doi.org/10.24432/C5F88Q). The publisher lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), allowing attributed reuse including commercial reuse, with license information and indication of modifications. Privacy and deployment rights remain a separate assessment.

The local source ZIP contains only `online_shoppers_intention.csv`. Its integrity check passed, the locally extracted CSV matched the ZIP member byte for byte, and the schema, class totals and row count agree with the official documentation. The first audit records the local archive and CSV SHA-256 fingerprints for future reproducibility. These are local integrity fingerprints, not publisher-supplied signatures.

| Artifact | SHA-256 |
|---|---|
| `source.zip` | `2972e6184d3ad7beaaa831d9fc2b059dc3ee29df69d1ec593c466a5cd8485d14` |
| `online_shoppers_intention.csv` | `b3055ee355f59134d851d32641183cb4a8b45def7124d2f50442a042f358e0d9` |

See the [provenance manifest](../analysis/results/v2/online-shoppers-audit/provenance_manifest.json). Raw records stay local and aggregate evidence is stored in the private project repository.

## 2. Establish row grain and target

Each row represents one sampled e-commerce session. The Boolean `Revenue` field means the binary purchase outcome: True means purchase observed during the session; False means no recorded purchase in that session. There is no monetary revenue field or follow-up outcome. No purchase-amount, lead, account, campaign, CRM or partner join key is published.

| Metric | Value |
|---|---:|
| Sessions | 12,330 |
| Input features | 17 |
| Purchasing sessions | 1,908 |
| Non-purchasing sessions | 10,422 |
| Purchase rate | 15.4745% |
| Parsed missing cells | 0 |
| Exact repeated rows after first occurrence | 125 |
| Rows in repeated-record groups | 201 |
| Repeated positive rows after first occurrence | 0 |

Identical records can describe separate visitors with identical summarized activities. Preserve the raw rows and compare a deduplicated sensitivity cohort (12,205 rows, 1,908 purchases, approximately 15.63%) without claiming it is a deduplicated user population. Keep identical input signatures in the same model partition. See the [audit summary](../analysis/results/v2/online-shoppers-audit/audit_summary.json).

## 3. Inspect the schema and ranges

| Group | Fields | Cleaning contract |
|---|---|---|
| Page visits | Administrative, Informational, ProductRelated | Nonnegative counts; retain genuine zero values. |
| Page durations | Administrative_Duration, Informational_Duration, ProductRelated_Duration | Nonnegative session totals; preserve zero-duration visits and examine long tails. |
| Analytics | BounceRates, ExitRates, PageValues | Rates within [0,1]; PageValues nonnegative. Exclude from conservative prediction due to timing concerns. |
| Calendar | Month, Weekend, SpecialDay | Treat month as category or known cyclical calendar; SpecialDay derives from calendar/holiday context and requires point-in-time verification. |
| Technology and geography | OperatingSystems, Browser, Region, TrafficType | Integer-coded categories; do not treat code magnitudes as continuous or infer unnamed locations/channels. |
| Visitor status | VisitorType | Retain New_Visitor, Returning_Visitor and Other categories. |
| Outcome | Revenue | Boolean target, never a feature. |

No negative page count/duration, fractional page count, out-of-range rate or SpecialDay value, or negative PageValues was observed. Six sessions have zero total page counts and 720 have zero total page duration. All three page categories have zero rows with zero count and positive duration. Positive counts with zero duration appear in 135 administrative, 226 informational and 717 product-related observations. Such rows may reflect timing instrumentation rather than invalid visits. They should remain flagged and retained for sensitivity checks. BounceRates exceeds ExitRates in 175 sessions. These are distinct aggregate metrics, so their relative ordering is a diagnostic rather than an invalidity rule. Do not force one equal to the other. Product-related duration ranges from zero to 63,973.522230 in source units and visits reach 705 pages. Inspect extreme sessions, retain the original data and fit optional robust transforms on training observations only. [Column profiles](../analysis/results/v2/online-shoppers-audit/column_quality.csv), [categorical distributions](../analysis/results/v2/online-shoppers-audit/category_counts.csv), [page consistency](../analysis/results/v2/online-shoppers-audit/page_consistency.csv).

## 4. Define leakage-safe feature contracts

The publisher explains that page counts and durations are updated as visitors interact with pages. The supplied table contains session summaries without intermediate event times or an as-of snapshot cutoff. Its `PageValues` feature derives from transaction-associated page values. `BounceRates` and `ExitRates` are also aggregated analytics metrics whose computation windows are unavailable. The audit therefore separates historical classification from prospective availability.

| Contract | Inputs | Eligibility |
|---|---|---|
| Arrival-context baseline | Month, Weekend, OperatingSystems, Browser, Region, TrafficType, VisitorType, SpecialDay | Eligible as a research baseline conditional on these values being known on arrival; confirm capture timing and exclude fields without an appropriate collection basis in production. |
| Session-summary classifier | The eight context fields and six page-count/duration fields | Eligible for retrospective session classification. Can compare model methods without outcome-derived analytics, but cannot demonstrate early-session prediction from this file. |
| Live in-session prediction | Page counts and durations observed only before explicit prediction time, plus authorized arrival context | Requires event timestamps and reconstructable snapshots, prediction horizon, and purchase time. Not currently supported by the released file. |
| Analytics sensitivity experiment | BounceRates, ExitRates, PageValues | Excluded from the primary contracts. Allow only an explicitly labeled historical sensitivity experiment; verified strictly prior-period values would be needed to consider live use. |

PageValues is zero for 9,600 sessions, including 370 purchases (3.85% purchase rate). It is positive for 2,730 sessions, including 1,538 purchases (56.34%). This strong association illustrates the potential for outcome-related leakage and does not prove that the values are available before purchase. Keep all three analytics fields out of the primary model and do not claim a session-summary classifier predicts purchases early enough to trigger an intervention.

## 5. Design evaluation and assess response variation

No reliable exact dates, row order guarantee, session IDs or visitor IDs are present. A true chronological or independently validated customer-disjoint split cannot be constructed. Use a held-out stratified group partition and `StratifiedGroupKFold` within the development set, grouping by the active allowed input signature for the particular experiment. Groups are identical feature vectors, not confirmed users. For a fair comparison within a contract, use the same held-out split for all models, fit all preprocessing on development folds only and retain imbalanced original validation/test distributions. Report PR-AUC, ROC-AUC, precision, recall, top-k lift, Brier score and calibration against a prevalence baseline. Run a separately labeled month-based sensitivity experiment with month groups held out, not a purported temporal train/test split. Fit categories on training and handle unseen values. Do not tune on test results.

| Feature contract | Distinct signatures | Repeated rows after first | Conflicting-outcome signatures |
|---|---:|---:|---:|
| All 17 inputs (diagnostic only) | 12,205 | 125 | 0 |
| Session summary without analytics (14) | 12,199 | 131 | 0 |
| Arrival context only (8) | 4,745 | 7,585 | 744 |

Arrival context contains 5,676 rows in signatures associated with both purchase and non-purchase. Identical arrival characteristics do not uniquely identify users and cannot determine individual outcomes. Preserve both outcomes and enforce signature-disjoint evaluation. [Feature-signature report](../analysis/results/v2/online-shoppers-audit/feature_signature_quality.csv).

| Segment | Sessions | Purchase rate |
|---|---:|---:|
| New visitors | 1,694 | 24.91% |
| Returning visitors | 10,551 | 13.93% |
| Other visitor type | 85 | 18.82% |
| February | 184 | 1.63% |
| May | 3,364 | 10.85% |
| November | 2,998 | 25.35% |
| December | 1,727 | 12.51% |

January and April are absent from the source month field. These are observations available in the sample, and absent months must not be interpreted as zero site sessions. Differences by month or visitor category are descriptive associations, not causal evidence. Small traffic-type groups (some one row) cannot establish reliable group rates. [Segment response counts](../analysis/results/v2/online-shoppers-audit/segment_response.csv).

## 6. Platform eligibility

| Module | Decision |
|---|---|
| Purchase-intention classification | Eligible independent retail historical benchmark with contracts above. |
| Logistic regression, XGBoost, PyTorch MLP and SHAP | Eligible for later comparison within a fixed contract and signature-disjoint split; use SHAP as model association, not causal explanation. |
| Behavioral segmentation | Eligible descriptive session clusters excluding target and suspect analytics from primary clustering; no account or customer clustering claims. |
| Marketing analytics | Eligible aggregate session counts, purchase proportion and anonymous traffic-category comparisons. Revenue, CAC, ROAS and campaign attribution unsupported. |
| Real-time website intent | Conditional on authorized event-level histories and point-in-time feature snapshots. |
| Sequential deep learning | Current file lacks actual ordered click events, so no LSTM/GRU sequence reconstruction; a tabular neural network is supported. |
| B2B SaaS lead score, ABM, text intent, churn, CRM enrichment | Unsupported by this dataset's labels and row grain. |
| Operational outreach or automation | Ineligible; no live identities, consent, account context or authorization. |

Keep this source separate from Olist, Bank Marketing and other benchmarks and do not infer cross-source joins. CC BY 4.0 permits attributed reuse, subject to the applicable terms; separately review privacy and scope before public artifact release. Operational modeling requires authorized business data.

## 7. Reproduce and track the audit

Run `python analysis/v2/audit_online_shoppers.py` from the repository root with pandas, `data/raw/online-shoppers/source.zip` and its unchanged extracted CSV. The [audit implementation](../analysis/v2/audit_online_shoppers.py) verifies the archive, validates schema and target, calculates quality checks and writes seven aggregate reports to `analysis/results/v2/online-shoppers-audit/`. Both raw files remain unmodified. The [dataset registry](../data/dataset-registry-v2.json) records the source fingerprint and benchmark restrictions. The Iranian Churn and KKBox audits and executable eligibility enforcement remain pending.
