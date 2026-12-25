# Phase 1, Step 3 — Executable data and model eligibility guard

**Status:** Implemented and verified. The active 2.0 data-loading interface is fail-closed. Seven legacy Python entry points are disabled before any input read, model fitting or artifact loading. Six legacy notebooks now display historical results only. The six audited historical sources remain registered, with four enabled training projections and explicitly deferred contracts. There are no approved operational sources or active 2.0 model artifacts yet.

## 1. Convert the source audits into an executable allowlist

The [source registry](../data/dataset-registry-v2.json) now contains an explicit set of source IDs, audit status, permitted modes, 24 audited CSV input references (relative paths, byte counts, SHA-256 fingerprints and delimiters), documented feature contracts and permitted Olist relationships. Fingerprints were carried forward from the six completed provenance audits. Each source record retains its licensing and research restrictions. The application defaults to denying unknown, unaudited, synthetic, fictional, hybrid and pending sources, even when a local file exists.

| Source | Inspection in private benchmark mode | Model input preparation | Decision |
|---|---|---|---|
| Olist Funnel | Allowed, two verified CSVs | Deferred | Recorded-win outcome coverage and censoring unresolved |
| Olist E-commerce | Allowed, nine verified CSVs | Deferred | Segmentation and forecasting require implemented grain/cutoff and derived-feature contracts |
| UCI Bank Marketing | Allowed, two verified CSVs | One enabled contract | Historical pre-contact response from bank-full only. Expanded edition deferred. |
| UCI Online Shoppers | Allowed, one verified CSV | Two enabled contracts | Arrival-context and historical retrospective session-summary models |
| UCI Iranian Churn | Allowed, one verified CSV | One enabled contract | First-nine-month conservative telecom predictors, month-12 endpoint |
| KKBox | Allowed, nine verified CSVs | Deferred | Restricted research. Cohort mapping, cutoff and listening-duration quality must be resolved. |

Blocked sources: `x_education`, `maven_crm_sales`, `synthetic_saas_churn`, `bitext_intent`, `fictional_intent_scenarios`, `ga4_public_obfuscated_demo`. `authorized_company_data` remains pending authorization and is also denied. These seven source entries have no allowed modes, input files or enabled training contracts. All six historical data sources are non-operational. No public model release or commercial application is authorized by this local interface.

## 2. Enforce file identity and operation boundaries

The [eligibility implementation](../analysis/v2/eligibility.py) centralizes source and model decisions. The new maintained CLI and Python methods only accept source and registered file or contract IDs. Arbitrary caller paths and feature lists are unsupported. When opening an approved source, the guard checks:

1. Registry version, deny-by-default policy, source identity, audit status and requested benchmark/operational mode.
2. The presence and location of audit evidence and the exact registered input reference.
3. The relative file path, directory containment and symbolic-link resolution. Files outside `data/raw` are blocked.
4. Local byte count and SHA-256 against the audit result. The content is hashed on the same binary file handle used for parsing, and file size/modification time are checked across the verified read.
5. For training input, an enabled contract fixes the single audited input, included features, target and binary label domain. The loader selects only those columns and validates observed target values. Raw records are never changed.

`inspect_file` verifies identity without reading source rows into a model. `open_audited_input` supports source-native exploratory analysis or future ingestion with a validated file handle. It does not grant training permission. `load_training_data` is the active training data boundary and rejects an unreviewed contract before opening or parsing a file. It returns a `TrainingBatch` with features, target, source/contract IDs, file fingerprint, split-policy identifier, categorical fields and constraints. The earlier `data/processed` cache is outside this input boundary. Future derived training features need a separately reviewed lineage and feature contract.

## 3. Enforce feature contracts and preserve historical meaning

| Contract ID | Source | Rows | Features | Target and scope |
|---|---|---:|---:|---|
| `campaign_response_pre_contact` | UCI Bank Marketing | 45,211 | 11 | `y` (historical subscription response), excludes duration and realized last-contact fields |
| `purchase_arrival_context` | UCI Online Shoppers | 12,330 | 8 | `Revenue` (binary purchase), historical arrival context only |
| `purchase_session_summary` | UCI Online Shoppers | 12,330 | 14 | `Revenue` (binary purchase), retrospective classification, excludes transaction-associated analytics |
| `telecom_churn_9month` | UCI Iranian Churn | 3,150 | 9 | `Churn` (month-12 outcome), excludes Status, demographic duplication and undocumented Customer Value |

The Bank contract records chronological 60/20/20 evaluation. Both Online Shoppers and Iranian Churn contracts record signature-disjoint stratified evaluation. This step validates the input boundary and carries the split requirements with each batch. Fitting or evaluating models, implementing the split and preprocessing strategies, applying sample-weight or fairness sensitivity and registering model artifacts are subsequent Phase 2 tasks. The guard does not transform missing business values, synthesize records or provide labels for missing outcomes.

`authorize_relationship` accepts only an explicit source/file/key tuple present in the registry. Olist's seller linkage and the documented MQL and commerce relationships are specified with their grain/coverage constraints. Unrelated dataset identities cannot be combined. This method checks the requested relationship and returns the recorded constraint. Future joins must use the verified input handles, preserve row grain and implement the required aggregation. KKBox model-ready event joins remain deferred pending its reviewed cutoff contract.

## 4. Retire active use of the 1.x experiments

Seven old script files (`prepare_and_explore`, `customer_segmentation`, `lead_scoring`, `lead_scoring_cv`, `explain_xgboost`, `intent_classification`, `plot_eda`) have an unconditional module-entry guard. It runs before optional ML imports and blocks direct execution and imports. Their method implementations are retained in the repository for study and careful reuse in approved 2.0 code. There is no command-line or environment-variable override. The six notebooks initialize their historical results directories and display previously recorded reports, figures and metadata. Their training calls and direct segmentation model deserialization have been removed. The old model files, raw data, cached results and prototype remain preserved as historical project artifacts. They are outside the 2.0 training and model registry boundaries. See [legacy experiments](legacy-experiments.md).

Read-only 2.0 source audits remain executable separately because they inspect registered original source evidence and perform no model fitting. The local historical prototype is identified as a legacy design reference in the project plan. It is not a 2.0 model integration.

## 5. Guard model loading before deserialization

The new [model registry](../models/v2/registry.json) begins empty and defaults to deny. `open_model`/`load_model` require an explicitly approved model ID and the requested source, contract and mode. The guard verifies the source remains eligible, the model's declared features, target and training file fingerprint exactly match the current contract, and the evaluation evidence and artifact file have registered SHA-256 hashes. Evaluation files must resolve within `analysis/results/v2` and model artifacts within `models/v2/artifacts`. The caller cannot select a legacy artifact path. A trusted format-specific loader is invoked only on the approved, verified binary handle. No current model is eligible and any loading attempt against a legacy or unregistered model is denied before deserialization.

A future approved model record requires `id`, `status=approved`, `source_id`, `contract_id`, `mode`, `features`, `target`, `training_input_sha256`, and `evaluation` and `artifact` records each with project-relative `path` and `sha256`. Approval is a reviewed repository action. The guard verifies declared provenance, compatibility and file integrity. Evaluators must independently review actual training lineage, validation results, calibration and rights before approval. There is no model-writing or approval command in this milestone.

The local guard covers the supported project entry points, not arbitrary independently written Python code or operating-system permissions. The future API and workspace isolation layer must call these same decisions before ingestion, training and prediction. Model-fit and prediction services, per-tenant authorization and public artifact publishing remain future implementation work. The currently registered data is research-only.

## 6. Run and reproduce the controls

From the repository root with Python 3.11+ and the analysis dependencies installed:

```powershell
python -m analysis.v2.eligibility status
python -m analysis.v2.eligibility inspect --source olist_funnel --file mql
python -m analysis.v2.eligibility prepare-training --source uci_bank_marketing --contract campaign_response_pre_contact
python -m analysis.v2.eligibility prepare-training --source uci_online_shoppers --contract purchase_arrival_context
python -m analysis.v2.eligibility prepare-training --source uci_iranian_churn --contract telecom_churn_9month
python -m analysis.v2.eligibility verify-all
python -m unittest discover -s tests -v
```

Expected deny examples return exit code 2 with a concrete reason:

```powershell
python -m analysis.v2.eligibility prepare-training --source x_education --contract lead_scoring
python -m analysis.v2.eligibility prepare-training --source kkbox --contract subscription_churn
python -m analysis.v2.eligibility prepare-training --source uci_iranian_churn --contract telecom_churn_9month --mode operational
python -m analysis.v2.eligibility check-model --model legacy_intent --source uci_bank_marketing --contract campaign_response_pre_contact
```

Direct legacy script execution raises an eligibility exception before ML dependencies are imported. The CLI `verify-all` rehashes the 24 approved source files, including the large KKBox logs, and validates all four enabled projections without training. It may take additional time depending on storage speed. Python consumers should import `EligibilityGuard` and use `load_training_data` instead of directly reading training files.

## 7. Verification evidence and completion

The [verification results](../analysis/results/v2/eligibility-verification.json) record 24 successfully verified input fingerprints and four valid training projections from the actual audited data. The [regression test suite](../tests/test_eligibility.py) passed eleven tests, including exclusions, deferred contracts, operational denial, exact file selection, documented relationships, real feature projection/row counts, modified-source rejection, model registry compatibility, evidence/artifact integrity and no loader invocation on denial, legacy entry-point blocking and notebook read-only checks. Inert test artifact bytes and a disposable corrupted-file copy are used only to test integrity controls. No synthetic research/evaluation records or model outputs were generated. No model was trained, evaluated, approved or deployed in this step.

Phase 1 Step 3 is complete for the existing repository. Phase 1 Step 4 now implements the [multi-company schema and data contracts](phase-1-multi-company-database.md) with workspace, brand and source-scope enforcement. The native application deployment remains a later phase. Phase 2 will use these verified training inputs and will add approved derived-source contracts where the earlier audits still impose conditions.
