# Signal to Pipeline - Phase 1, Step 2: Dataset inventory

## Downloaded sources

| Dataset | File | Rows | Role |
|---|---|---:|---|
| X Education Leads (Kaggle) | raw/lead-scoring/Leads.csv | 9,240 | Primary lead scoring and marketing source analysis |
| CRM Sales Opportunities (Kaggle/Maven) | raw/crm-sales/sales_pipeline.csv | 8,800 | B2B deal-stage reporting and commercial analytics |
| CRM accounts | raw/crm-sales/accounts.csv | 85 | Account-level segmentation |
| CRM products | raw/crm-sales/products.csv | 7 | Product catalogue and list prices |
| CRM sales teams | raw/crm-sales/sales_teams.csv | 35 | Routing owner and sales reporting |
| CRM dictionary | raw/crm-sales/data_dictionary.csv | 21 | Source field definitions |
| UCI Online Shoppers | raw/online-shoppers/online_shoppers_intention.csv | 12,330 | Optional purchase-conversion benchmark |

Source archives and the lead data dictionary are preserved. No raw fields were altered.

Sources:
- https://www.kaggle.com/datasets/ashydv/leads-dataset (review Kaggle license before redistribution)
- https://www.kaggle.com/datasets/innocentmfa/crm-sales-opportunities
- https://mavenanalytics.io/data-playground/crm-sales-opportunities (fictional B2B hardware company; public domain)
- https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset (CC BY 4.0, Sakar and Kastro, DOI 10.24432/C5F88Q)

## Observed quality and modelling constraints

- Leads: 37 columns, 9,240 unique prospect IDs and lead numbers, no exact duplicate rows. 3,561 converted (38.54%); 5,679 did not. Lead Source missing 36; TotalVisits and Page Views Per Visit each missing 137; Country missing 2,461. Standardize source aliases (Google/google) and placeholder categories. Exclude target, identifiers and any fields whose pre-conversion availability cannot be established, including Tags, Lead Quality and final/notable activity. No dated event sequences or true B2B trial-to-SQL target.
- CRM: all 8,800 opportunity IDs unique. 4,238 Won, 2,473 Lost, 1,589 Engaging, 500 Prospecting. There are 1,425 missing account names, 500 missing engagement dates and 2,089 missing close dates and values. The latter are open opportunities, so keep their outcomes null. All populated account keys and all agent keys matched; 1,480 product keys use GTXPro rather than GTX Pro. Normalize the alias before joining. Historical pipeline is predominantly US-oriented, and deal stages are current snapshot states.
- UCI: 18 columns, no nulls, 125 repeated full-row feature/label combinations (no user ID to establish duplicates), 1,908 purchases and 10,422 non-purchases. Omit PageValues in conservative pre-conversion benchmark because its availability can be outcome-dependent. Use a group-aware split for identical rows if retained.
- Source records are independent and cannot be joined as if they represent the same customers. The education and retail datasets measure purchase/enrollment conversion, not SaaS qualification. The CRM set describes a simulated hardware company's opportunities. Keep evaluation and provenance explicit.

## Platform coverage

| Module | Available evidence | Required demo fields or logic |
|---|---|---|
| Lead management | Prospect ID, lead source, account, product, owner | Brand, contact role, safe fictional contact identifier, explicit permissions |
| Segmentation | Industry, company size, revenue, country, lead engagement | Keep account and lead segments source-specific |
| Lead scoring | Converted label, visits, total website time, page views, lead origin/source | Define observation cutoff as far as data allows; no real trial/SQL label |
| AI outbound | Lead context, acquisition source, company profile | Approved fictional product facts, message drafts, channel eligibility and approval state |
| Automation | Deal stage, lead activity summary, owner, dates | Trial event, onboarding events, MQL/SQL stage timestamps, partner referral, SLA and task state |
| Analytics | Deal values, closed vs open, close date, product, agent, lead source and conversion | Campaign spend, explicit partner attribution, simulated revenue and funnel events; label demo measures |
| UI/UX | All supported fields and generated scores | Screens, filters, audit trail and approval controls |

## Implementation decision

Build the primary conversion model from the education leads using logistic regression and an MLP (tabular neural network). Compare to a rule-based score. Use the UCI dataset only as an independent optional benchmark. Use CRM sales records for deal reporting, account segmentation and portfolio examples. A small, labelled fictional fixture will provide the integrated trial-to-Sales journey and missing permissions, attribution, campaign costs and workflow event timestamps. Do not invent historical facts for downloaded records. Store the fixture separately and keep the original files unchanged.
