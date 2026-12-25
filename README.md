# Signal to Pipeline 2.0

A multi-company B2B marketing automation and revenue intelligence platform, developed as a solo TechLabs Copenhagen portfolio project. The revised application connects independently sourced business data, interpretable ML, CRM, prospect discovery, human-approved outreach, workflows and analytics.

## Current milestone: real-data foundation

**Implemented:** five publisher archives downloaded and audited, six supervised/unsupervised/forecasting experiments run, versioned model registry and global SHAP, a read-only historical Model Lab/API, workflow approval-schema validation, and a proposed PostgreSQL tenant schema.

**Not live yet:** actual CRM writes, authentication/tenant authorization, Apollo/Clay/Lemlist connectors, workflow execution, real-company pilots, subscription churn (KKBox), authorized GA4 and real-message intent classification. No sending or outreach has taken place.

- [V2 implementation scope and status](docs/v2-implementation.md)
- [Approved dataset inventory](data/catalog.json)
- [Dataset access and policy](data/README.md)
- [Measured dataset audit](reports/v2/dataset_audit.json)
- [Measured model registry](reports/v2/model_registry.json)

## Reproduce from real sources

Python 3.11+ recommended. The downloaded archives and fitted binaries are local, ignored by Git; the committed reports contain aggregate measurements, not row-level contact information.

    python -m venv .venv
    # Activate the virtual environment for your platform.
    python -m pip install -r requirements-v2.txt
    python -m signal_pipeline.data download
    python -m signal_pipeline.data audit
    python -m signal_pipeline.train
    python -m unittest discover -s tests -v
    python -m uvicorn signal_pipeline.api:app --reload

Visit http://127.0.0.1:8000 for the read-only Model Lab, or http://127.0.0.1:8000/docs for the API. By default the API displays the committed aggregate evaluation reports even before local downloads. Re-run the dataset audit and training together if source archives change; never load untrusted serialized model artifacts.

## Historical implementation

The earlier scope and experiment methodology remain in the Git history and older documentation/scripts. They are **superseded, not active v2 sources**. The pre-revision commit is [670eb21](https://github.com/meroebeigi/signal-to-pipeline/tree/670eb21d96f5632567b07c9d4b0fa8b8a435a366). Its fictional CRM, synthetic/part-synthetic intent artifacts, seeded prototype and other old fitted models are not accepted as active data or model artifacts.

No cross-company identity merges, fictional records, oversampling with synthetic observations, invented campaign results or fabricated test data are permitted for v2. AI-generated workflow definitions and outreach drafts are proposed outputs, not business observations. Generated drafts require human approval before any eventual handoff. 
