# Phase 2 — Step 4: Additional dataset inventory

Three additional public datasets have been downloaded and inspected. The CSVs are stored locally under data/raw and excluded from Git. Existing Phase 2 datasets and models remain reproducible.

| Dataset | File relative to data/raw | Shape | Observed outcome | Intended role |
|---|---|---|---|---|
| UCI Iranian Churn | iranian-churn/Customer Churn.csv | 3,150 x 14 | Churn: 495 positive, 2,655 negative | Main prospective churn benchmark |
| Bitext Customer Support Intent | support-intent/intent.csv | 26,872 x 5 | 27 intents, 11 categories | Text intent classification benchmark |
| MPSynthetics B2B SaaS Churn | saas-churn/MP_Synthetics_50000_Rows.csv | 50,000 x 18 | Is_Churned: 916 positive, 49,084 negative | Synthetic domain-shaped churn and customer health demonstration |

## Iranian Churn

The source describes a telecom company and uses the first nine months of aggregate features to predict customer status at month twelve. This creates a documented three-month gap. CSV fields include call failure, complaints, subscription length, charges, usage, tariff plan, status, age and customer value. Exclude age/age group from the initial business model; verify that status and customer value are pre-outcome and compare conservative feature sets. The file has no missing values and 300 exactly repeated rows. Without a stable customer ID, use duplicate-feature group splits. Positive rate is 15.71%.

Source: https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset

SHA-256: 90d5fb6bd1630cd4de4b4d28fcf8b4cb92a8f6ab7484605b0799d47386f7dbe1

## Bitext customer support intent

The dataset is hybrid synthetic, and its input is the instruction text, with intent as the class label. The response is not a feature. There are no missing cells or exact full-row duplicates, but only 24,635 unique instruction strings across 26,872 records. Normalize text and group duplicate/near-template instructions for evaluation; inspect conflicting labels and prevent leakage. Retain source support taxonomy; build and evaluate a separate labelled fictional B2B buying-intent set before connecting classifications to workflows.

Source: https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset
License listed on source: CDLA Sharing 1.0; source rows remain local and app examples are independently authored.

SHA-256: 6f81102b0100b97b8468eb04368033a23206bf1fde9d53500d5806ec1001a434

## MPSynthetics B2B SaaS Churn

The synthetic source includes company size, industry, plan, billing cycle, MRR, last active date, payment status, used/allowed seats, support tickets and adoption. No missing cells or exact duplicates; 50,000 unique customer IDs. Churn prevalence is 1.832%. The supplied Churn_Risk_Score is excluded from training to avoid leakage. Exclude customer identifiers, company/account manager names, payment status and any outcome-dependent features until timing is documented. Source does not establish a prospective prediction window; results describe simulated snapshot classification, not live B2B SaaS forecasting. In the demo, use labelled fictional customer records.

Kaggle source: https://www.kaggle.com/datasets/mpsynthetics/b2b-saas-churn-dataset
Publisher mirror and field description: https://huggingface.co/datasets/MPSynthetics2026/b2b-saas-churn-dataset

SHA-256: 659a184584e935b18dd588cbca7a877c5e1502e80cfde5ceb1dc264ff1bbba92

## Next actions

Clean and evaluate each dataset independently. Do not join customer identities across the education, CRM, retail, telecom, support or synthetic SaaS datasets. Use grouped splits, fit feature processing only on training data, and track source, target definition and uncertainty in the model dashboard. The source checks above complete the additional dataset inventory; training remains pending.
