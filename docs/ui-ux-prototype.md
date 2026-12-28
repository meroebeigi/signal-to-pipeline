# UI and UX — connected workspace

The original design used a purple, black and white interface for marketing and sales teams. The workspace entry now opens the real local application instead of a fictional CRM. The previous visual design can be reviewed in Git history.

## Open the interface

Start the [local app](phase-6-local-delivery.md), then open [the workspace entry](http://127.0.0.1:8000/prototype/). The [HTML entry](../prototype/index.html) also works as a local shortcut. Choose CRM or Model Lab and sign in. Both use the same FastAPI backend and PostgreSQL permission checks.

| Screen | Data and actions |
|---|---|
| CRM and pipeline | Authorized operational records, lifecycle and follow-up. Empty until company data is approved. |
| Model Lab | Real historical Olist, Bank Marketing, Online Shoppers, Iranian Churn, CFPB and SMS benchmarks, with source and evaluation details. |
| Workflow and outreach | Authorized CRM actions, draft review, dry runs and approval controls. |
| Revenue intelligence | Authorized CRM metrics and forecasts, with an explicit unavailable state if source records are missing. |
| Compatibility | Source registry, model contracts and records of validation. |

KKBox is withheld from prediction because its full outcome mapping remains unresolved. Public consumer and retail records are kept in research workspaces and cannot be treated as operational B2B contacts. No synthetic customer records are loaded into either interface.

## Current screenshots

- [Workspace entry](../analysis/results/v2/local-delivery/local-workspace-entry.png)
- [CRM](../analysis/results/v2/local-delivery/local-crm.png)
- [Olist segmentation](../analysis/results/v2/local-delivery/local-olist-segmentation.png)
- [Olist lead ranking](../analysis/results/v2/local-delivery/local-olist-lead-ranking.png)
- [Bank campaign](../analysis/results/v2/local-delivery/local-bank-campaign.png)
- [Shopper conversion](../analysis/results/v2/local-delivery/local-shopper-conversion.png)
- [Telecom churn](../analysis/results/v2/local-delivery/local-model-lab.png)
- [Olist forecast](../analysis/results/v2/local-delivery/local-olist-forecast.png)
- [Customer complaint intent](../analysis/results/v2/local-delivery/local-customer-intent.png)
- [SMS screening](../analysis/results/v2/local-delivery/local-sms-screening.png)
- [Compatibility](../analysis/results/v2/local-delivery/local-compatibility.png)

The [browser verifier](../scripts/verify_local_ui.cjs) signs into the running application and checks source-labelled charts, workspaces, the operational empty state and logout. Screenshots exclude individual records and credentials.
