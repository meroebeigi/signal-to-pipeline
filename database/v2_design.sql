-- Proposed PostgreSQL foundation (not applied to a live database in milestone 1).
-- Operational tenants are independent from published historical benchmark workspaces.
BEGIN;
CREATE TABLE IF NOT EXISTS workspaces (
    id uuid PRIMARY KEY,
    name text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS workspace_members (
    workspace_id uuid NOT NULL REFERENCES workspaces(id),
    user_id uuid NOT NULL,
    role text NOT NULL CHECK (role IN ('administrator','marketing','sales','customer_success')),
    PRIMARY KEY (workspace_id,user_id)
);
CREATE TABLE IF NOT EXISTS accounts (
    workspace_id uuid NOT NULL REFERENCES workspaces(id),
    id uuid NOT NULL,
    name text NOT NULL,
    domain text,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,id),
    UNIQUE (workspace_id,domain)
);
CREATE TABLE IF NOT EXISTS contacts (
    workspace_id uuid NOT NULL,
    id uuid NOT NULL,
    account_id uuid NOT NULL,
    email text,
    outreach_eligible boolean NOT NULL DEFAULT false,
    eligibility_evidence text,
    PRIMARY KEY (workspace_id,id),
    FOREIGN KEY (workspace_id,account_id) REFERENCES accounts(workspace_id,id),
    CHECK (NOT outreach_eligible OR eligibility_evidence IS NOT NULL)
);
CREATE TABLE IF NOT EXISTS signals (
    workspace_id uuid NOT NULL,
    id uuid NOT NULL,
    account_id uuid NOT NULL,
    source text NOT NULL,
    external_id text NOT NULL,
    observed_at timestamptz NOT NULL,
    facts jsonb NOT NULL,
    PRIMARY KEY (workspace_id,id),
    UNIQUE (workspace_id,source,external_id),
    FOREIGN KEY (workspace_id,account_id) REFERENCES accounts(workspace_id,id)
);
CREATE TABLE IF NOT EXISTS outreach_drafts (
    workspace_id uuid NOT NULL,
    id uuid NOT NULL,
    contact_id uuid NOT NULL,
    content text NOT NULL,
    source_facts jsonb NOT NULL,
    status text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','approved','rejected','cancelled')),
    approved_by uuid,
    approved_at timestamptz,
    PRIMARY KEY (workspace_id,id),
    FOREIGN KEY (workspace_id,contact_id) REFERENCES contacts(workspace_id,id),
    FOREIGN KEY (workspace_id,approved_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK ((status = 'approved') = (approved_at IS NOT NULL AND approved_by IS NOT NULL)),
    CHECK ((approved_at IS NULL) = (approved_by IS NULL))
);
-- Composite keys prevent cross-tenant references. Authorization, RLS policy, revalidation,
-- async jobs, send idempotency and immutable message versioning must precede writes.
COMMIT;
