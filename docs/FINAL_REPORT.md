# Signal to Pipeline 2.0 — Final project report

## Abstract

Signal to Pipeline is a local AI-powered marketing and sales platform. It helps teams explore customer behavior, prioritize leads, predict campaign response and churn, study revenue trends, and prepare marketing actions for human review.

The project includes a database, a backend API, a browser interface, machine learning models, AI-assisted workflows and an MCP server. The research uses real public datasets. The operational CRM requires authorized company data before it can be used for real customer decisions.

This report summarizes all six phases, the results and the limitations. The [detailed living report](PROJECT_REPORT.md) contains the full methods and reproducibility evidence.

## Mentor-aligned core delivery

The [seven-module core MVP](core-mvp.md) organizes the current application into a focused demonstration, including a separate source-native research lane and an operational CRM lane. The [technical blueprint review](blueprint-alignment.md) documents database/API differences, model-validation requirements and the still-pending operational pilot. The [presentation outline](core-mvp-presentation.md) summarizes the core business value, and `python scripts/verify_core_mvp.py` checks recorded evidence and module contracts without claiming new runtime validation.

The follow-on [operational readiness milestone](operational-pilot-readiness.md) adds explicit reviewed outreach-to-opportunity handoff evidence with revalidation at acceptance, a dedicated readiness verifier and offline tests. The configured native integration rerun and real authorized company pilot remain pending; the prior local verification results must not be interpreted as verification of this new workflow.

## 1. Phase 1 — Planning, data and design

The project began with a customer journey from lead discovery to qualification, sales handoff, retention and reporting. Requirements included multiple companies and brands, distinct user roles, approval steps, data privacy and traceable predictions.

### Real datasets

| Source | Research purpose |
|---|---|
| Olist Marketplace and Marketing Funnel | Customer groups, recorded wins and merchandise-value forecasting |
| UCI Bank Marketing | Campaign and subscription response |
| UCI Online Shoppers | Online purchase conversion |
| UCI Iranian Churn | Telecom churn risk |
| KKBox | Churn-data readiness checks; prediction remains blocked |
| CFPB complaints and UCI SMS | Complaint topics and message screening |
| UCI Online Retail and YouTube comments | Independent validation |

Each source was audited for provenance, permissions, missing values, duplicates, labels and appropriate prediction timing. An eligibility guard blocks unapproved training inputs. The revised workspace uses real research data and no fictional contacts. Public datasets remain in separate research workspaces because they describe different businesses and historical conditions.

The interface uses a simple purple, black and white design. The connected workspace allows users to choose the CRM or the Model Lab and sign in to the local backend.

![Connected workspace entry](../analysis/results/v2/local-delivery/local-workspace-entry.png)

## 2. Phase 2 — Machine learning and data science

### Methodology

The data was cleaned, joined at the correct record level and transformed into features. Models were trained and compared on separate training, validation and test subsets. Time-based or group-disjoint splits were used where appropriate to reduce leakage. Model selection used validation data before held-out testing. Results are specific to each public source.

### Segmentation and lead ranking

K-means grouped the Olist sellers (2,944) and customers (93,040) into two groups each. Their silhouette scores were 0.408 and 0.714. Higher silhouette scores indicate better separation. For lead ranking, four models were compared using the recorded win outcome within 90 days.

| Method | ROC AUC | Top 20% lift |
|---|---:|---:|
| Smoothed rule | 0.702 | 2.17x |
| Logistic regression | 0.709 | 2.28x |
| XGBoost | 0.598 | 1.31x |
| PyTorch neural network | 0.676 | 2.08x |

Lift measures how much more often the selected group contains recorded wins compared with the average. Logistic regression was the tentative ranking choice. Unrecorded wins have unknown outcomes.

![Olist customer segmentation in the live Model Lab](../analysis/results/v2/local-delivery/local-olist-segmentation.png)

### Campaign response and conversion

| Benchmark | Held-out result |
|---|---|
| Bank prior-outcome rule | 1.82x top-20% lift; ROC AUC 0.645 |
| Shopper arrival, logistic regression | ROC AUC 0.688; top-20% lift 1.95x |
| Shopper session, XGBoost | ROC AUC 0.745; top-20% lift 2.12x |

![Bank campaign evaluation in the live Model Lab](../analysis/results/v2/local-delivery/local-bank-campaign.png)

### Churn and revenue forecasting

The Iranian Churn random forest achieved ROC AUC 0.974, F1 0.815 and 5.89x lift in the top 10%. The top 64 ranked cases included 60 of 101 observed churn cases. KKBox remains restricted because the cohort and timing need additional verification.

![Iranian telecom churn results](../analysis/results/v2/local-delivery/local-model-lab.png)

Olist daily merchandise value was forecast over rolling seven-day windows. WAPE measures forecast error relative to total actual value, and lower is better.

| Method | Held-out weekly WAPE |
|---|---:|
| Seasonal naive | 15.05% |
| Holt-Winters | 10.50% |
| XGBoost | 11.39% |
| PyTorch | 16.71% |

![Forecast with held-out observed values](../analysis/results/v2/olist-forecasting/weekly_forecast.png)

### Customer message classification and SHAP

The CFPB complaint model achieved 58.95% accuracy and 45.81% macro F1 across 15 supported categories. The UCI SMS model achieved 98.65% accuracy and 97.10% macro F1. These labels support complaint routing and spam screening. B2B buying intent requires its own labelled messages.

SHAP and related attribution methods explain how features affect predictions. Model Lab contains 12 experiment cards, 11 evaluated experiments, 14 global reports and 42 private individual examples.

![Olist feature importance](../analysis/results/v2/model-lab/olist_observed_win_xgboost_global.png)

## 3. Phase 3 — Core application and architecture

The backend is written in Python with FastAPI. PostgreSQL stores users, permissions, customer and business records, workflow versions and prediction history. The browser uses HTML, CSS and JavaScript to display screens and sends requests to FastAPI. The API checks the user's identity and permissions before reading or writing data.

```mermaid
architecture
```

The authenticated Model Lab fetches verified evaluations, charts and model outputs from the backend. The CRM, sales pipeline and campaign controls retrieve authorized operational records. Apollo and Clay have passed bounded live integration tests. Their connector code supports prospect discovery and enrichment, subject to access and source approval.

![Operational CRM with an honest awaiting-data state](../analysis/results/v2/local-delivery/local-crm.png)

## 4. Phase 4 — AI automation

The AI modules help define an ideal customer profile, prioritize accounts, draft personalized messages and recommend follow-up actions. A human approval queue allows marketing and sales staff to review drafts before taking action. Workflow Studio allows users to connect events, conditions and actions and preview execution. The system checks source rights and permissions and supports dry runs and documented approvals.

No company outreach was sent during the local research evaluation. The application stores review and workflow state, making the process traceable.

### Step 4. AI-powered visual Workflow Studio

The workflow process uses a trigger, condition, draft or task, review gate and recorded result. The application can preview actions safely.

## 5. Phase 5 — Marketing and sales intelligence

The dashboards bring together funnel metrics, campaign results, risk indicators, forecasts and recommendations. The source compatibility monitor checks whether a model and its inputs match the recorded research or approved business context. Forecast and retention ideas are supported by the research evidence. Company-level CAC, ROI and revenue remain unavailable without approved financial and operational facts.

![Live compatibility monitor](../analysis/results/v2/local-delivery/local-compatibility.png)

## 6. Phase 6 — Evaluation and local delivery

The platform was tested using real public datasets because no authorized B2B company pilot was available. Independent testing shows that results change when the business context changes. For example, the SMS model's macro F1 fell from 0.971 to 0.459 on independent YouTube comments. On independent Online Retail data, the two-group customer segmentation silhouette was 0.436 compared with 0.714 for Olist. These findings show the need for local validation before operational decisions.

![Independent validation comparison](../analysis/results/v2/independent-validation/independent-validation.png)

The application and Model Context Protocol (MCP) server run locally. MCP exposes 20 authenticated tools for CRM, predictions and AI workflows. The live verification exercised all 11 evaluated experiments. The connected workspace browser test rendered eight real-data experiment views and captured 11 current screenshots without browser errors. The test also verified login, logout, CRM workspace selection and the compatibility monitor. The full automated regression suite was rerun after the UI change. All 120 tests passed.

## 7. Limitations and future work

- The public datasets represent retail, banking, telecom and consumer messages. Their outcomes cannot establish B2B SaaS pipeline impact.
- The current operational CRM has no authorized company source. Live prospect records require source approval, permissions and privacy checks.
- KKBox needs exact cohort mapping and mature target timing before prediction.
- Olist recorded merchandise value is a historical commercial proxy. Company accounting data is needed for actual revenue, CAC and ROI.
- Human review and company-specific validation are required before operational predictions or outreach.
- Local delivery has been verified. Remote deployment, production monitoring and external access controls are future work.

## 8. Conclusion and supporting evidence

The six phases delivered a working local system connecting real-data research, machine learning, CRM, AI-assisted workflows and a secure MCP interface. The connected UI shows measured results from verified public datasets. The next step for operational use is a permitted company pilot and evaluation against real business outcomes.

- [Full living report and methods](PROJECT_REPORT.md)
- [Connected UI and current screenshots](ui-ux-prototype.md)
- [Local delivery and test evidence](phase-6-local-delivery.md)
- [Model Lab methodology](phase-2-model-lab.md)
- [System architecture](system-architecture-v2.md)
