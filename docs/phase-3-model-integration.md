# Phase 3, Step 4 — Authenticated predictive model serving and Model Lab

**Status:** Implemented as a private source-compatible research service in the authenticated application. The evaluated research models can run on their audited historical observations. Operational model serving remains pending independently authorized B2B SaaS data, feature and model approval.

## 1. Integration architecture

The historical Phase 2 research registry remains the evidence catalog for the application. The existing operational model registry is empty and the operational prediction tables are unused. The service validates the source, research contract, feature scope, original evaluation fingerprint and local trained artifact before loading it. The API accepts only a registered experiment, model name and a zero-based observation index within that experiment's original evaluation cohort. It accepts no arbitrary customer feature vector, uploaded data, message or cross-source input.

```mermaid
flowchart LR
  A["Authenticated benchmark workspace"] --> B["Active source authorization"]
  B --> C["Versioned research catalog and eligibility checks"]
  C --> D["Verified local model artifact"]
  C --> E["Audited source-native observation"]
  D --> F["Source-compatible prediction adapter"]
  E --> F
  F --> G["Authorized research output and explanation"]
  G --> H["Scoped append-only prediction history"]
```

Source files are opened and verified through the existing eligibility guard. Model artifacts are deserialized only after SHA-256 verification on the same file handle. The catalog binds a model's source fingerprints, feature contract hash, evaluation hash and compiled artifact hash. A mismatch fails closed. Native XGBoost and linear attributions reconcile the predicted margin to the baseline and signed feature contributions.

## 2. Research model adapters

All twelve prior experiment cards are integrated. Eleven evaluated experiments offer 45 model or baseline combinations; KKBox is a blocked experiment, with eligibility evidence only.

| Experiment | Methods available |
|---|---|
| Olist seller segmentation | K-means RFM cluster assignment |
| Olist shopper segmentation | K-means RFM cluster assignment |
| Olist observed-win ranking | Prevalence, smoothed rule, Logistic Regression, XGBoost, PyTorch MLP |
| UCI bank pre-contact response | Prevalence, smoothed rule, Logistic Regression, XGBoost, PyTorch MLP |
| UCI bank history-only sensitivity | Prevalence, smoothed rule, Logistic Regression, XGBoost, PyTorch MLP |
| UCI shopper arrival conversion | Prevalence, smoothed rule, Logistic Regression, XGBoost, PyTorch MLP |
| UCI shopper session summary | Prevalence, smoothed rule, Logistic Regression, XGBoost, PyTorch MLP |
| UCI Iranian telecom churn | Prevalence, smoothed rule, Logistic Regression, XGBoost, PyTorch MLP, Random Forest |
| CFPB complaint issue routing | Majority, Complement Naive Bayes, TF-IDF Logistic Regression, PyTorch MLP |
| UCI SMS screening | Majority, Complement Naive Bayes, TF-IDF Logistic Regression, PyTorch MLP |
| Olist merchandise forecasting | Seasonal naive, Holt-Winters, XGBoost, PyTorch MLP |
| KKBox subscription churn | Blocked; verified readiness evidence only |

The segmentation adapters recreate the original RFM cohort at its documented cutoff and transform features with the saved scaler. They return a cluster and centroid distance. Tabular classification reconstructs the original held-out temporal or group-disjoint partitions and uses the frozen encoder, estimator or neural state. The binary output includes the probability and recorded historical label, and the original validation threshold where one was established. NLP similarly uses the original held-out normalized message, returning its predicted source-native category, confidence and top candidate labels. The original message and token vocabulary are withheld from the application.

Forecasting reconstructs the seven unscored historical final-origin forecast using the stored seasonal state, last 28 daily values and frozen model states. The output shows each day, total and original development-derived weekly interval. Test accuracy is reported in the earlier evaluation, and the returned projection does not establish current financial revenue. No retraining occurs on a request.

**Explainability:** New XGBoost and logistic classification predictions produce grouped additive attributions for the selected observation. Global charts and registered individual examples from the prior Model Lab can be viewed for all 14 documented explanations, including approximate permutation SHAP for forest and neural models. Individual registered cases are distinct from arbitrary new observations. Local text attribution labels are replaced by opaque contribution indexes at the authenticated API boundary. Source text, raw attributes and native record IDs are not included.

## 3. Authentication, workspace compatibility and roles

The new operator console commands provision private benchmark workspaces and explicitly reviewed benchmark source grants. The workspace context must match the source catalog. The operator supplies an actual authorized user or organization, research purpose and evidence reference. A benchmark grant cannot be created for an operational workspace. The authenticated Model Lab shows only experiments for active source authorizations within the selected benchmark workspace.

Owners, administrators, analysts and service roles may run research predictions. Other active membership roles can inspect permitted aggregate evidence and history. Each request resolves the token to the actor, checks workspace membership and source grants, then uses transaction-local PostgreSQL scope. An inaccessible or cross-source experiment returns 403. A blocked model, changed contract or unsupported sample returns 409. No authorization is inferred from exposure to the general research catalog.

The app now has a dedicated authenticated historical prediction history table, research_prediction_runs, with row-level security, source-authorization trigger and append-only runtime grants. It records workspace, requester, experiment, model version, source authorization, contract/artifact/catalog/evaluation fingerprints, sample index, scope, result, timestamp and request UUID. Duplicate request UUIDs bound to the same parameters return the existing result; conflicting reuse fails. Revoking the grant removes access to history and prevents future predictions. Research history is intentionally separate from operational feature snapshots and approved prediction records.

## 4. Application interfaces

Open the [authenticated Model Lab](http://127.0.0.1:8000/model-lab/) or use the Model Lab link from the CRM. The interface requires login and selection of an authorized benchmark workspace. It includes experiment status and provenance, evaluation metrics, global charts, selection of an eligible candidate model, indexed research prediction, individual contributions and history. It stores the session in browser memory and loads restricted charts and examples via authenticated requests. When no workspace/source grant is available it displays an empty state, rather than inventing records.

| Endpoint under /api/v2/workspaces/{workspace_id}/model-lab | Function |
|---|---|
| GET /experiments | Role and authorized source-compatible experiment catalog |
| POST /experiments/{experiment}/predict | Run checked research inference and persist provenance |
| GET /runs | Paginated research prediction history |
| GET /experiments/{experiment}/chart | Verified evaluation image |
| GET /experiments/{experiment}/explanations/{key}/chart | Verified global attribution chart |
| GET /experiments/{experiment}/explanations/{key}/examples | Verified private individual explanation examples |

The application exposes no direct raw-data, model artifact or unrestricted feature-scoring route. The research-only source policies, licensing conditions and shared source context remain enforced. The previous static Model Lab prototype remains a research design reference.

## 5. Native tests and live HTTP verification

The suite verifies the actual selected candidates on their original source observations, all alternative classification candidates, and all four forecast candidates against the stored unscored final-origin projection. It also checks changed contracts, blocked KKBox, unregistered models, artifact tampering before deserialization, out-of-range final forecast requests, explanation reconciliation, and text evidence sanitization. Native database tests provision structural users and grants in a disposable database, exercise actual XGBoost predictions, verify history, retry and revocation behavior, and ensure the operational predictions table remains empty.

The full regression suite includes the previous authentication, CRM, data contract, eligibility and research checks. The [aggregate verification report](../analysis/results/v2/model-serving/verification.json) records results and live HTTP status checks. The production-style local project database has no invented authentication, company, feature or prediction records.

## 6. Reproduction and operator setup

Install the frozen backend runtime and ML dependencies in the development Python environment. Existing local artifacts must be reconstructed from their audited phase-specific pipelines if unavailable.

```powershell
python -m pip install -r backend/requirements.txt
python -m backend.migrate
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
python -m backend.verify_foundation --models
```

After provisioning an actual authorized user and organization using the [authentication operator guide](phase-3-auth-workspaces.md), create a private research workspace for a reviewed source and explicitly document its research authorization:

```powershell
python -m backend.provision create-benchmark-workspace --organization-id <organization-uuid> --name "<research-workspace>" --owner-email <authorized-email> --source-id <audited-source-id>
python -m backend.provision authorize-benchmark --workspace-id <workspace-uuid> --source-id <audited-source-id> --admin-email <authorized-admin-email> --purpose "<approved-research-purpose>" --evidence-ref "<authorization-reference>"
```

The operator must possess the applicable source-specific rights, including the accepted KKBox competition terms or Olist private noncommercial research permissions as appropriate. These commands do not make a deferred training contract eligible. Sign in, select the benchmark workspace, choose the authorized experiment and a model, and run sample index 0. Forecasting uses index 0 only.

**Implementation:** [Model adapter](../backend/research_models.py) · [Authenticated API](../backend/model_routes.py) · [Migration](../database/v2/006_research_model_serving.sql) · [Model Lab frontend](../frontend/model-lab/) · [Native tests](../tests/test_research_serving.py).

**Next milestone:** Apollo prospect discovery and Clay enrichment, with authorized sources, integration credentials and permissions.
