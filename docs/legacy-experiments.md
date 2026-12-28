# Signal to Pipeline 1.x — Historical experiments (superseded)

This index preserves reproducibility and prior design decisions. These experiments and the fictional demo are not approved evidence for Signal to Pipeline 2.0. The active requirements and model eligibility policy are in the [2.0 plan](signal-to-pipeline-v2-plan.md) and [source registry](../data/dataset-registry-v2.json). Step 3 enforces this separation in code. The seven legacy Python entry points reject execution and imports, and the six notebooks display historical aggregate results, figures and metadata only. Direct model deserialization and training calls have been removed from the notebooks. The archived method implementations remain available for study and careful reuse in reviewed 2.0 code. See the [executable guard](phase-1-eligibility-guard.md) and [empty active model registry](../models/v2/registry.json).

| Legacy document or component | Disposition |
|---|---|
| [Initial requirements](project-requirements.md), [expanded scope](expanded-project-scope.md) | Superseded by general B2B 2.0 scope |
| [Original inventory](../data/README.md), [additional inventory](../data/ADDITIONAL_DATASETS.md) | Historical records; 2.0 eligibility determined by new registry |
| [Customer journey](customer-journey-and-automation.md), [SQLite architecture](system-architecture-and-database.md), [schema](../database/schema.sql) | Reuse concepts; redesign for tenant isolation, real records and external integrations |
| [Connected UI](ui-ux-prototype.md), [workspace entry](../prototype/index.html) | The former fictional UI has been replaced by the authenticated local application entry. Historical design remains in Git history. |
| [Data cleaning and EDA](phase-2-data-cleaning-and-eda.md) | Mixed-source historical analysis; reusable methodological code, rerun with approved sources |
| [K-means](phase-2-customer-segmentation.md) | Account model uses fictional Maven CRM; lead model uses unverified X Education. Retrain on approved Olist data. |
| [Predictive lead scoring](phase-2-predictive-lead-scoring.md), [cross-validation](phase-2-enhanced-lead-scoring.md), [SHAP](phase-2-shap-explainability.md) | Education source provenance unverified. Preserve methods and historical results; retrain and re-explain approved real data. |
| [Intent classifier](phase-2-intent-classification.md), historical [fictional intent scenarios](../data/demo/b2b_intent_scenarios.csv) | Hybrid synthetic and fictional inputs; retire artifacts from active inference/evaluation, retain classifier methodology |
| [Original model artifacts](../models/), [notebooks and scripts](../analysis/) | Existing binaries and results belong to 1.x historical experiments. Do not auto-load for 2.0. |

Raw and cleaned files remain local; no destructive deletion was performed. No 2.0 model has been trained or deployed in this scope revision.
