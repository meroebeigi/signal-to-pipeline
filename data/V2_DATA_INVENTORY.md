# Signal to Pipeline 2.0 â€” Active source inventory and preliminary audit

The fictional/hybrid-synthetic datasets and unverified X Education source are excluded from active model evaluation/training under the revised data policy. See the [machine-readable source registry](dataset-registry-v2.json). The executable registry now records approved benchmark modes, input fingerprints and enabled or deferred training contracts. See the [data eligibility guard](../docs/phase-1-eligibility-guard.md). Operational use and public artifact release require separate approval. Phase 2 includes audited historical model research; operational training remains pending.

## Source verification

| Source | Primary provenance and scope | Status |
|---|---|---|
| Olist Marketing Funnel | Olist states that these are sampled, anonymized real seller acquisition records | Audited; restricted private noncommercial benchmark; public release rights pending |
| Olist E-commerce | Olist states that these are anonymized real marketplace orders | Audited; restricted private noncommercial benchmark; public release rights pending |
| UCI Online Shoppers | Public real retail purchase benchmark | Audited; independent historical session purchase benchmark, CC BY 4.0; live prediction requires event-time data |
| UCI Iranian Churn | Telecom dataset with first-nine-month features and month-12 outcome | Audited; independent telecom churn benchmark, CC BY 4.0; signature-disjoint evaluation |
| UCI Bank Marketing | Real Portuguese bank telephone campaign records | Audited; independent historical response benchmark, CC BY 4.0; scope and privacy review for publication |
| KKBox | KKBox-donated historical subscription churn competition data | Audited after authorized download; restricted academic benchmark conditional on verified cohort and feature window |
| CFPB published complaint extract | Genuine consented historical complaints; textbook archival subset | Audited research-only consumer issue classification |
| UCI SMS Spam Collection | Documented real SMS messages with spam/ham labels | Audited independent research screening; no buying intent |
| Authorized company data and labelled messages | Real company CRM, GA4, campaign activity, customer messages and pilots | Access and documented authorization pending |

Sources: [Olist Funnel](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist), [Olist E-commerce](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), [Online Shoppers](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset), [Iranian Churn](https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset), [Bank Marketing](https://archive.ics.uci.edu/dataset/222/bank+marketing), [KKBox](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge).

Publisher metadata retrieved directly from the Kaggle dataset view API lists CC BY-NC-SA 4.0 for each Olist dataset. The archives and original metadata are stored locally under data/raw. They are intended as noncommercial research benchmarks; verify rights for public-facing derived artifacts and any commercial use before release. Bank Marketing, Online Shoppers and Iranian Churn license and attribution are verified in their audits. KKBox competition terms, authorized acquisition, archive integrity and measured file quality are documented in its completed audit. No source raw records are committed.

## Newly downloaded records

| Source file | Rows | Fields |
|---|---:|---:|
| Olist marketing qualified leads | 8,000 | 4 |
| Olist closed deals | 842 | 14 |
| Olist customers | 99,441 | 5 |
| Olist orders | 99,441 | 8 |
| Olist order items | 112,650 | 7 |
| Olist order payments | 103,886 | 5 |
| Olist reviews | 99,224 | 7 |
| Olist products | 32,951 | 9 |
| Olist sellers | 3,095 | 4 |
| Olist geolocation | 1,000,163 | 5 |
| Olist category name translation | 71 | 2 |
| Bank Marketing full | 45,211 | 17 |
| Bank Marketing additional full | 41,188 | 21 |
| Online Shoppers | 12,330 | 18 |
| Iranian Churn | 3,150 | 14 |
| CFPB textbook complaint extract | 117,214 | 18 |
| UCI SMS Spam Collection | 5,574 | 2 |

Archive checksums are recorded in the source registry. Bank full and bank-additional-full are alternative editions, not independent customer populations to join.

## Completed Olist audit and relationship check

- All 8,000 marketing-qualified lead IDs and all 842 recorded closed-deal MQL IDs are unique. Every closed-deal MQL exists in the source lead table.
- 380 of the 842 closed-deal seller IDs appear in the published commerce seller table. Unmatched records must stay unmatched; commerce coverage is partial.
- All 112,650 order-item seller IDs match the seller table.
- MQL first contact ranges 2017-06-14 through 2018-05-31. Recorded wins range 2017-12-05 through 2018-11-14.
- The funnel MQL table has four fields, including ID, contact date, landing page and origin. Most firmographics in closed deals are only observed for recorded wins; using them to predict all MQL outcomes would introduce major selection/outcome leakage. Use only prospectively available inputs and clearly define an outcome observation window. No recorded win is not automatically a confirmed loss.
- Olist commerce joins are within the documented source context via seller_id, order_id and product_id. Respect order-item grain: aggregate payments/reviews to the intended grain before combining; avoid multiplying values in one-to-many joins. Geolocation has 261,831 repeated full rows and needs review if used.
- Reviews contain anonymization substitutions; do not treat replaced company/partner names as factual records. Do not treat unlabelled reviews as real B2B intent labels.

## Completed Bank Marketing audit

See the [completed Bank Marketing audit](../docs/phase-1-bank-marketing-data-audit.md). Select bank-full.csv as the primary historical response benchmark. All four archive editions were audited. The smaller files are fully contained in their corresponding full editions. Retain unknown categories, exclude realized call duration and last-contact fields from the conservative baseline, and use the publisher’s chronological row order for evaluation. Customer IDs and exact timestamps are unavailable.

## Completed Online Shoppers audit

See the [completed Online Shoppers audit](../docs/phase-1-online-shoppers-data-audit.md). Historical retail sessions have 1,908 recorded purchases and no parsed missing cells. The 125 exact duplicate rows are reported without inferring duplicate customers. Use group-disjoint input signatures and separate arrival-context and retrospective session-summary contracts. Exclude transaction-derived PageValues and analytics with unverified calculation windows from primary features. Event timestamps and identities are unavailable.

## Completed Iranian Churn audit

See the [completed Iranian Churn audit](../docs/phase-1-iranian-churn-data-audit.md). The source contains 495 churned observations, zero parsed missing cells and 300 exact repeated rows. Use the publisher’s nine-month feature window and month-12 outcome; exclude Status, Age/Age Group and undocumented Customer Value from the conservative baseline, and keep identical feature signatures in the same partition. Customer identities and exact timestamps are unavailable.

## Completed KKBox audit

See the [KKBox assessment](../docs/phase-1-kkbox-data-audit.md). The official authorized download was completed after competition rule acceptance. All ten archive members were verified and all nine CSV tables were audited, totaling 444,093,455 observations across distinct table grains. Keep raw records local. Academic research eligibility is conditional on verified cohort timing and quality handling. Commercial and public data reuse remain unapproved.

## Excluded and pending source decisions

- X Education: source origin remains unverified. Historical education models, XGBoost/SHAP and lead segmentation are not active model evidence.
- Maven CRM: fictional. Historical CRM/K-means/EDA and fictional browser records are not current platform data.
- Bitext: hybrid synthetic. Historical intent classifier and fictional test cases are retired from active model inference/evaluation.
- Synthetic SaaS Churn: excluded. No churn model was trained before the 2.0 revision.
- Public GA4 obfuscated sample: Google documents placeholder values and limited consistency; use authorized actual company GA4 exports instead. [Google documentation](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset).

## Next audit actions

Completed audits: [Olist](../docs/phase-1-olist-data-audit.md), [Bank Marketing](../docs/phase-1-bank-marketing-data-audit.md) [Online Shoppers](../docs/phase-1-online-shoppers-data-audit.md) [Iranian Churn](../docs/phase-1-iranian-churn-data-audit.md) and [KKBox](../docs/phase-1-kkbox-data-audit.md). Repeat per-file hashes, column distributions, null/key checks, source rights review, row-grain contracts, feature windows and outcome definitions for the remaining sources. The executable ingestion/model compatibility guard now blocks synthetic, fictional, unverified and pending sources. It verifies source fingerprints and permits only explicitly enabled training contracts. Future multi-company services must enforce the same source scope and model guard. The historical benchmark audit set is complete. Collect and independently audit authorized real B2B messages and company records; if unavailable, record that limitation, do not fabricate substitutes.
