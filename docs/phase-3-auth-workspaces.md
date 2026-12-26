# Phase 3, Step 2 — Authentication, multi-company workspaces and role-based permissions

**Status:** Implemented and verified on PostgreSQL 16.16 and the locally running FastAPI application. The authentication service and trusted provisioning console are usable; the operational CRM interface is the next step.

## 1. Identity and session architecture

Migration 004 extends the existing schema with two private tables: auth_credentials and auth_sessions. The credential table references the existing app_users directory. Passwords are salted and hashed using PBKDF2-HMAC-SHA256 with 600,000 iterations. The API validates credentials using constant-time digest comparison and a dummy verification path for unknown accounts. Five failed attempts lock an existing account for 15 minutes. A successful login resets the failure counter.

Sessions use randomly generated opaque bearer tokens. Only their SHA-256 digests are stored in PostgreSQL. Each session expires after eight hours. Logout immediately revokes the token, and disabled users cannot authenticate even if their session is unexpired. Login errors are generic, and validation responses do not echo submitted password values. Protected responses use no-store caching headers. The local service is loopback-only; a public deployment requires HTTPS and additional production controls such as edge request throttling, secure secret management, account recovery and, where required, external identity or MFA.

The private authentication tables are inaccessible to the runtime role directly. A small set of explicitly granted, security-definer functions handles credential lookup, login completion, session verification, revocation and membership discovery. These functions are trusted backend interfaces, not arbitrary SQL exposed to clients.

## 2. Multi-company workspaces

The previous schema separates organizations, workspaces, users, workspace memberships, brands and brand memberships. The trusted operator uses the provisioning console to create actual users, companies, workspaces and brands and assign memberships. A user can be a member of multiple companies and have a different role or brand grant in each. Owners and admins can read all active brands in their authorized workspace. Other roles require explicit brand assignments.

The caller supplies a bearer token. The backend verifies the session, sets the actor's UUID in a transaction-local PostgreSQL setting, sets the requested workspace scope, then asks PostgreSQL for the active membership and role. A supplied workspace or brand UUID alone does not grant access. The existing row-level security policies enforce workspace and brand scope. The service denies inactive memberships and inactive brands, and returns a generic 403 for inaccessible workspaces or brands.

```mermaid
flowchart LR
   A["Credentials"] --> B["Password verification"]
   B --> C["Revocable session"]
   C --> D["Bearer token on request"]
   D --> E["Verified actor"]
   E --> F["Requested workspace + active membership"]
   F --> G["Transaction-local scope and PostgreSQL RLS"]
   G --> H["Authorized brands and role capabilities"]
```

## 3. Role-based permissions

The effective role capabilities come from the existing PostgreSQL authorization functions. Permissions apply within an authorized active brand.

| Role | Read | Write | Review | Brand scope |
|---|---|---|---|---|
| Owner | Yes | Yes | Yes | All active workspace brands |
| Admin | Yes | Yes | Yes | All active workspace brands |
| Marketing | Yes | Yes | Yes | Explicit grants |
| Sales | Yes | Yes | Yes | Explicit grants |
| Partnerships | Yes | Yes | Yes | Explicit grants |
| RevOps | Yes | Yes | Yes | Explicit grants |
| Analyst | Yes | No | No | Explicit grants |
| Viewer | Yes | No | No | Explicit grants |
| Service | Yes | Yes | No | Explicit grants |

The permission endpoint reports these policy capabilities. Operational mutations must additionally satisfy the relevant command contracts, source authorization, role-specific database checks and workflow rules when those APIs are implemented. The operator console permits membership updates, removes replaced brand grants, rejects other-workspace or inactive brand assignments and protects owners from accidental downgrade or deactivation. Membership changes are checked on each request and take effect immediately without issuing a new session.

## 4. API endpoints and trusted administration

| Endpoint | Authentication | Behavior |
|---|---|---|
| POST /api/v2/auth/login | Credentials | Issue expiring bearer token |
| POST /api/v2/auth/logout | Bearer token | Revoke session |
| GET /api/v2/auth/me | Bearer token | Return the authenticated user's identity |
| GET /api/v2/workspaces | Bearer token | Return active company/workspace memberships |
| GET /api/v2/workspaces/{workspace_id} | Bearer token and active membership | Return workspace/company identity and role |
| GET /api/v2/workspaces/{workspace_id}/brands | Bearer token and active membership | List authorized active brands |
| GET /api/v2/workspaces/{workspace_id}/brands/{brand_id}/permissions | Bearer token and brand grant | Return database-derived role capabilities |

Public health and historical research metadata endpoints remain available as before. Account and organizational provisioning is restricted to the trusted operator using the owner database connection. Public self-registration and anonymous company creation are outside this milestone.

Run the migrations with the existing environment configuration:

```powershell
python -m backend.migrate
```

To provision real user and company data, run the following operator commands with your authorized details. Password entry is interactive and hidden.

```powershell
python -m backend.provision create-user --email <authorized-email>
python -m backend.provision create-company --company "<company>" --workspace "<workspace>" --owner-email <authorized-email>
python -m backend.provision create-brand --workspace-id <workspace-uuid> --name "<brand>" --currency EUR
python -m backend.provision grant --workspace-id <workspace-uuid> --email <authorized-member-email> --role marketing --brand-id <brand-uuid>
```

Create each user first. The console also supports creating another workspace in an existing organization and deactivating a non-owner membership; run python -m backend.provision --help for options. Use the private owner connection only from the provisioning console. The application uses the existing restricted runtime connection. The project database intentionally contains no operational company or user records until the operator supplies authorized details.

With the API running, use [local Swagger](http://127.0.0.1:8000/docs) to call login and enter the returned token via the Authorize control. The workspace and brand endpoints then return access scoped to that identity.

## 5. Verification

The full 53-test suite passed on the native database, including the previous research, database and API foundation regression checks. New security integration tests create a unique disposable PostgreSQL database, apply all four migrations, construct structural authorization probes, and destroy only that disposable database after execution. They do not populate the active project database.

The cases verify:

- Salted password hashing, correct and incorrect passwords, generic failure and five-attempt lockout.
- Successful login, current identity, stored digest rather than bearer token, logout, forged tokens, expiry and disabled users.
- Multi-company membership, workspace selection, separate roles per workspace and spoofed header rejection.
- Active-brand filtering, all nine role capabilities, cross-company/brand denial and membership revocation.
- Restricted auth-table access, foreign brand assignment rejection and owner protection.

The running local API was checked for readiness, documentation, OpenAPI and unauthorized requests. The [aggregate verification report](../analysis/results/v2/auth-workspaces/verification.json) records measured schema, test results and endpoint statuses. The project database contains 56 tables, 47 RLS-enabled tables, 110 policies and four migrations, with zero operational organizations, workspaces, brands or credentials at verification.

Reproduce the full verification with the native database and API running:

```powershell
python -m backend.verify_foundation --auth
```

## 6. Implementation references and next milestone

- [Authentication migration](../database/v2/004_auth_workspaces.sql)
- [Authentication and tenant access service](../backend/auth.py)
- [API routes](../backend/auth_routes.py)
- [Trusted provisioning console](../backend/provision.py)
- [Native integration tests](../tests/test_auth_workspaces.py)

The next step builds CRM and sales pipeline interfaces on the authenticated context, with source-compatible command validation and scoped database queries.
