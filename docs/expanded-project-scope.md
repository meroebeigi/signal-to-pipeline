# Expanded project scope — requirements revision

This revision records the project owner's decisions after completing the original design and modelling phases. It extends the existing B2B SaaS platform and preserves the completed experiments as reproducible baselines. The career focus is AI Automation Specialist, with a working public portfolio application demonstrating AI-assisted business workflows.

## 1. Confirmed product decisions

| Area | Confirmed requirement | Acceptance evidence |
|---|---|---|
| Product and tenant | B2B SaaS; multiple brands in one workspace | Brand-specific records, lifecycle and attribution; brand-filtered dashboard |
| Roles | Marketing, Sales, Partnerships and Administrator | Role-specific permissions and UI responsibilities; server-side authorization |
| Data entry | CSV upload/import, API imports and manual entry | Field mapping, row validation, duplicate prevention, an import summary and replay safety |
| ABM | Account-based marketing | Target account list, ideal customer profile filters, relevant contacts, account fit signals and owner |
| Intent | Intent classification and account engagement signals | Display signal source, timestamp, classification, confidence and supporting text; uncertain results reviewed |
| Lead scoring | XGBoost in addition to the three completed approaches | Grouped cross-validation, comparison, held-out metrics and documented model selection |
| Explainability | SHAP | Global feature summary and per-prediction explanation on compatible test examples |
| Customer retention | Churn prediction | Independent churn experiment, risk queue and reviewable retention task |
| Model dashboard | Evaluation and model registry | Model versions, dataset scope, metrics, fold variability, training curves and explanations |
| AI workflow builder | AI-assisted creation of visual automations | Generate editable workflow draft from prompt; validate steps, preview against demo record and approve |
| Outreach | Individual messages via email, LinkedIn, WhatsApp and call scripts | Channel-specific draft, supporting facts, permission checks and approval |
| Enrichment | Apollo | Backend adapter, explicit search/enrichment action, mapped field provenance, deduplication and error handling |
| Release | Public deployment | Public demo URL with fictional data, restricted privileged actions, safe secrets and reproducible setup |

## 2. Revised application structure

| Workspace screen | Main users and function |
|---|---|
| Overview | All operational roles; balanced funnel, revenue, activity and pending work |
| CRM & lead management | Marketing, Sales, Partnerships; manual entry, CSV imports, account/contact records and activity |
| ABM & Intent | Marketing and Sales; target accounts, firmographic filters, recorded intent and Apollo enrichment review |
| Customer segments | Marketing; account and lead audiences, campaign context |
| Lead scoring & Model Lab | Marketing/Admin; predictions, metrics, version, SHAP and coverage by source |
| AI workspace & assistant | Marketing/Sales; generate or review individual drafts and answer questions over permitted records |
| Visual automation builder | Marketing/Admin; AI-generated structured workflow drafts, editable steps, validation, dry-run and approval |
| Sales pipeline | Sales and Partnerships; assigned handoffs, opportunity progression and closure |
| Customer health | Marketing/Sales; churn risk preview and retention task review |
| Revenue analytics | All authorized roles; brand, source, partner, funnel and customer performance |
| Settings | Administrator; brand access, users/roles, imports, integration settings, workflow and model administration |

### Role responsibilities

Marketing manages campaigns, segments, AI outreach approvals and workflow drafts. Sales manages assigned accounts and accepts sales handoffs. Partnerships manages partner referrals and partner opportunities. Administrators manage users, brands, access and integrations. The API scopes queries and mutations by role and brand. For the public demo, use seeded role identities and shared fictional records with controlled, isolated demo state.

### Data and architecture extension

Build on the verified SQLite baseline with versioned schema migrations. Proposed additional records: users, brand-role assignments, import jobs and row-level outcomes, target account selections, intent events and classifications, enrichment attempts/provenance, customer subscriptions and churn risk snapshots, model registry/evaluation metadata, workflow definitions and versions, generic workflow runs and audit events. Retain the existing unique identity, brand opportunity key and immutable original-source attribution. External calls run outside the write transaction, then persist validated outcomes. Detailed schema and API migrations are implementation work for Phase 3.

### AI workflow builder

A user describes a desired workflow in plain text. The LLM proposes structured JSON using a supported trigger, conditions and actions. Validate the response against a versioned schema, reject unsupported actions/invalid references and show the draft in the visual editor. The user can adjust thresholds, routing and actions, preview against fictional records, and explicitly publish a tested workflow. Scheduled execution later evaluates only approved definitions. Log each decision and maintain idempotent event handling. Provide a deterministic sample generator for the public demo if no model key is configured.

### Apollo integration

Start with company search/enrichment and account context; optionally enrich individual contacts with user-authorized access. Normalize domain, industry, employee count and permitted contact fields. Present proposed field changes for review and track provider, retrieval timestamp and match status. API keys stay server-side; never expose keys or fetched contact records in the public demo. The provider may consume credits and endpoint access depends on the account plan. Use the connected integration or local fixture while credentials and credits are unavailable, and verify live calls separately before describing them as working. No actual lookup or enrichment was performed for this requirements revision.

Official reference: https://docs.apollo.io/reference/organization-enrichment
https://docs.apollo.io/reference/people
https://docs.apollo.io/reference/rate-limits

## 3. Expanded Phase 2 — data and model checkpoints

Complete these before integrating predictive modules into the operational application.

| Step | Work | Evidence / completion criterion |
|---|---|---|
| 4. Additional dataset audit | Inspect intent, chronological churn benchmark and synthetic SaaS churn datasets; identify leakage, missingness and classes | Verified archive/CSV shapes, hashes, source licenses and limitations |
| 5. Enhanced predictive lead scoring | Add XGBoost, run group-disjoint cross-validation for all four candidates, fit preprocessing within fold, report variability and compare fixed prior held-out experiment separately | Fold metrics, ranking plots, reproducible model files and clear validation protocol |
| 6. Explainable lead scoring | Use SHAP for a trained tree model, inspect global importance and individual explanations; verify contributions reconcile to model output | Summary plot, waterfall example, metadata and evidence of transformed feature mapping |
| 7. Intent classification | Train an intent classifier on labelled support utterances; evaluate per-class and macro F1 with duplicate/template-aware splitting; separately test fictional B2B intent scenarios including demo request, pricing question, product research, support, renewal/cancellation and unknown | Confusion matrix, F1 by label, confidence/review policy and auditable model artifact |
| 8. Churn prediction | Use real telecom benchmark with documented 3-month prediction gap; compare baseline and model. Use synthetic SaaS data for domain-shaped experiment/demo, excluding Churn_Risk_Score and outcome-like features | Held-out PR-AUC, ROC-AUC, precision/recall, risk threshold and model limitations |
| 9. Model registry and dashboard design | Build an aggregate model catalog across segmentation, lead scoring, intent and churn; specify metrics, data source, version and supported inputs | Machine-readable registry and UI specification; dashboard integration in Phase 3 |

The prior education holdout was already observed. New model comparisons use group-disjoint outer folds and training/validation within each fold; no claim that the old holdout remains fresh. Keep feature transformations and any hyperparameter tuning within training folds. For intent, customer-service labels are not automatically B2B buying intent; an explicitly labelled demo evaluation set is needed. For churn, no live SaaS forecasting claim is valid without a documented pre-outcome feature window.

## 4. Phase 3 implementation order

1. Database migrations and authenticated role/brand access.
2. CRM import/API/manual entry, ABM target accounts and Apollo integration.
3. Scoring, segmentation, intent, churn and Model Lab adapters.
4. Individual outreach workspace with approval and AI assistant.
5. AI-assisted visual builder and approved workflow execution.
6. Sales pipeline, customer health and analytics.
7. Deploy an isolated public demo after core end-to-end testing.

To keep the solo project runnable, implement the existing trial-to-SQL journey first and integrate each extension as a separately tested vertical feature. The deployment target will use a public demo with only fictional records and seeded examples. Real customer data, provider secrets and unrestricted costly AI/enrichment actions stay outside public guest access.

## 5. Phase 4 acceptance

Test role/brand access, duplicate and invalid imports, account enrichment failure, model input and source compatibility, classification evaluation, explainability, channel eligibility, AI workflow schema validation, handoff idempotency, demo reset/isolation and analytics reconciliation. Provide a setup README, deployment URL, short demonstration, report and architecture diagram.

Status: this file records requirements and design decisions; it does not mark the new models, integration, or public deployment as completed.
