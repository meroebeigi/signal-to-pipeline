# Signal to Pipeline 2.0 — Portfolio case study

**Individual project · Copenhagen TechLabs · AI and the future of work**

## Business challenge

B2B marketing, sales and customer success teams often work across separate prospecting, CRM, analytics and automation systems. This project explores how to combine their workflows with accountable AI, predictive research and source-aware data governance in one local multi-company platform.

## Solution

I designed and implemented a marketing automation and revenue intelligence platform covering lead acquisition, account-based marketing, lifecycle and pipeline management, AI-assisted outreach, retention, workflow design and analytics. The system uses source contracts and role-based permissions to determine what information and actions are suitable for each workspace.

The native application runs locally with PostgreSQL, FastAPI, Uvicorn and a custom HTML/CSS/JavaScript interface. Research workflows use Python, Pandas, Scikit-learn, XGBoost, PyTorch, SciPy, SHAP-compatible model-specific explanations and Matplotlib. Apollo, Clay and Groq were integrated through server-side APIs. A 20-tool authenticated MCP server enables compatible AI agents to discover and call scoped services.

```mermaid
flowchart LR
    A["Audited data and authorized inputs"] --> B["Eligibility and feature contracts"]
    B --> C["PostgreSQL / workspace-scoped records"]
    C --> D["FastAPI services"]
    D --> E["CRM / revenue intelligence"]
    D --> F["Research Model Lab"]
    D --> G["AI and Workflow Studio"]
    D --> H["MCP tools"]
    G --> I["Human review and permission checks"]
    F --> J["Evaluation and explanations"]
```

## Product walkthrough

### Revenue intelligence and source governance

The actual local CRM opens to an empty operational workspace, where metrics remain unavailable until an independently authorized company source exists. This intentional state demonstrates how the platform avoids presenting historical research data as a live sales pipeline.

![Local CRM and revenue intelligence](../analysis/results/v2/local-delivery/local-crm.png)

The compatibility monitor summarizes research verification, current source permissions and operational lineage.

![Local compatibility monitor](../analysis/results/v2/local-delivery/local-compatibility.png)

### Data science, deep learning and explainability

Model Lab serves source-compatible historical evaluations, charts and registered predictions. It shows the original feature contract, source, model version, performance and limitations. The screenshot below shows the actual local research interface.

![Local Model Lab — Iranian telecom churn](../analysis/results/v2/local-delivery/local-model-lab.png)

### AI-assisted workflow and campaign decisions

The platform connects authorized prospect discovery and enrichment to reviewed ICP/ABM criteria, outreach draft generation, follow-up, retention and campaign recommendations. Workflow Studio validates automation graphs and records side-effect-free previews. Human review and current channel permission are mandatory where applicable.

The following previously verified illustration uses isolated structural calculation inputs to demonstrate the dashboard layout and campaign decision workflow.

![Campaign optimization browser verification](../analysis/results/v2/campaign-optimization/structural-campaign.png)

## Research findings

| Research task | Measured historical result |
|---|---|
| Olist lead ranking | Logistic regression achieved 2.28× lift at the top 20% follow-up capacity for recorded-win linkage |
| Customer segmentation | 93,040 Olist customers, silhouette 0.714; independent UCI retail method reproduction silhouette 0.436 on 4,337 customers |
| Campaign response | UCI bank response prior-outcome rule achieved 1.82× held-out top-20% lift |
| Shopper purchase | Arrival-context logistic regression achieved 1.95× held-out top-20% lift |
| Churn | Iranian random forest average precision 0.899 and 5.89× lift at top-10% capacity |
| Forecasting | Olist Holt-Winters weekly WAPE 10.50%; independent retail seasonal-naive method achieved 16.30% |
| NLP generalization | Original SMS logistic macro F1 0.971 fell to 0.459 on independent YouTube comments |

These results have distinct populations, outcomes, observation periods and evaluation designs. Independent retail forecasting used source-native method refitting rather than transferring currency-specific weights. The NLP transfer decline documents a meaningful limitation on deploying a model across communication channels.

![Independent validation comparison](../analysis/results/v2/independent-validation/independent-validation.png)

## Technical evaluation

- Eight approved historical benchmark source entries, 26 fingerprint-verified input files and ten enabled feature contracts.
- 12 research experiment cards, comprising 11 evaluated experiments and one withheld KKBox experiment.
- 20 authenticated MCP tools and 11 evaluated model prediction replays verified through the running local endpoint.
- Seven private research workspaces and one empty operational CRM workspace.
- Eight reviewed database migrations, 59 application tables, 50 RLS-enabled tables and 119 policies.
- 120 automated regression tests, six isolated browser scenarios and actual local browser verification.
- Bounded live Apollo, Clay and Groq integration evidence, plus controlled fault-handling and permission tests.

## Skills demonstrated

| Marketing automation and RevOps | AI automation and data science |
|---|---|
| CRM and pipeline design, lifecycle handoffs | API and MCP tool design, structured LLM outputs |
| B2B account-based marketing and ICP | Python, SQL, model pipelines and feature contracts |
| Enrichment and provider integration | K-means, logistic regression, random forest, XGBoost and PyTorch |
| Funnel and campaign reporting, attribution coverage | Held-out model comparison, transfer validation and explainability |
| Consent-aware outreach approval and governance | Authentication, RLS, idempotency, dry-run safeguards and testing |
| UI/UX design and documentation | Reproducible research and transparent evaluation |

## Outcome and boundaries

The completed deliverable is a locally executable research and automation platform. A participating B2B company did not provide approved operational data, so real conversion uplift, ROI, retention impact and productivity improvement remain unmeasured. Research benchmark models retain their source-specific restrictions. The application and MCP server remain local by design, and the repository retains documentation and aggregate evidence without secrets or private source records.

## Project links

- [Final project report](PROJECT_REPORT.md)
- [Local delivery and reproduction guide](phase-6-local-delivery.md)
- [System architecture](system-architecture-v2.md)
- [MCP tool catalog and integration](phase-6-mcp-integration.md)
- [Independent real-data evaluation](phase-6-independent-validation.md)
- [Public business dataset technical evaluation](phase-6-public-platform-evaluation.md)
- [Safeguard verification](phase-6-safeguard-verification.md)
- [GitHub repository](https://github.com/meroebeigi/signal-to-pipeline)
