# Phase 1, Step 5 — UI/UX prototype

## Design direction

The interface is an original B2B marketing workspace with a dark navy navigation, neutral workspace, and teal for primary actions and positive status. Text labels accompany status colors. The design prioritizes actionable records, reusable cards, clear filters and feedback. Responsive breakpoints support desktop and mobile layouts.

## Interactive prototype

Open [prototype/index.html](../prototype/index.html) locally in a modern browser. No installation, API key, server or build step is required. The clickable HTML/CSS/JavaScript prototype uses eight fictional customer records, two brands and Nordic/DACH markets. State is held in memory; Reset demo restores the initial scenario. The production-style Streamlit UI will be implemented in Phase 3. This is a coded high-fidelity prototype, which also serves as a reference for future Figma design work.

## Screen specification

| Screen | Purpose | Interactions and data | Planned API |
|---|---|---|---|
| Overview | Daily marketing command center | KPI cards, cumulative funnel, pending actions and highest-priority leads; select a lead | GET /api/analytics, GET /api/opportunities |
| Lead management | Manage CRM records | Search company/contact; filter brand and segment; open account | GET /api/opportunities |
| Account details | Review an individual opportunity | Lifecycle state, score evidence, company features, original source, partner, owner, activity, permissions and lifecycle controls | GET /api/opportunities/{id}, POST events/handoff/permissions/stage |
| Customer segments | Explore actionable audiences | View high-intent, active-trial and low-engagement group sizes and drill into a filtered lead list | GET /api/opportunities |
| Lead scoring | Prioritize prospects by score | Rank open opportunities; inspect score and known reasons; demo uses rule threshold, model results will be separate | GET /api/opportunities, GET /api/models |
| AI outreach | Preview contextual messages | Select contact/channel, check eligibility, generate local sample, edit, approve or reject; show approved fictional facts | POST /api/tasks/{id}/drafts, POST /api/drafts/{id}/review |
| Automation | Inspect workflows and handoffs | View trigger definitions and pending MQL handoffs; drill into details for acceptance | GET /api/opportunities, POST /api/workflows/evaluate |
| Revenue analytics | Measure pipeline and commercial performance | Brand filter, funnel, expected value, won revenue, source and partner attribution | GET /api/analytics?dataset=demo |

## Demonstration journey

1. Open Overview, then Open demo customer. NordWest Analytics is a fictional software company in Germany, referred by partner P-01 to Brand A.
2. Select Simulate trial signup. The score rises from 45 to 60. Replay the signup to demonstrate the duplicate guard.
3. Record three website visits; the score rises to 70 and the stage becomes MQL. The assigned team is Partnerships.
4. Open Review outreach. Generate and edit the email draft, then approve the preview. Switch to WhatsApp to see a blocked unknown permission.
5. For eligible examples of the remaining channels, use Arctic Commerce (LinkedIn), Fjord Systems (WhatsApp) and Rhein Digital (cold call).
6. Return to NordWest Analytics. Revoke email permission and confirm the existing draft is cancelled. Accept the Sales handoff; the account becomes SQL.
7. Open an opportunity, mark it won, then view Revenue Analytics. The EUR 12,000 closed-won value appears against Brand A and partner P-01.

## Functional boundary and verification

The prototype uses local sample message templates, a deterministic score simulation, and in-memory records. It never sends outreach. The actual model, database persistence, FastAPI commands, permission history, campaign costs, scheduler and SLA timestamps are planned for subsequent phases. Brand-level reporting, search, segment filters, lifecycle progression and draft interactions are live within the prototype.

Visual checks cover Overview, Account details, Outreach and Analytics. Browser checks cover navigation, duplicate replay, MQL threshold, draft approval, unknown-channel blocking, eligible outreach examples, revocation, Sales acceptance and closed-won revenue; mobile viewport checked for horizontal page overflow.

## Screenshots

- [Overview](../prototype/screenshots/overview.png)
- [Account detail](../prototype/screenshots/account.png)
- [AI outreach](../prototype/screenshots/outreach.png)
- [Revenue analytics](../prototype/screenshots/analytics.png)
