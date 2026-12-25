# Phase 2 — Step 1: Data cleaning and exploratory data analysis

## Objective

Prepare the three independent datasets for the next modelling and platform-development steps. Reproducible scripts load the original CSVs, normalize and validate records, save local cleaned tables and produce aggregate analysis tables. All source rows are retained and datasets are kept separate.

## 1. Load and audit

| Dataset | Raw rows | Raw columns | Exact repeated rows | Key outcome |
|---|---:|---:|---:|---|
| Kaggle X Education Leads | 9,240 | 37 | 0 | 3,561 converted (38.54%) |
| Kaggle CRM Sales Opportunities | 8,800 | 8 | 0 | 4,238 won / 6,711 closed (63.15%) |
| UCI Online Shoppers | 12,330 | 18 | 125 | 1,908 purchases (15.47%) |

The CRM source also includes 85 accounts, 7 products and 35 sales team rows. Each CSV's SHA-256, dimensions and per-column missing counts are in [data quality audit](../analysis/results/data_quality_and_eda.json). See [source inventory](../data/README.md) for licenses and links.

## 2. Clean the lead dataset

- Normalize field names into lower-case snake case, trim string whitespace, and map blank/Select placeholders to missing. This makes 13,380 additional placeholder cells explicit, increasing nulls from 41,039 to 54,419 (no row loss).
- Consolidate Google/google and normalize Bing labels. Keep missing source values as null in the clean dataset; report them as Unknown for descriptive source analysis.
- Validate unique prospect IDs and lead numbers, binary outcomes, non-negative engagement features, and no exact duplicates. Preserve 137 missing visit and page-view values and 2,461 missing countries. Zero is a genuine observed value and remains distinct from missing.
- Preserve observed extremes: maximum 251 visits and 55 page views per visit. Investigate outliers during modelling; fit transformations, encoders and imputation only on training data.
- Export five conservative candidate features: lead origin, source, total visits, total website time and page views per visit. Retain identifiers and Converted for traceability and target, but exclude them from model feature inputs. Exclude post-outcome or uncertain fields such as Tags, Lead Quality and final activity, plus sparse profile fields. Even the five candidate fields lack a timestamped cutoff; future scores must be labelled snapshot-based enrollment propensity.

## 3. Clean and join the CRM tables

- Correct 1,480 product keys from GTXPro to GTX Pro.
- Parse engagement/close dates and validate date order and source key uniqueness.
- Perform validated many-to-one left joins from opportunities to accounts, products and sales teams. All 8,800 opportunities remain; 7,375 link to accounts and 1,425 have no account. Every product and sales agent now matches.
- Preserve 2,089 missing close dates/values for open opportunities, and 500 missing engagement dates in Prospecting. Closed records have dates and values; lost records carry zero close value.
- Calculate sales-cycle days between engagement and close for closed deals and derive closed/won flags. Account segmentation uses the separate 85-row account table to avoid over-weighting frequently occurring opportunities.

## 4. Clean the shopper benchmark

- Normalize column names; confirm 12,330 rows, no nulls and boolean purchase outcome.
- Retain 125 repeated full-row combinations because no user ID exists to prove actual duplicate sessions.
- Create a deterministic grouping hash from candidate features excluding purchase outcome and PageValues, and keep groups together in a future model split. The hash is a split key, never a predictor.
- Export a separate model-candidate CSV excluding PageValues because of uncertainty around its pre-purchase availability. Treat coded categories as categorical when modelling. This is an independent retail benchmark.

## 5. Exploratory analysis

### Lead conversion and engagement

![Lead conversion by acquisition source](../analysis/results/lead_source_conversion.png)

Among sources with at least 100 leads, Reference had 490 conversions from 534 leads (91.76%), and Welingak Website had 140 from 142 (98.59%). Google provided the most leads (2,873) and 1,147 conversions (39.92%). Direct Traffic provided 2,543 leads with 818 conversions (32.17%). The very high referral-associated rates warrant investigation of selection and recording timing. Counts and rates are descriptive, not campaign lift or ROI. Small-source groups remain in the results CSV.

![Lead conversion by engagement time](../analysis/results/lead_engagement_conversion.png)

Converted leads spent a median 832 seconds on the website versus 179 seconds for non-converters. Leads with 601–1,200 seconds converted at 67.12%, and 1,201+ seconds at 69.16%. Zero recorded seconds had a 41.77% conversion rate, indicating that zero may include alternate acquisition paths; investigate instead of interpreting it as an automatically weak lead. Median visits and page views per visit are the same in the two target groups (3 and 2 respectively).

The source includes 734 Do Not Email and 2 Do Not Call flags. These are useful suppression evidence, but No does not establish affirmative permission for outreach.

### B2B sales pipeline

![CRM opportunity stage distribution](../analysis/results/crm_stage_distribution.png)

4,238 deals were won, 2,473 lost, 1,589 engaging and 500 prospecting. Closed-deal win rate was 63.15%; median closed sales cycle was 45 days. Total won deal revenue was 10,005,534 source currency units (close-value currency is unspecified in the field dictionary). GTX Pro contributed 3,510,578 source currency units, the largest product contribution. Keep open deal values, currency and marketing attribution separate from fictional demo values. Region is a sales office dimension, not customer geography.

### Retail purchase benchmark

![Shopping purchase rate by visitor type](../analysis/results/shopper_visitor_conversion.png)

1,908 sessions ended in a purchase (15.47%). New visitors recorded 422 purchases from 1,694 sessions (24.91%), versus 1,470 from 10,551 returning-visitor sessions (13.93%). Rates describe this dataset and cannot infer a causal advantage for new visitors.

## 6. Reproduction and deliverables

Install [analysis dependencies](../analysis/requirements.txt) into a Python environment, place original CSVs in the documented raw paths, and run from the project directory:

```bash
python analysis/prepare_and_explore.py
python analysis/plot_eda.py
```

- [Cleaning and EDA Python script](../analysis/prepare_and_explore.py)
- [Plot generation](../analysis/plot_eda.py)
- [Aggregate results](../analysis/results/)
- [EDA notebook](../analysis/data_cleaning_and_eda.ipynb)

Clean data is written to data/processed locally and excluded from Git (source licensing and row-level provenance). Scripts and aggregate tables/figures are tracked. The raw inputs remain unchanged.

## 7. Next modelling step

Fit K-means using the cleaned account table and separately evaluate lead engagement segments. Define train/validation/test splits before applying any learned preprocessing to conversion models. Compare rule baseline, logistic regression and an MLP on the same held-out education lead records. Evaluate retail data separately if time permits. The data sources do not establish true SaaS MQL/SQL outcomes or customer identity links.
