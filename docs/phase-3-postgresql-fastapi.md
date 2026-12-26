# Phase 3, Step 1 — PostgreSQL database and FastAPI services

**Status:** Implemented and verified on a native PostgreSQL 16.16 server and a locally running FastAPI service. Authentication, operational CRM commands, model serving and provider integrations follow in later steps.

## 1. Runtime setup

The previously reviewed schema is reused. A Docker Compose configuration provides a portable PostgreSQL 16 database with persistent storage, environment-supplied owner password and a port published only on localhost. Docker Desktop's engine was unavailable on the development machine, so the implementation was verified using the official portable PostgreSQL 16.16 binaries downloaded from the [EDB binary distribution](https://www.enterprisedb.com/download-postgresql-binaries). The downloaded archive matched the publisher's [SHA-256 checksum](https://get.enterprisedb.com/postgresql/postgresql-16.16-4-windows-x64-binaries.zip.sha256). The native cluster was initialized with UTF-8, SCRAM-SHA-256 password authentication and loopback binding on port 55432. Binaries, data, logs and locally generated random credentials remain in the ignored data/processed/phase3-postgres directory.

Python dependencies are pinned in [backend/requirements.txt](../backend/requirements.txt). FastAPI provides the web application and OpenAPI, Uvicorn the ASGI server, psycopg the PostgreSQL driver and Pydantic the existing contract framework.

## 2. Database migrations

The migration runner uses a dedicated PostgreSQL owner connection and a transaction-scoped advisory lock to prevent concurrent migration updates. It records file names and SHA-256 fingerprints in an owner-managed stp_meta.schema_migrations ledger. Line endings are normalized for cross-platform Git checkouts. It rejects unexpected versions, missing historical versions and changed migration fingerprints. It removes the reviewed SQL scripts' outer transaction wrappers so schema changes and ledger insertions commit together. Failing migrations roll back the entire pending batch. Re-running the current migration set makes no database changes.

| Migration | Purpose |
|---|---|
| 001_initial_schema.sql | Versioned schema, tenant relationships, roles, constraints, RLS policies and reporting views |
| 002_seed_audited_catalog.sql | Eight audited source entries, 26 file references and four enabled historical model-input contracts |
| 003_api_foundation.sql | Read-only historical source catalog access for the existing runtime role |

The migration runner also grants read-only access to the migration ledger for readiness checks. It can explicitly provision a dedicated stp_api login with no administrator or inherited privileges and permission to assume only stp_runtime. It verifies existing membership before rotating the runtime password. The API refuses an owner connection, assumes the runtime role per transaction and currently sets no tenant or actor context.

The resulting database contains no operational company or account records. The test probes use a rolled-back transaction. Future source authorization, authentication and tenant provisioning are separate application features.

## 3. FastAPI services

| Endpoint | Purpose | Current response |
|---|---|---|
| GET /health/live | Process liveness | 200 |
| GET /health/ready | Actual PostgreSQL connection, restricted role, verified migration ledger and catalog check | 200 |
| GET /api/v2/research/sources | Read-only historical source metadata from PostgreSQL | 200, eight sources |
| GET /api/v2/contracts/schema | Existing versioned JSON command schema | 200 |
| GET /docs | Swagger UI | 200 |
| GET /openapi.json | Machine-readable API definition | 200 |

Application liveness is independent of database availability. Readiness and catalog requests fail with a generic 503 if the connection, migration history or runtime role is invalid. No secret values or raw business data are returned. The foundation exposes read-only health, contract and research metadata; authenticated tenant-specific commands are Phase 3 Steps 2–3. The application connects to PostgreSQL using its restricted runtime credentials, while the owner connection is used only for provisioning and migrations.

```mermaid
flowchart LR
  A["FastAPI / OpenAPI"] --> B["Runtime connection"]
  B --> C["SET LOCAL ROLE stp_runtime"]
  C --> D["PostgreSQL read-only source catalog"]
  C --> E["Migration ledger and readiness"]
  F["Migration owner"] --> G["Transactional SQL migrations"]
  G --> D
  G --> E
```

## 4. Native verification

All 43 Python regression tests passed, with zero skipped, failures or errors. Existing data eligibility and model evidence tests were included. The new foundation tests cover missing database configuration, OpenAPI and read-only route surface, exact reviewed command schema, native migrations and rollback, role denial, source metadata, and workspace row isolation. The live Uvicorn server was tested using real HTTP requests.

| Measured database structure | Result |
|---|---:|
| Native PostgreSQL version | 16.16 |
| Business/schema tables | 54 |
| RLS-enabled tables | 47 |
| Row-level policies | 110 |
| Reviewed migrations applied | 3 |
| Registered historical sources | 8 |
| Audited file references | 26 |
| Enabled historical feature contracts | 4 |
| Operational organizations/accounts | 0 / 0 |

Aggregate evidence is recorded in [verification.json](../analysis/results/v2/api-foundation/verification.json). The [verification runner](../backend/verify_foundation.py) repeats the whole suite, queries PostgreSQL metadata and checks the live HTTP endpoints. The installed Starlette release emitted a test-client deprecation warning for httpx; all tests still passed.

## 5. Run locally

Install dependencies in a dedicated Python environment.

```powershell
python -m pip install -r backend/requirements.txt
```

For Docker, set a strong random STP_OWNER_PASSWORD in your shell and start the database:

```powershell
docker compose up -d db
```

Set STP_MIGRATION_DATABASE_URL to the owner connection string, STP_RUNTIME_PASSWORD to a separate strong random password, and STP_DATABASE_URL to the restricted stp_api connection string. The Docker host is 127.0.0.1:55432 and the database is signal_to_pipeline. The migration owner is stp_owner. URI credentials containing special characters must be URL encoded. Keep the environment values private.

```powershell
python -m backend.migrate --provision-runtime
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

On this development machine the native database is already initialized. To resume the local process after a shutdown, run pg_ctl from data/processed/phase3-postgres/pgsql/bin with the ignored cluster directory, loopback host and port 55432. The ignored local.env file contains the generated DSNs. Use the same environment variables for migration, the API and verification, keeping the owner DSN out of application-only environments. The API itself reads only STP_DATABASE_URL.

With PostgreSQL and the API running, verify:

```powershell
python -m backend.verify_foundation
```

Open [local Swagger UI](http://127.0.0.1:8000/docs) to inspect and call the available routes. The [Compose configuration](../compose.yaml), [migration runner](../backend/migrate.py), [database adapter](../backend/database.py), [FastAPI app](../backend/main.py) and [integration tests](../tests/test_api_foundation.py) are versioned in the repository.

## 6. Next step

Implement authentication and company workspaces. Authenticated server context will determine actor, workspace and brand on each request. Integration of CRM commands, prediction serving and outreach remains subject to tenant authorization and the existing eligibility contracts.
