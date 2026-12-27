# Phase 5, Step 3 — AI-powered campaign optimization recommendations

## 1. Purpose and connected workflow

The CRM now includes **Campaign optimization**, a read-only campaign analysis and human-reviewed recommendation workspace. It reuses the Revenue Intelligence fact loader and KPI calculations, reviewed ICP/ABM profiles and the configured Groq structured-output adapter. Outreach remains manually handled within the project's active scope; the assistant never sends a message, changes campaign targeting or modifies a budget.

```mermaid
flowchart LR
    A[Authorized recorded campaigns and touchpoints] --> B[Scoped first-touch and spend facts]
    C[Reviewed ICP and ABM targets] --> D[Aggregate audience fit]
    B --> E[Evidence diagnosis and prior-period comparison]
    D --> E
    E --> F[Allowed AI action suggestion]
    F --> G[Human review of current evidence]
    G --> H[Internal campaign optimization task]
```

## 2. Campaign analysis and comparative metrics

Choose start/end UTC dates, currency and optional account market. Campaign rows come from the same authorized `dashboard.load` and `dashboard.calculate` service used in Phase 5.1. The dashboard now retains campaign identifiers so the recommendation can reference the exact scoped campaign rather than match by name. Source eligibility is checked for campaigns and the underlying account/contact/opportunity/touchpoint/partner/spend facts. The prior period has the same number of calendar days immediately preceding the selected start. Both calculations share the same as-of time. A missing prior campaign row remains unavailable.

The analysis shows recorded touchpoints, distinct touched accounts, first-touch-linked wins, booked won value, fully contained recorded spend and booked-return proxy. No unrecorded opens, replies, click rates or automated delivery statistics are invented. The booked-return proxy is `(attributed booked won value − recorded campaign spend)/spend`, only available with compatible evidence and positive spend. Partial overlapping cost records are excluded and flagged. Market-level campaign costs are unavailable because fact records have no country cost allocation. Selected currency is not converted. Unattributed wins across the selected brand/currency/market are exposed and conservatively block the booked-return proxy. This is a descriptive commercial metric, not accounting profit, complete CAC or causal ROI.

The audience analysis uses unique eligible touched accounts in the period and the newest eligible human-reviewed ICP profile. It reports assessed accounts (at least one known criterion), high-fit accounts (fit ≥67 with known evidence), and distinct accounts that are approved ABM targets under that same profile. No actual company names, account IDs, individual fit records or profile text are sent to the AI. A missing eligible profile returns unavailable audience metrics. Audience alignment describes observed account fit; it does not establish that the profile or campaign caused a conversion.

## 3. Evidence diagnosis and action constraints

Prioritization uses transparent thresholds, rather than a learned campaign classifier. The following priority logic is deterministic and separately testable:

| Evidence condition | Priority | Example permitted actions |
|---|---|---|
| No recorded period campaign touches or wins | Evidence needed | Review tracking, verify attribution |
| Missing spend, partial cost, market cost unavailable or unattributed wins | Evidence needed | Reconcile spend, verify attribution, review tracking |
| Fewer than five distinct touched accounts, fewer than two first-touch wins or unavailable booked-return proxy | Investigate | Review sample, review messaging, review targeting |
| Minimum observed sample with negative booked-return proxy | Investigate | Review budget allocation, messaging or targeting |
| Minimum observed sample with non-negative booked-return proxy | Monitor | Monitor results or review budget allocation, messaging or targeting |

The thresholds are operational review rules, not statistically significant performance estimates. Budget review is allowed only with the minimum observed sample and available recorded-return proxy; it is a proposal to investigate allocation, never a command to change spend. The assistant does not infer a campaign has failed because evidence is missing or the sample is small.

## 4. AI recommendation generation and integrity

Users explicitly confirm transfer of the aggregate campaign context to the configured AI provider. The prompt contains only the channel, currency, market code, counts/amounts, coverage flags, historical comparative aggregates, aggregate ICP/ABM audience fit, evidence priority and allowed actions. Campaign identifiers and names are retained locally. Groq `openai/gpt-oss-20b` returns a strict JSON recommendation with action, rationale, next steps and due interval (1–30 days). Independent Pydantic and policy checks reject invented action codes and invalid intervals. The prompt forbids invented business facts, causal effects, profit claims, expected uplift and external execution; rationale and next steps remain suggestions requiring human judgment.

Each request uses a stable UUID, active campaign source authorization, existing `ai_runs` provenance, an aggregate input fingerprint and a private canonical output/evidence snapshot with SHA-256 integrity fingerprint. Replay of a committed request returns the same result. Failed generation records a failed run and creates no review or task. Recommendations are scoped to the exact campaign and reporting filters. The provider call is bounded; external usage may be ambiguous if an interruption occurs before transaction commit.

## 5. Human review and internal campaign action queue

Migration 008 adds `campaign_optimization_reviews` with a composite campaign/run/source reference, immutable decision details, reviewer identity, output hash and optional internal task fields. An authorized brand reviewer approves or rejects the individual recommendation and records a reason. Approval recalculates the current evidence snapshot; if it changed, a new recommendation is required. Approval creates one internal campaign-level task record with due date and assigned reviewer identity. Rejection creates no task. Duplicate review requests return the existing decision, and conflicting reviews are rejected. A campaign task may then be marked completed or cancelled by an authorized human reviewer, with actor and timestamp recorded. The database enforces tenant scope, valid completed AI provenance, immutable review evidence and terminal task transitions. All actions are audited. No account is artificially attached to a campaign task.

## 6. Interface, visualization and verification

Open the existing CRM and choose **Campaign optimization**. Filters use the same period/currency/market controls as Revenue Intelligence. The priority table shows evidence-needed, investigate or monitor status and its explanation. Selecting a campaign shows current versus prior touchpoints, wins, booked value, spend, booked-return proxy, aggregate ICP/ABM fit and unattributed wins. Generate one AI suggestion after confirming data transfer, review its evidence and action, and manage its approved internal task. The screen reports unavailable values when facts are incomplete rather than filling gaps with invented results.

![Structural campaign optimization verification](../analysis/results/v2/campaign-optimization/structural-campaign.png)

The [structural reference aggregate](../analysis/results/v2/campaign-optimization/structural_reference.json) is explicitly labelled isolated test evidence. The native reference checks a five-account campaign with two first-touch wins, EUR 1,800 booked value, EUR 2,000 observed spend and −10% booked-return proxy. The browser reference also visualizes a small-sample campaign and incomplete-cost campaign. A bounded live Groq check used only structural aggregate counts/amounts, returned an allowed `review_targeting` action and a ten-day due interval. No real campaign or contact identifiers were transmitted. No marketing results, live campaigns or commercial improvement were generated. No provider dispatch or actual budget change was performed.

Unit tests cover evidence priorities, missing/partial spend, attribution, sample constraints, exact existing dashboard arithmetic, market cost suppression, audience fit and AI action validation. Native disposable PostgreSQL tests cover authorized campaign reporting, viewer denial for generation/review, explicit transfer confirmation, committed AI replay, campaign review/task creation and completion, stale-evidence rejection, rejection without task, failed generation, source revocation and zero dispatches. Browser verification uses actual CRM assets and isolated aggregate API responses to exercise chart rendering, market filters, priority selection and internal review/task controls. The full regression suite passed 103 tests with zero failures and zero skips. Native PostgreSQL has eight migrations, 59 tables, 50 RLS-enabled tables and 119 policies. Local readiness and CRM/campaign JavaScript returned HTTP 200; unauthenticated campaign analysis returned 401. The headless Chrome campaign and existing dashboard checks passed with no browser errors. See the [aggregate verification record](../analysis/results/v2/campaign-optimization/verification.json).

The main operational database still requires independent authorized company/campaign facts, spend and attribution coverage to establish actual campaign performance. The interface depends on existing authorized ingestion/provisioning pathways for campaign data. Causal experimentation, observed uplift and complete accounting ROI require future real-company evaluation.

**Implementation:** [Campaign optimization service](../backend/campaign_optimization.py), [AI recommendation adapter](../backend/ai_campaign.py), [API routes](../backend/campaign_routes.py), [Migration 008](../database/v2/008_campaign_optimization_reviews.sql), [Interactive charts](../frontend/crm/campaign.js), [Unit tests](../tests/test_campaign_optimization.py), [Native CRM tests](../tests/test_crm.py), [Browser verification](../tests/verify_campaign_ui.cjs).
