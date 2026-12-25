# Phase 1, Step 2 — UCI Iranian Churn real-data audit

**Status:** Provenance, quality and eligibility assessment complete. Eligible as an independent historical telecom churn research benchmark with a documented three-month planning gap and feature-signature-disjoint evaluation. Operational SaaS retention requires authorized company data. No model was trained during this audit.

## 1. Verify the source, collection and license

UCI describes a random sample from an Iranian telecommunications company's database across twelve months. The publisher specifies that the predictors summarize the first nine months and that the binary churn label describes customer state at the end of month twelve. The three intervening months are the stated planning gap. The source was donated on 2020-04-08. The published file has 3,150 observations and thirteen predictors plus one outcome. [UCI Iranian Churn](https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset).

Attribution: *Iranian Churn* [Dataset]. (2020). UCI Machine Learning Repository. [DOI 10.24432/C5JW3Z](https://doi.org/10.24432/C5JW3Z). The publisher lists [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The license permits sharing and adaptation including commercial reuse with appropriate attribution, license information and indication of modifications. Privacy and deployment rights require separate consideration.

The local ZIP passed integrity checks. Its sole CSV member matched the locally extracted `Customer Churn.csv` byte for byte and matched the previously recorded CSV fingerprint. Its dimensions and label domain agree with UCI's documentation. The audit records local fingerprints for future integrity checks; these are not publisher-supplied signatures.

| Artifact | SHA-256 |
|---|---|
| `source.zip` | `696c3a1812267980751f30d19193a1b430ac4ad76172bb089e664c96813ead66` |
| `Customer Churn.csv` | `90d5fb6bd1630cd4de4b4d28fcf8b4cb92a8f6ab7484605b0799d47386f7dbe1` |

See the [provenance manifest](../analysis/results/v2/iranian-churn-audit/provenance_manifest.json). Only aggregate reports are committed. Raw files stay local.

## 2. Establish row grain, outcome and business journey

The publisher describes one row per sampled customer. The released CSV has no anonymous ID column despite the documentation mentioning an anonymous customer ID; it also has no calendar timestamps, monthly snapshots or churn date. Unique customer identity and chronology cannot be independently established from the file. `Churn=1` denotes churn at the end of twelve months, `Churn=0` denotes non-churn at that endpoint. There are no earlier endpoint labels, times to churn, intervention assignments or revenue amounts.

| Period | Meaning |
|---|---|
| Months 1–9 | Aggregate behavior and customer attributes |
| End of month 9 | Intended prediction cutoff and retention planning point |
| Months 10–12 | Publisher-defined planning gap |
| End of month 12 | Binary observed churn status |

This supports a fixed-horizon research task. It cannot determine the day an individual will churn or prove that a particular retention intervention prevents churn. The stated time boundary is supported by publisher documentation, but the released aggregates do not independently establish each field's calculation timestamp.

## 3. Profile data quality and class balance

| Metric | Result |
|---|---:|
| Customer observations | 3,150 |
| Predictors | 13 |
| Churn | 495 (15.7143%) |
| Non-churn | 2,655 (84.2857%) |
| Parsed missing cells | 0 |
| Negative numeric cells | 0 |
| Exact repeated rows after first occurrence | 300 |
| Rows in repeated-record groups | 465 |
| Repeated positive rows after first occurrence | 49 |
| Exact-row deduplicated sensitivity cohort | 2,850 (446 churn, 15.6491%) |

Rows may repeat because separate customers have identical aggregated characteristics or because the source contains duplicate records. The file lacks a reliable identity key. Retain the original observations, report duplicate sensitivity and keep identical feature signatures within one evaluation partition. Do not equate exact-row deduplication to unique-customer deduplication. Label imbalance requires evaluation beyond accuracy: an always-non-churn prediction achieves about 84.29% accuracy but zero churn recall. [Audit summary](../analysis/results/v2/iranian-churn-audit/audit_summary.json).

### Feature-level checks and cleaning decisions

| Feature group | Findings and treatment |
|---|---|
| Call Failure, Frequency of use, Frequency of SMS, Distinct Called Numbers | Nonnegative counts. 120 rows have more distinct called numbers than recorded call frequency; preserve and flag for investigation, because the exact counting definitions are incomplete. |
| Seconds of Use | Nonnegative; no observations with zero calls and positive seconds or positive calls and zero seconds. |
| Subscription Length | 3–47 months; this is customer tenure and can exceed the nine-month observation window. |
| Charge Amount | Publisher documents an ordinal code from 0 to 9, but seven rows contain 10. Keep raw values and encode 10 as an out-of-documentation category for the baseline, with sensitivity to treating it as unknown. Do not interpret ordinal codes as currency. |
| Complains, Tariff Plan, Status | Documented valid codes only. Strong outcome associations still warrant point-in-time checks. |
| Age Group and Age | Five age groups correspond one-to-one with five age values (15, 25, 30, 45, 55). They are redundant and the exact-age field is not separately explained by UCI. Exclude both from the conservative baseline and evaluate demographic sensitivity only if justified. |
| Customer Value | Nonnegative, 132 zero values. Calculation is unspecified, so exclude from primary model pending formula and timing verification. It is not verified monetary revenue or CLV. |

[Column quality and distributions](../analysis/results/v2/iranian-churn-audit/column_quality.csv) includes ranges, zero and missing counts for all 14 fields.

## 4. Evaluate signals and define leakage-safe feature contracts

The source's planned cutoff supports prior activity and tenure fields as plausible month-nine predictors. Conservatively exclude ambiguous status/derived and demographic fields. Keep outcome separate from feature transforms. No model performance is claimed from the descriptive comparisons below.

| Contract | Included features | Decision |
|---|---|---|
| Conservative baseline (9 inputs) | Call Failure, Complains, Subscription Length, Charge Amount, Seconds of Use, Frequency of use, Frequency of SMS, Distinct Called Numbers, Tariff Plan | Eligible for independent historical churn prediction under the publisher's documented cutoff; inspect seven out-of-range charge codes and 120 call-count inconsistencies. |
| Status sensitivity (10 inputs) | Nine baseline inputs plus Status | Conditional: inactive status is measured prior to outcome per general publisher schedule but may reflect existing cancellation or near-churn. Establish its meaning and cutoff before a prospective deployment claim. |
| Age / Age Group sensitivity | At most one demographic representation | Separate fairness and robustness analysis only if justified. |
| Customer Value | Derived value | Excluded from primary inputs until formula and date availability are documented. |
| Churn | Month-12 label | Target only. |

### Descriptive retention indicators

| Group | Observations | Churned | Churn rate |
|---|---:|---:|---:|
| Complaints recorded | 241 | 200 | 82.99% |
| No complaint | 2,909 | 295 | 10.14% |
| Active status (1) | 2,368 | 125 | 5.28% |
| Inactive status (2) | 782 | 370 | 47.31% |
| Pay as you go (1) | 2,905 | 489 | 16.83% |
| Contractual plan (2) | 245 | 6 | 2.45% |
| Lowest charge code (0) | 1,768 | 421 | 23.81% |

Complaint history, inactive status and pay-as-you-go tariff correlate with greater observed endpoint churn. These are associations within a historical sample. Different group sizes, customer characteristics and preexisting inactivity limit direct comparisons. Treat complaint history as a plausible aggregate risk signal, not proof that complaints cause churn or that interventions improve retention. Very small charge and tariff subgroups require uncertainty reporting. [Segment churn rates](../analysis/results/v2/iranian-churn-audit/segment_churn.csv).

## 5. Specify evaluation and assess conflicting signatures

| Feature signature | Distinct groups | Repeated rows after first | Groups with conflicting outcomes | Rows in conflicting groups |
|---|---:|---:|---:|---:|
| All 13 inputs (diagnostic) | 2,836 | 314 | 14 | 64 |
| Conservative 9 inputs | 2,785 | 365 | 18 | 116 |
| Conservative plus Status | 2,798 | 352 | 18 | 92 |

Identical input profiles with both churn outcomes illustrate feature uncertainty. Preserve conflicting labels and group equivalent input profiles into the same partition. The report uses raw feature signatures; future splits should use a common deterministic normalized baseline signature (including the selected handling of charge category 10) to prevent equivalent model inputs leaking across partitions for the primary and status sensitivity comparisons. The dataset has no customer IDs or exact calendar dates, so this is signature-disjoint validation, not verified entity-disjoint or chronological validation. [Signature diagnostics](../analysis/results/v2/iranian-churn-audit/feature_signature_quality.csv).

Proposed model evaluation: hold out approximately 20% using stratified group splitting, then use stratified group cross-validation within development data. Use the same frozen partitions for logistic regression, random forest, XGBoost and optional tabular PyTorch comparison. Fit transformers, any class weights or resampling, calibration and decision thresholds without test data. Report PR-AUC, ROC-AUC, recall, precision, F1, Brier score, calibration and precision/lift at a retention-team capacity (e.g. top 10%); provide fold variation and a prevalence baseline. Threshold selection and any retention cost assumptions must be explicit. Compare results with exact-row deduplication and the status exclusion. No chronological test or survival model is justified by this file's lack of timestamps. Confirm external generalization on a separate authorized customer dataset.

## 6. Eligibility for Signal to Pipeline 2.0

| Module | Decision |
|---|---|
| Telecom churn model (logistic regression, random forest, XGBoost, optional MLP) | Eligible independent research benchmark with conservative inputs and signature-disjoint evaluation. |
| SHAP and Model Lab | Eligible after training; describe associative explanations and source-specific calibration. |
| Customer health segmentation | Eligible descriptive telecom research using historical features; not validated SaaS customer health. |
| Retention priority queue | Eligible for retrospective ranking demonstration using predicted probabilities once evaluated, with no external outreach or claimed savings. |
| Revenue forecasting, CLV or renewal revenue | Unsupported; target is telecom churn status and value/charge fields do not establish money or contract renewal. |
| B2B SaaS churn, expansion and real retention workflows | Requires authorized product-usage, billing, account and time-stamped cancellation/renewal outcomes. |
| Sequential learning, survival analysis | Unsupported without actual time-series and event timing. |

Keep this source in a separate historical telecom context. No joins to unrelated Olist, Bank Marketing or Online Shoppers records. No operational contacts or retention treatment data are supplied. License allows attributed use, but public artifact scope and privacy require review prior to release.

## 7. Reproduce

Run `python analysis/v2/audit_iranian_churn.py` from the repository root with pandas, `data/raw/iranian-churn/source.zip` and untouched `data/raw/iranian-churn/Customer Churn.csv`. The [implementation](../analysis/v2/audit_iranian_churn.py) verifies the archive and extracted CSV, validates target and schema, and writes five aggregate reports under `analysis/results/v2/iranian-churn-audit/`. The [dataset registry](../data/dataset-registry-v2.json) records the source fingerprint and benchmark restrictions. KKBox access and terms, authorized business data and executable eligibility enforcement remain pending.
