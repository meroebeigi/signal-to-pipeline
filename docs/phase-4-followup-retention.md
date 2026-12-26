# Phase 4, Step 3 — AI-powered follow-up drafts and retention recommendations

## 1. Purpose and connected workflow

The CRM now has a **Follow-up & retention** workspace. Authorized users can record factual customer interactions and subscription observations, generate a contact-specific follow-up draft and request a retention recommendation. The assistant uses the current brand and source authorization, existing CRM records and structured Groq AI adapter. Human review remains mandatory for actionable recommendations or communication.

```mermaid
flowchart LR
    A[Authorized contact interaction] --> B[Evidence-backed follow-up draft]
    C[Current channel permission] --> B
    B --> D[Existing outreach revision and human approval]
    E[Authorized subscription observations] --> F[Descriptive health priorities]
    A --> F
    F --> G[AI retention recommendation]
    G --> H[Human review of current evidence]
    H --> I[Internal retention task]
```

## 2. Record real customer evidence

A contact interaction requires a CRM account/contact relationship, active operational source authorization, observed time and factual evidence reference. Supported interaction types are recorded meetings, email replies, completed calls, support requests, check-ins and manually recorded outreach. The backend rejects future timestamps, invalid contact/account relationships and unauthorized records. Requests have stable IDs and persist in the existing append-only `activity_events` table. Repeating the same request is inert. Evidence references remain scoped in the database; no interaction contents are sent to the model.

A reviewer can record a subscription's observed state and append a subsequent observation (trial start, activation, renewal, pause, cancellation, expiry, reactivation or plan change). The backend verifies the account and source, start time, compatible event/state, immutable subscription identity and advancing observation time. `subscriptions` stores the current state; `subscription_events` preserves the history. This entry point records observed facts, not fabricated model output. A subscription may be created from a known active, trial, paused or ended state when its evidence supports that observation.

## 3. Follow-up generation and approval

Select a recorded contact interaction in the retention workspace, then open the existing outreach workspace. The follow-up objective now requires a specific eligible, recorded interaction for that contact and account. The assistant receives only its allowed type, days since observation and the most recently created eligible opportunity's lifecycle if available, together with the existing minimized firmographics and selected writing preferences. Names, emails, event identifiers, meeting notes and evidence references remain local. The prompt prohibits inventing interaction details or prior commitments.

Generated copy receives an AI run and versioned outreach draft, just like Phase 4.2. It must pass the existing current channel-permission gate, revision checks, placeholder validation and human approval. A follow-up suggestion cannot dispatch an email, message or call. Prior outreach remains manually handled.

## 4. Customer health and retention priority

The service selects eligible, non-archived customer accounts and subscriptions with an authorized observation matching the current state. Only authorized, past interaction evidence contributes to recency. The initial descriptive prioritization rules are transparent:

| Observed condition | Priority | Example allowed actions |
|---|---|---|
| Cancelled or expired subscription | High | Review exit reason, assess reactivation |
| Paused subscription | High | Investigate pause, review customer needs |
| Trial age at least 14 days | Medium | Check onboarding, review trial goals |
| No authorized recorded interaction | Unknown | Verify customer history, review customer needs |
| Last recorded interaction at least 30 days ago | Medium | Schedule check-in, review customer needs |
| Recent recorded interaction | Low | Schedule check-in, review customer needs |

These rules describe observed subscription and contact history; they are not churn probabilities or a validated risk prediction model. Missing interaction evidence remains unknown, even when a subscription is old. The Phase 2 Iranian Churn and KKBox work remains in research, and the active operational model registry is empty. No benchmark predictions or synthetic data are promoted into company retention workflows. Operational churn model serving requires independently approved compatible real customer data, model validation and registration.

## 5. AI recommendation and human review

The Groq adapter sends only the subscription state, event type, age, last recorded interaction type/recency, priority reason and bounded allowed action codes. It requests a strict structured result containing action, rationale, next steps and due interval (1–30 days). Validation rejects unsupported action codes or invalid due intervals. The output is stored alongside an evidence snapshot and SHA-256 fingerprint in the existing `ai_runs` table; the provider/model and input digest are retained. Failed generation creates a failed run and no task. Repeated committed requests reuse their result.

A human brand reviewer approves or rejects the individual recommendation and records a reason. Approval rechecks source authorization, subscription state and interaction snapshot. If evidence changes, the reviewer must generate a new recommendation. On approval, one internal `tasks` record is assigned to the reviewer with the suggested action and due date. The append-only `audit_events` table stores the decision, reviewer, timestamp, output fingerprint and task reference. The UI displays the task state and due date. An identical review replay returns the prior record; a contradictory second review is denied. A rejection creates no task. No automated contact or external action is executed.

## 6. Interface and verification

Open the existing `/crm/` interface and select **Follow-up & retention**. The first panel selects contacts, records an interaction and links to the outreach draft flow. The subscription panel records or updates observed subscription facts. A priority table exposes state, interaction recency, reason, and the ability to request an AI recommendation after confirming external transfer of minimized context. The review queue displays suggestion, evidence priority, rationale, action and due interval, then the human review and internal task status.

A bounded live Groq `openai/gpt-oss-20b` smoke test used only structural context, with no company or contact identifiers. The retention result selected an allowed action and proposed a seven-day due interval; the follow-up generated a valid email subject and 297-character message using a recorded meeting context. No real data was transmitted or stored and no dispatch was created.

Unit tests cover rule priority, missing evidence, allowed action and due interval validation. Native disposable PostgreSQL tests cover source and role gates, recorded interaction replay, subscription observation replay, permission-linked follow-up, absence of interaction evidence, requester confirmation, generation replay, failed generation, review denial, task creation/deduplication, and stale evidence rejection after a subscription state changes. The full native regression suite passed 84 tests with zero failures and zero skips. HTTP readiness and CRM HTML/JavaScript returned 200; unauthenticated customer-health access returned 401. See the [aggregate verification record](../analysis/results/v2/followup-retention/verification.json). The test data is isolated structural evidence, not an operational dataset. The main operational database awaits actual authorized company workspaces, contacts, subscription history and event evidence. Measured churn reduction, response rates and actual business results remain unverified.

**Implementation:** [Customer evidence service](../backend/customer_evidence.py), [Retention service](../backend/retention.py), [AI recommendation adapter](../backend/ai_retention.py), [API routes](../backend/retention_routes.py), [Outreach service](../backend/outreach.py), [CRM UI](../frontend/crm/), [Unit tests](../tests/test_retention.py), [Native CRM tests](../tests/test_crm.py).
