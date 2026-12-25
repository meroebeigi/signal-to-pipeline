# Signal to Pipeline — Phase 1, Step 3
## Customer journey and marketing automation specification

### Objective

Help a B2B SaaS marketing team prioritize inbound and partner leads, prepare relevant outreach, route qualified prospects to the right team and measure lifecycle performance. The prototype supports two fictional brands across Nordic and DACH markets, with a single shared CRM and an auditable event history.

## 1. Customer journey

| Stage | Entry condition | Marketing automation | Exit condition |
|---|---|---|---|
| Lead | Unique signup, imported prospect or partner referral received | Validate, associate or create company and contact, create brand-specific opportunity, record source and permissions | Trial starts or sufficient engagement established |
| Trial / engaged | Product signup or engagement event received | Create onboarding task and update engagement metrics | Qualification threshold reached, or inactivity triggers a nurture task |
| MQL | Explicit demo request, or configured fit and engagement criteria met | Assign Sales or Partnerships owner, create handoff task and deadline, prepare an outreach draft when eligible | Owner accepts or rejects handoff |
| SQL | Assigned owner explicitly accepts MQL | Record acceptance timestamp and mark handoff complete | Qualified opportunity is pursued |
| Opportunity | Owner records active commercial opportunity | Track stage, expected value and next action | Owner records won or lost outcome |
| Customer | Opportunity marked won | Record closed revenue and an onboarding task if needed | Customer lifecycle extensions are future work |

Stage changes are recorded with timestamp, actor and reason. A resubmitted signup cannot regress the lifecycle or create an extra opportunity. Trial status is an engagement attribute as well as a visible milestone; missing trial status does not block explicit demo requests from consideration. Inactive is an activity flag, independent of lifecycle stage. A rejected MQL can return to nurture with a recorded reason and cannot automatically requalify until a new qualifying signal or a manual review is recorded.

## 2. Data flow

```mermaid
flowchart TD
    A["Inbound signup / partner referral / import"] --> B["Normalize and validate"]
    B --> C["SQLite CRM and event history"]
    C --> D["Account and lead segmentation"]
    C --> E["Conversion model and fit / engagement rules"]
    D --> F["Lifecycle decision engine"]
    E --> F
    F --> G["Routing, ownership and follow-up tasks"]
    G --> H["Permission check and AI draft review"]
    G --> I["Sales or Partnerships accepts MQL"]
    I --> J["Opportunity stage and outcome"]
    C --> K["SQL analytics dashboard"]
    G --> K
    J --> K
```

All operational modules read and write the shared database. Predictive scores and segments are versioned derived values, while lifecycle transitions and commercial outcomes are recorded as factual demo events. The dashboard calculates from saved events and opportunities.

## 3. Dataset roles and model boundary

| Source | Available fields | Use |
|---|---|---|
| Kaggle X Education Leads | Prospect ID, lead source/origin, visits, website time, page views, conversion outcome, suppression flags | Train and compare rule-based, logistic regression and neural-network conversion models; explore engagement segments |
| Kaggle CRM Sales Opportunities | Account, sector, employees, annual company revenue, product, owner, deal stage and value, engagement/close dates | Load separate historical demo data for account clustering, deal analytics and routing examples |
| UCI Online Shoppers | Session counts and durations, visitor type, month, purchase outcome | Optional independent conversion prediction benchmark |
| Fictional platform fixture | Brand, market, trial events, intent, permissions, partner ID, owner, lifecycle timestamps, campaign cost, opportunity values | Execute an integrated B2B SaaS marketing demonstration |

The three downloaded datasets are independent and are never joined by invented customer identity. The education model produces an experimental enrollment-propensity score on compatible educational lead features. It has no validated B2B SaaS MQL/SQL outcome. The integrated fictional SaaS journey therefore uses transparent fit/engagement rules for qualification; model outputs can be displayed as experimental only if the feature schema is compatible and labelled. The historical CRM dataset remains a separate dashboard dataset filter. Do not mix its financial values with demo metrics.

## 4. Prioritization, segmentation and channel logic

### Lead scoring rules for the SaaS demo

Configure a simple 0–100 priority score before training any model.

| Signal | Proposed points |
|---|---:|
| Target company size (20–500 employees) | 20 |
| Relevant industry (software, retail or professional services) | 15 |
| Nordic or DACH launch market | 10 |
| Trial registration | 15 |
| At least three qualifying website visits | 10 |
| At least two pricing-page visits | 10 |
| Completed onboarding milestone | 20 |

The rules sum to 100 and apply each signal once. Unknown data contributes zero; negative or stale events are handled by inactivity workflow. Default MQL eligibility is score >= 65 with at least one engagement signal, or an explicit demo request. Score threshold is a proposed demo setting, not a learned optimal cut-off. Account size, sector and region are configurable product-fit assumptions.

Customer segmentation: fit-based or K-means groups from account size/revenue/sector and separate lead engagement clusters built from website visits and time. The live demo uses explicit segment tags (high intent, active trial, low engagement) to make workflows auditable. A cluster ID never independently triggers qualification.

### Channel permissions and AI

- A draft can only enter an actionable channel queue when that channel is explicitly eligible for the demo contact. Unknown, suppressed or revoked is blocked; do-not-email and do-not-call flags take precedence.
- Email, LinkedIn, WhatsApp and call scripts are generated only from approved product facts and permitted context. LinkedIn/WhatsApp/call drafts require manual action; all channels are preview-only in the initial platform. Approval and eligibility are separate checks. Recheck before any action; revoked permission cancels pending tasks.
- The language model returns a channel, message, supporting facts and a reason. The automation engine owns all score decisions, routing, deadline and stage mutations, plus validation. The marketer can edit or reject draft content.

## 5. Automation workflows

| Workflow | Trigger | Conditions | Actions | Completion / exception |
|---|---|---|---|---|
| New trial onboarding | trial_started | Unique event and active opportunity | Add trial milestone; compute score; create onboarding task and eligible draft | One task per opportunity and onboarding version; no duplicate on replay |
| High-intent handoff | score_updated or demo_requested | Open Lead/Trial; threshold + engagement, or explicit demo request | Promote to MQL; assign owner by source, brand and region; create one handoff task due next business day; prepare eligible follow-up | Owner manually accepts to SQL or rejects; overdue flag after deadline |
| Inactivity re-engagement | daily evaluation | Open Lead/Trial; >= 7 days since last meaningful activity; no existing task for current inactivity episode | Assign nurture task; draft relevant message if eligible | Close task when new activity resumes; stop if qualified or closed |
| Partner routing | referral_received | Partner ID present and unique referral event | Preserve partner source and record partner attribution; choose Partnerships route; evaluate qualification and create handoff only if MQL eligible | Partner is associated to opportunity; later source changes cannot overwrite original attribution |
| Sales acceptance / handoff | owner decision | MQL with open handoff | On acceptance, record SQL and acceptance date; on rejection, record reason and return to nurture | Duplicate decision does not repeat stage event |
| Permission update | permission_changed | A channel becomes suppressed, revoked or unknown | Record last permission state; cancel pending action for channel | Review draft state and eligible alternatives |
| Deal progression | opportunity_updated | SQL or subsequent active opportunity; authorized owner | Record opportunity or won/lost stage and amounts | Record one canonical closure, exclude open rows from win-rate denominator |

Business-day SLA demonstration uses UTC timestamps and skips Saturday/Sunday; public holidays are outside the first release. Mark deadline as overdue when current time passes it while handoff remains open. Routing chooses partner team when partner ID is valid, otherwise Sales, then maps brand/market to configured owner. Use an unassigned queue if no owner exists.

## 6. Example end-to-end demonstration

Fictional account: NordWest Analytics, 120 employees, software, Germany, Brand A, partner referral P-01.

1. Trial registration creates company/contact/opportunity; records source, partner and email eligibility.
2. Fit score = 45; trial = 15; three qualifying visits = 10. Total = 70, so the case enters MQL after the visit signal.
3. Partner attribution stays on the opportunity; Partnerships owner receives the handoff task and deadline.
4. LLM generates a personalized email draft using approved Brand A product facts. WhatsApp is blocked when the permission state is unknown.
5. The assigned owner accepts the MQL; app records SQL timestamp and closes the handoff task.
6. Owner creates an active sales opportunity and later records a fictional EUR 12,000 closed-won deal.
7. Dashboard updates funnel conversion, handoff duration, opportunity value and partner-attributed won revenue.
8. Replay identical signup/event IDs: no new opportunity, stage transition or task. Revoke email permission: any pending email task is cancelled.

## 7. Dashboard and success measures

| Metric | Definition |
|---|---|
| Lead-to-MQL | Distinct demo opportunities ever reaching MQL / leads in the same creation cohort |
| MQL-to-SQL | Distinct MQL opportunities ever accepted / opportunities ever reaching MQL in same MQL cohort |
| Acceptance time | SQL acceptance timestamp minus MQL handoff timestamp for accepted handoffs |
| Overdue handoffs | Open handoff tasks past deadline |
| Pipeline value | Sum of expected value for open opportunities, using known values only and showing completeness |
| Won revenue | Sum of closed-won actual value; show currency and source dataset |
| Partner attribution | Won revenue and conversion by original partner ID when recorded |
| CAC | Simulated campaign spend / distinct newly acquired customers in the same campaign cohort; undefined when no acquired customers |
| Model performance | Precision, recall, F1, PR-AUC and precision among top 20 on held-out education leads |

## 8. Acceptance checks for development

- New signup stores one lead/opportunity and event; duplicate delivery changes no counts.
- One contact may have distinct opportunities for different brands; original referral is preserved.
- Threshold crossing generates exactly one pending handoff, with no automatic SQL promotion.
- Partner referral routes to Partnerships; direct inbound routes to Sales.
- Rejection and later new qualifying signal produce an auditable lifecycle.
- Suppressed or unknown permissions prevent queueing; revocation cancels the pending task.
- Dashboard values update after acceptance or closure; historical CRM and demo metrics do not mix.
- AI output references only supplied approved facts and requires review.

Next step: define relational database tables, keys, API routes and event/task records to implement these rules.
