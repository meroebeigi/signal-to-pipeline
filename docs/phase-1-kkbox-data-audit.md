# Phase 1, Step 2 — KKBox provenance, access and eligibility assessment

**Status:** Publisher provenance, public schema, churn definition, access gate and usage terms verified. The file-level quality audit remains blocked by authenticated Kaggle access and acceptance of competition rules. No competition files were downloaded or inspected, and no model was trained. Keep this source excluded from active training and deployment until access and quality validation are complete.

## 1. Verify original provenance

KKBox Group sponsored the WSDM Cup 2018 churn prediction challenge, hosted by Kaggle. The WSDM conference independently identifies KKBox as the provider of the subscription-based music streaming data. The research question is whether a subscriber renews their membership following expiration. Kaggle's current public data page describes historical user transaction and listening activity through March 2017, and its documentation describes listening-log coverage beginning January 2015. These are publisher-stated historical coverage dates and not measured from local records. The challenge is closed and the late-submission control is disabled in the inspected page.

Primary sources: [Kaggle competition](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge), [official data documentation](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge/data), [WSDM 2018 conference workshop](https://www.wsdm-conference.org/2018/workshops.html).

## 2. Verify access and licensing before acquisition

The live public Kaggle data page displays ten files, a total listed size of 8.95 GB, archive and Scala file types, and the license designation **Subject to Competition Rules**. The Data Explorer shows an acceptance gate, requiring sign-in or registration and agreement to the rules before data access. The current browser session was signed out. The project contains no local KKBox directory. The local environment has no Kaggle CLI/package, credential file, token file or relevant credential environment variable available. No account was created and no rules were accepted on behalf of the user. No alternative mirrors or third-party processed copies were acquired.

Section 7 of the [official competition rules](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge/rules) limits access and use following acceptance to the competition, Kaggle forum involvement, academic research and education. It requires protection against access by individuals without the required agreement and restricts onward distribution to nonparticipants. Participation does not convey ownership or a general data license. Section 8 contains separate code-sharing provisions. Its public-code provisions do not grant rights to publish competition data. Thus this project treats KKBox as a potentially permissible restricted academic benchmark only after verified access, terms acceptance and quality audit. Commercial product training/deployment, public artifact release, onward sharing and use by unauthorized recipients remain unavailable without appropriate separate rights. The private GitHub repository contains only public-source descriptions and plans for this assessment. Actual data, derived row-level extracts, trained weights and data-bearing results must not be added without an applicable permission review.

## 3. Record the publisher's current file inventory

| Current visible file | Publisher-documented purpose and grain | Proposed audit focus |
|---|---|---|
| `train.csv.7z` | Original labeled subscriber cohort | Unique `msno` within cohort; binary `is_churn`; class balance |
| `train_v2.csv.7z` | Updated March 2017 churn labels | Same checks; cohort overlap and period mapping |
| `sample_submission_zero.csv.7z` | Original submission template | Subscriber coverage; placeholder values are not ground-truth labels |
| `sample_submission_v2.csv.7z` | Updated April 2017 submission template | Cohort scope and no use as ground-truth outcomes |
| `transactions.csv.7z` | Subscription transaction history reported through 2017-02-28 | Transaction dates, cancellations, renewal periods, price and payment consistency |
| `transactions_v2.csv.7z` | Updated transactions through 2017-03-31 | Same checks and overlap with first edition |
| `user_logs.csv.7z` | Daily user listening aggregates reported through 2017-02-28 | Subscriber/day grain, duration/count ranges, coverage |
| `user_logs_v2.csv.7z` | Updated listening logs through 2017-03-31 | Same checks and updated file overlap |
| `members_v3.csv.7z` | Member attributes; publisher removed the earlier expiration snapshot | Member-key uniqueness, missing members, date validation, demographic range checks |
| `WSDMChurnLabeller.scala` | Publisher's label-generation example | Review date parameters, cancellation handling and cutoff logic before execution |

This inventory comes from the live official data page, not from disk. File sizes, archive bytes, extracted rows, checksums and data-quality metrics are unverified. Earlier member files with an extraction-time expiration snapshot are not the current listed version. The current v3 member file is the only member version planned for audit. Use the actual authorized archive inventory, and verify whether updates append, overlap or replace records before combining them. No source-specific row counts or outcome prevalence are asserted here. [Machine-readable evidence](../analysis/results/v2/kkbox-audit/access_assessment.json).

## 4. Specify churn outcome and prediction cutoff

The sponsor defines churn relative to expiration: an individual reaches the churn outcome when no valid new membership is recorded in the following 30-day period. A cancellation is a transaction action and can be followed by renewal or a change of subscription plan. It is not equivalent to churn. Treat the publisher's original label set as a February 2017 expiry cohort with subsequent outcomes, and the refreshed label set as March 2017 churn data according to the official descriptions. The refreshed submission template targets April 2017 churn; it is an unlabeled prediction cohort. The descriptions use both expiry-month and outcome-month terminology. Confirm exact cohort boundaries against the publisher's label-generator and dated transaction files before evaluating any model.

| Stage | Contract |
|---|---|
| Observation | A declared, historical subscription expiry cohort, with prior transaction and listening data available at the prediction cutoff |
| Prediction time | Define a specific pre-renewal cutoff at or before the expiry being predicted. Document advance notice window consistently. |
| Target window | A valid renewal within 30 days after the relevant expiration; no valid renewal gives the churn label only with complete follow-up. |
| Censoring | Missing subsequent observation or ambiguous expiry must remain unknown until coverage and cancellation logic are verified. |
| Join identifier | `msno` identifies a subscriber within the authorized data context, not a feature and not a link to any unrelated dataset. |
| Evaluation cohort | Use earlier fully labeled periods for training, later fully observed labeled periods for validation/test; submission templates contain identifiers and placeholders rather than observed test outcomes. |

At each cutoff, only transaction and log events available at that cutoff can contribute features. Future transactions may be needed to establish an outcome, but must be excluded from prediction features for the earlier observation. Validate expiration computations after cancellation and plan changes using sponsor definitions. Do not equate any fixed file's last event date with proof of complete outcome coverage.

## 5. Prepare the real file-level quality audit (pending)

The planned audit is deliberately design-level until files are authorized. Given the public archive listing is 8.95 GB and expanded size is unknown, plan for local free space and query files in chunks or through DuckDB/Polars rather than loading all tables into memory. Start with small label, member and transaction archives. Obtain official files only, preserve originals under the already ignored `data/raw/kkbox` path, record authorized acquisition date, competition source, file names and SHA-256, verify every archive and extracted member, and use only read-only aggregate diagnostics. Keep subscriber identifiers and data-bearing diagnostics local until permitted sharing is verified. Install a supported 7z reader if necessary after access is available.

| Audit stage | Checks to execute on actual rows | Current evidence |
|---|---|---|
| Archive and schema | Bytes, archive integrity, extracted member match, field names/types and per-file hashes | Pending, no files accessible |
| Label quality | Record counts, null keys, duplicates, conflicting labels by subscriber/cohort, churn rate | Pending |
| Member quality | Unique subscriber keys, missing member coverage, registration dates, categorical domains, age distribution and outliers | Publisher flags missing member coverage and implausible age values; counts pending |
| Transactions | Valid binary flags, date parsing, expiry versus transaction sequence, paid amount/currency and plan duration, duplicate and overlapping updates | Pending |
| Listening history | Check `(msno,date)` candidate grain, duplicates, nonnegative listening aggregates, missing days and time coverage | Pending |
| Relationships | Verify subscriber-key overlap, member coverage, label/submission overlap and one-to-many joins; aggregate transactions/logs before merging | Pending |
| Temporal integrity | Dates relative to cutoff, complete 30-day follow-up, prior expiry adjustments and label-generator consistency | Pending |
| Benchmark cohort | Document fully observed labeled cohorts, class imbalance, censoring, repeated subscribers and split overlap | Pending |

No automatically imputed values, deleted records, computed statistics or trained performance are presented as observed results. Once authenticated access is available, implement the read-only quality script against confirmed file schemas with bounded-memory execution and update this document, the verification evidence and registry. Until that occurs, the source remains deny-listed for training.

## 6. Proposed feature and evaluation contract

| Feature group | Planned eligibility once quality checks pass |
|---|---|
| Earlier renewals and plan history | Candidate subscription tenure, prior expiry, renewal cadence, plan length, cancellation history, previous payment amount and auto-renew setting if recorded before cutoff. |
| Earlier listening activity | Candidate active days, time since latest activity, listening duration, content-count aggregates and changes across historical windows; investigate missing logs separately from true inactivity. |
| Member registration context | Candidate tenure from known registration date and approved registration categories. Age, city and gender require a restricted-feature sensitivity and privacy review; age outliers are documented by sponsor. |
| Future renewals, cancellations or listening | Excluded from prediction features when recorded after cutoff. |
| Extraction-time membership expiry snapshot | Excluded, and sponsor removed the field from current member v3. Use only historically available transaction information. |
| Subscriber ID, test placeholders and outcome | Join or evaluation only; never prediction inputs. |

Use a historical cutoff per cohort and ensure full outcome observation. Compare logistic regression, XGBoost and an optional tabular neural network against prevalence and simple renewal-history baselines. If actual sequential logs support it, a later research experiment may evaluate GRU recurrence on verified prior windows. Use temporal development/holdout splits and document overlap of subscribers across periods; use a subscriber-disjoint sensitivity benchmark, fit imputers/models/calibration only on development data and report per-period outcomes, PR-AUC, ROC-AUC, log loss, calibration and precision/lift at a reviewed retention capacity. The competition's submission templates do not support local performance evaluation. No result or model comparison is currently available.

## 7. Eligibility decision for the platform

| Module | Current decision |
|---|---|
| Subscription churn prediction | Conditional future restricted academic benchmark once authorized and quality-audited |
| Engagement/retention segmentation | Conditional descriptive research, subject to same access and source checks |
| Sequential behavioral model | Conditional on actual daily log structure, chronological coverage and rights |
| Historical retention ranking | Conditional on eligible validation; no operational subscriber outreach |
| Commercial B2B SaaS churn or live CRM training | Ineligible under current project and rights status; needs authorized company data |
| Public demo, raw or derived data distribution and released model artifacts | Not approved; review appropriate written permission separately |

The [source registry](../data/dataset-registry-v2.json) now records verified public provenance and usage terms with the remaining access and quality blocker. Iranian Churn remains an independently audited historical telecom alternative for Phase 2, permitting the project to continue without synthetic substitutes. KKBox is optional within the revised roadmap. Phase 1's overall source-audit checkpoint remains open until the approved source set is resolved. No assessment of other company-specific data rights is implied.

## 8. Resolve access

Sign in to Kaggle and review the [competition rules](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge/rules). If eligible and willing to accept the terms, use the authorized account's official [Data page](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge/data) to obtain the files for the restricted education/research workflow. If the closed competition no longer permits access or acceptance for the account, ask Kaggle or the sponsor for permission. Inform the project maintainer once authorized official files are available locally so that the blocked file-level audit can be completed. Do not send access credentials in chat.
