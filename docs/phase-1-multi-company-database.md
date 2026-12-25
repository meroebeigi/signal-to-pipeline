# Phase 1, Step 4 — Multi-company PostgreSQL database and data contracts

**Status:** Implemented and verified as a versioned database design and executable contract layer. The initial migration creates 54 tables, with row-level security (RLS) on all 47 runtime-exposed tables and 110 policies. The catalog migration registers six audited historical sources, 24 verified file references and four enabled historical model-input contracts. It creates no operational company, brand, contact, source authorization, prediction or model records. Thirty-nine versioned command contracts validate the intended application boundary. Deployment and API services belong to the subsequent implementation phases.

## 1. Tenant model and workspace boundaries

An `organization` represents one customer company using the platform. A `workspace` is its isolated data and access boundary. A CRM `account` is a prospect or customer of a particular workspace and brand. These are separate concepts.

- An organization may own multiple workspaces. Users receive an explicit role and membership for each accessible workspace.
- Operational workspaces may contain multiple brands. Every operational CRM, campaign, event, task, AI action and financial record has a workspace and brand dimension. Cross-brand records are prohibited via composite foreign keys, even if an identifier from another brand or workspace is supplied.
- Operational account and contact identifiers, normalized domains and email addresses are isolated per brand. A reviewed `account_links` relationship supports authorized cross-brand account associations within one workspace and requires access to both brands. The same domain/email can appear in separate authorized brand contexts without automatically merging identities.
- Benchmark workspaces are source-context-specific, with a dedicated native historical schema. Olist Funnel and E-commerce share the documented `olist` context. Independent UCI and KKBox data use separate contexts. Benchmark records retain an authorized file and native key/row locator. Large historical datasets can remain in their approved local file or analytics storage instead of duplicating all rows in the application database.

```mermaid
erDiagram
    ORGANIZATIONS ||--o{ WORKSPACES : contains
    APP_USERS ||--o{ WORKSPACE_MEMBERS : assigned
    WORKSPACES ||--o{ WORKSPACE_MEMBERS : authorizes
    WORKSPACES ||--o{ BRANDS : operational_only
    WORKSPACE_MEMBERS ||--o{ BRAND_MEMBERS : granted
    BRANDS ||--o{ BRAND_MEMBERS : scopes
    SOURCE_CATALOG ||--o{ SOURCE_FILES : fingerprints
    SOURCE_CATALOG ||--o{ FEATURE_CONTRACTS : defines
    SOURCE_CATALOG ||--o{ SOURCE_AUTHORIZATIONS : approved_by_context
    WORKSPACES ||--o{ SOURCE_AUTHORIZATIONS : permits
    BRANDS o|--o{ SOURCE_AUTHORIZATIONS : operational_scope
    SOURCE_AUTHORIZATIONS ||--o{ IMPORT_JOBS : permits
    IMPORT_JOBS ||--o{ IMPORT_ROWS : reports
    IMPORT_JOBS ||--o{ BENCHMARK_RECORDS : locates
```

The migration contains no real business rows, or simulated ones. The catalog seed is actual reviewed source and feature-contract metadata derived from the [Step 3 eligibility registry](../data/dataset-registry-v2.json). It does not activate any workspace source permission. The [catalog generator](../database/v2/catalog_seed.py) derives the scope, audited file fingerprints and enabled contracts from the eligibility guard.

## 2. Schema and responsibilities

The complete executable definition is [001_initial_schema.sql](../database/v2/001_initial_schema.sql). The [002_seed_audited_catalog.sql](../database/v2/002_seed_audited_catalog.sql) migration inserts only audited metadata. Core keys use UUIDs, with composite foreign keys on `(workspace_id, brand_id, id)` for business rows. Workspace-only benchmark/model entities use `(workspace_id, id)`. PostgreSQL `timestamptz` records timezone-aware events, ingestion and cutoff times. Currency is an explicit three-letter code, actual and expected money is stored in integer minor units, and forecast values use `numeric`. JSONB is used for structured, versioned features, facts and graph configuration. IDs, source, scope, status and relational references remain typed columns.

| Domain | Tables | Purpose and relationship |
|---|---|---|
| Tenants and roles (6) | `organizations`, `app_users`, `workspaces`, `workspace_members`, `brands`, `brand_members` | Organization → workspace → brand, users have explicit company and brand access |
| Sources and imports (7) | `source_catalog`, `source_files`, `feature_contracts`, `source_authorizations`, `import_jobs`, `import_rows`, `benchmark_records` | Reviewed source + local hash → authorized workspace/brand use → import outcome and native locator |
| Integrations and discovery (4) | `integration_connections`, `provider_events`, `prospect_candidates`, `enrichment_evidence` | Authorized connector → idempotent event → reviewed candidate and verified account/contact enrichment |
| CRM and sales (13) | `accounts`, `contacts`, `account_links`, `partners`, `campaigns`, `touchpoints`, `pipeline_stages`, `opportunities`, `activity_events`, `stage_history`, `handoffs`, `tasks`, `routing_rules` | Brand-specific identities, traceable acquisition, account/contact and opportunity relationships, explicit stage history, routing and sales SLA |
| ICP, ABM and AI (3) | `icp_versions`, `abm_targets`, `ai_runs` | Reviewed ICP criteria, account targeting and evidence-linked AI generation history |
| Customer and finance (5) | `subscriptions`, `subscription_events`, `revenue_events`, `campaign_spend`, `attribution_allocations` | Actual subscription states, observable financial evidence, spend and fractional touchpoint credit |
| Model Lab and intelligence (6) | `feature_snapshots`, `model_versions`, `predictions`, `intent_observations`, `health_alerts`, `forecast_points` | Source-compatible features/model/output, evidence-linked intent, subscription risk and separate forecasts |
| Consent and outreach (5) | `permission_events`, `channel_permissions`, `outreach_drafts`, `outreach_reviews`, `outreach_dispatches` | Permission evidence and current pointer, exact immutable message revision, human decision, dispatch and provider evidence |
| Workflow Studio (4) | `workflow_versions`, `workflow_releases`, `workflow_runs`, `workflow_steps` | Typed versioned graph, human release review, dry/live execution identity and immutable step outcomes |
| Audit (1) | `audit_events` | Scope, actor, action, entity reference and evidence for the service audit trail |

## 3. Operational relationships and module connections

```mermaid
erDiagram
    BRANDS ||--o{ ACCOUNTS : owns
    ACCOUNTS ||--o{ CONTACTS : employs
    ACCOUNTS ||--o{ OPPORTUNITIES : pursues
    ACCOUNTS ||--o{ SUBSCRIPTIONS : owns
    ACCOUNTS ||--o{ TOUCHPOINTS : attracts
    PARTNERS o|--o{ TOUCHPOINTS : refers
    CAMPAIGNS o|--o{ TOUCHPOINTS : associated
    TOUCHPOINTS o|--o{ OPPORTUNITIES : initial_attribution
    OPPORTUNITIES ||--o{ ACTIVITY_EVENTS : receives
    PIPELINE_STAGES ||--o{ OPPORTUNITIES : current_stage
    OPPORTUNITIES ||--o{ STAGE_HISTORY : progresses
    ACTIVITY_EVENTS ||--o{ STAGE_HISTORY : proves_transition
    OPPORTUNITIES ||--o{ HANDOFFS : assigned
    ROUTING_RULES o|--o{ HANDOFFS : selects_team_and_sla
    ACCOUNTS ||--o{ TASKS : follows_up
    SUBSCRIPTIONS ||--o{ SUBSCRIPTION_EVENTS : observed_lifecycle
    OPPORTUNITIES o|--o{ REVENUE_EVENTS : recorded
    SUBSCRIPTIONS o|--o{ REVENUE_EVENTS : recorded
    CAMPAIGNS ||--o{ CAMPAIGN_SPEND : incurs
    TOUCHPOINTS ||--o{ ATTRIBUTION_ALLOCATIONS : attributed
    OPPORTUNITIES ||--o{ ATTRIBUTION_ALLOCATIONS : credited
```

Primary data flow for an authorized company:

```mermaid
flowchart TD
    CSV["CSV / manual / authorized API"] --> IMPORT["Source guard + import jobs and row results"]
    PROVIDER["Apollo / Clay / GA4 / Lemlist"] --> INTEGRATION["Connector and idempotent provider events"]
    INTEGRATION --> DISCOVERY["Prospect candidate + review + enrichment"]
    IMPORT --> CRM["Brand CRM / accounts / contacts"]
    DISCOVERY --> CRM
    CRM --> SIGNALS["Touchpoints / activity / documented source"]
    SIGNALS --> FEATURES["Verified feature snapshots"]
    FEATURES --> MODELS["Approved compatible model and predictions"]
    MODELS --> ABM["ICP / ABM / intent / risk"]
    SIGNALS --> SALES["Opportunity / lifecycle / routing / handoff / task"]
    ABM --> SALES
    ABM --> AI["AI generation with input and output evidence"]
    SALES --> AI
    AI --> DRAFT["Immutable individual outreach revision"]
    DRAFT --> REVIEW["Human approval + current channel permission"]
    REVIEW --> DISPATCH["Authorized dispatch + provider result"]
    DISPATCH --> INTEGRATION
    SALES --> BILLING["Observed subscription and revenue events"]
    BILLING --> FEATURES
    SIGNALS --> ANALYTICS["Separate actual pipeline, cash, spend and forecasts"]
    BILLING --> ANALYTICS
    MODELS --> ANALYTICS
    AI --> WORKFLOW["Typed graph / review / dry or live runs"]
    WORKFLOW --> SALES
    WORKFLOW --> DRAFT
```

### Model Lab, AI assistant and customer health

```mermaid
erDiagram
    FEATURE_CONTRACTS ||--o{ FEATURE_SNAPSHOTS : constrains
    FEATURE_CONTRACTS ||--o{ MODEL_VERSIONS : compatible
    SOURCE_AUTHORIZATIONS ||--o{ FEATURE_SNAPSHOTS : authorizes
    BENCHMARK_RECORDS o|--o{ FEATURE_SNAPSHOTS : source_native
    ACCOUNTS o|--o{ FEATURE_SNAPSHOTS : operational_subject
    FEATURE_SNAPSHOTS ||--o{ PREDICTIONS : input
    MODEL_VERSIONS ||--o{ PREDICTIONS : approved_model
    PREDICTIONS o|--o{ INTENT_OBSERVATIONS : learned_evidence
    PREDICTIONS ||--o{ HEALTH_ALERTS : risk
    SUBSCRIPTIONS ||--o{ HEALTH_ALERTS : subject
    PREDICTIONS ||--o{ FORECAST_POINTS : estimate
    AI_RUNS o|--o{ ICP_VERSIONS : generated_evidence
    ICP_VERSIONS ||--o{ ABM_TARGETS : reviewed_criteria
    ACCOUNTS ||--o{ ABM_TARGETS : targeted
    AI_RUNS o|--o{ OUTREACH_DRAFTS : generated_evidence
    AI_RUNS o|--o{ WORKFLOW_VERSIONS : generated_evidence
```

The feature snapshot references its audited source authorization, mode, feature schema hash and observed-through/cutoff timestamps. Benchmark snapshots link to native record locators. Operational snapshots link to a brand account, and optionally an opportunity or subscription. Model records contain a repository registry identifier/version, source/contract, artifact and evaluation fingerprints and training-manifest evidence. A prediction must match both snapshot and approved model on workspace, brand (when operational), source authorization, source, mode, contract and schema hash. Feature keys must match the enabled contract. Model approval, output target and cutoff checks occur before insertion. Intent and health alerts additionally check that the referenced prediction concerns the same account or subscription. The existing Python [eligibility guard](../analysis/v2/eligibility.py) remains responsible for model artifact verification before actual loading.

Generated AI content has a separate `ai_runs` record with source authorization, request idempotency, purpose, provider/model, input evidence, output reference and output fingerprint. A generated outreach draft, ICP version or workflow graph can reference a completed AI run of the matching purpose. This supports a dedicated assistant workspace and individual messages without treating generated recommendations as measured customer facts. Raw prompts, credentials and provider payloads can remain in authorized storage rather than being included in database event records.

### Outreach and visual automation

```mermaid
erDiagram
    CONTACTS ||--o{ PERMISSION_EVENTS : evidence
    PERMISSION_EVENTS ||--o| CHANNEL_PERMISSIONS : current_pointer
    CONTACTS ||--o{ OUTREACH_DRAFTS : recipient
    OUTREACH_DRAFTS ||--o| OUTREACH_REVIEWS : exact_revision
    OUTREACH_REVIEWS ||--o| OUTREACH_DISPATCHES : approved
    PERMISSION_EVENTS ||--o{ OUTREACH_DISPATCHES : eligible_evidence
    INTEGRATION_CONNECTIONS o|--o{ OUTREACH_DISPATCHES : delivery
    PROVIDER_EVENTS o|--o{ OUTREACH_DISPATCHES : actual_response
    WORKFLOW_VERSIONS ||--o| WORKFLOW_RELEASES : reviewed
    WORKFLOW_VERSIONS ||--o{ WORKFLOW_RUNS : pinned
    WORKFLOW_RELEASES o|--o{ WORKFLOW_RUNS : live_approval
    WORKFLOW_RUNS ||--o{ WORKFLOW_STEPS : execution_history
    OUTREACH_DISPATCHES o|--o{ WORKFLOW_STEPS : approved_action
```

A draft is a new revision with an immutable contact, channel, supporting evidence and body. A review names the exact revision and authenticated human reviewer. Service-role approval is denied. A dispatch references an approved review and the specific current eligible permission event. At queue and sending state transitions, a trigger locks and checks the current channel permission, its expiry and the provider/source grant for automated email. An expired, changed or revoked permission blocks execution. A provider-completed dispatch requires actual provider event evidence from the same authorized connection and a message identifier. Initially automated provider delivery is limited to authorized Lemlist email. LinkedIn, WhatsApp and telephone actions can be reviewed and manually recorded, subject to eligibility. External execution is handled by the future provider worker.

Workflow versions hold validated graphs and graph hashes. Live execution requires approval of the exact graph version. Each run pins its version, release, mode and trigger without allowing a dry-run to be converted later into a live run. Step evidence uses a stable node and attempt key. A dry-run cannot record an external side effect or reference an outreach dispatch. The actual workflow compiler/executor, idempotent provider adapter, cancellation/reconciliation and scheduling are later application work.

## 4. Data contracts and server validation

[contracts.py](../database/v2/contracts.py) implements the Pydantic validators and [data-contracts-v2.schema.json](../database/v2/data-contracts-v2.schema.json) is their generated JSON Schema. There are 39 discriminated command types. These represent proposed application request boundaries, with no running HTTP API in this step.

Every request has `schema_version`, `kind`, `workspace_id`, `brand_id`, `actor_id` and `mode`. The server supplies a separately authenticated `TrustedContext`. Submitted scope must match it. Operational commands require a brand, benchmark commands omit it. Source-backed commands also identify the `source_id` and `source_authorization_id`. The validator invokes Step 3's eligibility guard for the source and mode, checks a registered file ID and fingerprint for CSV uploads, and checks current feature/model contracts before accepting snapshots and predictions. Ingestion must still open the same verified file through the guard, resolve the source authorization in PostgreSQL and process only authorized rows. Actual paths, credentials and row payloads are not caller-selected by the catalog seed.

| API command group | Required data and validation | Result in database |
|---|---|---|
| `import`, `account_upsert`, `contact_upsert`, `partner_create`, `campaign_create` | Source grant, explicit input origin/identity, verified checksum for CSV, idempotency, required known attributes | `import_jobs`, per-row `import_rows`, brand CRM and partner/campaign records |
| `integration_registration`, `provider_event`, `prospect_review`, `enrichment_evidence` | Connection reference, registered source, payload hash/reference, provider event ID and time, reviewed identity | `integration_connections`, `provider_events`, candidate review, enrichment evidence |
| `touchpoint`, `opportunity_open`, `activity_event`, `stage_transition`, `routing_rule`, `handoff_request`, `handoff_decision` | Brand-specific identity, event key/time, current business stage, actor/reason, assigned route and SLA | Source attribution, opportunity, immutable event and stage history, handoff and tasks |
| `icp_review`, `abm_target_review`, `ai_generation_request`, `ai_generation_result` | Versioned criteria, review/evidence, generation ID and completed output hash | ICP/ABM records, traced AI requests and results |
| `feature_snapshot`, `prediction`, `intent_observation`, `health_alert`, `forecast_point` | Source, exact known feature keys/types/hash, legal cutoff, verified model registry ID/target, matching subject, probability/forecast bounds | Model Lab snapshots, model-compatible predictions, intent, alerts and forecast points |
| `subscription_upsert`, `subscription_event`, `revenue_event`, `campaign_spend`, `attribution_allocation` | Observed state/event, correct time window, integer minor units, currency, explicit subject and attribution fraction | Actual customer/revenue/cost facts and attributable credit |
| `permission_event`, `outreach_draft`, `outreach_review`, `outreach_dispatch`, `outreach_dispatch_result` | Channel and evidence, exact draft revision, human reviewer, valid permission and provider result for sent provider state | Permission history/current pointer, approved revision, dispatch and actual feedback |
| `workflow_version`, `workflow_release`, `workflow_run`, `workflow_step` | Typed graph, unique node IDs, connected acyclic structure, one trigger, human approval on every outbound path, valid release and dry-run constraints | Immutable graph version, release, run and step evidence |

JSON Schema captures discriminator, field types and allowed values. Cross-field, graph and authenticated-scope checks run in the Python validator. `contract_fingerprint` computes a canonical SHA-256 from the approved Step 3 feature contract. The catalog generator records the same fingerprint in PostgreSQL. Schema and contract changes require a versioned migration and review, not client-side overrides.

### Transaction requirements for later API services

- Import job: verify real input, insert the authorized job with unique idempotency key, record each row result, then finalize status in a transaction. Retries reuse the existing job identity and never silently duplicate accepted rows.
- CRM: resolve normalized email/domain or provider key within the brand. Link existing identities only when verified. A reviewed cross-brand link does not copy contact permission or evidence between brands.
- Qualification: append the triggering event, insert matching stage history, update the opportunity stage/current-transition pointer and create one handoff/task in the same transaction. The database rejects stage changes without matching new history, invalid brand/team assignments and unauthorized handoff decisions. Service rules enforce configured business transitions and the SLA calculation.
- Outreach: persist an immutable generated/edit revision, append a human decision, check current permission and queue the dispatch with an idempotency key. A worker locks/rechecks immediately before external execution. Provider responses are recorded as idempotent provider events, then the dispatch completion links the exact connection's evidence. Cancellation/revocation prevents pending sends. External network execution is not transactionally atomic with PostgreSQL, so the future integration needs an idempotent outbox/reconciliation flow.
- Workflow: approve the exact graph release, pin the trigger and version, use stable run and step identity, and record outcomes. The service validates node-specific effects and permissions. Dry runs use only authorized real records and no external side effects.
- Analytics: store actual invoice, payment, refund and credit events separately and distinguish projected/won opportunity values from payment evidence and forecast estimates. Record spend by campaign, period and currency. Credit allocations are constrained to a maximum of one within each opportunity/method/version, using a serialized update. An unallocated remainder must remain visible. Exact spend periods, FX, recognition policy, complete acquisition cohorts and attribution method are required before CAC, CLV, ROI or accepted-pipeline metrics can be asserted.

## 5. Isolation, access and data governance

The migration creates a non-login, non-owner, non-superuser `stp_runtime` role without `BYPASSRLS`. It receives access only to explicitly exposed tables and views. The private identity, membership and source/contract catalog tables have no runtime grants. Source authorization and model registry decisions are trusted administrator actions, with read-only runtime access where required. `organizations`, `app_users`, `workspace_members`, `brand_members`, `source_catalog`, `source_files` and `feature_contracts` remain private. All 47 runtime-exposed tables have RLS. Business rows use `FORCE ROW LEVEL SECURITY`. The owner-managed authorization lookup retains controlled owner access for the trusted security-definer source guard. Explicit INSERT/UPDATE checks enforce workspace membership, brand membership, write roles and selected actor identities. The runtime has no general DELETE or TRUNCATE privileges and cannot update append-only evidence tables.

Owner/admin members have scope across their workspace brands. Marketing, Sales, Partnerships and RevOps members require explicit brand access to read/write the associated business rows. Analyst and viewer roles have read access to assigned brands and no general write access. Service accounts have explicitly assigned workspace/brand membership. Only a trusted service member can ingest into a benchmark workspace, while ordinary benchmark users remain read-only. Source and model catalog administration and routing/integration setup require controlled provisioning. The future API will enforce finer action-specific permissions, for example who may move a particular deal, approve an ICP, configure a connector or read sensitive contact details. Database-level scope checks remain an additional control and do not replace authentication.

In each transaction the authenticated backend must establish the actor/workspace context using parameterized `set_config` with `is_local=true` and the non-owner runtime role. The SQL functions derive the current actor's active workspace membership and brand grants. Missing context fails closed. Connection credentials must remain server-side, because a client with unrestricted SQL access could otherwise set session variables. The runtime role is never exposed directly to browser clients. Provisioning is performed by a controlled migration/administrator principal. PostgreSQL table owners and superuser/bypass roles must never be used for user queries. The reporting views use `security_invoker=true` so the underlying RLS policies apply to dashboard results. Composite foreign keys independently protect brand, workspace, source and model compatibility even when IDs are known.

See the [PostgreSQL 16 row security documentation](https://www.postgresql.org/docs/16/ddl-rowsecurity.html), [constraints](https://www.postgresql.org/docs/16/ddl-constraints.html) and [policy syntax](https://www.postgresql.org/docs/16/sql-createpolicy.html) for the database mechanisms used. Credential references are storage references rather than secret values. Raw operational personal data and restricted benchmark records remain private. No automatic public grant is created by the migrations. Real privacy, consent, deletion/retention obligations and company authorization must be verified before an operational deployment.

## 6. Implementation and verification

Database files and reproducible commands:

| Artifact | Purpose |
|---|---|
| [Initial schema migration](../database/v2/001_initial_schema.sql) | DDL, keys, constraints, triggers, role permissions, RLS, indexes and three invoker-secure aggregate views |
| [Audited catalog migration](../database/v2/002_seed_audited_catalog.sql) | Actual reviewed historical source/file/feature contract metadata only |
| [Catalog generator](../database/v2/catalog_seed.py) | Deterministic generation from the eligibility registry |
| [Python contracts](../database/v2/contracts.py) | Executable typed and contextual validation |
| [JSON Schema](../database/v2/data-contracts-v2.schema.json) | Exported 39-command schema for future API integration |
| [SQL verification harness](../tests/verify_schema_v2.mjs) | Migration, integrity, authorization and security regression checks |
| [SQL verification report](../database/v2/schema-verification.json) | Actual engine, table/policy counts and results |
| [Contract regression tests](../tests/test_database_contracts.py) | Catalog consistency, scope, lineage, workflow graph, approval and request validation |
| [Contract verification report](../database/v2/contract-verification.json) | Actual Python test outcomes and schema count |

From the repository root:

```powershell
python -m pip install -r database/v2/requirements.txt
python -m database.v2.catalog_seed
python -m database.v2.contracts
python -m unittest discover -s tests -v
npm install --prefix .deps --no-save --ignore-scripts @electric-sql/pglite@0.6.4
node tests/verify_schema_v2.mjs
```

A future PostgreSQL deployment should use a new dedicated database and a controlled migration principal, apply `001_initial_schema.sql` followed by `002_seed_audited_catalog.sql` (for example via `psql -v ON_ERROR_STOP=1 -f ...`), then provision reviewed tenant/source grants and a restricted backend login with the runtime role. Applied migrations are immutable, so later metadata and schemas must use new changes rather than regenerating an already-applied migration. No live PostgreSQL server was started in this task. Docker was installed but its daemon was inactive, so the schema was actually executed in a disposable embedded PostgreSQL 19.0 engine (PGlite 0.6.4). The SQL uses PostgreSQL 16+ mechanisms, with native PostgreSQL deployment verification and database connection-pool/authentication integration scheduled for Phase 3.

| Verification | Result |
|---|---:|
| Tables created successfully | 54 |
| Runtime-exposed RLS tables | 47 |
| Row-level policies | 110 |
| SQL integrity and security checks passed | 62 |
| New Python contract tests passed | 15 |
| Prior eligibility tests passed | 11 |
| Historical metadata seeds | 6 sources, 24 file references, 4 enabled contracts |
| Operational source grants or real operational/model records created | 0 |

The SQL tests use inert structural identifiers and constraint fixtures solely in an in-memory database, then roll back the test transaction. They do not create a synthetic research dataset, train a model, contact a provider or generate business results. Tests confirmed cross-company and cross-brand isolation, read-only viewer scope, benchmark restrictions, source revocation, unique provider keys, guarded stage changes, feature and model compatibility, approval/consent controls, provider response linkage, attribution limits, AI evidence, reviewed routing and dry/live separation. The Python tests check that submitted request scope cannot impersonate authenticated context, blocked sources and unknown models are denied, Feature Lab schema and cutoff rules are enforced, unauthorized graph branches/cycles and dry-run actions are rejected, and the generated contracts and source catalog match current reviewed code.

Phase 1 is complete for the planned architecture and available historical research sources. Phase 2 begins with real-data segmentation and predictive model experiments under the Step 3 guard. Phase 3 will create the native PostgreSQL database, API/service transactions and workspace authentication, followed by the reviewed operational vertical workflow. Conditional historical model contracts, authorized company data, actual integrations and external deployment remain subject to the existing eligibility decisions.
