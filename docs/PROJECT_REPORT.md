# Signal to Pipeline 2.0 — Final project report

**Project:** AI-powered B2B marketing automation and revenue intelligence  
**Programme:** Copenhagen TechLabs  
**Project format:** Individual project  
**Report status:** Final for the completed local research and application delivery scope<br>
**Delivery:** Local application and authenticated MCP server; public deployment deferred by project-owner decision<br>
**Repository:** [Signal to Pipeline](https://github.com/meroebeigi/signal-to-pipeline)

## Abstract

Signal to Pipeline investigates how data science, deep learning, explainable AI and workflow automation can improve the coordination of marketing, sales and customer success in B2B organizations. The proposed platform brings customer segmentation, lead prioritization, conversion prediction, churn risk, message classification and commercial forecasting into a multi-company workspace.

Phase 1 established requirements, real-data source audits, enforceable data eligibility rules and a multi-company database design. Phase 2 developed and evaluated independent predictive and analytical models on audited historical research data. The research Model Lab presents the evaluations and source-compatible explanations. Phase 3 Step 1 deployed and verified the PostgreSQL and FastAPI foundation. Step 2 implemented authentication, multi-company and brand scopes, and role-based permissions. Step 3 implemented the authenticated CRM, account CSV import, sales pipeline and handoff interfaces. Step 4 integrated source-compatible research prediction serving and the authenticated Model Lab. Step 5 implemented company discovery and enrichment interfaces and verified live Apollo search and Clay enrichment. Operational source authorization remains a prerequisite; Phase 4 Step 1 implemented AI-generated evidence-constrained ICP suggestions and reviewed ABM account ranking. Step 2 implemented individualized AI outreach, channel permission evidence, versioned copy and human review. Step 3 implemented evidence-backed follow-up and descriptive customer retention recommendations with reviewed internal tasks. Step 4 implemented a visual workflow editor, validated AI graph generation, version review and side-effect-free run traces. Phase 5 Step 1 implements revenue intelligence dashboards over eligible operational facts. Step 2 implemented evidence-based observed customer alerts and transparent recorded-value scenarios with historical research links. Step 3 implemented evidence-constrained campaign analysis, AI optimization recommendations and reviewed campaign-level internal tasks. Phase 5 Step 4 implemented source and model compatibility auditing and brand-scoped lineage monitoring. Phase 6 Step 1 evaluated frozen SMS models on independent YouTube spam and reproduced RFM and forecasting methods on UCI Online Retail. Phase 6 Step 2 evaluates the platform with audited public datasets and authenticated benchmark workspaces because company pilot access is unavailable. Phase 6 Step 3 verifies permission, provider and workflow safety boundaries and corrects malformed provider handling and stale workflow release evidence. An additional pre-deployment milestone adds an authenticated MCP server with source-scoped CRM, model, analytics and AI workflow tools. Phase 6 Step 4 finalizes the locally running application, private research workspaces, live local HTTP and MCP verification, browser evaluation and portfolio documentation. The operational CRM remains ready for independently authorized company data.

The final results demonstrate an integrated local platform and source-native historical model research, including independent transfer limitations. All 120 automated regression tests passed, and the running local MCP endpoint served all eleven evaluated historical experiments across seven private research workspaces. Operational B2B performance, financial outcomes and actual outreach effectiveness remain to be established through compatible, authorized company data and evaluation.

## 1. Introduction

### 1.1 Background and motivation

Marketing teams collect customer records, website activity, campaign responses and sales outcomes across several systems. Fragmented definitions and incomplete information can make it difficult to identify suitable prospects, prioritize follow-up, track handovers and understand commercial performance.

Signal to Pipeline provides a design for a shared workspace where users can inspect customer activity and predictive signals, review AI recommendations, configure automation and measure recorded outcomes.

### 1.2 Problem statement

How can a B2B marketing and sales team use authorized business data, interpretable predictive models and human-reviewed automation to support the customer journey from prospect discovery to conversion and retention?

### 1.3 Objectives

1. Design a scalable, tenant-scoped platform for companies and their brands.
2. Establish real-data provenance, quality and feature eligibility before predictive modeling.
3. Develop and evaluate source-compatible segmentation, scoring, conversion, churn, NLP and forecasting.
4. Explain predictions through global and individual model attribution.
5. Connect research evidence, CRM workflows, AI-assisted outreach and commercial analytics in a usable application.
6. Validate the system and assess its usefulness using authorized business data and measured outcomes.

### 1.4 Intended users and scope

The primary users are marketing and sales professionals, with roles for business development, partnerships, RevOps, customer success and administrators. The platform scope includes CRM and lifecycle management, ICP and account-based marketing, prospect discovery, an AI workspace, visual workflow automation, customer health, Model Lab, revenue analytics and integration settings.

The operating principles are real and traceable data, commercial relevance, explainability, privacy and approval controls, maintainable architecture and accessible Scandinavian-inspired UI design.

See the [requirements and six-phase roadmap](signal-to-pipeline-v2-plan.md) and [repository overview](../README.md).

## 2. Project approach and implementation status

| Phase | Objective | Current status |
|---|---|---|
| 1. Scope and data architecture | Requirements, source audits, policy and database design | Completed |
| 2. Machine learning and data science | Independent research models, analysis and explainability | Research milestones completed; outcome and operational prerequisites remain open |
| 3. Core application | Database deployment, APIs, authentication, company workspaces and CRM | Completed locally; operational source permission remains pending |
| 4. AI automation | ICP, ABM, outreach approval, follow-up, retention and visual workflows | Completed locally |
| 5. Revenue intelligence | Funnel analytics, churn alerts, forecasts, campaign optimization and compatibility checks | Implemented; pilot validation pending |
| 6. Testing and local delivery | Independent validation, public business dataset evaluation, safeguards, MCP and final local delivery | Completed for agreed local scope |

Research benchmarks are evaluated independently within their original source, target and observation-window context. The project requires traceable data, appropriate held-out evaluation and documented limitations. Synthetic customer records, generated training examples and fabricated outcomes are excluded.

## 3. Phase 1 — Scope and data architecture

### Step 1. Requirements and architecture

The project moved from an early workflow prototype to the 2.0 real-data product plan. The revised requirements specify company and brand isolation, role-based access, configurable lifecycle stages, ICP and ABM, AI-assisted workflows and commercial reporting.

The system architecture connects authorized source ingestion to a tenant-scoped CRM and feature layer, compatible predictive models, automation and AI business intelligence, review and permission controls, and authorized execution. Outcome events can then return to the data layer for measured reporting.

```mermaid
flowchart LR
    A["Authorized data sources"] --> B["Ingestion and eligibility validation"]
    B --> C["Workspace and brand scoped CRM"]
    C --> D["Predictive models and Model Lab"]
    C --> E["AI and workflow engine"]
    D --> E
    E --> F["Human review and channel checks"]
    F --> G["Authorized execution and analytics"]
    G --> B
```

This architecture underpins the completed local application. The operational path becomes available with independently approved source and permission evidence; source-specific research remains separately scoped.

**Evidence:** [Revised product plan](signal-to-pipeline-v2-plan.md) · [System architecture](system-architecture-v2.md).

### Step 2. Real-data provenance, quality and eligibility audit

The source audits checked origin, permitted use, observation grain, schemas, identities, missing values, duplicates, anomalies, relationships, target definitions and evaluation boundaries. Two additional text sources were subsequently audited during Phase 2.

| Data source | Research scope | Key eligibility outcome |
|---|---|---|
| Olist Marketing Funnel | 8,000 seller acquisition leads, 842 recorded wins | Recorded-win linkage can be investigated. Actual lead-conversion claims require verified outcome capture. |
| Olist E-commerce | 99,441 orders, 112,650 order items | Segmentation and recorded merchandise-value forecasting under restricted noncommercial research conditions. |
| UCI Bank Marketing | 45,211 primary campaign observations | Historical campaign response with conservative pre-contact features and chronological holdout. |
| UCI Online Shoppers | 12,330 retail sessions | Separate arrival-context purchase and retrospective session-summary contracts. |
| UCI Iranian Churn | 3,150 observations, 495 churn labels | Independent telecom churn benchmark using nine-month features and a later endpoint. |
| KKBox | 992,931 and 970,960 labelled historical cohort records | Download and quality audit completed. Training remains conditional on verified cohort and outcome timing. |
| CFPB complaint archive extract | 117,214 published complaint narratives | Consumer-selected issues support complaint routing research; no buying-intent label. |
| UCI SMS Spam Collection | 5,574 genuine SMS messages | Independent historical message-screening research, separate from customer intent. |

Original files are retained locally and excluded from version control. The local hashes and source conditions are recorded in the [dataset registry](../data/dataset-registry-v2.json).

**Source audit reports:** [Olist](phase-1-olist-data-audit.md), [Bank Marketing](phase-1-bank-marketing-data-audit.md), [Online Shoppers](phase-1-online-shoppers-data-audit.md), [Iranian Churn](phase-1-iranian-churn-data-audit.md), [KKBox](phase-1-kkbox-data-audit.md), [Message sources](phase-2-intent-data-audit.md). See the [complete data inventory](../data/V2_DATA_INVENTORY.md).

### Step 3. Data eligibility guard

The Python eligibility guard implements a default-deny source and model boundary. Registered source hashes are checked before using audited files. Benchmark and operational permissions are evaluated separately. Feature contracts control which original fields and outcomes can enter training; documented source relationships control joins; restricted derived research uses a dedicated builder.

The guard prevents prior synthetic and unverified datasets from entering the active 2.0 research pipelines. The active application model registry remains empty until operational model approval.

**Evidence:** [Eligibility guard design](phase-1-eligibility-guard.md) · [Implementation](../analysis/v2/eligibility.py) · [Active registry](../models/v2/registry.json).

### Step 4. Multi-company database and system contracts

The PostgreSQL design separates organization, workspace, user membership, brand, CRM records and source-specific benchmark contexts. Composite scope keys and row-level access policies help isolate data across workspaces and brands. The initial migration defines 54 tables, with 47 runtime-exposed tables covered by row-level security and 110 policies. The command boundary includes 39 versioned data contracts.

Business entities, consent and outreach reviews, activity events, opportunities, handoffs, source authorizations, integrations, model versions and commercial records are represented as separate related tables. The seed catalog records only audited source metadata. Native database deployment is complete in Phase 3 Step 1. Authenticated command execution remains subsequent work.

**Evidence:** [Database schema and relationships](phase-1-multi-company-database.md) · [SQL migration](../database/v2/001_initial_schema.sql) · [Catalog migration](../database/v2/002_seed_audited_catalog.sql) · [Command contracts](../database/v2/contracts.py).

### UI and workflow foundation

The early design explored collaboration between marketing and sales with a purple, black and white interface, a shared dashboard, account detail, segmentation, lead scoring, outreach review, AI assistant and visual automation builder. It established user interactions and presentation structure. The original design has been replaced by a connected local workspace entry. The CRM uses authorized operational records, and Model Lab uses verified public research data. The previous design remains in Git history.

**Evidence:** [UI/UX prototype](ui-ux-prototype.md) · [Customer journey and workflows](customer-journey-and-automation.md) · [Legacy limitations](legacy-experiments.md).

## 4. Phase 2 — Machine learning and data science

### Step 1. Customer segmentation and observed-win lead scoring

Olist transaction facts were joined at the correct order-item grain. Two independent RFM profiles were built for seller and shopper populations using purchase recency, order frequency and recorded merchandise value. K-means compared cluster configurations and selected a two-cluster solution for both populations.

| Population | Included | Clusters | Silhouette |
|---|---:|---:|---:|
| Sellers | 2,944 | 2 | 0.408 |
| Shoppers | 93,040 | 2 | 0.714 |

For seller acquisition, the released funnel data was used to investigate recorded wins within 90 days. The classification target describes observed record linkage, because absence of a recorded win does not establish an actual lost lead. Training and evaluation were separated chronologically.

| Scoring approach | ROC AUC | Average precision | Lift at top 20% |
|---|---:|---:|---:|
| Smoothed rule | 0.702 | 0.157 | 2.17x |
| Logistic regression | 0.709 | 0.163 | 2.28x |
| XGBoost | 0.598 | 0.140 | 1.31x |
| PyTorch MLP | 0.676 | 0.178 | 2.08x |

Logistic regression was the tentative capacity-limited ranking candidate. The model comparison supports the design of a priority queue, with actual qualification and conversion dependent on verified sales outcomes.

![Olist seller segment profiles](../analysis/results/v2/olist-models/seller_cluster_profiles.png)

**Evidence:** [Segmentation and observed-win methodology](phase-2-olist-models.md) · [Implementation](../analysis/v2/olist_models.py) · [Results](../analysis/results/v2/olist-models/).

### Step 2. Campaign response and purchase conversion

The UCI Bank Marketing dataset provides historical subscription response observations. Chronological training, validation and test blocks preserve the publisher's record order. The full-feature PyTorch model was selected by validation average precision, while the simple history-only rule achieved particularly strong test lift. A reduced-feature sensitivity analysis examined reliance on demographic and financial attributes.

UCI Online Shoppers provides historical retail session purchase labels. Identical input signatures were assigned to disjoint partitions. The arrival-context contract uses context fields only; the retrospective session-summary contract includes recorded browsing counts and durations.

| Benchmark | Evaluation result |
|---|---|
| Bank prior-outcome rule | 1.82x held-out top-20% lift; ROC AUC 0.645 |
| Shopper arrival, validation-selected logistic regression | ROC AUC 0.688, top-20% lift 1.95x |
| Shopper session summary, validation-selected XGBoost | ROC AUC 0.745, top-20% lift 2.12x |

Temporal and month-based sensitivity experiments show the importance of distribution shift and model calibration. The historical tests support marketing response and conversion research, subject to the source-specific prediction windows and labels.

![Shopper arrival precision-recall and calibration](../analysis/results/v2/uci-marketing-models/shoppers_arrival_curves.png)

**Evidence:** [UCI methodology and evaluation](phase-2-uci-marketing-models.md) · [Implementation](../analysis/v2/uci_marketing_models.py) · [Results](../analysis/results/v2/uci-marketing-models/).

### Step 3. Churn prediction and retention intelligence

The Iranian Churn dataset was used for a fixed-horizon telecom churn benchmark with conservative nine-month input features. Identical feature signatures were kept in the same partition. Five candidate approaches and a constant prevalence baseline were evaluated. Random forest was selected on validation average precision.

| Selected model result | Held-out value |
|---|---:|
| Average precision | 0.899 |
| ROC AUC | 0.974 |
| F1 | 0.815 |
| Precision at top 10% | 93.75% |
| Lift at top 10% | 5.89x |

A priority capacity of 64 test observations identified 60 of 101 observed churn cases. Risk bands and duplicate-sensitivity results help assess historical ranking reliability. These results do not measure prevented churn.

KKBox readiness was assessed using the verified labelled files and earlier cohort diagnostics. Candidate reconstruction covered 86.26% and 86.04% of the respective labelled cohorts. Full supervised modeling remains conditional on exact cohort mapping and mature outcome/feature timing.

![Iranian retention lift](../analysis/results/v2/churn-models/iranian_retention_lift.png)

**Evidence:** [Churn and retention methodology](phase-2-churn-models.md) · [Implementation](../analysis/v2/churn_models.py) · [Results](../analysis/results/v2/churn-models/).

### Step 4. Merchandise-value forecasting and commercial intelligence

The audited Olist order and item tables supplied a daily recorded-merchandise-value series covering 572 observed days, from February 1, 2017 through August 26, 2018. Sparse archive boundary days were excluded. The retained cohort contained 98,162 orders and approximately 13.41 million in recorded merchandise value, expressed in source currency units.

Seasonal naive, Holt-Winters, XGBoost and PyTorch methods were compared using 24 rolling-origin seven-day forecast windows. Holt-Winters was selected on development and achieved the following independently measured test performance.

| Model | Held-out weekly WAPE |
|---|---:|
| Seasonal naive | 15.05% |
| Holt-Winters | 10.50% |
| XGBoost | 11.39% |
| PyTorch MLP | 16.71% |

The selected model's prediction interval covered 11 of the 12 held-out weeks. The analysis also developed commercial indicators for order volume, average item-order value, active sellers, freight and recorded merchandise value. Accounting revenue, actual profit and campaign ROI require financial records and permitted business attribution.

![Held-out forecast and interval](../analysis/results/v2/olist-forecasting/weekly_forecast.png)

**Evidence:** [Forecasting methodology and evaluation](phase-2-olist-forecasting.md) · [Implementation](../analysis/v2/olist_forecasting.py) · [Results](../analysis/results/v2/olist-forecasting/).

### Step 5. NLP customer message classification

The project identified two genuine labelled text sources with documented provenance. The CFPB archived complaint sample was filtered to credit-card and prepaid-card customer narratives and the supported consumer-selected issue taxonomy. The UCI SMS corpus supported an independent spam/legitimate-text screening task.

Four NLP approaches were compared using TF-IDF, a majority reference, Complement Naive Bayes, Logistic Regression and a PyTorch model. Model selection used validation macro F1, with exact normalized text signatures held disjoint between partitions.

| Benchmark | Selected method | Held-out result |
|---|---|---|
| CFPB complaint issue routing, 15 supported classes | Logistic regression | 58.95% accuracy, 45.81% macro F1, 85.52% top-three accuracy |
| UCI SMS spam screening | Logistic regression | 98.65% accuracy, 97.10% macro F1 |

The CFPB confidence-based selective-routing analysis achieved 76.69% test accuracy among accepted examples at 48.77% coverage. This supports a human-reviewed classification workflow; actual B2B SaaS buying-intent classes require a separate authorized and labelled corpus.

![Customer issue classifier evaluation](../analysis/results/v2/message-intent/cfpb_model_comparison.png)

**Evidence:** [Message-source audit](phase-2-intent-data-audit.md) · [NLP methodology](phase-2-message-intent-models.md) · [Implementation](../analysis/v2/message_intent_models.py) · [Results](../analysis/results/v2/message-intent/).

### Step 6. SHAP explainability and research Model Lab

The research Model Lab integrates 12 experiment cards and their evaluation results, source and feature contracts, selected candidate models and local artifact fingerprints. Exact native TreeSHAP was used for XGBoost, exact linear attribution for applicable logistic models, and approximate grouped Shapley attribution for selected neural network and random forest models. The system verifies that the baseline and signed contributions reconstruct the explained output.

Fourteen global importance reports and 42 private individual examples were generated. Individual examples remain local to protect restricted information; the GitHub research catalog contains aggregate evidence. The interactive prototype supports model comparison, research status, global importance and verified local individual explanations.

The Olist observed-win model's global attribution highlights contact month, landing page and origin. This reinforces the importance of historical cohort effects and documented outcome capture. Iranian telecom churn explanations highlight complaints and customer usage, consistent with the task's observational customer-behavior context.

![Olist observed-win SHAP](../analysis/results/v2/model-lab/olist_observed_win_xgboost_global.png)

**Evidence:** [Model Lab methodology](phase-2-model-lab.md) · [Research registry](../models/v2/research-registry.json) · [Implementation](../analysis/v2/model_lab.py) · [Interactive interface](../prototype/model-lab.html) · [Global results](../analysis/results/v2/model-lab/).

**Verification at the end of Phase 2:** 31 automated regression tests passed, including source eligibility, database contracts and Model Lab evidence verification. All research experiments have source-specific labels, limitations and reproducible evaluation outputs.

## 5. Phase 3 — Core application

**Status:** Completed for local implementation and bounded provider verification. Operational source and model approval remain pending.

| Step | Planned deliverable | Status |
|---|---|---|
| 1 | PostgreSQL deployment and FastAPI services | Completed |
| 2 | Authentication, companies, workspaces, brands and permissions | Completed |
| 3 | CRM and sales pipeline interfaces | Completed |
| 4 | Source-compatible predictive model integration | Completed for historical research; operational approval pending |
| 5 | Apollo and Clay integrations | Completed for implementation and bounded live provider verification; operational source approval pending |

### Step 1. PostgreSQL and FastAPI foundation

The reviewed Phase 1 SQL schema was deployed to a native PostgreSQL 16.16 database bound to loopback. A portable Compose configuration was implemented; Docker Desktop was unavailable locally, so the checksum-verified official PostgreSQL binaries were used for the actual verification.

The migration runner applies the three versioned migrations atomically under an advisory lock, records checksums, rejects changed migration history and supports idempotent reruns. The restricted stp_api login assumes the existing stp_runtime role for API requests. FastAPI exposes health, migration readiness, a database-backed research source catalog and the reviewed JSON command schema. Authentication and tenant-specific operational commands are reserved for later steps.

| Measured result | Value |
|---|---:|
| PostgreSQL tables / RLS-enabled tables | 54 / 47 |
| Row-level policies | 110 |
| Applied migrations | 3 |
| Historical sources / audited file references / active historical contracts | 8 / 26 / 4 |
| Operational organizations and accounts | 0 |
| Full regression suite | 43 passed, 0 skipped |
| Live HTTP smoke checks | 6 of 6 successful |

Native tests verified idempotent migrations, failed-migration rollback, runtime role restrictions, and workspace isolation using rolled-back structural probes. Uvicorn served the API locally and readiness returned PostgreSQL 16.16 and the expected migration count.

**Evidence:** [Foundation methodology and setup](phase-3-postgresql-fastapi.md) · [API implementation](../backend/main.py) · [Verification results](../analysis/results/v2/api-foundation/verification.json).

### Step 2. Authentication, multi-company workspaces and role-based permissions

Migration 004 added private credential and session tables. The backend uses salted PBKDF2 password hashes and random opaque bearer tokens, storing only token digests. Sessions expire after eight hours and are revocable. Failed login attempts are rate-limited per existing account, and inactive identities are denied. Password failure responses are generic.

A trusted operator console provisions users, companies, workspaces, brands and role memberships using the reviewed database schema. Authenticated requests derive the actor from the verified session, use transaction-local PostgreSQL scope and recheck active membership for each requested workspace. Owners and administrators access active brands within their workspace; other roles require explicit grants. The database supplies read, write and review capability flags for nine roles. Inaccessible brands, cross-company access and revoked memberships are denied.

Seven authentication and workspace API endpoints were added. Native integration exercises isolated structural authorization probes in a unique disposable database; the main project database has no company, brand or user records until authorized provisioning.

| Measured verification | Result |
|---|---:|
| Applied migrations | 4 |
| Database tables / RLS-enabled tables | 56 / 47 |
| Role capabilities verified | 9 |
| Full regression suite | 53 passed, 0 skipped |
| Active project credentials and sessions | 0 / 0 |

Tests cover password and session validation, lockout, expiry, logout, multi-company access, brand isolation, role capabilities, membership revocation, protected owner status and private credential storage. Live HTTP checks confirmed API readiness and rejection of unauthenticated workspace requests. Production identity recovery, TLS and edge throttling remain deployment prerequisites.

**Evidence:** [Authentication and workspace methodology](phase-3-auth-workspaces.md) · [Native integration tests](../tests/test_auth_workspaces.py) · [Aggregate verification](../analysis/results/v2/auth-workspaces/verification.json).

### Step 3. CRM and sales pipeline interfaces

The authenticated CRM browser workspace connects directly to the scoped FastAPI and PostgreSQL services. It provides company and brand selection, accounts, contacts, configurable pipeline stages, opportunities and handoff review. It applies the existing operational source and command validation boundary. Pending or revoked sources cannot be used for new records, and roles restrict stage configuration and writes. The trusted operator can register independently approved real source authorizations and audited file metadata.

The opportunity flow records each stage transition, activity and history transactionally. Sales and partnerships handoffs carry an assignee, team and SLA; accepting a handoff transfers ownership. Closed-won value must be provided explicitly and remains distinct from accounting revenue. Account/contact create requests use stable request IDs, and per-brand identity constraints prevent duplicates. The reviewed CSV importer validates the authorized file fingerprint, account columns and every row, and writes job/row evidence atomically. A malformed batch rolls back and repeating a successful job does not duplicate records.

| Measured verification | Result |
|---|---:|
| Applied migrations | 5 |
| Database tables / RLS-enabled tables | 56 / 47 |
| Row-level policies | 111 |
| Full regression suite | 56 passed, 0 skipped |
| Active operational CRM records | 0 |

Native tests exercised the complete CRM lifecycle, access denial, source revocation, duplicate prevention, handoff ownership transfer and verified CSV import replay/rollback in a disposable database. Live HTTP checks confirmed interface assets and protected API access. Real-company data authorization and broader provider imports remain prerequisites for operational use.

**Evidence:** [CRM implementation and workflow report](phase-3-crm-pipeline.md) · [Native tests](../tests/test_crm.py) · [Aggregate verification](../analysis/results/v2/crm-pipeline/verification.json) · [CRM interface](../frontend/crm/).

### Step 4. Authenticated predictive model integration and Model Lab

Migration 006 introduces a private append-only research prediction history table with workspace-level row security and an active source-authorization trigger. The service binds each prediction to the authorized workspace, requester, source, feature contract, evaluation, model version, artifact digest and sample index. Native model adapters reconstruct original audited historical observations and load frozen fitted models only after fingerprint validation. User input is limited to experiment, candidate and source-native sample index, preserving the original feature contract.

The authenticated Model Lab integrates 12 research experiment cards, with 11 evaluated experiments supporting 45 model and baseline combinations across segmentation, recorded-win ranking, campaign response, purchase conversion, churn, NLP and forecasting. KKBox remains blocked. Binary and linear/tree model outputs, verified global charts, private individual example contributions and recent prediction history are available in the scoped web interface. Text and source identities remain withheld. All four final-origin forecasting methods reproduce their stored historical projection.

| Measured verification | Result |
|---|---:|
| Applied migrations | 6 |
| Database tables / RLS-enabled tables | 57 / 48 |
| Row-level policies | 113 |
| Integrated evaluated experiment cards | 11 |
| Evaluated model/baseline combinations | 45 |
| Full regression suite | 65 passed, 0 skipped |
| Active operational models / predictions | 0 / 0 |

Native tests verify source grants, unauthorized cross-workspace access, viewer restrictions, model and feature compatibility, artifact tampering, actual held-out predictions, history, idempotency, and revocation. They exercise the original model artifacts and source data in addition to isolated authorization probes. The local project database remains free of fictional records. Operational serving is pending independently authorized and validated SaaS data and model approval.

**Evidence:** [Model integration methodology](phase-3-model-integration.md) · [Native tests](../tests/test_research_serving.py) · [Aggregate verification](../analysis/results/v2/model-serving/verification.json) · [Authenticated Model Lab](../frontend/model-lab/).

### Step 5. Apollo prospect discovery and Clay enrichment

The CRM adds provider connection visibility, Apollo company discovery, human candidate review and account linkage. Clay enrichment submits one approved account domain, persists its run reference, polls for completion, checks domain consistency and records source-linked evidence for review. Both workflows use the existing workspace, brand, role and operational data eligibility controls and store only approved firmographic fields and audit references.

Live Apollo and Clay authentication each returned HTTP 200. One Apollo company search returned one company. The older documented Clay routine returned HTTP 404. The connected catalog identified a current routine ID; a successful live rerun returned seven populated firmographic fields. Isolated PostgreSQL tests verify the CRM workflow with controlled provider results, including access denial, request deduplication, candidate review, account creation and enrichment evidence. The full regression suite passed 70 tests with zero skips. No live provider data was persisted in the main database.

**Evidence:** [Implementation and verification](phase-3-apollo-clay.md) · [Provider unit tests](../tests/test_providers.py) · [Native CRM tests](../tests/test_crm.py) · [Aggregate verification](../analysis/results/v2/provider-integrations/verification.json). The remaining prerequisites are approved operational provider source authorization and provisioning of a real company workspace.

### Remaining application steps

Evaluation will cover authenticated tenant/brand isolation, request and response contracts, CRM behavior and integration authorization as the next milestones are implemented.

## 6. Phase 4 — AI automation

**Status:** Completed for local application implementation. ICP, ABM, outreach approval, retention and visual workflow Studio implemented; bounded live AI generation verified. Operational source and model approval remain pending.

| Step | Planned deliverable | Status |
|---|---|---|
| 1 | ICP generation and ABM assistant | Completed for implementation and bounded live AI test; authorized operational cohort pending |
| 2 | Personalized outreach and approval queue | Completed for implementation and bounded live AI tests; authorized recipient permission pending |
| 3 | Follow-up drafts and retention recommendations | Completed for implementation and bounded live AI tests; authorized operational histories and churn-model approval pending |
| 4 | AI visual workflow editor | Completed for visual graph editing, AI generation, version review and dry-run simulation |

### Step 1. AI-powered ICP generation and ABM assistant

The new CRM workspace derives an ICP from distinct, approved recorded-won accounts. It aggregates only industry, country and employee-size bands, withholding categories below three observations and excluding individual identifiers and deal values. A structured LLM output selects only observed categories and generates a rationale and suggested strategy. The service records input/output fingerprints and a completed AI run. Authorized human reviewers approve an immutable version, then rank eligible CRM prospect accounts by equally weighted observed fit and show missing-data coverage. ABM decisions record the account, reviewed profile, rationale, reviewer and evidence fingerprint.

A direct OpenAI smoke test returned HTTP 401; the configured Groq provider (`openai/gpt-oss-20b`) successfully returned a schema-valid ICP suggestion on a structural aggregate, selecting three criteria. The native disposable database test verified the end-to-end generation, reviewer-gated profile approval and target decision flow with a controlled provider response. All 75 regression tests passed with no skips. No structural or provider records are persisted into the main operational database. The actual company cohort still requires independent authorization and sufficient won-account history. Predictive commercial impact is not established by this descriptive fit score.

**Evidence:** [Implementation and verification](phase-4-icp-abm.md) · [ICP tests](../tests/test_abm.py) · [Native CRM tests](../tests/test_crm.py).

### Step 2. Personalized outreach and human approval queue

The CRM now drafts individualized email, LinkedIn, WhatsApp and cold-calling scripts using authorized contact and account context, optional approved ABM fit, tone, language and objective. Human reviewers record source-linked channel permission evidence; eligibility, expiry, contact/account scope and current authorization are checked before generation, editing and approval. The AI only receives minimized business context, with names resolved locally after generation. AI runs record provider/model, input/output digests and generated copy. Draft edits or regeneration append immutable revisions, and only the latest version can be reviewed. Reviewer identity, decision, reason and timestamp remain tied to that version.

The live Groq GPT-OSS 20B checks returned validated copy for all four channels using structural firmographics, without recipient identities. Native disposable PostgreSQL tests verify permission recording, missing, expired and revoked permission denial, prompt minimization, AI request replay, revision handling, viewer denial, placeholder validation, approval, rejection and failed AI runs. The full regression suite passed 80 tests, no failures or skips. Final targeted CRM and outreach checks also passed. No dispatch or provider message was created. Actual authorized recipient records and channel-specific permission evidence remain prerequisites for manually handled outreach; campaign analytics require authorized recorded outcomes.

**Evidence:** [Implementation and verification](phase-4-personalized-outreach.md) · [Outreach unit tests](../tests/test_outreach.py) · [Native CRM tests](../tests/test_crm.py) · [Aggregate verification](../analysis/results/v2/outreach-approval/verification.json).

### Step 3. AI-powered follow-up and retention recommendations

The CRM accepts authorized observed interactions and subscription state events, preserves their provenance and uses the selected contact interaction for a permission-aware follow-up draft. AI receives only the recorded interaction type, recency and eligible lifecycle context, combined with minimized firmographics. The draft uses the existing versioned outreach and human approval workflow.

Customer priority is derived from descriptive subscription status and interaction recency, with explicit missing-data handling. Groq generates a structured retention action constrained to allowed actions supported by the observed state. Output provenance and the input evidence snapshot are retained. Reviewers approve or reject recommendations; approval revalidates the current evidence and creates a single internal task with a due date. The original research churn models remain unavailable for operational use pending compatible authorized data and independent approval, so no predicted churn probability is presented.

Both bounded live Groq smoke tests completed using structural context: the retention action matched its permitted set with a seven-day due interval and the follow-up email had a valid subject and 297-character message. Native tests verify source and role controls, event and generation replay, permission-linked follow-up, failed generation, review denial, stale-evidence rejection and internal task creation. The full regression suite passed 84 tests with zero failures or skips. No external outreach was dispatched, and actual operational customer histories remain pending.

**Evidence:** [Implementation and verification](phase-4-followup-retention.md) · [Retention unit tests](../tests/test_retention.py) · [Native CRM tests](../tests/test_crm.py) · [Aggregate verification](../analysis/results/v2/followup-retention/verification.json).

### Step 4. AI-powered visual Workflow Studio

The CRM includes a visual canvas for drag-and-drop node placement, typed parameter editing, directed connections, templates and natural-language AI graph generation. Graphs are validated against the existing typed workflow contract and an active allowlist before immutable version persistence. AI-created versions retain a completed generation run and graph fingerprint. An authorized reviewer approves or rejects the latest version after a completed dry-run preview, and revised versions require their own review.

The dry-run engine uses a recorded, source-authorized CRM event and current eligible account/contact, lifecycle, reviewed ICP fit, descriptive retention priority and channel permission facts. It evaluates conditions, previews delays and planned actions, blocks missing evidence or unavailable model execution, and records an ordered per-node trace with `side_effect=false`. No draft, task, CRM stage or external dispatch is created during the preview. A live Groq structured-output check produced a valid seven-node, six-edge graph from an abstract instruction. Native isolated PostgreSQL tests verify graph versions, idempotency, both branches, review denial, AI success/failure and zero side effects. A headless Chrome test verified the visual editor drag, add/remove, save, dry-run and review controls using intercepted structural API responses, without browser errors. The full native regression suite passed 89 tests with zero failures or skips. Operational data authorization and an approved model remain prerequisites for real-company use; live orchestration is outside the completed preview module.

**Evidence:** [Implementation and verification](phase-4-visual-workflow-studio.md) · [Graph unit tests](../tests/test_workflows.py) · [Native CRM tests](../tests/test_crm.py) · [Browser smoke test](../tests/verify_workflow_ui.cjs) · [Aggregate verification](../analysis/results/v2/workflow-studio/verification.json).

### Subsequent automation evaluation

Report evidence-backed recommendations, approval checks, provider events, retry behavior, auditability and the results of authorized workflow tests.

## 7. Phase 5 — Revenue intelligence

**Status:** Implementation complete. Revenue intelligence workflows and compatibility monitoring are implemented; independent operational pilot validation remains pending.

| Step | Planned deliverable | Status |
|---|---|---|
| 1 | Marketing and sales dashboards | Completed for implementation, reference KPI verification and interactive visualization; actual authorized business performance pending |
| 2 | Churn alerts and forecasts | Completed for observed alerts and recorded-value scenarios; compatible operational predictive model approval pending |
| 3 | Campaign optimization recommendations | Completed for implementation, bounded live AI test and interactive visualization; actual authorized campaign outcomes pending |
| 4 | End-to-end source and model compatibility checks | Implemented and verified on local research evidence and isolated structural data |

### Step 1. Marketing and sales dashboards

The authenticated CRM Revenue intelligence screen provides UTC-date, currency, market and accessible-brand filters. The reporting API independently validates operational sources and related business records before calculating marketing and sales KPIs. Open pipeline and current customer/ABM state are reported as current snapshots. Period acquisition, booked opportunities, cash payments/refunds, win rate, cohort conversion, cycle duration and estimated velocity use the defined recorded fact grain. Campaign touch counts, explicitly linked first-touch opportunity/campaign/partner attribution, contained spend and qualified observed cost and booked-return proxies are shown independently, avoiding touchpoint/payment fan-out. Incomplete cost intervals, absent market allocation, unobserved values and missing evidence return coverage flags or unavailable values. Current subscription states and descriptive retention priorities reuse the reviewed existing application rules; no operational churn probability is fabricated.

The isolated arithmetic reference verifies EUR 1,500 booked value, EUR 900 net cash, EUR 800 known open pipeline, 50% closed win rate, EUR 300 observed spend, EUR 300 observed cost per first-won account and 400% booked-return proxy. These are structural calculation checks, not business outcomes. Native disposable PostgreSQL tests verify actual database aggregation, exact results, currency and market filtering, authorized brand comparison, access denial and source revocation. The visual dashboard includes KPI cards, monthly charts, sales stages, acquisition channels, campaign/partner attribution, ABM, subscription, retention and evidence coverage. All 94 regression tests passed without skips; the final targeted KPI/native CRM tests and headless Chrome dashboard and workflow UI checks also passed.

**Evidence:** [Implementation, KPI definitions and visualization](phase-5-marketing-sales-dashboards.md) · [Structural reference aggregate](../analysis/results/v2/dashboards/structural_reference.json) · [Unit tests](../tests/test_dashboard.py) · [Native CRM tests](../tests/test_crm.py) · [Browser verification](../tests/verify_dashboard_ui.cjs) · [Aggregate verification](../analysis/results/v2/dashboards/verification.json). Actual company data authorization, complete cost and attribution coverage and observed business outcomes remain pilot prerequisites.

### Step 2. Customer churn alerts and revenue forecasting intelligence

The CRM adds an observed customer alert queue over the existing authorized subscription and interaction history. Migration 007 provides a separate scoped alert entity with immutable evidence, source authorization, deduplication fingerprint, priority and reviewed/resolved lifecycle. Human reviewers record a reason and the queue distinguishes current versus changed signals. The original prediction-linked health-alert table remains separate. Current project eligibility permits no operational churn model; the module therefore presents descriptive observed priorities, and links to the authorized historical Iranian Churn/KKBox Model Lab evidence and Olist forecasting evaluations.

The scenario service loads independently eligible payment/refund and booked-won records, groups closed UTC months by selected currency and optional account market, excludes the current month and refuses to zero-fill missing months. With at least 12 consecutive observed months, it compares last-observed, trailing-mean and linear monthly baseline scenarios on common rolling development origins (plus seasonal naive when 18 months are available), then evaluates the selected method on three held-out origins and projects the next three months. The visual range is a maximum historical holdout residual envelope, without a calibrated probability guarantee. The result is a recorded-value baseline scenario, not an operational registered model prediction or recognized accounting revenue. Historical Olist Holt-Winters and Iranian random-forest metrics remain research evidence and are not transferred to company predictions.

Native tests verify alert refresh deduplication, human review and resolution, revoked-source removal, separate cash/booking sources, gap handling and exact structural forecast calculations. The isolated visualization reference selected linear-trend cash and trailing-mean booked-win scenarios with held-out WAPE 4.18% and 8.31%, respectively. These are structural checks, not observed business performance. Native PostgreSQL has seven migrations, 58 tables, 49 RLS-enabled tables and 116 policies. The full regression suite passed 99 tests without skips and the final targeted CRM and browser checks passed. Actual company histories, financial completeness and compatible model approval remain pending prerequisites.

**Evidence:** [Implementation and methodology](phase-5-churn-forecast-intelligence.md) · [Structural reference](../analysis/results/v2/churn-forecast-intelligence/structural_reference.json) · [Scenario tests](../tests/test_forecast_scenarios.py) · [Native CRM tests](../tests/test_crm.py) · [Browser verification](../tests/verify_intelligence_ui.cjs) · [Aggregate verification](../analysis/results/v2/churn-forecast-intelligence/verification.json).

### Step 3. AI-powered campaign optimization recommendations

Campaign Optimization reuses the existing source-gated dashboard calculations for recorded first-touch wins, touched accounts, booked value, spend, partial cost and unattributed win coverage. It compares current and immediately preceding equal-duration periods and shows aggregate fit of unique touched accounts against the latest eligible reviewed ICP and ABM targets. A deterministic evidence-priority policy flags missing spend or attribution, limited sample, negative recorded return, or monitoring. AI recommendations are constrained to the resulting permitted internal actions; missing evidence and limited sample cannot authorize budget review. No causal performance or actual campaign uplift is inferred.

Migration 008 stores immutable human campaign reviews and their approved internal campaign-level tasks. Recommendations link to the completed AI run and a fingerprinted evidence snapshot. Approval rechecks current evidence and requires a human brand reviewer; rejection creates no task. A reviewer can complete or cancel an open task. The source-gated service does not send outreach or modify targeting or spend. The bounded live Groq smoke check returned a valid `review_targeting` recommendation and ten-day due interval using structural aggregates without campaign or customer identities. The native calculation reference verifies five touched accounts, two wins, EUR 1,800 booked value, EUR 2,000 observed spend and −10% booked-return proxy. These are isolated structural observations, not actual business performance. Native PostgreSQL has eight migrations, 59 tables, 50 RLS-enabled tables and 119 policies. The full regression suite passed 103 tests with no skips; headless Chrome campaign and dashboard checks passed.

**Evidence:** [Implementation and visualization](phase-5-campaign-optimization.md) · [Structural reference](../analysis/results/v2/campaign-optimization/structural_reference.json) · [Unit tests](../tests/test_campaign_optimization.py) · [Native CRM tests](../tests/test_crm.py) · [Browser verification](../tests/verify_campaign_ui.cjs) · [Aggregate verification](../analysis/results/v2/campaign-optimization/verification.json). Actual authorized campaign evidence, accounting completeness and measured business outcomes remain pilot prerequisites.

### Step 4. Source and model compatibility

The operator verifier checks source approval, audited file identity, feature-contract compatibility, research artifacts, evaluation and explanation evidence. The aggregate audit verified eight source entries, 26 files, ten enabled contracts, eleven evaluated research experiments and 63 evidence references with zero failures. Seven source entries and one experiment remain withheld. No operational model is approved. The full regression suite passed 106 tests without skips and the CRM browser check passed. The authenticated brand compatibility dashboard compares current authorization and lineage of CRM facts, AI output fingerprints, outreach permission, workflow graph/dry-run evidence, model contracts, predictions and model-derived outputs. Research history also rechecks the exact authorization and current research evidence. The screenshot records local audit results and an empty structural brand. Actual independently authorized company data and operational model validation remain prerequisites.

**Evidence:** [Implementation and visualization](phase-5-source-model-compatibility.md) · [Measured audit](../analysis/results/v2/compatibility/registry-verification.json) · [Compatibility tests](../tests/test_compatibility.py) · [Browser verification](../tests/verify_compatibility_ui.cjs).

### Remaining revenue intelligence validation

Record forecast accuracy, campaign recommendations and business validation evidence as later milestones are implemented.

## 8. Phase 6 — Testing and local delivery

**Status:** Completed for the agreed local technical and research scope. Public deployment is deferred; remaining model-specific independent validation and actual company pilots are future work.

| Step | Planned deliverable | Status |
|---|---|---|
| 1 | Independent eligible real-data evaluation | Study completed for eligible tasks; remaining contracts documented |
| 2 | Public business dataset platform evaluation (revised) | Completed in benchmark mode; actual company pilot pending |
| 3 | Permission, integration and workflow testing | Completed for reviewed native, fault-injection, credential and browser checks |
| MCP | Authenticated MCP server integration before deployment | Implemented and verified |
| 4 | Local application and MCP delivery, final report and portfolio | Completed |

### Step 1. Independent real-world validation

Two UCI real-world archives were independently sourced, audited and registered for validation-only access. Frozen SMS model transfer on 1,615 unique YouTube comments excluded normalized overlap with the entire original SMS corpus. The selected logistic model's macro F1 dropped from 0.971 to 0.459, and the external PyTorch F1 was 0.510. The results establish a substantial channel transfer limitation. Model Lab shows experiment-specific aggregate external evidence, and the full native regression suite passed 109 tests with seven subsequent targeted tests passing.

Online Retail provides independent GBP transaction data. Source-native reproduction of two-cluster customer RFM produced a silhouette of 0.436 on 4,337 customers, compared with 0.714 on Olist. Forecast methods reproduced over twelve chronological seven-day external holdouts yielded weekly WAPE of 16.30% (seasonal naive), 17.48% (Holt-Winters), 16.97% (XGBoost) and 21.94% (PyTorch). This is methodology validation with independent refitting rather than frozen Olist weight transfer. Incompatible historical experiments remain explicitly pending independent matching contracts, and no operational approval is implied.

**Evidence:** [Independent evaluation study and coverage matrix](phase-6-independent-validation.md) · [Measured results](../analysis/results/v2/independent-validation/results.json) · [Validation registry](../data/validation-registry-v1.json).

### Step 2. Public business dataset platform evaluation

The project revised the original company pilot milestone because no participating B2B company is available. The approved alternative evaluates source-native research records from Olist Marketing Funnel and E-commerce, UCI Bank Marketing, Online Shoppers, Iranian Churn and Online Retail. The separate historical contexts are preserved. Guarded ingestion computes 8,000 seller leads with 690 90-day recorded links, 99,441 marketplace orders, 45,211 bank campaign observations with 5,289 responses, 12,330 shopper sessions with 1,908 purchases, 3,150 telecom observations with 495 churn labels, and 530,104 positive retail sale lines. These are published historical observations and cannot establish actual business impact.

A disposable native PostgreSQL test exercises five benchmark workspaces, nine source-authorized research predictions, corresponding evaluation charts, idempotent retry, isolated prediction history and cross-source/revoked-source denials. All six attempted operational source registrations are denied. The operational CRM rejects a benchmark grant; its dashboard reports awaiting source with unavailable KPIs. There are zero operational accounts, predictions and outreach dispatches. The Model Lab displays verified source-native aggregates. All 111 regression tests and the browser verification passed. Existing operational modules are tested structurally; company-specific personalization, consent, real workflow efficiency, user satisfaction and causal revenue/retention improvements remain unmeasured.

**Evidence:** [Public dataset platform evaluation and limitations](phase-6-public-platform-evaluation.md) · [Measured aggregates](../analysis/results/v2/public-platform-evaluation/results.json) · [Native platform checks](../analysis/results/v2/public-platform-evaluation/platform-verification.json).
### Step 3. Permission, integration and workflow safeguard verification

The native test suite exercises nine workspace roles, authenticated company/brand isolation, session and membership revocation, source/feature/model contract validation and database row-level security. Controlled transport failures verify redirect/authentication/rate-limit/server errors, malformed provider payloads, incomplete AI output, failed discovery rollback, invalid polling references and revoked provider access. Live read-only Apollo, Clay and Groq credential checks returned HTTP 200; the configured Groq model remains available.

The implementation adds stricter provider and AI response-envelope validation and rechecks account source authority during provider linkage/enrichment. Workflow release approval now requires a successful, side-effect-free preview with current evidence; changed permissions and revoked trigger/source evidence prevent approval and replay, and revoked-source history is withheld. The full regression suite passed 115 cases (24 permissions, 9 integration, 23 workflow, 48 data/model and 11 business regression), with no failures or skips. All six final targeted fault/native cases passed again. Browser verification covers six existing CRM and Model Lab scenarios. These are isolated functional and boundary tests, with no external delivery or actual company data processed.

**Evidence:** [Safeguard verification and limitations](phase-6-safeguard-verification.md) · [Regression results](../analysis/results/v2/safeguard-verification/regression-verification.json) · [Live credential results](../analysis/results/v2/safeguard-verification/live-provider-health.json) · [Browser results](../analysis/results/v2/safeguard-verification/browser-verification.json).
### Additional pre-deployment milestone. MCP server integration

The FastAPI application provides stateless Streamable HTTP MCP access at /mcp, with 20 schema-defined tools spanning company/brand discovery, CRM and source lookup, recorded analytics, model experiments and predictions, AI proposals and workflow dry runs. It negotiates the 2025 protocol lifecycle, verifies the existing expiring bearer session on every request and delegates to reviewed application services subject to tenant, role, source, permission and model compatibility checks. Draft transfer requires explicit confirmation, approvals remain in the application, and operational model or source activation is outside the tool surface.

Native disposable database tests exercise scoped CRM searches, revenue intelligence, AI drafting, workflow graph generation and dry-run traces, and source-native benchmark model prediction and explanation retrieval. The official Python MCP SDK independently negotiated version 2025-11-25, discovered all 20 tools, decoded structured results and verified controlled invalid-argument responses. All 120 full regression tests and ten final targeted protocol/native cases passed. A final five-workspace benchmark check verified all nine MCP prediction replays with no duplicate research records or operational predictions. The server currently uses the existing bearer authentication scheme; remote OAuth discovery and public deployment remain open.

**Evidence:** [MCP architecture, catalog and usage](phase-6-mcp-integration.md) · [Protocol test suite](../tests/test_mcp_protocol.py) · [Official SDK interoperability evidence](../analysis/results/v2/mcp-integration/sdk-verification.json).
### Step 4. Local delivery and portfolio completion

The project owner chose to retain the application and MCP server locally. The existing PostgreSQL 16.16 cluster and FastAPI/Uvicorn process run on loopback ports 55432 and 8000, respectively. A documented launcher resumes the existing native cluster and starts the restricted API process with optional private provider credentials. A local operator command creates a dedicated private portfolio login, seven source-authorized benchmark workspaces and one empty operational CRM workspace. Repeated provisioning preserved workspace counts. A CRM selector correction now excludes benchmark workspaces, while Model Lab retains its source-scoped research selector.

The live HTTP verifier checked eight application and health/documentation routes, rejected an unauthenticated MCP call with 401, authenticated the local user, discovered all 20 tools, executed and replayed all 11 evaluated historical model predictions and verified logout. One KKBox experiment remains withheld by its source eligibility contract. Native checks confirm 11 research prediction records, no operational predictions, accounts or outreach dispatches, and no active operational grants. An independent official MCP client connected through actual loopback HTTP, negotiated 2025-11-25 and retrieved the authorized workspaces.

The final source and model audit reverified 26 audited files, ten enabled contracts and 63 evidence references with zero failures. The actual local browser verified CRM selection and its awaiting-source state, the compatibility monitor, Model Lab selection and chart loading, and login/logout. The connected workspace entry and refreshed real-data interface screenshots are documented in the [UI guide](ui-ux-prototype.md). Six additional browser regression scenarios and all 120 automated native regression tests passed. The [local delivery guide](phase-6-local-delivery.md) documents startup, verification and evidence. The [portfolio case study](PORTFOLIO_CASE_STUDY.md) summarizes business context, architecture, implemented features, comparative research results, skills and limitations.

No public hosting or operational company-data pilot was performed. The completed scope provides a locally executable technical research and automation platform. A future remote deployment would require hosting, TLS, remote OAuth/secret management, production monitoring and source-specific release rights.

**Evidence:** [Local delivery guide](phase-6-local-delivery.md) · [Actual live HTTP verification](../analysis/results/v2/local-delivery/live-http-verification.json) · [Actual local MCP SDK verification](../analysis/results/v2/local-delivery/live-sdk-verification.json) · [Portfolio documentation](PORTFOLIO_CASE_STUDY.md) · [Final verification summary](../analysis/results/v2/local-delivery/verification-summary.json).


## 9. Current limitations and research questions

| Open item | Why it matters | Planned resolution |
|---|---|---|
| Olist true lead outcome coverage | No record of a win is an unknown final disposition | Verify full follow-up and label coverage before actual conversion modeling |
| KKBox exact cohort mapping and time windows | Candidate cohort overlap is incomplete and prior labels may mature after the next prediction cutoff | Validate the source definition, feature windows and mature labels before supervised fitting |
| Operational SaaS buying-intent data | CFPB complaint and SMS labels differ from sales reply intent | Collect authorized labelled business messages and evaluate the approved taxonomy |
| Accounting revenue and cost data | Olist merchandise values do not establish net revenue, profit or actual CAC | Obtain approved financial and attribution records |
| Operational integrations and permissions | Local permission, provider and approval controls are verified; real company source grants remain unavailable | Conduct authorized company onboarding and production-provider validation |
| Measured business impact | Historical model performance does not establish pipeline, conversion or retention uplift | Conduct an authorized pilot and measure relevant outcome metrics |
| Public hosting and remote MCP access | Local loopback delivery is the agreed final scope | When authorized, implement HTTPS, remote client authorization, tenant-specific credentials and production monitoring |

## 10. Final conclusions and learning outcomes

### 10.1 Evaluation against the project objectives

| Objective | Final achievement |
|---|---|
| 1. Tenant-scoped multi-company platform | Implemented PostgreSQL schema, migrations, nine role capabilities, workspace/brand permissions and authenticated CRM |
| 2. Real-data provenance and feature eligibility | Audited historical sources, verified file fingerprints and reviewed source and feature contracts; default-deny operational authorization |
| 3. Develop and evaluate predictive models | Eleven evaluated source-native experiments across segmentation, observed linkage, campaign response, purchase, churn, NLP and forecasting; KKBox withheld pending compatible cohort evidence |
| 4. Explain predictions | Integrated model evidence, model-specific SHAP reports, compatible local individual contributions and Model Lab |
| 5. Integrate CRM, AI and automation | Implemented Apollo/Clay, ICP/ABM, personalized drafts, retention, workflow editor, revenue intelligence and 20 authenticated MCP tools |
| 6. Validate the system and assess usefulness | Completed independent research evaluation, public business dataset technical evaluation, 120 native automated tests, browser and live HTTP/MCP checks. Actual company usefulness, user feedback and impact remain unmeasured |

### 10.2 Answer to the research question

The project demonstrates how source-authorized business records, interpretable models and human-reviewed workflows can be connected in a single local marketing platform. Source policies and tenant boundaries are integral to making a model result actionable: a historical result becomes usable only when its input contract, outcome definition, observation window and current source permissions agree with the intended decision.

The comparative research shows the value of evaluating simpler baselines alongside deep learning. The Olist linkage model supported prioritization with 2.28× lift at 20% capacity, and Iranian telecom random forest achieved 0.899 average precision on its original held-out cohort. Independent evaluation also exposed substantial limitations. The SMS logistic macro F1 declined from 0.971 to 0.459 across communication channels, and a seasonal-naive retail forecast was more accurate than the refitted complex alternatives on the independent test. These results establish source-specific scientific evidence and support cautious model selection, with no inference of B2B conversion or retention improvement.

The six phases and added MCP milestone produced a functional system that connects audited data, model evaluation and explanation, scoped marketing workflows, human approvals and recorded analytics. It also produced reproducible tests, documented architecture and a technical portfolio demonstrating individual project ownership.

### 10.3 Limitations and future work

The project lacked an authorized participating B2B company. Its evaluation therefore combines genuine historical benchmark data and disposable structural workflow probes rather than measured operational performance. The source contracts do not authorize mapping historical consumer or telecom subjects to B2B leads. Accurate accounting revenue, consent records, CRM outcomes, sales-cycle efficiency and real customer feedback require company-specific evidence. Independent validation remains incomplete for several historical model families, and the KKBox contract remains withheld.

The application and MCP server are delivered locally by project-owner decision. Public availability, remote OAuth, durable provider orchestration, production monitoring and source-specific release rights are future deployment work.

### 10.4 Individual learning outcomes

The work integrated marketing operations and commercial KPI design with database architecture, API engineering, machine learning and deep learning, model explainability, frontend design and controlled AI automation. It demonstrates practical ownership of a multi-phase project, including refinement of the scope when real labels or compatible data were unavailable, fair model evaluation, and documentation of actual evidence and unresolved limitations.

The completed portfolio is a locally executable research and automation platform, with the [portfolio case study](PORTFOLIO_CASE_STUDY.md) and [local delivery guide](phase-6-local-delivery.md) providing a concise walkthrough and reproduction steps.

## 11. Milestone history

This is an append-only project log. The phase narratives above are revised as research and implementation evidence develops. Git commit references identify the milestone changes.

| Milestone | Work recorded | Git evidence |
|---|---|---|
| Phase 1.1 | Adopted the 2.0 real-data plan and architecture | [c2651ff](https://github.com/meroebeigi/signal-to-pipeline/commit/c2651ff) |
| Phase 1.2 | Audited Olist, UCI benchmark sources and authorized KKBox dataset | [1fa3596](https://github.com/meroebeigi/signal-to-pipeline/commit/1fa3596) · [b0c7f71](https://github.com/meroebeigi/signal-to-pipeline/commit/b0c7f71) · [3e662e3](https://github.com/meroebeigi/signal-to-pipeline/commit/3e662e3) · [5cb4ff3](https://github.com/meroebeigi/signal-to-pipeline/commit/5cb4ff3) · [3d3d199](https://github.com/meroebeigi/signal-to-pipeline/commit/3d3d199) |
| Phase 1.3 | Implemented source and model eligibility enforcement | [1679f19](https://github.com/meroebeigi/signal-to-pipeline/commit/1679f19) |
| Phase 1.4 | Designed tenant-scoped PostgreSQL schema and data contracts | [6b64b25](https://github.com/meroebeigi/signal-to-pipeline/commit/6b64b25) |
| Phase 2.1 | Evaluated Olist segmentation and observed-win ranking | [1835e74](https://github.com/meroebeigi/signal-to-pipeline/commit/1835e74) |
| Phase 2.2 | Evaluated UCI campaign response and purchase conversion | [6923edf](https://github.com/meroebeigi/signal-to-pipeline/commit/6923edf) |
| Phase 2.3 | Evaluated churn and retention intelligence, documented KKBox readiness | [3da04b4](https://github.com/meroebeigi/signal-to-pipeline/commit/3da04b4) |
| Phase 2.4 | Evaluated merchandise-value forecasting and commercial KPIs | [0683aac](https://github.com/meroebeigi/signal-to-pipeline/commit/0683aac) |
| Phase 2.5 | Audited real messages and evaluated NLP models | [4dcb153](https://github.com/meroebeigi/signal-to-pipeline/commit/4dcb153) |
| Phase 2.6 | Integrated Model Lab and verified SHAP explanations | [1df6b8f](https://github.com/meroebeigi/signal-to-pipeline/commit/1df6b8f) |
| Documentation | Organized README, core values, product scope and six phases | [15f2d49](https://github.com/meroebeigi/signal-to-pipeline/commit/15f2d49) |
| Living report | Consolidated Phase 1–2 evidence and established ongoing report maintenance | [89e5234](https://github.com/meroebeigi/signal-to-pipeline/commit/89e5234) |
| Phase 3.1 | Deployed PostgreSQL and FastAPI foundation, verified 43 tests and six HTTP checks | [30aeb23](https://github.com/meroebeigi/signal-to-pipeline/commit/30aeb23) |
| Phase 3.2 | Implemented authentication, workspace and brand permissions; verified 53 tests | [217809b](https://github.com/meroebeigi/signal-to-pipeline/commit/217809b) |
| Phase 3.3 | Implemented CRM, sales pipeline and audited account CSV import; verified 56 tests | [031ec24](https://github.com/meroebeigi/signal-to-pipeline/commit/031ec24) |
| Phase 3.4 | Integrated authenticated research model serving, Model Lab and prediction history; verified 65 tests | [Verification evidence](../analysis/results/v2/model-serving/verification.json) |
| Phase 3.5 | Implemented CRM provider integration; both live provider operations verified; 70 tests passed | [Implementation and verification](phase-3-apollo-clay.md) |
| Phase 4.1 | Implemented AI ICP generation, reviewed profile versions and explainable ABM target decisions; live Groq structured output verified; 75 regression tests passed | [Implementation and verification](phase-4-icp-abm.md) |
| Phase 4.2 | Implemented permission-aware personalized outreach and versioned human approval; all four live AI channels verified; 80 regression tests passed | [Implementation and verification](phase-4-personalized-outreach.md) |
| Phase 4 plan revision | Removed the planned external campaign delivery integration; renumbered follow-up and workflow editor milestones | [Updated roadmap](signal-to-pipeline-v2-plan.md) |
| Phase 4.3 | Implemented evidence-backed follow-up and reviewed retention recommendations; both bounded live AI tests verified; 84 regression tests passed | [Implementation and verification](phase-4-followup-retention.md) |
| Phase 4.4 | Implemented visual Workflow Studio, AI graph generation, reviewed definitions and side-effect-free dry-run traces; live AI graph verified; 89 regression tests and browser smoke passed | [Implementation and verification](phase-4-visual-workflow-studio.md) |
| Phase 5.1 | Implemented scoped marketing and sales KPI dashboards, charts and brand comparison; verified structural reference calculations; 94 regression tests and browser checks passed | [Implementation and verification](phase-5-marketing-sales-dashboards.md) |
| Phase 5.2 | Implemented observed churn alerts, review lifecycle and recorded-value scenario forecasts; 99 regression tests and browser checks passed; operational model approval remains pending | [Implementation and verification](phase-5-churn-forecast-intelligence.md) |
| Phase 5.3 | Implemented evidence-constrained campaign recommendations, comparative audience charts and reviewed internal campaign tasks; bounded live AI output verified; 103 regression tests and browser checks passed | [Implementation and verification](phase-5-campaign-optimization.md) |

| Phase 5.4 | Implemented source and model compatibility verification and authenticated monitoring; 26 files, 10 contracts, 11 evaluated experiments and 63 evidence references verified with zero audit failures; 106 regression tests and browser checks passed | [Implementation and verification](phase-5-source-model-compatibility.md) |

| Phase 6.1 | Independently evaluated frozen SMS classifiers and reproduced retail RFM and forecasting methods; recorded transfer degradation and remaining model compatibility limits; 109 regression tests and seven targeted tests passed | [Independent validation study](phase-6-independent-validation.md) |

| Phase 6.2 | Revised company pilot to public-source evaluation; verified six datasets, five benchmark workspaces, nine source-authorized research predictions and all six operational source denials; 111 regression tests and browser check passed | [Evaluation and limitations](phase-6-public-platform-evaluation.md) |

| Phase 6.3 | Verified permissions, provider integration and workflow safeguards; hardened malformed responses, account source checks, stale workflow preview approval and revoked history; 115 full regression checks, six final targeted checks, three live credentials and six browser scenarios verified | [Safeguard verification](phase-6-safeguard-verification.md) |

| Phase 6 MCP | Implemented 20 authenticated MCP tools using existing CRM, Model Lab, analytics and AI workflow services; verified official SDK discovery and native source/role controls; 120 regression tests and ten targeted checks passed | [MCP integration](phase-6-mcp-integration.md) |

| Phase 6.4 | Completed local loopback application and MCP delivery, provisioned seven private research workspaces and one empty CRM workspace, verified all eleven evaluated model replays, final 120 regression tests, browser checks and portfolio documentation | [Final local delivery](phase-6-local-delivery.md) |

| Phase 6.4 UI refresh | Replaced the fictional prototype with a connected entry to the authenticated CRM and Model Lab; verified eight real-data experiment views, 11 screenshots, zero browser errors and all 120 automated regression tests; prepared a plain-language final report | [UI guide](ui-ux-prototype.md) · [Browser verification](../analysis/results/v2/local-delivery/live-browser-verification.json) · [Final report](FINAL_REPORT.md) |

## 12. Sources, technical evidence and reproduction

The detailed phase documentation throughout this report contains original dataset attribution, publisher links, licensing information, source audit findings, preprocessing, model parameters and reproduction instructions. The primary evidence is versioned within the repository.

- [Olist datasets](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and [Olist marketing funnel](https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist).
- [UCI Bank Marketing](https://archive.ics.uci.edu/dataset/222/bank+marketing), [Online Shoppers](https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset), [Iranian Churn](https://archive.ics.uci.edu/dataset/563/iranian+churn+dataset) and [SMS Spam Collection](https://archive.ics.uci.edu/dataset/228/sms+spam+collection).
- [KKBox WSDM Cup churn challenge](https://www.kaggle.com/competitions/kkbox-churn-prediction-challenge).
- [CFPB consumer complaint data](https://www.consumerfinance.gov/data-research/consumer-complaints/) and the documented [Hvitfeldt and Silge historical extract](https://smltar.com/appendixdata).
- [Audited source inventory](../data/V2_DATA_INVENTORY.md), [aggregate evaluation reports](../analysis/results/v2/), [research model catalog](../models/v2/research-registry.json) and [repository overview](../README.md).

Raw historical records, private individual example files and trained weights are excluded from Git. Any public portfolio export must respect the source-specific release rights and privacy conditions. This final report is the canonical narrative for the completed local delivery, and the linked phase documents provide the deeper technical appendix.
