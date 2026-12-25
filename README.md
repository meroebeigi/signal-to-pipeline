# Signal to Pipeline
AI-powered B2B marketing automation and revenue intelligence platform.

A solo TechLabs Copenhagen project combining data science, deep learning, marketing automation, CRM and UI/UX design.

## Project documentation

- [Expanded requirements and roadmap](docs/expanded-project-scope.md) (AI Automation Specialist focus)

### Phase 1 — Research and design
- [Step 1: Business problem and requirements](docs/project-requirements.md)
- [Step 2: Dataset inventory and quality audit](data/README.md)
- [Step 3: Customer journey and automation specification](docs/customer-journey-and-automation.md)
- [Step 4: Database and system architecture](docs/system-architecture-and-database.md)
- [Step 5: UI/UX prototype](docs/ui-ux-prototype.md) — [interactive source](prototype/index.html)

### Phase 2 — Data science and deep learning
- [Step 1: Data cleaning and exploratory data analysis](docs/phase-2-data-cleaning-and-eda.md)
- [Analysis notebook](analysis/data_cleaning_and_eda.ipynb)
- [Step 2: Customer segmentation using K-means](docs/phase-2-customer-segmentation.md) — [notebook](analysis/customer_segmentation.ipynb)
- [Step 3: Predictive lead scoring and deep learning](docs/phase-2-predictive-lead-scoring.md) — [notebook](analysis/lead_scoring.ipynb)

- [Step 4: Additional intent and churn dataset audit](data/ADDITIONAL_DATASETS.md)
- [Step 5: XGBoost and nested group-disjoint cross-validation](docs/phase-2-enhanced-lead-scoring.md) — [notebook](analysis/lead_scoring_cv.ipynb)
- [Step 6: XGBoost SHAP explainability](docs/phase-2-shap-explainability.md) — [notebook](analysis/explain_xgboost.ipynb)
- [Step 7: NLP intent classification and B2B routing](docs/phase-2-intent-classification.md) — [notebook](analysis/intent_classification.ipynb)
- Step 8: Churn prediction (planned)
- Step 9: Model registry and dashboard design (planned)

### Phase 3 — Platform development
Expanded implementation order is defined in the [scope revision](docs/expanded-project-scope.md).

### Phase 4 — Testing and finalization
Planned.

Raw public dataset archives are stored locally. Source links and reproducible dataset inventory are in the data documentation.
