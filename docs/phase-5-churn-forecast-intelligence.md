# Phase 5, Step 2 — Customer churn alerts and revenue forecasting intelligence

## 1. Architecture and separation of evidence

The CRM now includes **Churn & forecasting**. It combines source-authorized observed subscription signals, a human-reviewed alert queue, recorded-value time series, transparent baseline scenarios and an explicit link to the independently authorized research Model Lab. The registry of approved operational models remains empty. Consequently no historical telecom churn probability, Olist forecast, SHAP contribution or benchmark customer record is presented as a prediction for a real company.

```mermaid
flowchart LR
    A[Authorized subscription and interaction history] --> B[Observed retention priority]
    B --> C[Observed alert queue]
    C --> D[Human review or resolution]
    E[Eligible booked wins and payment/refund facts] --> F[Closed monthly observations]
    F --> G[Rolling baseline selection and held-out error]
    G --> H[Three-month recorded-value scenario]
    I[Historical churn and Olist forecasting evaluations] --> J[Authorized research Model Lab]
```

## 2. Observed customer alerts

A refresh scans the existing eligible retention snapshots, which require an authorized subscription observation and source-scoped account and interaction facts. High-priority observed conditions include paused, cancelled or expired subscriptions. Medium-priority conditions include trials of at least 14 days or the last authorized recorded interaction being at least 30 days old. Missing interaction history remains unknown, rather than a churn probability. Other priorities remain visible in the existing retention workspace.

Migration 007 adds `stp.observed_health_alerts` as a separate entity from the original prediction-linked `health_alerts`. Every alert includes a scoped subscription/account, active source authorization, observed priority, immutable evidence JSON and a SHA-256 signal fingerprint. The fingerprint includes the originating subscription/interaction event IDs, priority and reason, excluding continuously changing age counters. Repeated refreshes do not create a duplicate for unchanged evidence. A changed signal can create a new alert; older alerts display whether their evidence is still current. No automatic task or message is created.

The runtime may create open alerts under brand write permissions. A human with brand review permission may review or resolve an alert, recording a reason, reviewer and timestamp. Resolved alerts are terminal. Repeated identical reviews are inert. The database enforces brand isolation, source validity on insert, immutable evidence and advancing state; the API additionally revalidates the original subscription/interaction evidence and account sources on read and review. The live project database receives only the additive migration; test alerts are created in a disposable database.

## 3. Forecasting fact preparation

The scenario service reuses the source-gated dashboard fact loader. It builds two independent UTC monthly series: recorded net cash (payments minus refunds only) and booked won value (recorded won opportunities). Invoices and credits do not count as cash. Values are restricted to the selected ISO currency and optional account country; no FX conversion occurs. The current incomplete month is excluded. No missing month is implicitly zero-filled; a month is observed only when it has eligible underlying records. An observed net-zero cash month remains a legitimate observation.

At least 12 consecutive closed observed months ending last month are needed. The service uses at most the last 36 months. If there are insufficient consecutive observations or the latest closed month is missing, it displays recorded history and an unavailable scenario rather than extrapolating across missing records. The presence of some eligible records in a month does not independently establish complete accounting coverage. Source authorization, consistent accounting definitions and completeness remain prerequisites for business interpretation.

## 4. Transparent baseline selection and uncertainty

Candidate methods are last observed monthly value, trailing three-month mean and ordinary linear trend, plus a 12-month seasonal naive where at least 18 consecutive months are available. With a 12-month series, begin rolling development origins after six observations; where seasonal naive is eligible, begin after 12 observations so all candidates share the same origins. Hold back the latest three observations from development selection. Choose the lowest development rolling one-step MAE, then evaluate the chosen baseline against the three untouched rolling holdout origins. Report MAE in currency minor units and WAPE, excluding a zero WAPE denominator. The selected method is not reselected based on the holdout. Project the next three months recursively on the complete qualified observed prefix. Booked values are constrained nonnegative; negative net cash remains permitted.

For visualization use the maximum absolute holdout residual as a symmetric error envelope around each scenario estimate (booked lower bound floored at zero). This is a descriptive historical error band, not a statistically calibrated confidence/prediction interval; its width does not assert horizon-specific coverage. No registered predictive artifact is created, and no records are written to the model-backed `forecast_points` table. The on-demand monthly scenario is a transparent calculation from eligible observed records with a separately measured holdout, kept distinct from research model serving and recognized accounting revenue.

## 5. Evaluated research evidence and integration boundary

The earlier Iranian Churn evaluation selected random forest (held-out average precision 0.899, ROC AUC 0.974, Brier 0.045); KKBox fitting remains subject to its documented research readiness conditions. The Olist historical forecast selected Holt-Winters, with held-out weekly WAPE 10.50% and observed nominal interval coverage 11/12 outcomes (91.7%). The Olist target is merchandise item value in the source archive, not current company cash or booked revenue. These independently evaluated models and authorized explanations remain accessible through Model Lab and the existing reports. Their historical results do not supply operational churn probabilities or future company forecasts. A compatible eligible company training/input contract, validation and explicit operational model registration are required before the actual model-backed alert and forecast tables can be populated.

Historical evaluation references (research-only):

- [Iranian churn model methodology](phase-2-churn-models.md) · [Held-out risk bands](../analysis/results/v2/churn-models/iranian_risk_bands.png)
- [Olist forecasting methodology](phase-2-olist-forecasting.md) · [Held-out weekly forecast and intervals](../analysis/results/v2/olist-forecasting/weekly_forecast.png)
- [Model Lab integration and authorized individual explanations](phase-3-model-integration.md)

## 6. Visualization and structural verification

Open the existing CRM and choose **Churn & forecasting**. Refresh observed alerts, review or resolve them, and see current versus changed evidence. The report filters by currency and account market. Two line charts display recorded monthly history, the three scenario estimates and the residual band. The comparison tables show development MAE/WAPE, holdout metrics, selected method and projected ranges. Missing observations leave gaps in the history chart. The research panel links to Model Lab rather than mixing its benchmark rows with operating company data.

![Structural intelligence verification](../analysis/results/v2/churn-forecast-intelligence/structural-intelligence.png)

The labelled screenshot uses isolated arithmetic fixture values only. In the [structural reference aggregate](../analysis/results/v2/churn-forecast-intelligence/structural_reference.json), net cash selects linear trend with held-out WAPE 4.18% and maximum absolute holdout residual EUR 129.75. Booked won selects trailing mean with held-out WAPE 8.31% and residual EUR 310.00. These results validate mechanics and display; they are not pilot/business performance. A separate exact linear reference asserts held-out MAE zero and the next values 220,000, 230,000 and 240,000 minor units. Tests cover gaps, negative cash, currency filtering, incomplete current month, method selection before holdout, stable evidence fingerprints, alert refresh deduplication, reviewer rights, resolved terminal state and source revocation. The native tests run in a disposable PostgreSQL database and no real company facts are injected into the main project database. Migration 007 was applied locally; the schema has seven migrations, 58 tables, 49 RLS-enabled tables and 116 policies. The full regression suite passed 99 tests with zero failures or skips and the final targeted native CRM check passed all 10 tests. Headless Chrome verified alert refresh/review, forecast lines and bands, market filtering and no browser errors using isolated reference aggregates. The existing dashboard browser check also passed. Local readiness and CRM/intelligence JavaScript returned HTTP 200; unauthenticated forecasts returned 401. See the [aggregate verification record](../analysis/results/v2/churn-forecast-intelligence/verification.json).

**Implementation:** [Observed alert migration](../database/v2/007_observed_health_alerts.sql), [Alert lifecycle](../backend/health_alerts.py), [Scenario calculation](../backend/forecast_scenarios.py), [API routes](../backend/intelligence_routes.py), [Interactive charts](../frontend/crm/intelligence.js), [Unit tests](../tests/test_forecast_scenarios.py), [Native CRM tests](../tests/test_crm.py), [Browser verification](../tests/verify_intelligence_ui.cjs).
