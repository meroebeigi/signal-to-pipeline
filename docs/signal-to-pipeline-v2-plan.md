# Signal to Pipeline 2.0 — Product plan and implementation roadmap

## Vision

AI-powered B2B marketing automation and revenue intelligence: acquire, understand, engage, convert, retain and optimize using traceable business records. The platform targets B2B organizations across industries, including SaaS, manufacturing, consulting, enterprise technology, professional services and subscription businesses. Users are Marketing, Sales, Business Development, Partnerships, RevOps, Customer Success, Business Owners and Administrators. Workspaces configure their own brands, ICP, lifecycle definitions, qualification rules and approval workflows.

The application can serve multiple industries. Models are approved for a particular data source, feature schema, observation window and business outcome. A model validated on a consumer dataset is a scientific benchmark, not verified B2B deployment evidence.

## Mandatory data policy

- Use only real, authorized historical or operational business records with traceable provenance and permitted use. Preserve original source identifiers within their authorized workspace.
- No synthetic customer, financial, campaign or CRM records, no synthetic evaluation scenarios, and no fabricated values to complete missing business information. No SMOTE or artificially generated training samples. Unknown fields remain unknown; any learned numerical preprocessing used for modelling must be documented without rewriting business records.
- Join records only via documented keys within a common business/source context. Do not mix identities or revenue across independent datasets.
- Historical benchmarks, restricted integration tests and authorized company pilots are separate environments. The active application must refuse to train on ineligible sources.
- AI may generate outreach and recommendations grounded in approved source evidence. Scores, observed intent and forecasts come from compatible evaluated models or explicit rules, with provenance and uncertainty.
- Human approval and checked channel eligibility precede external outreach. Automatic follow-up prepares drafts, then waits for approval.
- Public deployment shows permitted anonymized historical data and aggregates only, with fictional records removed from the current product. Live credentials, personal prospect information and private company records remain restricted to authorized users.
- Claims of commercial impact require measured pilot results. Benchmark classification performance cannot establish real sales or retention lift.

## Current vs legacy work

Original code, reports and figures remain intact for reproducibility. The [legacy index](legacy-experiments.md) records the first version's evidence status. The [2.0 source registry](../data/dataset-registry-v2.json) governs new data use. Olist Funnel and E-commerce, UCI Iranian Churn and Online Shoppers, UCI Bank Marketing, and KKBox after access/terms review are proposed real-world benchmarks. Olist is sampled/anonymized real commercial data, licensed CC BY-NC-SA 4.0 according to publisher metadata; treat it as noncommercial benchmark material and verify publication/redistribution terms before public deployment. Actual company data is required for validated B2B operation.

## Architecture

```mermaid
flowchart TD
    HIST["Authorized historical datasets"] --> ING["Ingestion & validation"]
    CSV["Company CSV / CRM / GA4"] --> ING
    APIS["Apollo / Clay"] --> ING
    ING --> DATA["Workspace-isolated CRM, warehouse and feature layer"]
    DATA --> ML["Model registry & compatible predictive models"]
    DATA --> AG["AI workflow and business intelligence engine"]
    ML --> AG
    AG --> APPROVE["Review, rules and permission checks"]
    APPROVE --> APP["Application: CRM, ABM, workflows, campaigns, sales, customer health, analytics"]
    APPROVE --> EXEC["Approved external campaign execution"]
    EXEC --> ING
```

See the [2.0 architecture and data contracts](system-architecture-v2.md) for the proposed implementation.

## Predictive and analytical engine

| Capability | Methods | Data | Evaluation |
|---|---|---|---|
| Customer segmentation | K-means, RFM, hierarchical clustering | Olist seller and transaction data | Silhouette, cluster stability, interpretable segment profiles |
| Lead scoring | Logistic regression, Random Forest, XGBoost, MLP | Olist Funnel; X Education only if provenance verified | PR-AUC, precision@K, lift; time/cutoff and missing outcome checks |
| Conversion prediction | Logistic regression, XGBoost, MLP | UCI Online Shoppers, Olist Funnel | PR-AUC, F1, calibration |
| Intent classification | TF-IDF, logistic regression, transformer | Authorized labelled, anonymized real customer inquiries/sales replies | Macro F1, per-class results, unknown/out-of-domain review |
| Churn | Logistic regression, Random Forest, XGBoost | UCI Iranian Churn; KKBox if accessible/permitted | PR-AUC, recall, precision, calibrated risk |
| Revenue forecasting | Seasonal baseline, ETS, lag-based XGBoost | Olist transaction history | Rolling-origin MAE, WAPE, prediction interval coverage |
| Campaign response | Logistic regression, XGBoost | UCI Bank Marketing; authorized recorded campaign outcomes when sufficient | PR-AUC, lift, calibration, pre-contact leakage check |
| Explainability | Native TreeSHAP and appropriate model-specific methods | Each separately evaluated model | Additive contribution consistency, uncertainty, source and feature compatibility |

Every Model Lab report must identify fit/validation/test data, feature windows, outcome boundary, model version, validation method, metrics/variability, model explanation where applicable, limitations and supported input schema.

## Product workspaces and AI capabilities

| Workspace | Main purpose |
|---|---|
| Overview | Real business KPIs, pipeline, priority tasks; empty state until authorized data arrives |
| CRM | Company/account/contact records, import jobs, activities and opportunities |
| ICP & ABM | Analyze actual successful customers, build reviewed target criteria, prioritize accounts |
| Prospect discovery | Apollo search, Clay enrichment, verified source traceability |
| Campaigns | Draft personalized outreach, approval queue, recorded campaign activity and measured results |
| Workflow Studio | Natural-language to editable validated workflow; triggers, conditions, APIs, ML, AI, delays, approvals and history |
| Sales Pipeline | Configurable stages, qualification, Sales handoffs and recorded opportunities |
| Customer Health | Compatible churn models, risk indicators, reviewed retention recommendations |
| Model Lab | Registry, training/evaluation, model cards, performance and explainability |
| Revenue Analytics | Actual revenue, pipeline, attribution, campaign outcomes and forecasts |
| Integrations | Credential status, imports, provider activity, retries and synchronization |
| Settings | Tenant/workspace/brand configuration, roles, permissions and audit logs |

AI services generate evidence-backed ICP suggestions, account recommendations, individual messages, approved follow-up drafts, workflow definitions, retention suggestions and campaign improvements. A visual workflow builder validates a constrained structured workflow schema, supports versioning and dry runs on authorized real records without side effects. AI output does not create historical facts or invent model results.

## Proposed technology direction

Retain FastAPI and reusable Python analysis. Move the final platform toward React/TypeScript with Tailwind and React Flow for interactive workflows; PostgreSQL, SQLAlchemy and Alembic for tenant data; Pandas/Polars/SQL; Scikit-learn, XGBoost, PyTorch; Statsmodels for forecasting; an internal registry; structured-output LLM tools; Celery/Redis background execution; Plotly/Recharts; Docker, Pytest and GitHub Actions. This is a proposed 2.0 direction pending implementation validation, not a completed migration.

## Six-phase implementation roadmap

The user-provided 28-item plan is the authoritative roadmap. The [living project report](PROJECT_REPORT.md) consolidates methods, results and implementation evidence and is updated as milestones are verified. Checkpoints below are pending until their implementation and verification are evidenced. The prior 1.x work is reusable methodology, not completion of 2.0 requirements.

### Phase 1 — Scope and data architecture

- [x] Revise project requirements and architecture plan.
- [x] Complete provenance, license and data-quality audit for the six available historical benchmark sources. Each source retains its documented eligibility conditions. Authorized operational company data will require an independent audit.
- [x] Remove synthetic and unverified datasets from active pipeline selection and enforce source/contract/mode allowlisting and model-loading compatibility in current executable research interfaces. See [eligibility guard](phase-1-eligibility-guard.md).
- [x] Implement detailed multi-company database design and data contracts. See [PostgreSQL migration, relationships and executable contracts](phase-1-multi-company-database.md). Native database deployment and API integration remain Phase 3.

### Phase 2 — Machine learning and data science

- [x] Train Olist customer and seller segmentation and evaluate exploratory recorded-win linkage scoring. See [results and limitations](phase-2-olist-models.md).
  - [ ] Confirm outcome coverage before true lead-conversion training. X Education remains subject to provenance verification.
- [x] Implement and evaluate independent UCI conversion and campaign response models. See [evaluation and sensitivity results](phase-2-uci-marketing-models.md).
- [x] Implement and evaluate Iranian Churn models and assess KKBox training prerequisites. See [retention benchmarks and readiness](phase-2-churn-models.md).
  - [ ] Resolve KKBox exact cohort mapping, feature availability and label maturity before restricted academic training.
- [x] Develop and evaluate historical Olist merchandise-value forecasting and commercial intelligence. See [rolling-origin evaluation](phase-2-olist-forecasting.md).
  - [ ] Obtain authorized financial revenue and cost data before operational revenue forecasts.
- [x] Find and audit real labelled message sources, and evaluate independent CFPB issue routing and UCI SMS screening NLP models. See [source audit](phase-2-intent-data-audit.md) and [NLP evaluation](phase-2-message-intent-models.md).
  - [ ] Collect authorized, labelled B2B SaaS marketing and sales messages before operational buying-intent classification.
- [x] Integrate research model catalog, source-compatible SHAP and an interactive Model Lab prototype. See [Model Lab and explanations](phase-2-model-lab.md).
  - [x] Connect research Model Lab to authenticated application services in Phase 3 Step 4.
  - [ ] Approve operational models after compatible authorized company data and validation.

### Phase 3 — Core application

- [x] Create and verify PostgreSQL database and FastAPI foundation. See [native implementation and verification](phase-3-postgresql-fastapi.md).
- [x] Implement authentication, company workspaces and role-based permissions. See [verified authentication and workspace services](phase-3-auth-workspaces.md).
- [x] Build authenticated CRM and sales pipeline interfaces, including reviewed account CSV import. See [CRM implementation and verification](phase-3-crm-pipeline.md).
- [x] Integrate evaluated source-compatible research models into authenticated Model Lab, with operational approval still pending. See [verified model integration](phase-3-model-integration.md).
- [x] Connect Apollo and Clay. CRM integration and both live provider operations verified; real-company source approval remains pending. [Verification](phase-3-apollo-clay.md).

### Phase 4 — AI automation

- [x] Develop ICP generation and ABM assistant. [Implementation and verification](phase-4-icp-abm.md).
- [x] Implement personalized outreach and approval queue. [Implementation and verification](phase-4-personalized-outreach.md).
- [x] Develop evidence-backed AI follow-up drafts and retention recommendations. [Implementation and verification](phase-4-followup-retention.md).
- [x] Build AI visual workflow editor with versioned definitions, review and side-effect-free dry-run simulation. [Implementation and verification](phase-4-visual-workflow-studio.md).

### Phase 5 — Revenue intelligence

- [x] Build marketing and sales dashboards with recorded KPI definitions, interactive charts and brand comparison. [Implementation and verification](phase-5-marketing-sales-dashboards.md).
- [x] Integrate observed churn alerts and recorded-value forecasting scenarios, with compatible operational model approval pending. [Implementation and verification](phase-5-churn-forecast-intelligence.md).
- [x] Add campaign optimization recommendations, aggregate audience analysis and reviewed internal tasks. [Implementation and verification](phase-5-campaign-optimization.md).
- [x] Implement source and model compatibility checks. [Implementation and verification](phase-5-source-model-compatibility.md).

### Phase 6 — Testing and local delivery

- [x] Conduct independent eligible real-data evaluation and document incompatible or pending model populations. [Results](phase-6-independent-validation.md).
- [x] Evaluate the platform on audited public business datasets in benchmark mode. [Results and limitations](phase-6-public-platform-evaluation.md). Authorized company pilot validation remains outside the completed benchmark milestone.
- [x] Test permissions, integrations and workflow safeguards. [Verification results and limitations](phase-6-safeguard-verification.md).
- [x] Add authenticated MCP server integration for CRM, source-native models and AI workflows before deployment. [Implementation and verification](phase-6-mcp-integration.md).
- [x] Deliver application and MCP server locally, verify the live environment, prepare portfolio documentation and finalize the report. [Local delivery results](phase-6-local-delivery.md). Public deployment is deferred by project-owner decision.

First complete vertical integration: Apollo prospect discovery → Clay enrichment → qualification using verified signals and compatible models/rules → AI outreach draft → human approval → authorized manual outreach → recorded campaign activity and analytics. Progress must remain demonstrable without inventing results. The application can operate on permitted imported records, including authorized campaign outcomes when available.

## Test environments and blockers

1. Historical benchmark workspaces: independent real-source evaluations, read-only by default and noncommercial where required.
2. Restricted integration workspace: authorized API access, credential handling, credit budgets, explicit approval, deduplication, retries, provider event verification.
3. Authorized real-company pilots: business-specific permission, compatible input data, observed outcomes, audit logs, impact evaluation.

Future validation includes KKBox-compatible feature/outcome coverage, authorized business NLP and analytics records, approved operational Apollo/Clay source permissions and real company pilots. Excluded and unverified sources retain their documented status. Public release rights must be checked for each benchmark or derived artifact.
