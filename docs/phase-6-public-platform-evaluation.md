# Phase 6, Step 2 — Public business dataset platform evaluation

## Scope and revised milestone

Because no participating B2B company is available, this milestone uses audited public business datasets to evaluate the historical research path and authorization boundaries of the platform. This is a benchmark evaluation. An actual company pilot, user feedback, commercial attribution and measured improvement remain future validation requirements.

## 1. Data access and import evaluation

The executable evaluation reads each approved source with the existing eligibility guard; the independent Online Retail workbook uses the separate validation-only registry introduced in Step 1. The source files are SHA-256 verified before parsing. Existing Olist relationship contracts constrain joins to the declared source-native keys. For the tabular datasets the guard projects the approved feature and target contract. The evaluation deliberately keeps each source population independent. It does not import historical research rows into an operational tenant, create artificial companies from customer IDs, or infer permission to contact individuals.

| Source | Native data grain | Measured results |
|---|---|---|
| Olist Marketing Funnel | Released seller acquisition lead | 8,000 leads; 842 linked deals; 690 recorded links within 90 days (8.625%); 7,158 unlinked |
| Olist E-commerce | Marketplace order and item | 99,441 orders; 98,666 with items (99.22% coverage); 112,650 item rows; BRL 13,591,643.70 recorded item value |
| UCI Bank Marketing | Historical campaign observation | 45,211 observations; 5,289 term-deposit responses (11.70%) |
| UCI Online Shoppers | Historical session | 12,330 sessions; 1,908 purchase outcomes (15.47%) |
| UCI Iranian Churn | Telecom customer outcome | 3,150 observations; 495 month-12 churn outcomes (15.71%) |
| UCI Online Retail | Historical transaction line | 541,909 lines; 530,104 positive sale lines; 19,960 positive invoices; 4,338 identified customers; 132,220 positive lines with missing customer ID; GBP 10,666,684.54 recorded positive item value |

The retail aggregate includes the last recorded partial day, unlike the forecast evaluation in Step 1. Consequently its customer count differs from the Step 1 cutoff cohort of 4,337. Exact observed outcomes retain their original definitions. Unlinked Olist leads have unknown actual outcomes, item values are not accounting revenue or net cash, and a purchase session is not an individual buyer. The datasets provide no source-compatible cost, contact permission, or B2B revenue attribution.

![Source-native outcomes and commercial coverage](../analysis/results/v2/public-platform-evaluation/public-platform-evaluation.png)

## 2. Native platform evaluation

The native test creates a disposable PostgreSQL database using the current migrations. It provisions an isolated research organization and five benchmark workspaces with the normal user, workspace and source authorization services. The same authenticated FastAPI endpoints used by Model Lab are exercised for each source and all nine relevant evaluated experiments:

- Olist funnel recorded-link classifier.
- Olist seller and customer segmentation and final-origin forecast.
- Bank pre-contact and history-only campaign response.
- Online Shoppers arrival and retrospective session summary.
- Iranian churn.

The test retrieves experiment metadata and evaluation charts, requests the selected model on an original held-out source-native observation (or original segmentation cohort/final forecast origin), confirms idempotent retry, reads each workspace's prediction history and denies charts from unrelated sources. These are platform execution checks, while the actual original and independent model metrics remain the Phase 2 and Phase 6 Step 1 evaluation evidence. A single prediction probe per experiment is not a new held-out accuracy estimate.

The control branch separately attempts to authorize each of the six research/validation datasets operationally. All are rejected. An operational brand with no eligible source rejects an account import attempted with a research grant and shows unavailable metrics in the revenue dashboard. The compatibility monitor returns zero eligible operational predictions. Revoking the funnel research grant removes its prediction history from visibility. The disposable database has nine research prediction records, zero production predictions, zero operational accounts and zero outreach dispatches. It is removed at test exit.

## 3. What the platform evaluation can establish

| Function | Evaluation outcome |
|---|---|
| Real dataset parsing and source provenance | Exercised on six sources |
| Historical CRM funnel concepts | Evaluated as source-native research aggregates and recorded-link classifier |
| Lead scoring/segmentation/forecast/conversion/churn | Nine authenticated native experiment executions; their existing metrics remain applicable only to their source contracts |
| Research visualization | Source coverage chart, Model Lab public dataset panel with aggregate evidence and explicit limitations |
| Operational CRM and KPI dashboard | Default-deny controls verified; operational use unavailable without authorized data |
| Apollo and Clay enrichment | Existing integration and isolated workflow tests; no public dataset person or company identity enriched |
| ICP/ABM, outreach and approval | Existing structural controls verified by regression tests; no real prospect targeting or consent |
| Workflow Studio and AI recommendations | Existing structural workflow tests; no automatic actions on historical research subjects |
| Commercial and UX impact | Unmeasured; company participation and baseline outcomes unavailable |

The Model Lab panel is available only through the authorized source's experiment catalog. It reads the aggregate report when its current registry fingerprint matches. The Online Retail data remain validation-only and are displayed in the offline evaluation chart/report rather than being added to production research serving or the CRM.

![Model Lab aggregate evidence panel](../analysis/results/v2/public-platform-evaluation/model-lab-public-data.png)

The screenshot uses actual computed source aggregates and isolated browser API responses to verify the interface, without displaying raw historical records.

## 4. Reproduction

- Run `python -m analysis.v2.public_platform_evaluation` with the audited local archives available. It generates the aggregate JSON and visualization.
- Run `python -m unittest discover -s tests -p test_public_platform_evaluation.py -v` with the configured isolated native PostgreSQL test environment. Set STP_RECORD_PUBLIC_EVALUATION=1 to write the aggregate execution evidence.
- Run `node tests/verify_public_platform_ui.cjs` with the local app available (STP_UI_URL can specify the address).
- [Source audit and business aggregates](../analysis/results/v2/public-platform-evaluation/results.json)
- [Native platform execution checks](../analysis/results/v2/public-platform-evaluation/platform-verification.json)
- [Evaluation script](../analysis/v2/public_platform_evaluation.py) and [native test](../tests/test_public_platform_evaluation.py)

## 5. Provenance and limitations

Olist market/funnel data are subject to their existing noncommercial source restrictions. UCI Bank Marketing, Online Shoppers, Iranian Churn and Online Retail retain their audited publisher and licensing conditions. Original sources and rights discussions are documented in the project's dataset audits and Step 1 independent validation report. No public release of individual records or model-serving rights is assumed. The platform remains a technically evaluated research prototype with operational data and outcome validation outstanding.

## 6. Test results

All 111 native regression tests passed without skips or failures, including the public benchmark API test. The browser check passed using the real source aggregates and matching original evaluation chart. JavaScript syntax verification passed. See the [verification record](../analysis/results/v2/public-platform-evaluation/verification.json).
