# Phase 1, Step 2 — KKBox real-data provenance, quality and eligibility audit

**Status:** All ten authorized official ZIP members have been extracted and verified. All nine CSV tables have completed file-level quality, relationship, chronology and edition assessments. Eligibility is conditional restricted academic research with verified cutoff and data-quality handling.

## 1. Verify provenance, access and usage terms

KKBox Group provided historical subscription and listening activity for the WSDM Cup 2018 churn prediction challenge hosted by Kaggle. The WSDM conference independently identifies KKBox as the provider. The sponsor describes historical listening and transaction data and a prediction problem based on valid subscription renewal following expiration. [Official competition](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge), [data documentation](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge/data), [WSDM workshop](https://www.wsdm-conference.org/2018/workshops.html).

The initial assessment found a sign-in and rule-acceptance gate. The project owner subsequently reported accepting the competition rules. An authenticated Chrome session showed the enabled download and data explorer without the acceptance gate. The official download was completed directly from that session. The downloaded ZIP is `kkbox-churn-prediction-challenge.zip`, 8,953,290,156 bytes. Its recorded SHA-256 is `b9c3ec4fa5a44b91e71267f44f0988a372853750e3248f17dd943e82b3ae6543`. All ten outer ZIP members passed CRC verification during extraction. All nine nested 7z CSVs were successfully extracted, and local SHA-256 hashes were recorded for all archive members and CSV files. These are locally measured reproducibility fingerprints. The original archive is retained in the user's Downloads folder and the source members/CSV files remain in the ignored `data/raw/kkbox` directory. The extracted original listening history alone is 30,514,081,415 bytes.

Kaggle labels the data **Subject to Competition Rules**. Section 7 of the [official rules](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge/rules) permits academic research and education after acceptance and restricts onward access and redistribution. Section 8 addresses code separately. Treat KKBox as a restricted academic benchmark, with no established right for commercial operational training or public release of underlying data, model weights or derived data-bearing artifacts. The private project repository includes the audit implementation, source metadata, aggregate statistical diagnostics and eligibility conditions. No subscriber identifiers, raw records, source archive, sponsor code or trained artifacts are shared. Public portfolio or other external release of data-bearing artifacts requires separate review.

## 2. Profile every official table

The ZIP includes nine CSV archives and the sponsor's Scala example. `msno` is a within-source subscriber identifier. The four cohort files have one row per listed subscriber. Submission templates contain placeholder predictions, while the two training files contain ground-truth binary labels. Transaction rows are event records, and listening records describe daily subscriber aggregates. Member v3 is a subscriber lookup table with no expiration snapshot field.

| CSV | Rows | Fields | Missing cells | Distinct subscriber IDs | Repeated key rows after first | Exact repeated rows |
|---|---:|---:|---:|---:|---:|---:|
| `train.csv` | 992,931 | 2 | 0 | 992,931 | 0 | 0 |
| `train_v2.csv` | 970,960 | 2 | 0 | 970,960 | 0 | 0 |
| `sample_submission_zero.csv` | 970,960 | 2 | 0 | 970,960 | 0 | 0 |
| `sample_submission_v2.csv` | 907,471 | 2 | 0 | 907,471 | 0 | 0 |
| `members_v3.csv` | 6,769,473 | 6 | 4,429,505 | 6,769,473 | 0 | 0 |
| `transactions.csv` | 21,547,746 | 9 | 0 | 2,363,626 | 286,404 | 3,339 |
| `transactions_v2.csv` | 1,431,009 | 9 | 0 | 1,197,050 | 33,292 | 0 |
| `user_logs.csv` | 392,106,543 | 9 | 0 | 5,234,111 | 0 | 0 |
| `user_logs_v2.csv` | 18,396,362 | 9 | 0 | 1,103,894 | 0 | 0 |

Total observed records across distinct table grains: **444,093,455**. Subscriber counts are per file and can overlap. All nine CSVs have no missing subscriber identifiers. The 4,429,505 missing member gender values are the only parsed null cells observed. The transaction candidate key measures same-day event repetition and the log candidate key measures subscriber/day repetition. Exact repeated rows refer to identical typed records after strict parsing.

The original and refreshed submission templates must never be scored as actual labels. All placeholder values in both templates are zero. Member registration dates extend beyond earlier cohort cutoffs. Member coverage and registration availability were examined separately to prevent a later registration event from being used at an earlier cutoff.

## 3. Assess label balance and quality

| Labeled cohort | Positive churn | Negative renewal | Churn rate |
|---|---:|---:|---:|
| `train.csv` | 63,471 | 929,460 | 6.3923% |
| `train_v2.csv` | 87,330 | 883,630 | 8.9942% |

Both files have complete binary targets, unique `msno` within the cohort, no repeated rows and no conflicting labels within the same cohort. Class imbalance is substantial and prevalence shifts between cohorts. Report PR-AUC, recall, precision, log loss, calibrated risk and top-k lift, together with baseline accuracy. Subscribers can repeat across historical cohorts. Later group labels are distinct time-specific outcomes that must retain their cohort association.

## 4. Audit domains and relationships

**Member profile:** 4,429,505 of 6,769,473 members have missing gender. Age (`bd`) ranges from -7,168 to 2,016. 4,540,215 values are zero and 4,542,952 are outside a deliberately broad plausible range of 1–110. A registration method code is negative in one row. Registration dates parse successfully, but span 2004-03-26 to 2017-04-29. Use missing/unknown categories, retain original source values and exclude age/gender and mutable snapshot metadata from the conservative benchmark. The raw lookup key is unique. Age range checks are quality flags that do not establish actual ages.

**Transactions:** Approximately 0.29 million additional same-day rows appear in repeated original subscriber/date groups, but only 3,339 exact repeated parsed rows. The refreshed transaction edition contains 33,292 same-day repeats after the first row and zero exact repeats. Multiple transactions, plan changes and cancellations on the same day are plausible, so do not deduplicate on subscriber/date alone. Preserve raw rows and compare exact-row deduplication sensitivity with the publisher's documented event ordering. Payment values, duration fields and payment method IDs are nonnegative, and auto-renew and cancellation flags remain in the binary domain. Zero plan duration and zero paid amount may represent distinct subscription actions that can be valid. The original edition has 153,660 expiry-before-transaction observations, including possible sentinel dates, and the refreshed edition 5,106. Flag and evaluate these in the context of cancellation/renewal, without forcing a date correction. The original recorded expiry range begins at 1970-01-01. The updated expiry range extends to 2036-10-15. Both transaction dates and expiry dates are structurally parseable, which does not establish semantic validity.

The refreshed transaction file includes 361,187 events dated on or before February 28 and 1,069,822 events dated after that boundary. None of those earlier refreshed events exactly matches a complete original transaction record, even though 1,134,533 subscribers appear in both editions. This rules out a simple assumption that the update consists solely of March events or exact copies. Review transaction-edition conflicts and historical arrival semantics before combining updated earlier events into a prior-cutoff cohort. The candidate reconstruction used the original transaction history through February and only March events from the refreshed file. The original file has 1,776 epoch-date expiry records and 6,460 non-cancellation records with expiry before transaction. The refreshed file has no epoch-date expiry records and 2 non-cancellation records with expiry before transaction. These are quality flags that require explicit handling before feature and label construction.

**Listening logs:** The original file contains 392,106,543 rows across 26 monthly partitions (2015-01-01 to 2017-02-28), representing 5,234,111 distinct subscriber IDs. The update contains 18,396,362 rows from 2017-03-01 to 2017-03-31 and 1,103,894 distinct subscriber IDs. Both files have zero missing fields, invalid parsed dates, repeated subscriber/day keys and exact duplicate records. The two log editions have disjoint date ranges despite 998,583 shared subscribers. All play-count fields are nonnegative. The original duration feature has 61,493 negative observations and 142,993 daily totals above 86,400 seconds, including extreme sentinel-like values near ±9.22×10^15. The updated duration feature has 4,200 daily totals above 86,400 seconds and no negative values. Flag negative and nonfinite durations as invalid, investigate extremely large positive totals and run a sensitivity test excluding daily totals above a day. Valid play-count fields and original records remain preserved. The audit found zero nonfinite duration values and zero observations where the unique-song count exceeds the sum of play categories in either log file.

**Relationships:** Match the subscriber key within the KKBox context only. For each labeled and submission cohort, examine member coverage and observed transaction/log coverage, both at any time and at or before illustrative cohort cutoffs. Missing member or listening activity must remain unknown until coverage and extraction semantics establish otherwise. Do not equate missing records to zero engagement. The published data contains users outside the labeled cohorts. Aggregate transactions and logs to one subscriber/cutoff observation before joining to a labeled cohort, to avoid multiplying rows.

| Cohort | Cutoff (illustrative) | Cohort IDs | Registered member by cutoff | Original transactions by cutoff | Original logs by cutoff | Update transactions by cutoff | Update logs by cutoff |
|---|---|---:|---:|---:|---:|---:|---:|
| `train` | 2017-01-31 | 992,931 | 876,186 | 990,834 | 865,735 | 14,682 | 0 |
| `train_v2` | 2017-02-28 | 970,960 | 859,910 | 968,433 | 850,296 | 92,686 | 0 |
| `sample_submission_zero` | 2017-02-28 | 970,960 | 859,910 | 968,433 | 850,296 | 92,686 | 0 |
| `sample_submission_v2` | 2017-03-31 | 907,471 | 795,089 | 874,181 | 766,422 | 907,470 | 700,229 |

The original and refreshed labeled cohorts share 881,701 subscribers. All 970,960 original submission-template IDs also occur in `train_v2`. Thus the original template is an earlier prediction cohort that has matching labels in the refreshed training file, and it cannot serve as a separate independent evaluation population. The updated submission file shares 801,490 subscribers with `train_v2`; its own CSV still contains placeholders. Member presence and registration date coverage do not establish that all member attributes were observed at the cutoff. The complete any-time and prior-cutoff relationship report is in the aggregate evidence.

## 5. Define churn timing and evaluate cohort construction

The sponsor defines the outcome around membership expiration and a subsequent renewal window of 30 days. Cancellation transactions can precede a later renewal or modify the expiration date. They are not direct churn labels. The Scala example uses a one-month prior transaction history, determines last expiration and classifies a renewal gap strictly below 30 days as renewal and at least 30 days as churn. The example's dates and logic must be interpreted consistently with the actual labeled cohort. The refreshed submission file represents a prediction cohort and has no observable test labels in the supplied CSV.

The audit reconstructed candidate membership-expiry cohorts using one month of earlier transactions and the documented example ordering (not the label itself). For the illustrative January 31 cutoff and February expiry, 856,522 candidates were identified and 856,464 were members of `train.csv` (86.26% of that labeled cohort). For February 28 cutoff and March expiry, 857,133 candidates were identified and 835,415 matched `train_v2.csv` (86.04%). For March 31 cutoff and April expiry, 880,596 candidates were identified and 879,811 matched `sample_submission_v2.csv` (96.95%). This diagnostic demonstrates the need to verify exact cohort definitions before presenting a prospective benchmark for every row. It does not regenerate the labels or guarantee complete outcome observation. See local candidate diagnostics for alternative cross-cohort matching.

| Contract | Proposed treatment |
|---|---|
| Historical unit | Subscriber and explicitly documented cutoff/expiry cohort |
| Prediction time | Use a known pre-expiry cutoff, such as the preceding month end only for records with verified candidate and observation eligibility |
| Target | Sponsor-provided churn label for a verified cohort. If reconstructing labels, require observed valid renewals or fully covered follow-up through the 30-day boundary |
| Transaction features | Known earlier transaction history, plan duration, renewal/cancel history, payment amount and auto-renew status prior to cutoff |
| Engagement features | Earlier logs, active days, time since latest activity, counts and duration through the cutoff. Separate missing history from observed inactivity |
| Member context | Registration date only if available before cutoff. Exclude ambiguous age, gender, mutable member snapshots and IDs from primary features |
| Leakage exclusions | Future transactions, future logs, target, submission placeholders and post-cutoff member information |

The original transaction file reaches 2017-02-28 and the refreshed version 2017-03-31. An April outcome cannot be reconstructed fully from the released transaction history. Use the sponsor's actual labeled files for eligible historical evaluation and never treat unlabeled prediction placeholders as measured outcomes. The newest prediction cohort is outside locally observable outcome coverage. Full-follow-up and exact corpus mapping remain model-training prerequisites.

## 6. Model and platform eligibility

| Platform capability | Decision |
|---|---|
| Independent subscription churn research | Conditional restricted academic benchmark after verified cohort/cutoff contract, source-quality handling and applicable access/terms |
| Logistic regression, XGBoost, optional PyTorch MLP and SHAP | Candidate methods for later comparison on equally eligible records and time-aware splits |
| Historical engagement segmentation | Conditional descriptive research using observed prior activity. Exclude post-cutoff information and unresolved data anomalies |
| Sequential learning with daily log histories | Candidate after verifying subscriber/day grain and observation windows, with actual recorded observations |
| Retention priority queue | Historical educational ranking only after actual model evaluation, no intervention efficacy claims |
| B2B SaaS churn and live CRM decisions | Operationally ineligible until the project obtains separately authorized company subscription/account histories, timestamped outcomes and permissions |
| Commercial release and public distribution | Not approved under current research-only eligibility assessment |

Use the earlier eligible labeled cohort for development and a later eligible labeled cohort for test, with explicit membership overlap reporting. Apply a subscriber-disjoint sensitivity evaluation because repeated subscribers can span months. Fit preprocessing, imputation, model tuning, balancing and calibration using development records only. Use PR-AUC, ROC-AUC, log loss, Brier score, precision/recall, lift at retention capacity and calibration, and compare with prevalence/renewal-history baselines. No model was trained, no test-cohort score was reported and no outreach was executed. Keep KKBox independent of Iranian Churn and all unrelated source contexts.

## 7. Reproduce the audit

Preserve the downloaded official ZIP and accepted competition rights. The [extractor](../analysis/v2/extract_kkbox.py) verifies the exact outer inventory, extracts archives to `data/raw/kkbox/archives` and CSVs to `data/raw/kkbox/csv`, checks integrity and records SHA-256 fingerprints. It uses Python standard libraries and libarchive `tar` with 7z support. Example commands from the repository root:

```powershell
python analysis/v2/extract_kkbox.py "PATH_TO_AUTHORIZED_OFFICIAL_ZIP"
python analysis/v2/audit_kkbox.py --memory-limit 6GB --threads 6
```

The [audit implementation](../analysis/v2/audit_kkbox.py) uses DuckDB and all detailed aggregate results are written locally under `data/raw/kkbox/audit/`. The large original listening log is partitioned into local month Parquet files before exact duplicate checks, bounding group size and disk use. The process performs exact key and duplicate metrics, types, domains, coverage and cohort candidate diagnostics. For the one-month cohort mapping diagnostic separately, use `python analysis/v2/audit_kkbox.py --candidate-diagnostics-only`. Temporary/database files and the original source records remain inside the ignored data directory. The tracked [aggregate quality evidence](../analysis/results/v2/kkbox-audit/quality_summary.json), [access evidence](../analysis/results/v2/kkbox-audit/access_assessment.json) and updated [dataset registry](../data/dataset-registry-v2.json) document scope, findings and eligibility. Review applicable permissions before sharing outside the private project.
