# Phase 1, Step 5 — UI/UX prototype

## Design direction

The revised design follows the project owner’s preferences: a modern SaaS platform with minimal Scandinavian styling, near-black navigation, white surfaces and purple accents. Marketing and Sales share a balanced dashboard covering lead intelligence, lifecycle conversion and pipeline value. The design prioritizes legible typography, clear spacing, actionable records, reusable cards, labelled statuses and feedback. Responsive breakpoints support desktop and mobile layouts.

## Interactive prototype

Open [prototype/index.html](../prototype/index.html) locally in a modern browser. No installation, API key, server or build step is required. The clickable HTML/CSS/JavaScript prototype uses eight fictional customer records, two brands and Nordic/DACH markets. State is held in memory; Reset demo restores the initial scenario. The production-style Streamlit UI will be implemented in Phase 3. This is a coded high-fidelity prototype, which also serves as a reference for future Figma design work.

## Screen specification

| Screen | Purpose | Interactions and data | Planned API |
|---|---|---|---|
| Overview | Shared Marketing and Sales command center | KPI cards, cumulative funnel, pending actions and highest-priority leads; select a lead | GET /api/analytics, GET /api/opportunities |
| Lead management | Manage CRM records | Search company/contact; filter brand and segment; open account | GET /api/opportunities |
| Account details | Review an individual opportunity | Lifecycle state, score evidence, company features, original source, partner, owner, activity, permissions and lifecycle controls | GET /api/opportunities/{id}, POST events/handoff/permissions/stage |
| Customer segments | Explore actionable audiences | View high-intent, active-trial and low-engagement group sizes and drill into a filtered lead list | GET /api/opportunities |
| Lead scoring | Prioritize prospects by score | Rank open opportunities; inspect score and known reasons; demo uses rule threshold, model results will be separate | GET /api/opportunities, GET /api/models |
| AI workspace | Preview contextual messages | Select contact/channel, check eligibility, generate local sample, edit, approve or reject; show approved fictional facts | POST /api/tasks/{id}/drafts, POST /api/drafts/{id}/review |
| Automation builder | Design visual workflows and inspect handoffs | Drag or click to add steps, reorder, change thresholds/channels, preview a sequence, save the design for the demo session and inspect pending MQL handoffs | Planned workflow configuration API; GET /api/opportunities, POST /api/workflows/evaluate |
| AI assistant | Context-aware assistant available from every screen | Ask about priority, pipeline, pending handoffs and permissions; use suggestions or free text; responses computed from current fictional state | Planned read-only assistant API |
| Revenue analytics | Measure pipeline and commercial performance | Brand filter, funnel, expected value, won revenue, source and partner attribution | GET /api/analytics?dataset=demo |

## Revised design interactions

- **AI assistant:** Open from the persistent top bar. Ask about current pipeline, handoffs, priorities, and permissions. The simulation computes answers from the same demo records as the dashboard; no external model is called.
- **Visual automation builder:** Start with the trial-to-sales sequence. Drag steps from the library or click to add. Reorder by dragging existing nodes or using Move up/down; remove steps, configure priority threshold and outreach channel, then save the design within the current session. Select a test account and Run preview to inspect each simulated decision without modifying customer records. A valid sequence begins with one trigger and contains at least one action. Persisted configuration and execution remain Phase 3 work.
- **Marketing and Sales collaboration:** Marketing uses segments, scoring, the AI workspace and automation design. Sales uses account details, the pending handoff queue and deal progression. Both see shared funnel and revenue metrics.

## Demonstration journey

1. Open Overview, then Open demo customer. NordWest Analytics is a fictional software company in Germany, referred by partner P-01 to Brand A.
2. Select Simulate trial signup. The score rises from 45 to 60. Replay the signup to demonstrate the duplicate guard.
3. Record three website visits; the score rises to 70 and the stage becomes MQL. The assigned team is Partnerships.
4. Open Review outreach. Generate and edit the email draft, then approve the preview. Switch to WhatsApp to see a blocked unknown permission.
5. For eligible examples of the remaining channels, use Arctic Commerce (LinkedIn), Fjord Systems (WhatsApp) and Rhein Digital (cold call).
6. Return to NordWest Analytics. Revoke email permission and confirm the existing draft is cancelled. Accept the Sales handoff; the account becomes SQL.
7. Open an opportunity, mark it won, then view Revenue Analytics. The EUR 12,000 closed-won value appears against Brand A and partner P-01.

## Functional boundary and verification

The prototype uses local sample message templates, a deterministic score simulation, and in-memory records. It never sends outreach. The actual model, database persistence, FastAPI commands, permission history, campaign costs, scheduler and SLA timestamps are planned for subsequent phases. Brand-level reporting, search, segment filters, lifecycle progression, draft interactions, the assistant and visual workflow editing are live within the prototype. The builder is a linear sequence preview; branching, production persistence, scheduling and real AI integration remain later implementation work.

Visual checks cover Overview, Account details, Outreach and Analytics. Browser checks cover navigation, duplicate replay, MQL threshold, draft approval, unknown-channel blocking, eligible outreach examples, revocation, Sales acceptance and closed-won revenue; mobile viewport checked for horizontal page overflow. The redesigned version was also browser-tested for assistant answers, threshold editing, workflow preview, drag-and-drop, node removal and design saving.

## Screenshots

- [Overview](../prototype/screenshots/overview.png)
- [Account detail](../prototype/screenshots/account.png)
- [AI outreach](../prototype/screenshots/outreach.png)
- [Revenue analytics](../prototype/screenshots/analytics.png)
- [Visual automation builder](../prototype/screenshots/automation-builder.png)
- [AI assistant](../prototype/screenshots/assistant.png)
