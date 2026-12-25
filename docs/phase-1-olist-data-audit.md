# Phase 1, Step 2 — Olist real-data audit

**Status:** Olist provenance, integrity and eligibility assessment completed. Conditional noncommercial research benchmark; operational use and public release remain unapproved. No model was trained.

## 1. Verify origin, versions and rights

Olist describes the marketing funnel as a randomly sampled anonymized real seller-acquisition dataset, and the e-commerce dataset as anonymized actual Brazilian marketplace transactions. Both local archives match the previously registered SHA-256 checksums. The audit verified all 11 extracted CSVs byte-for-byte against the archives, and recorded per-file and metadata hashes in the [provenance manifest](../analysis/results/v2/olist-audit/provenance_manifest.json).

| Dataset | Publisher attribution | Version | Publisher update | License |
|---|---|---:|---|---|
| [Olist Marketing Funnel](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist) | Olist / Andre Sionek | 2 | 2018-11-16 | CC BY-NC-SA 4.0 |
| [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) | Olist / Francisco Magioli | 2 | 2021-10-01 | CC BY-NC-SA 4.0 |

The [license](https://creativecommons.org/licenses/by-nc-sa/4.0/) requires attribution and limits licensed use to noncommercial purposes, with share-alike requirements for shared adaptations. The audit is a private educational research exercise. Review rights for derived artifacts, model weights, a public demo or other use before release. Operational commercial training requires separately authorized real business data. Raw rows stay local, and this report publishes only aggregate findings to the private project repository.

## 2. Profile every source table

The Python audit counts records, fields, missing cells, exact duplicate rows and candidate-key repeats. It also checks column-level distributions and parses all documented timestamps. Counts are before cleaning.

| Table | Rows | Fields | Missing cells | Exact duplicates | Candidate key |
|---|---:|---:|---:|---:|---|
| MQL | 8,000 | 4 | 60 | 0 | mql_id |
| Closed deals | 842 | 14 | 3,300 | 0 | mql_id |
| Customers | 99,441 | 5 | 0 | 0 | customer_id |
| Orders | 99,441 | 8 | 4,908 | 0 | order_id |
| Items | 112,650 | 7 | 0 | 0 | order_id + order_item_id |
| Payments | 103,886 | 5 | 0 | 0 | order_id + payment_sequential |
| Reviews | 99,224 | 7 | 145,903 | 0 | review_id + order_id |
| Products | 32,951 | 9 | 2,448 | 0 | product_id |
| Sellers | 3,095 | 4 | 0 | 0 | seller_id |
| Geolocation | 1,000,163 | 5 | 0 | 261,831 | ZIP prefix is a nonunique lookup |
| Category translation | 71 | 2 | 0 | 0 | product_category_name |

No candidate-key values are missing. Review ID alone repeats 814 times, spanning multiple orders for 789 IDs. Review ID plus order ID is unique. ZIP prefixes are nonunique (19,015 distinct, 17,972 have multiple rows). Treat them as a location lookup after deduplication and explicit aggregation. For MQL origin, 60 values (0.75%) are missing; preserve an unknown category. Closed-deal company status, GTIN and catalog/stock attributes are over 90% missing. Review titles and text are missing for 88.34% and 58.70% of rows. No timestamp parsing failures were found, but valid formatting alone does not establish chronological correctness. See the [complete table](../analysis/results/v2/olist-audit/table_quality.csv), [column](../analysis/results/v2/olist-audit/column_quality.csv) and [date](../analysis/results/v2/olist-audit/date_quality.csv) diagnostics.

## 3. Validate relationships and customer journey

| Relationship | Matched child rows | Decision |
|---|---:|---|
| Closed deal → MQL | 842/842 | Left-join to preserve all leads |
| Closed deal → commerce seller | 380/842 | Partial coverage; preserve 462 unmatched |
| Order item → order, seller, product | 112,650/112,650 each | Validated many-to-one joins |
| Order → customer | 99,441/99,441 | Validated many-to-one join |
| Payments → order | 103,886/103,886 | Aggregate payments before order-level joins |
| Reviews → order | 99,224/99,224 | Aggregate reviews before order-level joins |
| Product → category translation | 32,328/32,951 | 610 missing categories and 13 unmatched non-null rows; use unknown |
| Customer → ZIP lookup | 99,163/99,441 | Optional; 278 unmatched |
| Seller → ZIP lookup | 3,088/3,095 | Optional; 7 unmatched |

The documented `seller_id` bridge connects 380 won sellers to 5,044 commerce item rows. No observed linked item was purchased before that seller's recorded win. Coverage is partial and does not establish that unmatched sellers generated zero sales. Keep seller-acquisition and shopper-order journeys separate. Use `customer_unique_id` for identifiable repeat-customer analysis within this dataset (96,096 distinct IDs), and `customer_id` for the order-level relationship. The [relationship report](../analysis/results/v2/olist-audit/relationship_quality.csv) contains all joins.

## 4. Define a prospective lead-scoring contract

The 8,000 lead records contain 842 recorded wins (10.525%) and 7,158 leads without recorded wins. First contact spans 2017-06-14 to 2018-05-31. The latest observed win is 2018-11-14, and median recorded time to win is 14.65 days. One win timestamp predates first contact and must be excluded from a time-to-win target. 690 valid wins occurred within 90 days and 151 after 90 days.

| Contract | Proposed specification |
|---|---|
| Prediction time | First contact |
| Unit | One MQL |
| Eligible candidate inputs | Origin, landing page, calendar features from first contact |
| Join-only identifier | mql_id |
| Excluded inputs | won_date, seller_id, SDR/SR and closed-deal-only firmographics, commerce activity after contact |
| Provisional label | Recorded win within 90 days of contact |
| Provisional cohort before coverage review | 7,999 leads, 690 recorded wins within 90 days, 7,309 without a recorded win in the window |
| Evaluation | Chronological split with a 90-day gap when necessary to avoid training on outcomes unavailable at the test cutoff; fit encoders/scaling only on training data; compare prevalence baseline and real-data models |

All lead dates plus 90 days precede the latest observed win. This is a useful check, but the latest observed event cannot prove complete observation for all leads. Confirm outcome capture and censoring before using the proposed target for supervised performance claims. Absence of a recorded win is an unknown final disposition. The 90-day horizon is an explicit design choice. The three prospective fields also do not establish rich B2B SaaS intent or account fit. [Contact cohort](../analysis/results/v2/olist-audit/funnel_by_contact_month.csv) and [origin group](../analysis/results/v2/olist-audit/funnel_by_origin_group.csv) counts support further exploration.

## 5. Check commercial metrics and temporal quality

There are 775 orders without items, one without payments, 768 without reviews, 9,803 with multiple items, 1,278 with multiple sellers, 2,961 with multiple payments and 547 with multiple review rows. Preaggregate each fact table at its target grain. A direct item/payment join would overstate matched merchandise value from 13,591,508.73 to 14,209,115.34 source units (4.5441%). Among the 98,665 orders with both item and payment totals, 303 differ by over 0.01 between payment and merchandise plus freight. Retain the difference for investigation rather than forcing totals to agree.

The source totals are merchandise 13,591,643.70, freight 2,251,909.54 and recorded payments 16,008,872.12. All component values are nonnegative. Label these as merchandise value, freight and customer payments respectively. Financial net revenue, profit, realized LTV, actual CAC and advertising spend are unsupported. For delivery analyses, flag 1,359 carrier timestamps before approval, 23 delivery timestamps before carrier and eight delivered orders with missing customer delivery date. Item shipping-limit dates extend into 2020, beyond the purchase history. Retain raw values and quarantine affected records for the particular time-based analysis. Purchase counts have sparse boundary months and gaps, so verify period completeness before time-series forecasting. Do not silently fill absent months with zeros. See [purchase months](../analysis/results/v2/olist-audit/commerce_purchase_months.csv), [order statuses](../analysis/results/v2/olist-audit/order_status_counts.csv) and [audit summary](../analysis/results/v2/olist-audit/audit_summary.json).

## 6. Eligibility for platform modules

| Module | Olist decision and conditions |
|---|---|
| CRM funnel and conversion | Eligible for descriptive historic seller acquisition counts in private noncommercial research |
| Lead scoring | Conditional on documented observation coverage and the prospective feature contract above |
| Seller/customer segmentation | Eligible as distinct marketplace populations, using observed transaction history up to a declared cutoff; separate incomplete seller links |
| Historical forecasting | Conditional on verified coverage, explicit period and order-status policy; rolling-origin validation, forecast merchandise or order counts |
| Retention | Repeat-purchase analysis possible; subscription churn and true retention outcomes unavailable |
| NLP/intent | Reviews are anonymized, partially missing, and lack real B2B intent labels; not eligible for B2B intent model training |
| ABM, outreach and automation | Historical anonymized records lack authorization, live contacts and campaign consent; no operational use |
| Multi-brand revenue/attribution | Unavailable; no real brand, partner attribution, ad cost or SaaS contract evidence |

This limits Olist to its actual historical seller and shopper context. Do not join unrelated external benchmark datasets to Olist IDs. The other source audits, authorized company data and an executable eligibility guard remain pending.

## 7. Reproduce the audit

With the original registered archives, publisher metadata and unmodified extracted CSVs under `data/raw/olist-funnel` and `data/raw/olist-ecommerce`, run `python analysis/v2/audit_olist.py` from the repository root (requires pandas). The script checks archive fingerprints and extracted content, calculates quality and relationship metrics, and writes aggregate CSV/JSON reports to `analysis/results/v2/olist-audit/`. The [audit implementation](../analysis/v2/audit_olist.py) and [source registry](../data/dataset-registry-v2.json) record the repeatable evidence and eligibility decisions. The script does not clean or overwrite the raw records. No model training was done in this step.
