# Signal to Pipeline 2.0 — Architecture and data boundaries

## Implemented local delivery

The delivered local stack uses authenticated HTML/CSS/JavaScript interfaces, FastAPI/Uvicorn, psycopg, native PostgreSQL 16, reviewed SQL migrations, Pydantic contracts and Python evaluation/serving modules. The PostgreSQL and API listeners are loopback-only; MCP shares the FastAPI application. React, TypeScript, ORM and durable queue orchestration remain potential future work. The initial SQLite schema and browser prototype remain historical references. See [final local delivery](phase-6-local-delivery.md).

## Workspace design

A workspace has an organization, one or more brands, membership roles and allowed sources. Historical dataset workspaces are scoped by source; authorized users can record research prediction runs, but cannot use benchmark grants for operational CRM imports or combine identities across independent contexts. Live integration and company pilots have explicit owner/authorization and event provenance. Public views use authorized aggregate data or a genuine empty state and never automatically show restricted operational records. Each data query, model prediction, workflow run and integration credential is scoped by workspace ID; brand access is checked where relevant.

## Bounded stores and planned extensions

| Store / entity group | Contents and controls |
|---|---|
| Workspace, brand, user and membership | Tenant-scoped roles, brand access, authorization |
| Dataset/source registry and import manifests | Origin, publisher, source hash, license, permitted purpose, provenance/eligibility status, ingestion version |
| Historical tables | Source-native grain, documented join keys, noncommercial/restricted scopes, original outcome timestamps |
| Operational CRM | Companies, contacts, activities, opportunities, ownership and original source; verified identity association only |
| Feature snapshots | Entity, source/workspace, feature contract, observed-at/cutoff timestamp, null flags and transformation version |
| Model registry and predictions | Artifact/version, training source, validation evidence, compatible workspace/schema, target horizon, prediction/uncertainty, reason; block incompatible application |
| Integration credentials and events | Provider, encrypted credential reference, authorized account, retrieval time, source fields, match quality and idempotent request/event key |
| ICP/ABM and intent | Reviewed target criteria, source evidence, discovered/reviewed contacts, recorded intent and confidence, pending review |
| Campaigns and approvals | Original message/draft, approved revision, eligible channel, approver and actual recorded campaign activity |
| Workflow definitions and runs | Versioned structured graph, typed node contracts, execution/step status, error, idempotency, dry-run side-effect flag |
| Customer health and analytics | Observed retention events, risk/forecast model scope, workflow recommendation and recorded action, source-level metrics and units |

The [implemented multi-company schema and data contracts](phase-1-multi-company-database.md) specify composite keys, foreign keys, PostgreSQL constraints, row-level policies, versioned request contracts and migrations. The initial migration and catalog were validated in an isolated embedded PostgreSQL engine; native PostgreSQL deployment and FastAPI integration were completed in Phase 3. The [implemented eligibility guard](phase-1-eligibility-guard.md) default-denies unapproved source, feature-contract, mode and model selections in the current research interfaces. Implemented database/API services enforce scoped authorization and applicable source/model guard checks; operational model registration remains pending. Benchmarks and operational data use distinct stores or enforced source/workspace scopes.

## Tool and workflow boundaries

Apollo performs approved prospect discovery. Clay may enrich authorized records and must retain provenance. Outreach is handled manually after content approval and verified channel eligibility. Campaign analytics use authorized recorded outcomes. Keep credentials server-side and confirm provider permissions, plan/credit constraints and API contracts before live execution. AI-generated workflow definitions may only reference allowed node types/parameters. Dry runs use real authorized inputs and never send messages or mutate external systems; any approved execution is separately recorded.

Models predict only compatible outcomes and input schema/time window. SHAP explains a fitted model rather than asserting causality. User-facing views show source, timestamp, model version and uncertainty. If data or rights are missing, render Awaiting data or Unavailable with the concrete reason.

## Implemented design contracts for application integration

- Company data import: validated input fields, stable import/event identifiers, normalized field values without inventing missing data, row-result report.
- Historical model records: source key, workspace scope, feature cutoff and outcome observation window. For Olist, join only documented mql_id/seller_id within the Olist context; maintain order-item grain and avoid payment/review fanout.
- Model interface: schema version, supported domains, source type, model/version, input provenance, prediction and optional explanation.
- Outreach: selected recipient, verified channel eligibility, source facts, content revision, approval and recorded activity.
- Workflow: approved graph/version, allowed operations, run ID, side effects enabled only for actual authorized execution, append-only execution history.

## Implemented MCP access layer

The FastAPI application exposes an authenticated stateless Streamable HTTP endpoint at /mcp. Twenty generated-schema tools reuse the existing workspace-scoped CRM, analytics, Model Lab, AI draft and Workflow Studio services. The same bearer session, PostgreSQL row-level policy, data eligibility and model artifact checks protect each tool. AI transfer requires confirmation and approvals remain in the application. See [MCP integration, architecture and test evidence](phase-6-mcp-integration.md).

## Mentor-aligned seven-module view

The [core MVP](core-mvp.md) maps M1–M7 to the existing routers and separates research evidence from authorized operational workflow. The [blueprint alignment review](blueprint-alignment.md) cross-references the existing database relationship groups, REST contracts and validation gaps. The application preserves versioned approvals, research prediction history and explicit handoff decisions: draft approval is not automatically an opportunity handoff. The explicit reviewed-handoff route binds exact approval/permission and opportunity identities in the existing scoped trigger event, rechecks them on acceptance, and preserves separate manual handoffs. Workflow previews do not execute external actions. See [operational readiness](operational-pilot-readiness.md) for native validation and pilot gates.

## Reference implementation history

The existing FastAPI/SQLite schema design, legacy UI and model notebooks remain in the repository as research history. They are not active 2.0 interfaces. See [legacy experiments](legacy-experiments.md) and [source registry](../data/dataset-registry-v2.json).
