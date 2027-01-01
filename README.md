# Signal to Pipeline 2.0

**AI-powered B2B marketing automation and revenue intelligence.**

Signal to Pipeline is a solo Copenhagen TechLabs project designed to connect marketing, sales and customer success through a multi-company platform. It combines audited data, machine learning, explainable AI, human-approved outreach, marketing automation and commercial analytics.

The platform focuses on the complete customer journey, from prospect discovery and qualification to conversion, retention and revenue measurement. Each company can manage its own brands, lifecycle stages, qualification rules and approval workflows.

[Final project report (PDF)](docs/Signal-to-Pipeline-2.0-Final-Report.pdf) · [Plain-language report source](docs/FINAL_REPORT.md) · [Detailed living report](docs/PROJECT_REPORT.md) · [Portfolio case study](docs/PORTFOLIO_CASE_STUDY.md) · [Local delivery guide](docs/phase-6-local-delivery.md) · [Project roadmap](docs/signal-to-pipeline-v2-plan.md) · [System architecture](docs/system-architecture-v2.md) · [Connected workspace](prototype/index.html) · [Research Model Lab](http://127.0.0.1:8000/model-lab/)

## Mentor-aligned core MVP

Open the **Core MVP walkthrough** at `http://127.0.0.1:8000/prototype/core-mvp/` after starting the local app (or open [the guide HTML](prototype/core-mvp.html) directly). The seven-module core demonstration is deliberately narrower than the full 2.0 platform. It preserves the current PostgreSQL/FastAPI architecture, source-native research, human review and additional features. **The local technical scope is implemented; an authorized operational company pilot remains pending.**

- [Seven-module core MVP, demo and pilot runbook](docs/core-mvp.md)
- [Technical blueprint alignment: database, APIs, evaluation and validation gates](docs/blueprint-alignment.md)
- [Eight-minute presentation and Q&A outline](docs/core-mvp-presentation.md)
- [Reviewed handoff implementation and operational readiness milestones](docs/operational-pilot-readiness.md)

Run `python scripts/verify_core_mvp.py` from the repository root to verify route definitions and reconcile recorded evidence without credentials or raw data. With the existing local portfolio running, `python scripts/verify_core_mvp.py --live` additionally checks the authenticated read paths and current OpenAPI, without creating business records or sending outreach. These checks do not replace the original native regression suite or establish end-to-end operational validation.

The Outreach & approval queue implements an explicit **reviewed sales handoff** for a matching open opportunity, with exact approval and permission rechecks at request and acceptance. No message is sent. The existing independent manual handoff remains available. Run `python -m scripts.check_operational_readiness` (optionally `--live`) for separate pilot gates. Offline policy/contract tests have been executed; the new native integration test, live browser verification and real company pilot remain pending.

## Core values

| Value | What it means in practice |
|---|---|
| Real data and scientific rigor | Use traceable, authorized records. Audit data quality and labels, evaluate models on appropriate held-out data, and account for uncertainty. |
| Commercial relevance | Translate segmentation, scoring, intent, churn and forecasting into decisions that marketing, sales and customer success teams can review and act on. |
| Explainable AI | Show model provenance, input feature contracts, evaluation metrics and feature contributions so users can understand predictions. |
| Privacy and responsible automation | Protect workspace data, check channel eligibility, require human approval before external outreach, and maintain auditable decisions. |
| Scalability and ownership | Design reusable services, versioned data contracts, multi-company and multi-brand separation, documented integrations and reproducible research. |
| User-centered design | Provide clear, accessible workflows and actionable dashboards with a minimal Scandinavian-inspired interface. |

## Product workspaces

| Workspace | Purpose |
|---|---|
| Overview and CRM | Company, brand, account and contact records, lifecycle stages, activity and sales handovers |
| ICP and ABM | Ideal customer profile discovery, account segmentation and prioritization |
| Prospect discovery | Apollo research and Clay enrichment, with source traceability |
| AI workspace and campaigns | Message intent, individual outreach drafts, approvals, follow-up and recorded campaign activity |
| Workflow Studio | Editable, validated marketing and sales automation with triggers, conditions, AI tools and approvals |
| Customer health | Churn indicators, retention priorities and reviewed recommendations |
| Model Lab | Research catalog, model comparisons, model performance, global SHAP and individual prediction explanations |
| Revenue analytics | Funnel reporting, attribution, recorded revenue, forecasts and commercial KPIs |
| Integrations and settings | Workspace administration, roles, credential management, synchronization and audit logs |

The local application includes the [CRM](http://127.0.0.1:8000/crm/), [authenticated Model Lab](http://127.0.0.1:8000/model-lab/), [API documentation](http://127.0.0.1:8000/docs) and authenticated MCP endpoint at http://127.0.0.1:8000/mcp. Seven private research workspaces and one empty operational workspace are available locally. Operational model and provider source approval remain pending. Both provider connections have passed bounded live tests.

## Implementation roadmap

| Phase | Deliverable | Status |
|---|---|---|
| 1 | Scope and data architecture | Completed |
| 2 | Machine learning and data science | Research milestones completed; specific validation prerequisites remain open |
| 3 | Core application | Completed locally; operational source approval pending |
| 4 | AI automation | Completed locally — ICP, ABM, outreach, retention and Workflow Studio |
| 5 | Revenue intelligence | Implemented — dashboards, churn alerts, forecasting scenarios, campaign optimization and compatibility monitoring |
| 6 | Testing and local delivery | Completed for the agreed local scope; portfolio and final report prepared |

### Phase 1 — Scope and data architecture

Establish the product scope, source provenance and data foundation for a multi-company B2B platform.

| Step | Deliverable | Documentation |
|---|---|---|
| 1 | Define product requirements, research policy and system architecture | [Product plan](docs/signal-to-pipeline-v2-plan.md) · [Architecture](docs/system-architecture-v2.md) |
| 2 | Audit real-data provenance, quality, licensing and eligibility | [Data inventory](data/V2_DATA_INVENTORY.md) · [Source registry](data/dataset-registry-v2.json) |
| 3 | Implement the executable eligibility guard for training, source relationships and model loading | [Eligibility guard](docs/phase-1-eligibility-guard.md) |
| 4 | Design the multi-company PostgreSQL database, relationships and executable data contracts | [Database design and contracts](docs/phase-1-multi-company-database.md) |

**Audited historical datasets**

- [Olist marketing funnel and e-commerce](docs/phase-1-olist-data-audit.md)
- [UCI Bank Marketing](docs/phase-1-bank-marketing-data-audit.md)
- [UCI Online Shoppers](docs/phase-1-online-shoppers-data-audit.md)
- [UCI Iranian Churn](docs/phase-1-iranian-churn-data-audit.md)
- [KKBox subscription churn](docs/phase-1-kkbox-data-audit.md)

The local raw archives are excluded from Git. Native PostgreSQL deployment and the initial FastAPI foundation are complete in Phase 3 Step 1.

### Phase 2 — Machine learning and data science

Develop, evaluate and document independent historical research benchmarks using audited real-source data.

| Step | Deliverable | Documentation |
|---|---|---|
| 1 | Olist seller/customer segmentation and observed-win lead scoring | [Methods and results](docs/phase-2-olist-models.md) |
| 2 | Campaign response and purchase conversion prediction using UCI datasets | [Methods and results](docs/phase-2-uci-marketing-models.md) |
| 3 | Iranian telecom churn and retention intelligence, plus KKBox eligibility assessment | [Methods and results](docs/phase-2-churn-models.md) |
| 4 | Olist merchandise-value forecasting and commercial intelligence | [Methods and results](docs/phase-2-olist-forecasting.md) |
| 5 | Real-message NLP, complaint issue routing and SMS screening | [Source audit](docs/phase-2-intent-data-audit.md) · [Methods and results](docs/phase-2-message-intent-models.md) |
| 6 | Research Model Lab, SHAP and model-specific explanations | [Model Lab and explainability](docs/phase-2-model-lab.md) |

**Selected benchmark results**

| Research task | Selected result |
|---|---|
| Olist segmentation | K-means on 2,944 sellers and 93,040 shoppers |
| Olist observed-win ranking | Logistic regression, 2.28x lift at top-20% follow-up capacity |
| UCI bank response | Prior-outcome rule, 1.82x held-out top-20% lift; PyTorch was selected on full-feature validation |
| UCI shopper arrival conversion | Logistic regression, 1.95x held-out top-20% lift |
| UCI Iranian telecom churn | Random forest, 0.899 average precision and 5.89x lift at top-10% capacity |
| Olist merchandise forecasting | Holt-Winters, 10.50% held-out seven-day WAPE |
| CFPB complaint issue routing | TF-IDF Logistic Regression, 58.95% exact accuracy and 85.52% top-three accuracy |
| UCI SMS screening | TF-IDF Logistic Regression, 98.65% held-out accuracy |
| Research Model Lab | 12 experiment cards, 14 global attribution reports and 42 local individual explanations |

These results describe different historical outcomes and evaluation designs. Operational B2B sales, retention or financial impact requires compatible authorized company data and independent validation.

**Open research and application prerequisites**

- Establish complete Olist outcome coverage before true lead-conversion modeling.
- Resolve KKBox exact cohort mapping, feature availability and label maturity before restricted academic training.
- Collect authorized B2B SaaS buying-intent messages with verified labels.
- Obtain authorized revenue and cost data for accounting-based forecasting.
- Obtain independent approval for operational model serving; the authenticated research Model Lab is implemented.

**Model Lab and evidence**

- [Interactive Model Lab prototype](prototype/model-lab.html)
- [Research model catalog](models/v2/research-registry.json)
- [Aggregate evaluation and visualization outputs](analysis/results/v2/)
- [Active application model registry](models/v2/registry.json) — operational models awaiting approval

![Olist observed-win global SHAP](analysis/results/v2/model-lab/olist_observed_win_xgboost_global.png)

### Phase 3 — Core application (completed locally)

- [x] Create and verify the PostgreSQL database and FastAPI services. [Implementation and verification](docs/phase-3-postgresql-fastapi.md).
- [x] Implement authentication, company workspaces and role-based permissions. [Implementation and verification](docs/phase-3-auth-workspaces.md).
- [x] Build authenticated CRM and configurable sales pipeline interfaces. [Implementation and verification](docs/phase-3-crm-pipeline.md).
- [x] Integrate the evaluated source-compatible research models into authenticated Model Lab. [Implementation and verification](docs/phase-3-model-integration.md).
- [x] Connect Apollo prospect discovery and Clay enrichment. CRM integration and both live provider operations verified; real-company source approval remains pending. [Implementation and verification](docs/phase-3-apollo-clay.md).

### Phase 4 — AI automation (completed locally)

- [x] Develop the ICP generation and ABM assistant, with reviewed evidence, explainable account fit and human approval. [Implementation and verification](docs/phase-4-icp-abm.md).
- [x] Build personalized outreach and the human approval queue, including four channels, permission evidence and versioned reviews. [Implementation and verification](docs/phase-4-personalized-outreach.md).
- [x] Develop evidence-backed AI follow-up drafts and retention recommendations, with reviewed internal tasks. [Implementation and verification](docs/phase-4-followup-retention.md).
- [x] Build the AI-powered visual workflow editor with versioned definitions, review and dry-run traces. [Implementation and verification](docs/phase-4-visual-workflow-studio.md).

### Phase 5 — Revenue intelligence (implemented)

- [x] Build authenticated marketing and sales dashboards with interactive filters, charts and brand-level comparisons. [Implementation and verification](docs/phase-5-marketing-sales-dashboards.md).
- [x] Integrate observed churn alerts, recorded-value forecasting scenarios and historical Model Lab links. [Implementation and verification](docs/phase-5-churn-forecast-intelligence.md).
- [x] Add evidence-constrained campaign optimization recommendations, audience comparison and human-reviewed internal tasks. [Implementation and verification](docs/phase-5-campaign-optimization.md).
- [x] Implement the source and model compatibility verification and authenticated monitoring dashboard. [Implementation and verification](docs/phase-5-source-model-compatibility.md).

### Phase 6 — Testing and local delivery (completed)

- [x] Conduct independent real-data validation study, document transfer failures and outstanding model-specific compatibility requirements. [Implementation and results](docs/phase-6-independent-validation.md).
- [x] Conduct public business dataset platform evaluation in source-authorized benchmark workspaces. [Implementation and limitations](docs/phase-6-public-platform-evaluation.md). Actual company pilots remain future validation.
- [x] Verify permissions, integrations and workflow safeguards with native, fault-injection, live credential and browser checks. [Implementation and results](docs/phase-6-safeguard-verification.md).
- [x] Add an authenticated MCP server exposing 20 source-scoped CRM, model, analytics and AI workflow tools. [MCP architecture and usage](docs/phase-6-mcp-integration.md).
- [x] Deliver the application and MCP server locally, verify runtime and UI, prepare portfolio documentation and finalize the project report. [Local delivery](docs/phase-6-local-delivery.md).

All phases follow the [authoritative detailed roadmap](docs/signal-to-pipeline-v2-plan.md). The [living project report](docs/PROJECT_REPORT.md) records completed work, methods, results, limitations and milestones as development progresses.

## System architecture

```mermaid
flowchart LR
    A["Authorized sources"] --> B["Ingestion and validation"]
    B --> C["Workspace-isolated CRM and feature layer"]
    C --> D["Compatible predictive models and Model Lab"]
    C --> E["AI workflow and business intelligence"]
    D --> E
    E --> F["Human review and permission checks"]
    F --> G["Authorized execution and analytics"]
    G --> B
```

The implemented local architecture includes PostgreSQL, FastAPI, authenticated CRM, Model Lab, analytics, AI workflows and the authenticated MCP tool layer. Source contracts, user permissions and human review govern operational actions.

**Technology stack**

| Layer | Implemented local stack |
|---|---|
| Data and persistence | Python, Pandas, native PostgreSQL 16, psycopg, reviewed SQL migrations and Pydantic contracts |
| ML and forecasting | Scikit-learn, XGBoost, PyTorch, SciPy, model-specific SHAP explanations |
| Visualization and UI | Matplotlib, HTML, CSS and JavaScript with authenticated interactive CRM and Model Lab |
| APIs and AI automation | FastAPI, Uvicorn, Apollo, Clay, Groq and stateless Streamable HTTP MCP |
| Testing and delivery | Python unittest, native PostgreSQL integration, Playwright/Chrome, official MCP SDK, Compose and GitHub |

### Languages and implementation responsibilities

| Language or format | Where it is used | What it implements |
|---|---|---|
| Python | [backend/](backend/), [analysis/v2/](analysis/v2/), [database/v2/contracts.py](database/v2/contracts.py), [tests/](tests/) | FastAPI routes and business services, authentication, integrations, evidence validation, analytics, data preparation, model training and inference, explainability, MCP tools and automated tests |
| SQL and PL/pgSQL (PostgreSQL) | [database/v2/](database/v2/) | Eight versioned migrations, data tables, keys and relationships, transactional constraints, indexes, functions, grants and row-level security |
| HTML | [frontend/crm/index.html](frontend/crm/index.html), [frontend/model-lab/index.html](frontend/model-lab/index.html) | Page structure, forms, navigation, workspace selectors and accessibility labels |
| CSS | [CRM styles](frontend/crm/style.css), [Model Lab styles](frontend/model-lab/style.css) | Responsive layouts, visual design, cards, tables, dashboards and the purple, black and white interface |
| JavaScript | [frontend/crm/](frontend/crm/), [frontend/model-lab/app.js](frontend/model-lab/app.js), [tests/](tests/) | Browser state, authenticated HTTP requests, forms, dynamic tables and charts, visual workflow editor and Playwright browser verification |
| JSON | [source registry](data/dataset-registry-v2.json), [model registry](models/v2/research-registry.json), [data contract schema](database/v2/data-contracts-v2.schema.json), [results](analysis/results/v2/) | Data and model provenance, schema validation, structured AI outputs, REST/MCP messages and reproducible aggregate evaluation records |
| PowerShell | [scripts/Start-Local.ps1](scripts/Start-Local.ps1) | Local loopback startup, environment loading, PostgreSQL readiness and API process lifecycle |
| YAML | [compose.yaml](compose.yaml) | Portable PostgreSQL container configuration and local persistent storage |
| Markdown and Mermaid | [docs/](docs/), [README](README.md) | Methodology, architecture diagrams, test evidence, operating instructions and portfolio documentation |

The browser frontend uses native HTML, CSS and JavaScript. Python is the server and research implementation language. SQL is the relational data and permission layer. React, TypeScript, SQLAlchemy and an external workflow queue were considered in planning and are future implementation options.

### How the application components connect

1. **Frontend.** FastAPI mounts the two static applications at `/crm/` and `/model-lab/`. JavaScript calls scoped JSON REST endpoints using the browser's expiring bearer session token. The CRM uses separate modules for revenue dashboards, customer intelligence, campaign optimization, compatibility monitoring and the visual workflow editor. Model Lab renders source-specific experiment metadata, charts and authorized prediction results.
2. **Backend.** [main.py](backend/main.py) starts FastAPI and registers domain-specific routers. Route modules validate Pydantic inputs and delegate to Python services, including [crm.py](backend/crm.py), [integrations.py](backend/integrations.py), [dashboard.py](backend/dashboard.py), [workflows.py](backend/workflows.py) and [retention.py](backend/retention.py). The services enforce role and source eligibility, record audit events and handle transactional commands.
3. **Database.** [database.py](backend/database.py) connects through psycopg using a restricted PostgreSQL login. Each authenticated request applies transaction-local identity and workspace scope. SQL migrations establish organizations, brands, CRM facts, source authorization, prediction provenance, workflow versions and permission controls. RLS and composite foreign keys enforce boundaries at the database layer.
4. **Machine learning.** [analysis/v2/](analysis/v2/) contains distinct data audits, feature builders and training/evaluation scripts using Pandas, Scikit-learn, XGBoost, PyTorch and SciPy. [eligibility.py](analysis/v2/eligibility.py) verifies registered source and feature contracts. [research_models.py](backend/research_models.py) loads verified fitted artifacts and serves only compatible, source-native research observations. Matplotlib produces reproducible evaluation charts; Model Lab displays them and model-specific explanations.
5. **AI and external integrations.** Apollo and Clay services use server-side HTTP clients to submit authorized discovery or enrichment requests. Groq services generate structured ICP, outreach, retention, workflow and campaign recommendation proposals. Source checks, typed schemas, request idempotency, evidence fingerprints and human approval govern their use.
6. **MCP.** [mcp_routes.py](backend/mcp_routes.py) implements authenticated Streamable HTTP JSON-RPC at `/mcp`, while [mcp_tools.py](backend/mcp_tools.py) exposes 20 schema-defined tools that reuse the same CRM, model, analytics and workflow services. The same database and permission policies apply to MCP calls.
7. **Verification and delivery.** Python unittest exercises the native database, API services, permissions, model contracts and provider faults. Node.js and Playwright test the browser interfaces. The official MCP SDK independently verifies protocol interoperability. PowerShell starts the local environment, and separate delivery scripts verify the running application.
**Local access:** Run the [local launcher](scripts/Start-Local.ps1) using the configured Python environment. See the [delivery guide](docs/phase-6-local-delivery.md) for private credential and source setup.

![Local Model Lab](analysis/results/v2/local-delivery/local-model-lab.png)

## Repository guide

```text
analysis/v2/             Audits, research pipelines and explainability
analysis/results/v2/     Aggregate model evaluation and charts
data/                    Data inventory and eligibility registry
backend/                 FastAPI, authentication, CRM and migration tooling
frontend/crm/            Authenticated CRM and sales pipeline interface
frontend/model-lab/      Authenticated research prediction and explainability interface
database/v2/             PostgreSQL migrations and data contracts
docs/                    Phase-by-phase methodology and roadmap
models/v2/               Research and active model registries
prototype/               Connected workspace entry and historical research catalog
tests/                   Eligibility, database, CRM, MCP and Model Lab regression checks
scripts/                 Local launcher and delivery verification
```

To explore the live research interface, start the local backend and open [the connected workspace](http://127.0.0.1:8000/prototype/) or [Model Lab](http://127.0.0.1:8000/model-lab/). For individuals with local trained artifacts and explanations, load the verified local explanation bundle as described in the [Model Lab reproduction guide](docs/phase-2-model-lab.md#5-reproduce).

Final verification includes 120 passing regression tests, six structural browser scenarios, actual local browser verification and live MCP checks across all 11 evaluated experiments. The standalone model pipelines and exact reproduction instructions are documented in their respective phase reports.

## Data governance and legacy work

Historical data and trained artifacts remain local. The current research policy requires real and audited source data. The eligibility guard enforces feature contracts and permitted benchmark use. Public release and operational company access require source-specific rights, privacy and authorization review.

The historical 1.x experiments are documented in the [legacy index](docs/legacy-experiments.md). Their methodology remains available for reference; the current research evidence and deployment roadmap use the 2.0 source policy.

## Connected real-data UI

The former fictional CRM prototype now opens the authenticated local CRM or Model Lab. Research screens retrieve source-labelled results from FastAPI, using real public datasets. The operational CRM stays empty until an authorized business source is connected. The renewed browser check verified eight real-data experiment views and captured 11 screenshots, and all 120 automated regression tests passed. See the [UI guide and current screenshots](docs/ui-ux-prototype.md). KKBox remains restricted until its target and time-window checks pass.
