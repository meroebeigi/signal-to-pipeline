# Signal to Pipeline 2.0 — seven-module core MVP

**Purpose:** demonstrate one bounded acquisition-to-handoff workflow and its analytics, using the existing FastAPI/PostgreSQL application. This is the mentor-facing scope of the completed local project, not a new implementation roadmap and not a claim of operational business validation.

## Evidence boundaries

| Track | Data | What it establishes |
|---|---|---|
| A — historical research | Authorized, source-native Olist seller and acquisition benchmarks | Evaluated segmentation and ranking, with explicit target and model limits |
| B — operational CRM | One dedicated operational workspace and brand | Actual access controls, available CRM/approval/workflow interfaces and honest empty-state behavior; an authorized company pilot is still required |
| C — verification | Recorded native, controlled-service, browser and live local checks | Software reliability and isolation; not business efficacy |

Never move benchmark identities into Track B, match individuals across unrelated datasets, infer contact permission from a public dataset, or populate missing business outcomes. No fictional CRM data are required. Controlled HTTP responses used in tests are software fixtures, not datasets or commercial evidence.

## Module map and minimum acceptance

The original module numbers follow the mentor's CRM proposal; the execution order is M1 → M2/M3 → M5 task planning → M4 draft/review → M5 handoff → M6 analytics, through M7. Research and operational steps are separate.

| Module | Core scope | Existing application | Demonstration acceptance / gate |
|---|---|---|---|
| M1 Lead management | Review authorized source, accounts, contacts, opportunities and stages | CRM and import service | Records are visible only through current authorized scope; missing source stays unavailable |
| M2 Segmentation | Explain two seller segments in Olist | Model Lab, K-means, historical RFM | Show source and cutoff, cluster sizes, silhouette and stability; no operational ranking |
| M3 Opportunity prioritization | Compare rule baseline and logistic observed-win ranking; distinguish reviewed ABM fit | Model Lab, ABM, compatibility monitor | Held-out lift with label definition; score ≠ win probability; no operational probability without approved target-compatible model |
| M4 AI outbound | Draft, edit, human review and permission check | AI workspace and outreach queue | Inspect a permitted source-grounded exact revision, approve/reject manually only in pilot; no external send |
| M5 Marketing automation and handoff | Workflow definition, preview, internal task/handoff and decision | Workflow Studio, CRM pipeline, handoffs | Dry-run trace and explicit handoff acceptance; no live workflow execution or auto-approval |
| M6 Revenue analytics | Recorded funnel, booked value, available KPI filters | Revenue dashboard | Respect date/brand/currency boundaries; show unavailable if no source; no inferred financial impact |
| M7 User interface | Unified navigation, CRM and Model Lab | Authenticated browser pages | Both interfaces load, visibly separate research from operational CRM; no fake account cards |

Advanced capabilities stay in the repository: ICP / ABM generation, Apollo/Clay, churn, forecasting, NLP screening, campaign recommendations, SHAP, visual workflow editing, multiple brands/roles, MCP. They are supporting architecture or optional extensions, not acceptance dependencies of the core presentation. Operational prediction, production deployment, autonomous dispatch and company ROI remain outside current delivery.

## Run the focused verification

From the repository root:

```bash
python scripts/verify_core_mvp.py
python -m unittest discover -s tests -p test_core_mvp.py -v
```

The first command statically checks existing seven-module and cross-module REST contracts, reconciles checked-in verification reports, and explicitly labels the results as **recorded, not rerun**. It does not need raw datasets, credentials, PostgreSQL or an LLM.

For the optional live read-path check, start the **existing configured local** platform following [local delivery](phase-6-local-delivery.md), with the dedicated private portfolio login, exactly one operational workspace and one brand. In a separate shell:

```powershell
python scripts/verify_core_mvp.py --live
```

It authenticates against fixed loopback port 8000, verifies current OpenAPI contracts, reads scoped CRM records and source grants, checks source-native experiment cards, ABM profiles, draft queue, workflow versions/triggers, handoffs, dashboard and compatibility, confirms the two guide URLs respond, then revokes its session. It prints only counts/presence/status, not identifiers, contacts, secrets or messages. It makes no business mutations and no provider calls. The dashboard probe uses the historical 2018 review interval; choose the appropriate actual business period for a future pilot in the UI. A successful read check is not execution of an opportunity-to-draft-to-handoff transaction. Browser rendering and model inference are covered by separately recorded checks; rerun the documented original local verifiers if needed.

## Demonstration runbook (8 minutes)

1. **M7 / M1 (1 min):** open `/prototype/core-mvp/` from the workspace home, then CRM. Select the local operational brand. Show permissions/source and honest awaiting-data status. Do not invent contacts or sales records.
2. **M2 (1 min):** switch to Model Lab, select the Olist marketplace benchmark; show seller segmentation (2,944 sellers, two clusters, silhouette 0.408). Explain RFM and observed historical cutoff; no predicted revenue uplift.
3. **M3 (1 min):** in the Olist acquisition benchmark show observed-win ranking: logistic 2.28x and smoothed-rule 2.17x top-20% lift; explain 90-day recorded-link outcome and why unknown outcomes are not genuine losses. Show feature provenance/SHAP where available.
4. **M4 (1 min):** return to the operational brand. Show outreach queue and review controls. With no authorized records, do not generate or approve a draft. Explain the existing evidence-backed generation and versioned review behavior using the test/method evidence.
5. **M5 (1.5 min):** show the Workflow Studio editor and allowed nodes; inspect an existing authorized version/trace only if available, otherwise explain dry-run semantics without inducing a fake trigger. Show the reviewed handoff control in the Outreach queue when an eligible approved draft and matching open opportunity exist; explain separate acceptance. With no authorized real records, show the controls and recorded evidence only.
6. **M6 (1 min):** show the operational dashboard and compatibility state (missing metrics are unavailable). Contrast with source-labelled Model Lab aggregates, never combine the numbers or claim attribution. In a future authorized pilot show same-period, same-brand recorded KPIs.
7. **Close (1.5 min):** run the offline verification or show a freshly generated local read report, then discuss limitations and pilot acceptance. Optional: show MCP tool discovery and additional research modules if asked.

Presenter reference: [short presentation narrative](core-mvp-presentation.md), [technical alignment review](blueprint-alignment.md).

## Future authorized pilot — one real opportunity, no external outreach

A company owner must first authorize the source, purpose, workspace/brand, contact/channel use, data retention and permitted external-provider context transfer. Obtain complete pre-decision feature/target definitions and an independent time-appropriate labelled cohort before approving an operational model. If absent, use explicitly reviewed rule/ICP fit or manual prioritization, not a benchmark probability.

| Step | Operator action in existing application | Required evidence before moving on |
|---|---|---|
| Import | Import reviewed account file; create/contact link and open an opportunity with an appropriate stage | Accepted rows, unique source-native locators, scope, account/contact/opportunity links, no duplicate imports |
| Prioritize | Review actual account context/approved ICP fit or approved compatible model | Source and feature coverage, score interpretation, actor, score date and intended outcome; no unsupported prediction |
| Draft | Use a currently eligible channel, relevant contact and authorized AI transfer; inspect generated message | No invented claims, approval/rejection references the exact immutable revision, new edit requires review |
| Preview | Select an actual recorded event for the workflow; preview validated graph and review trace | Typed graph, run ID and per-step outcomes; no external dispatch |
| Handoff | In Outreach, explicitly confirm the approved draft and matching open opportunity; request a reviewed handoff, then the authorized assignee or administrator accepts/rejects separately | The scoped service records exact draft/review/permission/event links and rechecks them at acceptance; stale, rejected, revoked or mismatched evidence is blocked. No external send, no auto-acceptance. Native runtime verification and real pilot remain pending. |
| Analytics | Open the same brand, date range and currency; reconcile visible records to CRM/source evidence | Separate recorded outcomes from workflow activity; unknown revenue/costs remain unavailable; no conversion caused by an unsent draft |

Stop on any failed gate. An authorized pilot can only be marked complete after the actual permitted records, scoped IDs, approval and handoff evidence, and reconciled metrics have been reviewed. Do not publish private evidence in the repository. No send step is needed for the educational demonstration.

## Evidence and remaining work

- [Public benchmark platform evaluation](phase-6-public-platform-evaluation.md)
- [Local recorded verification](../analysis/results/v2/local-delivery/verification-summary.json)
- [Native safeguards](phase-6-safeguard-verification.md)
- [Model validation and independent transfer limitations](phase-6-independent-validation.md)

The core documentation, contract verifier and guided read check are complete. The opt-in reviewed handoff route and UI now provide the linked approval-to-handoff gate, with offline policy checks and a native structural test prepared for rerun. A real operational pilot, configured native/live verification, production model approval and commercial outcome measurement remain acceptance gates, not completed milestones. See [operational readiness and remaining stages](operational-pilot-readiness.md).
