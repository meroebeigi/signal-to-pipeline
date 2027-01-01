# Technical blueprint alignment and review

This review maps the mentor's proposed CRM MVP (sections 4–13; M1–M7) to the current Signal to Pipeline 2.0 code and documented verification. No restricted blueprint, raw records, credentials or model artifacts are redistributed. The narrower [core demonstration](core-mvp.md) is the immediate deliverable; the existing broader product architecture, research and role controls are preserved.

## Decisions and reasons

| Proposal | Existing implementation / decision | Rationale and remaining action |
|---|---|---|
| Fixed fictional hardware CRM dataset | Retain audited real historical sources and separately authorized operational sources | Fictional data can exercise software, not establish real-world model performance. Real independent benchmarks do not form one company's lifecycle. Obtain permitted company data for an actual pilot. |
| SQLite and one workspace | Retain PostgreSQL with composite keys, migrations, RLS, workspace and brand scoping | SQLite is reasonable for a one-user snapshot MVP; tenant isolation is an explicit existing product requirement. Do not replatform. |
| FastAPI orchestration | Retained; scoped routers + transactional services | Reuse current typed schemas and authorization, avoid parallel competing endpoints. |
| K-means and logistic regression | Keep simple baselines and source-specific comparative experiments | Logistic is the tentative Olist observed-win ranking choice; complex models only when evidence supports selection. |
| Rule follow-up and AI email drafting | Retain reviewable drafts, current eligibility, task/preview and manual handoff | No external send or autonomous executor; the opt-in reviewed handoff links the exact approved revision to an opportunity and still requires explicit human request and acceptance. |
| Streamlit/Plotly/Figma | Retain existing responsive browser UI, FastAPI JSON endpoints and charts | Streamlit is adequate for a quick analytics proof; existing interface supports custom CRM and workflow interactions. No redesign needed; use the guided demonstration. |
| Historical revenue reporting | Retain source-scoped recorded KPIs and separately label research forecasts | Forecasts are not accounting revenue or causal effects. |
| Implementation roadmap | Retain six completed local phases and add focused verification and pilot acceptance | Avoid restarting completed work, distinguishing local implementation from operational validation. |

## Database relationship and lineage review

The following crosswalk is based on [schema and relational contracts](phase-1-multi-company-database.md), [implemented service architecture](system-architecture-v2.md) and actual route modules. Tables/relationships are conceptual groups; a proposed table is not automatically an implemented user-facing API.

| Blueprint concept | Existing storage | Review outcome |
|---|---|---|
| Account, lead, product, sales agent, opportunity | workspaces, brands, accounts, contacts, pipeline_stages, opportunities, membership/ownership | Company context, source authorization and account/opportunity relationships are richer than one CSV schema. There is no equivalent dedicated product master required by the core; use only known product facts, no invented product catalogue. |
| Imports and validation | source_catalog, source_files, source_authorizations, import_jobs, import_rows | Authorized native keys/hash, per-row lineage and outcomes; preserve source version and errors. Do not silently overwrite prior imports. |
| Account/opportunity features and models | feature_contracts, feature_snapshots, model_versions, predictions; separate research_prediction_runs | Version, fit/feature contracts, source, cutoff and prediction history are necessary. Benchmark experiment and operational registry are distinct. Do not collapse to latest scores only. |
| Tasks and sales assignment | activity_events, tasks, pipeline_stages, stage_history, handoffs | Explicit scoped opportunity, assignee, status/history and decision. The workflow engine is preview-only; a workflow preview does not create an actual task. |
| Drafts and approval | permission_events, channel_permissions, outreach_drafts, outreach_reviews | Review refers to immutable revision, current eligibility and human decision. Approval is not dispatch. Keep review timestamp/actor/evidence in review history. |
| Workflow/activity/run metadata | workflow_versions, workflow_releases, workflow_runs, workflow_steps, audit_events | Distinct versions, dry runs and human review; no external action from preview. Do not overwrite step history. |
| Revenue/KPIs | opportunities, stage_history, revenue_events, campaign_spend, attribution_allocations | Distinguish won/booked amount, recorded money and coverage; calculate per currency/period. Cost/ROI missing unless source records establish it. |

**Reviewed handoff implementation:** an explicit outreach-linked handoff now uses the existing append-only trigger event to persist exact draft/review/permission references, contact/account/opportunity, request ID, assignee and SLA. It rechecks latest revision, approval, active source and channel eligibility when requested and accepted. It uses existing relational opportunity/event links plus application-validated JSON evidence, not new draft/review FKs. Ordinary manual handoff remains separate. Native integration rerun and authorized pilot evidence remain pending; see [operational readiness and test plan](operational-pilot-readiness.md).

## API and module integration review

All operational examples use `/api/v2/workspaces/{workspace_id}/brands/{brand_id}` as prefix, and research uses `/api/v2/workspaces/{workspace_id}/model-lab`. Service code validates roles, provenance and current authorization, and user context is not accepted from spoofable request fields.

| Module | Current endpoint equivalents | Scope and dependencies |
|---|---|---|
| M1 | GET /crm/{resource}; POST /crm/imports/accounts, /crm/accounts, /crm/contacts, /crm/opportunities | Requires approved source for writes. Import receives registered file ID and SHA-256, not arbitrary uploaded URL. |
| M2 | GET /experiments; POST /experiments/{experiment}/predict (research prefix) | Exact grant, experiment/model, source-native sample and request ID. |
| M3 | Same research endpoints; GET /abm/profiles and /abm/profiles/{key}/rank; GET /compatibility | Source-native ranking separate from human-reviewed ABM score. Operational ML remains unapproved. |
| M4 | GET /outreach/queue; POST /outreach/drafts, /outreach/drafts/{key}/edit, /outreach/drafts/{key}/review | Contact, current channel eligibility, user-confirmed transfer, review exact revision. |
| M5 | GET /workflows/versions and /workflows/triggers; POST /workflows/versions/{key}/dry-run and /review; POST /crm/opportunities/{record_id}/handoffs, /crm/opportunities/{record_id}/reviewed-handoffs and /crm/handoffs/{record_id}/decision | Version/graph and authorized event, no live execution; reviewed handoff requires current approved evidence and separate human acceptance. |
| M6 | GET /dashboard?start=…&end=…; GET /compatibility | Brand scope, date/currency/market, current eligible source. |
| M7 | /prototype/, /prototype/core-mvp/, /crm/, /model-lab/; /openapi.json | Session, role, explicit workspace. |
| Extensions | /integrations/discover and /enrich, /customer-success/*, /intelligence/*, /campaign-optimization/*; /mcp | Existing scoped and guarded services; not mandatory for the focused core. |

Validate contract coverage with `python scripts/verify_core_mvp.py`; optional `--live` compares current OpenAPI and reads the relevant scoped services, without sending messages or creating business evidence. This verifies route names and availability, not all transaction semantics. Existing phase tests remain authoritative for validation behavior.

## Model evaluation and transfer review

| Task | Existing evidence | Requirement before operational use |
|---|---|---|
| Olist seller segmentation | 2,944 sellers, k=2, silhouette 0.408, seed ARI 1.0; shopper equivalent 93,040, silhouette 0.714 | Determine actual B2B account grain, business relevance and stability on company data. Similar-looking shopper groups do not validate targeting decisions. |
| 90-day recorded Olist win ranking | Held-out chronological ranking, logistic 2.28x vs smoothed rule 2.17x at top 20%; ROC AUC 0.709 for logistic | Outcome coverage, known losses, label maturity, time-gap split, same eligible features and independent validation. Unknown recorded linkage is not true loss. |
| Campaign response and visit conversion | Held-out bank and shopper source-specific research | Match decision time, target, contact/channel and event schema. Session summary is not a pre-arrival predictor. |
| Telecom churn | RF average precision 0.899, 5.89x top-10% lift in source cohort | Compatible horizon and subscription/customer contract; independent B2B customer data, reviewed threshold and action policy. KKBox remains withheld. |
| Forecast | Olist Holt-Winters 10.50% seven-day WAPE; independent retail seasonal naive 16.30% vs Holt-Winters 17.48% | Refit for source currency, target unit, frequency, rolling-origin evaluation, missing records and baseline. Merchandise value is not accounting revenue. |
| Message classification | SMS macro F1 0.971 in-domain vs 0.459 frozen cross-channel; CFPB complaint routing | Separate buying-intent label taxonomy, permitted B2B message population and review. Spam detection is not intent prediction. |

For a future opportunity model: define prediction date and target horizon; exclude same-opportunity close date/value/outcome and retrospective stage changes; generate historical account/product/agent features from events known before scoring; group or gap splits where required; fit preprocessing only on training; use validation-only tuning and one held-out chronological test. Compare rule baseline and candidate models on the same cohort using prevalence, PR-AUC/average precision, precision/recall/F1 at chosen thresholds and Precision@K/lift at actual follow-up capacity. A rank/priority point score is not a probability. Before operational probability display, evaluate reliability curves and Brier score or log loss against a baseline, report cohort size and uncertainty; calibrate on separate validation data and re-evaluate held-out. Thresholds require agreed costs/capacity, not an arbitrary number. SHAP is explanatory attribution, not causal evidence.

Model evidence: [Olist](phase-2-olist-models.md), [Model Lab](phase-2-model-lab.md), [independent validation](phase-6-independent-validation.md), [public benchmark platform check](phase-6-public-platform-evaluation.md). No new training or calibration claim is made by this documentation change.

## Operational readiness and validation protocol

Present independent datasets as separate benchmark tasks, never as independent participating company pilots. Before any operational data, require verified authorization and permitted use, actual CRM data owners, scoped access, reviewed data retention and transfer, stable schema, source-native identities, timestamps and labels. Verify model artifact/version, feature fingerprint, source and use grant; deny unknown, revoked, stale or incompatible data. Provider tests confirm connectors, not operational approval. Use a single authorized opportunity and run the [manual pilot procedure](core-mvp.md#future-authorized-pilot--one-real-opportunity-no-external-outreach); record test cases for duplicates, unauthorized scope, missing permission, rejected or edited draft, withheld predictions, time-window/currency KPI checks and review/handoff decisions. Independent participant feedback and measured baseline/outcomes are required for an impact claim.

| Evidence level | Current disposition |
|---|---|
| Existing implementation | Local interfaces/services delivered, recorded 120 native passes, 11 evaluated experiments, 20 MCP tools |
| Core alignment | Seven-module documentation and contract/read verifier, focused presentation and pilot gates |
| Operational deployment | Pending authorized company data, reviewed model artifacts, actual linked workflow evaluation, production hosting/security controls |
| Business results | No measured conversion, ROI, productivity or retention uplift |

Source and derived artifact publication rights must be reviewed before wider distribution; restricted raw archives/artifacts remain local and untracked. The mentor's suggested source may be useful for software-only demonstrations, but it does not supersede the project's no-fictional-business-data policy.
