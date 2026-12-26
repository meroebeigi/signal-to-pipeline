# Phase 3, Step 3 — CRM and sales pipeline interfaces

**Status:** Implemented and verified using the native PostgreSQL database, FastAPI and a new authenticated browser interface. The active project database retains no fictional operational records. Actual account imports and sales activity require a real operational source and authorization.

## 1. Design and scope

The CRM uses the Phase 1 relational database and Phase 3 authentication service. It exposes account and contact management, pipeline stage configuration, opportunities, recorded lifecycle changes, sales and partnerships handoffs, and audited account CSV imports.

The authenticated browser interface is available at [local CRM](http://127.0.0.1:8000/crm/). It uses the purple, black and white visual direction from the earlier prototype. It signs in through the real authentication API, selects a company workspace and brand, and reads only that scope. The account and contact views allow authorized users to create and edit records. The pipeline board displays configured stages and opportunities, supports stage movement and handoffs, and shows the status of the visible records. The settings view allows workspace owners and administrators to add compatible lifecycle stages. The UI presents empty or pending-source states when actual company data is unavailable.

The browser stores the bearer token only in memory. All server-side identity, scope, role and authorization checks are repeated for each API request. It does not use the legacy fictional demo. The [FastAPI OpenAPI interface](http://127.0.0.1:8000/docs) exposes the same endpoints.

## 2. Database and source eligibility

Migration 005 grants scoped stage configuration only to owners and administrators, creates a narrow brand-scoped assignee directory function, and adds source authorization enforcement to opportunity creation. The existing schema maintains immutable provenance, entity relationships, assignment constraints, row-level policies, stage history and reporting views.

Each CRM source-dependent write requires an active brand source authorization and an independently eligible operational source in the reviewed registry. The API resolves the source ID from the database authorization and supplies the trusted actor, workspace and brand to the existing command validation interface. Caller-supplied business records cannot manufacture these authenticated context fields. The database enforces source authorization timing and tenant relationships.

The trusted operator console supports source authorization after an actual source has been independently audited and approved in the operational registry. It requires the workspace and brand, the approved source identifier, an authorized administrator, purpose and evidence reference. Verified file fingerprints are synchronized to SQL for approved CSV inputs. The command rejects the existing pending company dataset, so the active source registry remains unchanged until actual evidence is supplied.

## 3. CRM interface and API

All endpoints are under /api/v2/workspaces/{workspace_id}/brands/{brand_id}/crm. All require a valid session and authorized operational brand.

| Method and relative path | Function |
|---|---|
| GET /{resource} | Read accounts, contacts, stages, opportunities, activity, history, handoffs, eligible sources or permitted assignees |
| POST /accounts, PUT /accounts/{id} | Create or edit an authorized account |
| POST /contacts, PUT /contacts/{id} | Create or edit an authorized contact linked to its account |
| POST /imports/accounts | Import a reviewed and fingerprint-verified account CSV |
| POST /stages | Create a brand-specific lifecycle stage, owner/admin only |
| POST /opportunities | Open a deal against an account and open stage with the brand currency |
| POST /opportunities/{id}/transition | Record a stage change and optional recorded won deal value |
| POST /opportunities/{id}/handoffs | Request a sales/partnerships handoff with an explicit SLA |
| POST /handoffs/{id}/decision | Record the assignee or administrator's decision; acceptance changes the opportunity owner |

The list API supports limit/offset paging. The UI supports loading additional records from the current view. Scope validation uses authenticated actor identity and active brand permissions, not data supplied by the UI. Invalid role or source returns 403, missing scoped records return 404, conflicts return 409 and invalid commands return 422. Responses suppress database exception details.

Account/contact, opportunity and stage creation use a client-supplied request UUID as the record ID and an advisory lock, so repeated requests with the same initial data return the existing record. Changes to immutable source or account relationships are rejected. The database's per-brand domain/email constraints prevent duplicate account domains and contact emails. Edits are explicit PUT operations; their record and request IDs must agree.

## 4. Sales journey and commercial evidence

```mermaid
flowchart LR
   A["Authorized company source"] --> B["Account and contact"]
   B --> C["Open opportunity"]
   C --> D["Stage transition + activity + history"]
   D --> E["Sales or partnerships handoff"]
   E --> F["Assigned reviewer decision"]
   F --> G["Accepted: opportunity ownership transfers"]
   G --> H["Explicit lifecycle progression and recorded deal outcome"]
```

A stage transition locks the opportunity, checks the expected current stage and active source, records an activity event and stage history, then updates the current transition pointer and opportunity outcome atomically. Closed opportunities cannot be moved by this workflow. A won stage requires explicit recorded deal value in the brand currency; no monetary value is fabricated. A handoff stores an actual assignment, due time, team and trigger activity. The assignee must have the proper workspace and brand capability. Only the assigned member or a workspace administrator may decide. Acceptance transfers ownership inside the same transaction. The database retains the handoff decision and requires subsequent lifecycle movement to be a separate explicit decision.

The CRM audit entries record actor, entity identifier and action without copying contact content. The recorded deal values represent opportunity evidence, while accounting revenue, attribution and pipeline-wide commercial metrics are later milestones.

## 5. Audited account CSV import

The import accepts the reviewed source authorization, audited file ID, exact SHA-256 and a unique request ID. It reads the verified open file through the eligibility guard. Supported CSV columns are name (required), domain, industry, employees, country_code and external_key. The file must contain 1–1,000 records and be no larger than 5 MB. No arbitrary path or unreviewed browser upload is accepted.

The importer validates every record against the existing account command contract and writes the import job, row evidence and account data in a single transaction. Invalid input or a database conflict rolls back the complete batch. A repeated request for the same file returns the prior completed job without duplicating accounts. The import summary reports accepted row count. The current import is intentionally scoped to account records; contacts are entered through the manual API, and broader provider/bulk import workflows are later integration work.

## 6. Verification and limitations

Native PostgreSQL tests use a unique disposable database and temporary structural CSV audit probes, which are deleted after testing. No fixture data or test source is added to the active project registry or database. The test-specific eligibility substitution is confined to the test process and disposable database.

The tests cover actual authenticated native writes, restricted roles, cross-brand/company denial, unapproved and revoked source rejection, stage creation, duplicate account handling, account/contact writes, idempotent opportunity opening, atomic stage history, handoff reviewer authorization and ownership transfer, closed-won value, audited CSV import, mismatched SHA rejection, import replay and rollback of malformed input. The existing authentication, database, eligibility and Model Lab regression suite is also run. The JavaScript syntax is checked and the live HTTP application, static interface and protected routes are smoke-tested.

The [verification evidence](../analysis/results/v2/crm-pipeline/verification.json) records the actual database structure, test counts and HTTP statuses. This is a working authenticated application foundation; no authorized real-company account source has yet been supplied, so its operational CRM data remains empty. The visual prototype does not contain synthetic customers or claimed business outcomes.

## 7. Reproduce

With the existing PostgreSQL server running and the environment variables configured:

```powershell
python -m backend.migrate
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
python -m backend.verify_foundation --crm
```

Use the [authentication provisioning guide](phase-3-auth-workspaces.md) for authorized user, company and brand setup. After independent source audit and approval, the operator can use:

```powershell
python -m backend.provision authorize-source --workspace-id <workspace-uuid> --brand-id <brand-uuid> --source-id <approved-source-id> --admin-email <authorized-admin-email> --purpose "<reviewed-purpose>" --evidence-ref "<authorization-reference>"
```

Then sign in to [CRM](http://127.0.0.1:8000/crm/) and configure stages, add authorized accounts or import a reviewed CSV, add contacts, open opportunities and review handoffs.

**Implementation:** [service](../backend/crm.py) · [API routes](../backend/crm_routes.py) · [migration](../database/v2/005_crm_pipeline.sql) · [operational interface](../frontend/crm/) · [native tests](../tests/test_crm.py).

Next: integrate the existing source-compatible predictive models with application context and Model Lab, while preserving the operational data eligibility boundary.
