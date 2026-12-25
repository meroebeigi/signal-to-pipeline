# Phase 1, Step 2 — UCI Bank Marketing real-data audit

**Status:** Provenance, quality and eligibility assessment complete. Eligible as an independent historical telephone-campaign response research benchmark subject to the feature and evaluation contract below. No 2.0 models have been trained. Operational use requires authorized business data.

## 1. Provenance and license

The publisher documents observations from Portuguese bank telephone marketing campaigns in which clients were contacted about subscribing to a term deposit. The two full files are in the publisher's date order, May 2008–November 2010. The archive contains two versions and their smaller benchmark samples. The expanded version adds five national economic indicators, omits some original fields and contains fewer examples. Neither edition provides a customer identifier or exact timestamp. [UCI dataset page](https://archive.ics.uci.edu/dataset/222/bank+marketing) and the original archive's variable descriptions establish this scope.

Attribution: Moro, S., Rita, P., & Cortez, P. (2014). *Bank Marketing* [Dataset]. UCI Machine Learning Repository. [doi:10.24432/C5K306](https://doi.org/10.24432/C5K306). The publisher lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), allowing reuse including commercial reuse with appropriate credit, license information and indication of modifications. Privacy and deployment rights remain a separate assessment. Retain the archive documentation's publication references: S. Moro, R. Laureano and P. Cortez, *Using Data Mining for Bank Direct Marketing: An Application of the CRISP-DM Methodology* (2011), [repository](https://hdl.handle.net/1822/14838); S. Moro, P. Cortez and P. Rita, *A Data-Driven Approach to Predict the Success of Bank Telemarketing* (2014), [DOI](https://doi.org/10.1016/j.dss.2014.03.001).

The local source archive matches SHA-256 `e0bf5f5de5b846e2f18e9d90606637267d46dfa260e0f17bb12e605db5efbeb4`. The audit checks the two nested ZIPs, verifies the extracted full CSVs byte-for-byte, and records the hashes of all four CSVs and both variable-description files. The samples are read directly from the archive. [Provenance manifest](../analysis/results/v2/bank-marketing-audit/provenance_manifest.json).

## 2. Select the data edition

| File | Rows | Fields (target included) | Positive | Negative | Positive rate | Exact repeated rows after first |
|---|---:|---:|---:|---:|---:|---:|
| bank-full.csv | 45,211 | 17 | 5,289 | 39,922 | 11.70% | 0 |
| bank-additional-full.csv | 41,188 | 21 | 4,640 | 36,548 | 11.27% | 12 |
| bank.csv | 4,521 | 17 | 521 | 4,000 | 11.52% | 0 |
| bank-additional.csv | 4,119 | 21 | 451 | 3,668 | 10.95% | 0 |

Every row in each small sample matches its own full edition, accounting for multiplicity. Samples therefore cannot serve as independent test datasets. The two editions have different feature definitions and incomplete linkage, so keep them as separate experiments. Choose `bank-full.csv` for the primary baseline, because its row count is larger, it has no exact repeated records and its prior-contact sentinel is internally consistent. The expanded series is suitable for a separate, conditional robustness experiment. [Sample overlap](../analysis/results/v2/bank-marketing-audit/sample_overlap.csv).

## 3. Assess quality and cleaning requirements

All four files have zero parsed null cells and complete binary outcome labels. Literal `unknown` is a documented missing/unknown category, so parsed null counts alone overstate data completeness.

| Field | Bank full unknown count | Additional full unknown count |
|---|---:|---:|
| job | 288 | 330 |
| marital | 0 | 80 |
| education | 1,857 | 1,731 |
| default | 0 | 8,597 |
| housing | 0 | 990 |
| loan | 0 | 990 |
| contact | 13,020 | 0 |
| poutcome | 36,959 | 0 |
| Rows with at least one literal unknown | 37,369 (82.7%) | 10,700 (26.0%) |

Treat unknown categories explicitly, fit encoders on training only and keep them separate from genuine negative values. In bank full `pdays=-1` occurs 36,954 times, with zero preceding-contact-count inconsistencies. In additional full `pdays=999` occurs 39,673 times, including 4,110 rows with positive previous-contact counts. This conflicts with a literal never-contacted interpretation. Preserve the sentinel and previous count separately, and flag the discrepancy for sensitivity experiments. Do not silently convert the sentinel into zero elapsed days. Additional full also includes five age-17 observations; flag for review rather than assuming erroneous records. Negative bank balances (minimum -8,019 euros) may represent overdrafts and should be retained. No negative duration or previous counts, invalid month/day values, or campaign counts below one were observed. Duration is zero on three full and four additional-full rows, all with negative outcome.

The expanded full file has 12 exact repeated rows and no exact full-feature groups with contradictory labels. There is no customer ID, campaign ID or stable event key in either edition. Exact matches may represent different clients. Preserve original rows, record the duplicate concern and compare sensitivity to dropping repeated rows while keeping earliest occurrences. Do not interpret row uniqueness as customer uniqueness or feature equality as identity. [Edition quality](../analysis/results/v2/bank-marketing-audit/edition_quality.csv), [column quality and ranges](../analysis/results/v2/bank-marketing-audit/column_quality.csv), [category counts](../analysis/results/v2/bank-marketing-audit/category_counts.csv).

## 4. Define the marketing response prediction contract

The target `y=yes` means observed term-deposit subscription, while `y=no` records no subscription in the source outcome. Each row is a campaign observation summarized around its last contact. It does not contain a timestamped history of each individual call or an independently verified unique client. The benchmark estimates response propensity immediately before a prospective call, using a conservative profile and prior-campaign feature contract for the historical observations. It cannot establish incremental treatment effects or whether calling someone causes a sale.

| Field group | Eligibility and handling |
|---|---|
| age, job, marital, education, default, housing, loan, balance (bank full only) | Candidate historical profile features, subject to point-in-time availability. Run a restricted-feature sensitivity comparison excluding demographics and financial attributes before considering application. |
| pdays, previous, poutcome | Candidate prior-campaign context; handle the edition-specific sentinel and unknown categories, do not infer identity. |
| duration | Exclude. Realized call duration is unavailable before the call and highly outcome-associated. |
| campaign | Exclude from conservative baseline. Count contains the recorded current contact; it is only admissible in a separate experiment if a pre-call count can be justified without final-contact selection leakage. |
| contact, day, month, day_of_week | Exclude from conservative baseline. Last-contact information can be known for a scheduled call only if timestamp and scheduling semantics support it. |
| emp.var.rate, cons.price.idx, cons.conf.idx, euribor3m, nr.employed | Expanded edition only; exclude from baseline unless publication timing and known-at-call availability can be verified. |
| y | Outcome only; never included among input features. |

The proposed baseline provides a historical benchmark using conditional assumptions about when profile and previous-campaign information was known. The raw dataset lacks point-in-time records to prove those assumptions for each observation. It is not evidence that these fields are available or appropriate in a prospective B2B SaaS pipeline. Document privacy, fairness, consent and authorized access separately for any production model; do not generate or contact prospects from these rows.

## 5. Design chronological evaluation and check drift

Both full editions are ordered by date according to the publisher. Use row-order 60/20/20 train/validation/test blocks. Exact dates and customer IDs are absent, so calendar gaps, calendar-boundary validation and customer-disjoint splits cannot be established from the available fields. No chronological ordering is assumed for the random samples. Split before fitting transformation, imputation, balancing, thresholds or models. Reserve the last block as an untouched test set after model selection. Use expanding-window cross-validation within development data and report per-fold prevalence, PR-AUC, ROC-AUC, precision/recall, top-k lift, Brier score and calibration against prevalence and simple rule-based baselines. Do not oversample test or validation.

| Edition | Train positive rate | Validation positive rate | Test positive rate |
|---|---:|---:|---:|
| bank-full.csv | 5.04% (1,367/27,126) | 11.79% (1,066/9,042) | 31.58% (2,856/9,043) |
| bank-additional-full.csv | 4.81% (1,188/24,712) | 11.07% (912/8,238) | 30.83% (2,540/8,238) |

The positive prevalence changes materially across the ordered blocks. A random split would conceal this temporal shift. No exact full records cross the proposed block boundaries. After removing duration, the expanded edition has one validation row and two test rows matching an earlier partition's full remaining features. In the conservative profile/history feature space, the primary edition has 203 validation and 145 test rows matching earlier partitions; the expanded edition has 4,497 and 3,911. These are aggregate collision counts among categorical/numeric signatures, not known repeated customer IDs. Report sensitivity to duplicate/signature overlap, but do not claim customer-disjoint validation or fabricate customer groups. [Chronological blocks](../analysis/results/v2/bank-marketing-audit/chronological_partitions.csv), [partition overlap](../analysis/results/v2/bank-marketing-audit/partition_feature_overlap.csv), [month-of-year response](../analysis/results/v2/bank-marketing-audit/month_of_year_response.csv) (months pool years, so not a time series).

## 6. Platform eligibility

| Platform module | Decision |
|---|---|
| Historical marketing response propensity | Eligible as independent consumer banking benchmark with the conservative feature contract and chronological evaluation. |
| Logistic regression, XGBoost, PyTorch and SHAP | Eligible for later benchmark comparison using the same prospective inputs and data splits. Explanations reflect learned associations, not causal effects. |
| Segmentation | Conditional descriptive research on historical profile and prior-campaign context, with unknown/demographic sensitivity. |
| Campaign dashboard | Eligible for aggregate historical response counts, response rate and class balance; precise campaign timelines, contact-level attribution, CAC, ROI and revenue absent. |
| B2B SaaS lead score, ABM, intent classification, churn, multibrand attribution | Unsupported by this dataset's labels and structure. |
| Live outreach, consent or automated decisions | Operationally ineligible; no live contact identifiers, consent or authorized company context. |

No joins to Olist or unrelated business datasets. Only authorized real company data may support operational workflows. CC BY 4.0 allows attributed release under its terms, but each public artifact still requires privacy and scope review. Aggregate diagnostics are documented in the private project repository; source files remain local.

## 7. Reproduce

Run `python analysis/v2/audit_bank_marketing.py` (pandas required) from the repository root with the registered archive and the two extracted full CSVs in `data/raw/bank-marketing/`. The [audit implementation](../analysis/v2/audit_bank_marketing.py) verifies the archive, checks the data and writes eight aggregate reports under `analysis/results/v2/bank-marketing-audit/`. It does not change source data. The [eligibility registry](../data/dataset-registry-v2.json) now records Bank Marketing as audited. Remaining source audits and executable eligibility enforcement are pending.
