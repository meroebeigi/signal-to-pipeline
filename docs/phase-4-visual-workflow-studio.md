# Phase 4, Step 4 — AI-powered Visual Workflow Studio

## 1. Purpose and architecture

Workflow Studio provides an authenticated visual graph editor for marketing, sales and customer-success workflows. It uses the established CRM workspace/brand permissions, versioned workflow tables and typed graph contracts. The application previews workflows against approved observed CRM events. The current roadmap uses manually handled outreach and internal human review; no workflow live execution or external campaign delivery is implemented in this milestone.

```mermaid
flowchart LR
    A[Template, visual editing or AI instruction] --> B[Typed graph validation]
    B --> C[Immutable workflow version]
    D[Authorized recorded interaction] --> E[Dry-run simulation]
    C --> E
    E --> F[Per-node trace and status]
    F --> G[Human release review]
    G --> H[Approved or rejected version]
```

## 2. Visual editor and graph settings

The CRM navigation now includes **Workflow Studio**. Load a version, start from an editable meeting follow-up or retention template, or ask the AI to design a graph. Drag toolbox nodes onto the canvas or click to add them, reposition cards using pointer dragging, select a node to edit its parameters, and use the connection controls to define directed graph edges and true/false branches. Nodes and edges can be removed. The graph layout is calculated from its topology; manual card positions are session-local and loading a version recalculates the layout. The persisted definition contains the actual executable graph topology and parameters, rather than browser layout coordinates.

| Node | Behavior in safe dry run |
|---|---|
| Trigger | Matches the selected recorded event type |
| Condition | Evaluates an allowlisted typed field and chooses true/false branch |
| Delay | Shows the intended wait and cumulative delay without sleeping |
| Prediction | Shows a blocked outcome because operational model execution is not available in Workflow Studio |
| AI draft | Checks current channel eligibility, previews preparing a draft |
| Human approval | Displays a required review step as a hypothetical preview |
| Internal task | Previews creating an allowlisted internal task |
| Update stage | Checks a valid scoped stage and trigger-linked opportunity, previews the change |
| End | Marks the preview completed |

The legacy external-dispatch node remains in the historical data contract but the active Workflow Studio rejects it. No provider dispatch is available in the editor or engine. Prediction, draft, task and stage nodes are planning operations in a dry run, so no prediction serving, AI draft request or business record mutation occurs during the preview. Actual model serving would need a compatible registered operational model and a separately implemented execution service.

## 3. Validation and AI generation

The backend reuses the established `WorkflowGraph`/`WorkflowVersion` data contracts and adds a bounded active node/event/field/task allowlist. It requires unique node IDs, exactly one trigger, a fully reachable acyclic graph, valid endpoints, exactly one true and false edge per condition, a single successor for other non-end nodes, explicit ends and typed condition values. Numeric comparisons require finite numbers; unknown data produces a blocked result instead of silently choosing a false branch. Stage updates must reference an actual pipeline stage in the selected brand.

AI generation uses the existing Groq `openai/gpt-oss-20b` structured-output adapter. The user supplies an abstract workflow instruction, explicitly authorizes its transfer and chooses an eligible source authorization. The model receives no account records, contact data or operational IDs from the service. It returns a constrained flat JSON node-and-edge format, which the backend converts to the typed graph and validates independently. AI output can only use allowed trigger, condition, delay, draft, approval, task and end nodes. AI-generated graphs receive a completed `ai_runs` row with provider/model and request/output fingerprints; failed or invalid generation records a failed run and creates no graph. A committed request ID is replay-safe; external model usage may be ambiguous if an interruption occurs before the transaction commits.

## 4. Versioning and approval

Each save creates an immutable `workflow_versions` row with the graph, schema version, SHA-256 graph fingerprint, creator and workflow family/version number. Editing the latest version creates the next version; earlier graphs remain available for inspection and dry-run history. AI-created versions reference their completed generation run. Manually edited versions retain the same workflow family and are separately reviewed.

A human brand reviewer can approve/reject the latest version. Approval requires a completed dry run on that exact version; rejecting an unready version is permitted. The review is append-only, with reviewer and timestamp, and a conflicting second decision requires a new version. Release approval records governance status for the definition, not permission to send a message or enact external side effects. An approved earlier version cannot approve a later edited version.

## 5. Safe dry-run inputs and execution trace

Select a real authorized `activity_events` trigger within the current brand. The backend verifies event/account/contact/opportunity source authorization and chronology. Conditions use actual event type, recorded account industry, country or headcount, known contact, lifecycle, latest eligible reviewed ICP fit, observed retention priority and current channel permission. ICP and retention fields reuse the existing application logic, with missing evidence left unknown. The ICP profile ID and the resolved condition facts are retained in the first trace step; no actual benchmark model prediction is fabricated. A mismatched trigger, missing evidence, unsupported prediction or unavailable channel/stage blocks the path and records a failed preview. Delays and human approvals are represented as hypothetical steps; the preview proceeds through an approval step only to display subsequent planned actions.

The engine records the immutable version/trigger/request actor/mode in `workflow_runs` and ordered `workflow_steps` with explicit outcome, `side_effect=false` and no dispatch ID. A successful path ends explicitly. Reusing the request ID for the same version/trigger returns its existing trace. Database constraints also prohibit side effects in a dry-run record. The simulation makes no contact, draft, task, opportunity or dispatch changes.

## 6. Verification

A bounded live Groq structured-output request used an abstract permission-based meeting follow-up instruction; it returned a valid seven-node, six-edge workflow. No real company or contact data was transmitted or stored. Unit tests cover true/false branches, unknown condition evidence, invalid field/value types, unsupported dispatch, missing connections, simulated delay, unavailable model and AI format conversion. Native PostgreSQL tests use isolated structural evidence to verify authorized graph persistence, idempotent save and run, both branches, reviewer denial, successful-run approval requirement, new versions, AI-generation success/failure, and zero newly created task, outreach or dispatch records. The headless Chrome smoke test served the actual CRM assets and used isolated mocked API responses to verify the visual template, card dragging, add/remove, save, dry-run controls and release review, with no browser errors. To reproduce it with the local API running and Playwright plus Chrome available, execute `node tests/verify_workflow_ui.cjs`. Local HTTP readiness, CRM HTML and both JavaScript assets returned 200; unauthenticated workflow-version access returned 401. The full regression suite passed 89 tests with zero failures or skips. See the [aggregate verification record](../analysis/results/v2/workflow-studio/verification.json).

The operational database still requires an approved company workspace and actual recorded event/source authorizations to run real-company previews and use AI generation within a real tenant. The current active registry contains no approved operational churn or lead model. The project makes no claim of workflow business impact, automatic campaign delivery or live orchestration. Workflow scheduling, background execution and multi-worker delivery remain outside the scope of the completed visual dry-run module.

**Implementation:** [Graph validator and preview engine](../backend/workflow_graph.py), [AI generator](../backend/ai_workflow.py), [Versioning and workflow service](../backend/workflows.py), [API routes](../backend/workflow_routes.py), [Visual editor](../frontend/crm/workflow.js), [Unit tests](../tests/test_workflows.py), [Native CRM tests](../tests/test_crm.py), [Visual browser smoke test](../tests/verify_workflow_ui.cjs).
