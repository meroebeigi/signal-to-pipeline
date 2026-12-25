# Signal to Pipeline 2.0 — milestone 1

## Revised architecture and delivery boundaries

Target: all B2B industries with independently authorized company workspaces. Predictive models are source/schema-specific, not universally transferable. The initial benchmark workspaces are Olist (seller acquisition and transactions), an online retailer, an Iranian telecom and a Portuguese bank. These do not all represent B2B buyer data; they establish reproducible methods. Operational pilots must be validated independently.

Architecture: source catalog and audit -> source-specific pandas features -> scikit-learn / XGBoost training -> local fitted artifacts and aggregate model registry -> FastAPI Model Lab. Proposed operational architecture: PostgreSQL/Alembic, authenticated workspace scoped CRM, React/React Flow client, worker queue, LLM structured outputs, verified Apollo/Clay integration, and approved Lemlist handoff.

Prioritize vertical implementation: verified prospect discovery -> enrichment -> fit and compatible scoring -> grounded message draft -> recorded human approval -> Lemlist handoff -> actual campaign feedback. No external action in this milestone.

## Current experiment design

- Olist lead scoring: 7,999 training/evaluation source rows after removal of one negative recorded win lag; chronological split by first contact; only known-at-contact source, landing page, weekday and month. Labels mean linked recorded wins, not confirmed closed-lost. Reporting uses all supplied win dates rather than asserting uniform fixed-horizon ascertainment.
- Shoppers: 12,330 observed sessions; group identical feature vectors across splits; exclude PageValues. This is purchase prediction, not B2B pipeline qualification.
- Iranian churn: 3,150 observations; group identical feature vectors; remove age, age group, status and customer value pending proxy/timing review. This is a telecom benchmark.
- Bank: 41,188 rows in publisher's date-ordered bank-additional-full version; chronological split; exclude call duration, current campaign contact count and personal age, marital status, education. Telephone response differs from Lemlist response.
- Classification: logistic regression, random forest and XGBoost; preprocessing fit only on training, selected by validation average precision. Test metrics use the selected model and both fixed 0.5 and validation-selected F1 thresholds. These thresholds are evaluation settings, not deployment approval. SHAP positive-class global feature magnitude calculated on actual held-out inputs; model-specific scales differ and importance is not causality.
- Segmentation: 2,945 Olist business sellers with delivered orders in Jan 2017–Aug 2018; seller recency/frequency/merchandise GMV; log scaling; compare K-Means k=2..6 by silhouette. This is descriptive clustering, not independent outcome validation.
- Forecasting: weekly delivered-order item price total in BRL, excluding incomplete edge weeks in the dense window. Compare naïve last-week, four-week moving average and ridge lag model using validation MAE, then evaluate held-out one-step forecasts using prior observed weeks. Gross merchandise value is not platform revenue; final delivery is retrospective and unavailable at purchase time.

## Real recorded measurements

See the [model registry](../reports/v2/model_registry.json) for exact values, test base rates, features, partition sizes, model versions, archive hashes, validation scores, test metrics and explainability.

| Benchmark | Selected method | Held-out evidence |
|---|---|---|
| Seller lead scoring | Logistic regression | AP 0.202, base rate 0.118; top 20% precision 0.228 |
| Website purchase | XGBoost | AP 0.357, base rate 0.155 |
| Telecom churn | XGBoost | AP 0.910, base rate 0.159 |
| Banking campaign response | Random forest | AP 0.370, base rate 0.308 |
| Seller segmentation | K-Means, 2 clusters | silhouette ≈ 0.405, descriptive |
| Weekly Olist merchandise GMV | Four-week mean | WAPE 22.7%, MAE BRL 45,943 |

These are measured local benchmark results, not business uplift. The bank's chronological class distribution shifts substantially; default 0.5 threshold has zero positive predictions for Olist and bank and the validation-selected thresholds are more useful for inspection, not proof of readiness. Additional calibration, feature audits, and independent real-company validation are required. No MLP rerun or model for true B2B email response, live pipeline revenue, or real-world NLP intent has occurred.

## Implemented code and next steps

- `signal_pipeline/data.py`: approval gate, downloads, archive SHA-256, measured table audit.
- `signal_pipeline/train.py`: four binary models, seller segmentation, one-step GMV forecasting, fitted artifacts and registry.
- `signal_pipeline/api.py`: read-only Model Lab and source-scoped historical metadata APIs.
- `signal_pipeline/workflows.py`: typed linear workflow definition. A new draft requires its own approval before any proposed Lemlist handoff; validation does not execute or approve actual outreach.
- `database/v2_design.sql`: proposed PostgreSQL schema. Composite keys prevent cross-tenant references; not deployed, and real authentication, per-request tenant authorization, RLS policy, audit history, opportunities, durable approvals and idempotent sending still required before operational endpoints.
- `tests/test_v2.py`: policy/registry/workspace/approval contracts.
- Legacy code/documentation remains for comparison; older synthetic fixtures, fitted binaries, results and demo front end are superseded in the revised branch and available via the pre-revision Git commit. Do not run legacy v1 scripts against the revised catalog.

Next milestone: actual authenticated workspace/CRM implementation and audited Apollo/Clay read adapters, with an explicit human-approved outreach queue before Lemlist can be connected for execution. Then add permitted KKBox and GA4, authorized labelled messages, deep-learning comparisons, real campaign feedback, and independent real-company evaluation.
