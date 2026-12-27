# Phase 6, Step 1 — Independent real-world validation

The independent validation study distinguishes frozen model transfer from source-native methodology reproduction. Both use externally published real records. The study also records models for which suitable independent contracts have not been established.

## 1. Provenance and eligibility

| Dataset | Publisher and license | Intended validation |
|---|---|---|
| [YouTube Spam Collection](https://archive.ics.uci.edu/dataset/380/youtube%2Bspam%2Bcollection) | Alberto and Lochter (2015), UCI, CC BY 4.0, DOI 10.24432/C58885 | Frozen SMS classifiers, cross-channel stress test |
| [Online Retail](https://archive.ics.uci.edu/dataset/352/online-retail) | Chen (2015), UCI, CC BY 4.0, DOI 10.24432/C5BW33 | Independent RFM and daily-to-weekly forecasting method reproduction |

The archives were downloaded from the original UCI publisher and recorded in the [validation-only registry](../data/validation-registry-v1.json), with byte lengths, SHA-256 fingerprints, license, DOI and precise permitted purpose. The reader denies unknown sources and mismatched contracts and checks the exact open file before accessing it. These files remain local and ignored by Git; their registry is independent of the production and historical training registries. No operational authorization is granted.

## 2. Frozen SMS classifier validation

The published five-video corpus has 1,956 comments (1,005 spam and 951 ham). Only text and binary labels are read. The original model normalization is applied, removing eight empty signatures, two signatures overlapping the **entire** original SMS corpus and 331 further duplicate rows. There were no conflicting normalized label groups. The final cohort consists of 1,615 unique signatures (765 spam, 850 ham); 32 examples have an empty vector under the frozen SMS vocabulary.

The original verified artifact supplies TF-IDF, logistic regression, Complement Naive Bayes, SVD and PyTorch weights. The original label mapping and argmax decision rule are retained; there is no external fitting or threshold optimization. Results include majority prevalence baseline, accuracy, macro/weighted F1, ROC-AUC, average precision, confusion matrices and five video cohort scores. The original held-out F1 is reported alongside independent cross-channel performance.

| Model | Original macro F1 | Independent macro F1 | Independent accuracy | ROC-AUC |
|---|---:|---:|---:|---:|
| Majority baseline | .464 | .345 | .526 | .500 |
| Complement Naive Bayes | .953 | .492 | .574 | .512 |
| TF-IDF logistic | .971 | .459 | .552 | .667 |
| PyTorch MLP | .944 | .510 | .571 | .584 |

The selected original logistic model has a 0.512 absolute macro-F1 decline and recalls 111 of 765 spam signatures (14.5%). The external test reveals major channel-specific vocabulary and label-distribution shift. PyTorch has the highest external F1 among the evaluated candidates; this post-hoc ranking does not establish a newly validated production model. YouTube comments are a different channel, and the task is binary spam moderation, with no B2B purchasing-intent or consent inference.

## 3. Independent retail methodology reproduction

The workbook has 541,909 source lines. Sales are restricted to positive quantities and prices, excluding cancellation identifiers and missing invoice/date fields. There are 530,104 positive sale lines and 135,080 source rows without customer ID. There are 5,268 exact duplicate rows in the source workbook. Line duplicates are retained because the source has no unique line-level identifier and identical lines can be legitimate. Product quantity multiplied by unit price defines recorded positive transaction value in GBP. It excludes refunds and does not establish accounting revenue. The final partial day is excluded. Daily bins without recorded positive sales are zero for this defined recorded-sales series, with 69 such bins in 373 calendar days. There is no assumption of verified business operation on those dates.

The original Olist RFM weights cannot be transferred directly because merchandise value uses a different currency, seller/customer grain and purchase/delivery definition. Instead, the two-cluster customer method is reproduced on 4,337 identified UCI customers with recency, distinct invoice count and positive transaction value, log transform, standard scaling and K-means. Silhouette is 0.436 versus 0.714 on Olist, with seed stability ARI 1.0. Clusters contain 1,658 and 2,679 customers, respectively. Their relative median frequencies are six and one invoices.

Forecasting reproduces the four original methods locally in GBP, with twelve chronological non-overlapping seven-day holdouts. Every origin fits only prior recorded history. Weekly WAPE is the comparable scale-independent error metric; store-specific model weights are fitted on the previous external history.

| Forecast method | Original Olist weekly WAPE | Independent retail weekly WAPE |
|---|---:|---:|
| Seasonal naive | 15.05% | 16.30% |
| Holt-Winters | 10.50% | 17.48% |
| XGBoost | 11.39% | 16.97% |
| PyTorch MLP | 16.71% | 21.94% |

The seasonal-naive benchmark has the lowest observed independent error. All forecast comparisons are descriptive, based on the same twelve external test origins. Different sales definitions, calendar and currencies limit direct comparison. The model weights themselves are not externally validated.

![Independent model evaluation](../analysis/results/v2/independent-validation/independent-validation.png)

![Independent retail segmentation](../analysis/results/v2/independent-validation/retail-segments.png)

## 4. Complete research coverage review

| Existing research experiment | Independent validation disposition |
|---|---|
| SMS spam | Frozen three-model test completed; weak cross-channel generalization |
| Olist customer segmentation | Independent same-method refit completed; direct weights withheld |
| Olist merchandise forecast | Independent four-method temporal backtest completed; direct weights withheld |
| Olist seller segmentation | Pending independent seller-level marketplace transaction and delivery contract |
| Olist seller recorded win | Pending compatible acquisition and 90-day recorded-linkage contract |
| Bank pre-contact and history-only | Pending separate campaign population with the original pre-contact variables, coding and deposit outcome; alternate releases from the same original study cannot establish independence |
| Online Shoppers arrival and session summary | Pending independent sessions with original visitor context, behavioral definitions and observed purchase |
| Iranian Churn | Pending independent telecom cohort with equivalent nine-month features and month-12 label |
| KKBox | Remains blocked under prior research eligibility for the proposed contract |
| CFPB issue classifier | Pending independently sourced compatible complaint taxonomy and reviewed narrative population |

A future pilot needs independently authorized business data and exact operational feature and target definitions. No source-specific operational model or raw record is activated through this work.

## 5. Reproduction and tests

Download the two original UCI archives into the registered local paths. Hash verification is mandatory. From the repository root, run `python -m analysis.v2.independent_validation`. The output is an [aggregate JSON report](../analysis/results/v2/independent-validation/results.json) and two PNG charts. No customer identifiers, comment text, authors or model weights are published by the script. Tests cover unknown and cross-contract sources, operational denial, integrity verification and duplicate/conflicting/overlapping text removal. The scope of the study maintains all original artifact and source eligibility restrictions.

[Validation implementation](../analysis/v2/independent_validation.py) · [Test suite](../tests/test_independent_validation.py)

The authenticated Model Lab shows experiment-specific aggregate independent results for the SMS model, Olist customer segmentation and Olist forecasting. Other experiments show that a compatible independent cohort is pending. The source authorization for the original experiment is required before this evidence is returned.

The full native regression suite passed 109 tests without skips or failures. After adding the Model Lab aggregate evidence, all seven targeted independent-validation and Model Lab tests passed. The Model Lab JavaScript syntax check passed, and the final full independent evaluation reproduced the reported metrics and generated both charts.
