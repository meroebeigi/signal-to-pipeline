# Signal to Pipeline 2.0

AI-powered B2B marketing automation and revenue intelligence platform. The revised TechLabs project connects real-source predictive models, ICP/ABM, CRM, prospect discovery, human-approved outreach, workflow automation and commercial intelligence.

## Active plan

- [Signal to Pipeline 2.0 requirements and six-phase roadmap](docs/signal-to-pipeline-v2-plan.md)
- [Proposed architecture and data contracts](docs/system-architecture-v2.md)
- [Real-data inventory and audit status](data/V2_DATA_INVENTORY.md)
- [Phase 1 Step 2: completed Olist audit](docs/phase-1-olist-data-audit.md)
- [Phase 1 Step 2: completed Bank Marketing audit](docs/phase-1-bank-marketing-data-audit.md)
- [Phase 1 Step 2: completed Online Shoppers audit](docs/phase-1-online-shoppers-data-audit.md)
- [Phase 1 Step 2: completed Iranian Churn audit](docs/phase-1-iranian-churn-data-audit.md)
- [Phase 1 Step 2: completed KKBox restricted-source audit](docs/phase-1-kkbox-data-audit.md)
- [Phase 1 Step 3: executable data and model eligibility guard](docs/phase-1-eligibility-guard.md)
- [Phase 1 Step 4: multi-company PostgreSQL schema and data contracts](docs/phase-1-multi-company-database.md)
- [Phase 2 Step 1: Olist segmentation and observed lead scoring](docs/phase-2-olist-models.md)
- [Phase 2 Step 2: UCI campaign response and purchase conversion models](docs/phase-2-uci-marketing-models.md)
- [Phase 2 Step 3: Iranian churn and KKBox readiness](docs/phase-2-churn-models.md)
- [Phase 2 Step 4: Olist merchandise-value forecasting and commercial intelligence](docs/phase-2-olist-forecasting.md)
- [Phase 2 Step 5: real-message NLP source audit and intent routing](docs/phase-2-message-intent-models.md)
- [Phase 2 Step 6: Model Lab and SHAP explainability](docs/phase-2-model-lab.md)
- [Research model catalog](models/v2/research-registry.json)
- [Interactive Model Lab prototype](prototype/model-lab.html)
- [Dataset eligibility registry](data/dataset-registry-v2.json)
- [Active model registry](models/v2/registry.json)
- [Legacy 1.x experiments and disposition](docs/legacy-experiments.md)

The active policy excludes fictional/synthetic records and unverified sources. Historical research artifacts are preserved for reproducibility but are not active 2.0 evaluation or deployment evidence. Source archives remain local and untracked. Phase 2 Olist research has now trained two segmentation models and four observed record-linkage scoring methods. Independent UCI campaign response, purchase conversion and Iranian telecom churn experiments are complete. Olist merchandise-value forecasting is complete. Verified CFPB issue routing and UCI SMS screening research are included in Phase 2. KKBox training remains conditional on cohort and outcome timing validation. Operational model training and deployment have not started.

## Current milestone

Phase 1 complete: scope, historical source audits, executable eligibility enforcement, multi-company schema design and data contracts. Phase 2 is the real-data model implementation and evaluation. Native PostgreSQL deployment and FastAPI services are planned for Phase 3. The first operational vertical workflow is approved prospect discovery â†’ enrichment â†’ qualification â†’ AI outreach draft â†’ human approval â†’ authorized execution â†’ actual campaign analytics.
