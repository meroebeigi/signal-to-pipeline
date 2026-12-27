# Phase 5, Step 4 — Source and model compatibility

The read-only Compatibility monitor brings together source eligibility, research evidence verification and brand-scoped operational lineage. It is available in the authenticated CRM sidebar. The operational source and model registries continue to default to denial.

## Implementation

1. Run the operator audit from the repository root with `python -m backend.compatibility`. It reopens every benchmark-approved input, verifies the registered SHA-256, checks enabled feature contracts, validates evaluated research cards, model artifacts, evaluation files, charts and SHAP references. It also checks the local-only individual explanation file without reading its contents into the report. An expected policy exclusion is withheld; an eligible item that fails verification is a failure.
2. The audit writes an aggregate JSON snapshot with the verification timestamp and registry fingerprints. The API displays verification required if the registries change or the report is unavailable. Re-run the audit after data or artifact changes. Runtime access controls still apply independently.
3. The authenticated brand endpoint `GET /api/v2/workspaces/{workspace_id}/brands/{brand_id}/compatibility` inherits company and brand authorization and database row-level security. It rechecks current grants and uses the existing revenue dashboard's source and related-record filtering for core CRM facts. It counts eligible and withheld data without returning company identities, operational values, prompts or raw research records.
4. Feature snapshots require an operational source, exact registered contract fingerprint, exact feature keys and observation cutoff. Models require approval, matching version and artifact/evaluation fingerprints and the actual registered artifact. Predictions require a compatible snapshot and model, matching target and prediction time. Model-derived alerts and forecasts inherit prediction eligibility. AI runs require a completed recognized output format and matching output hash. Outreach additionally checks contact/campaign lineage and current channel permission. Workflow versions require a validated graph and matching fingerprint, and run checks require eligible trigger evidence and side-effect-free dry-run steps.
5. The research serving layer refreshes source eligibility rather than caching approval at startup. Research prediction history requires the exact currently authorized grant, matching catalog and contract/evaluation/artifact evidence. The operational monitor never activates a model or authorizes a source.

## Measured local audit

| Check | Result |
|---|---:|
| Verified source entries | 8 |
| Withheld source entries | 7 |
| Audited input files verified | 26 |
| Enabled contracts verified | 10 |
| Evaluated research experiments verified | 11 |
| Withheld research experiment | 1 |
| Model, evaluation, visualization and explanation references verified | 63 |
| Approved operational models verified | 0 |
| Verification failures | 0 |

The underlying datasets remain subject to their existing licenses, research restrictions and operational eligibility. The 63 references count individual references checked, including the local explanation bundle, rather than distinct files.

![Compatibility monitor, local audit and empty structural workspace](../analysis/results/v2/compatibility/compatibility-monitor.png)

The screenshot combines real local registry results with an empty isolated brand for interface verification. It illustrates the actual readiness blockers without presenting invented business activity. Current source authorization, source-specific operational validation and an independently evaluated approved operational model remain pilot prerequisites. The monitor is point-in-time and read-only; its report does not imply continuous file integrity monitoring or operational model approval.

## Evidence and reproducibility

- [Registry audit results](../analysis/results/v2/compatibility/registry-verification.json)
- [Compatibility verifier](../backend/compatibility.py) and [REST endpoint](../backend/compatibility_routes.py)
- [Native CRM tests](../tests/test_crm.py), [unit tests](../tests/test_compatibility.py), [browser verification](../tests/verify_compatibility_ui.cjs)
- Run the regression suite with the configured disposable PostgreSQL test environment using `python -m unittest discover -s tests -p "test_*.py" -v`.
- Run the browser test with the application running locally using `node tests/verify_compatibility_ui.cjs` (optionally set STP_UI_URL).

The full native regression suite passed 106 tests with zero failures and zero skips. Following the expanded outreach/workflow monitor, all 12 native CRM tests passed again. Headless Chrome verified the dashboard, audit charts, withheld and unavailable states, and screenshot generation.

The final targeted Model Lab run passed all nine tests after the research history evidence recheck.
