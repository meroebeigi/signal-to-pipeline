-- Signal to Pipeline 2.0, initial PostgreSQL 16+ schema.
-- Apply to a new database as migration owner. Runtime users never own these tables.
BEGIN;
CREATE SCHEMA stp;
REVOKE ALL ON SCHEMA stp FROM PUBLIC;
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'stp_runtime') THEN
        CREATE ROLE stp_runtime NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    ELSIF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'stp_runtime'
                  AND (rolsuper OR rolbypassrls OR rolcanlogin OR rolcreaterole OR rolcreatedb OR rolinherit)) THEN
        RAISE EXCEPTION 'Existing stp_runtime role has unsafe privileges';
    END IF;
    IF EXISTS (SELECT 1 FROM pg_auth_members m JOIN pg_roles r ON r.oid=m.member WHERE r.rolname='stp_runtime') THEN
        RAISE EXCEPTION 'stp_runtime must not inherit or assume other roles';
    END IF;
END $$;
GRANT USAGE ON SCHEMA stp TO stp_runtime;
SET LOCAL search_path = stp, pg_catalog;

CREATE DOMAIN sha256_hex AS text CHECK (VALUE ~ '^[0-9a-f]{64}$');
CREATE DOMAIN currency_code AS text CHECK (VALUE ~ '^[A-Z]{3}$');
CREATE DOMAIN nonempty_text AS text CHECK (length(btrim(VALUE)) > 0);

-- Private tenant and access-control directory. Provisioning is performed by a trusted administrator.
CREATE TABLE organizations (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name nonempty_text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE app_users (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    identity_subject nonempty_text NOT NULL UNIQUE,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE workspaces (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    organization_id uuid NOT NULL REFERENCES organizations(id),
    name nonempty_text NOT NULL,
    mode text NOT NULL CHECK (mode IN ('operational','benchmark')),
    context_key nonempty_text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (organization_id, name),
    UNIQUE (id, mode, context_key),
    UNIQUE (id, mode),
    CHECK ((mode = 'operational' AND context_key = 'company') OR
           (mode = 'benchmark' AND context_key <> 'company'))
);
CREATE TABLE workspace_members (
    workspace_id uuid NOT NULL REFERENCES workspaces(id),
    user_id uuid NOT NULL REFERENCES app_users(id),
    role text NOT NULL CHECK (role IN ('owner','admin','marketing','sales','partnerships','revops','analyst','viewer','service')),
    active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (workspace_id,user_id)
);
CREATE TABLE brands (
    workspace_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    mode text NOT NULL DEFAULT 'operational' CHECK (mode = 'operational'),
    name nonempty_text NOT NULL,
    default_currency currency_code NOT NULL,
    active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (workspace_id,id),
    UNIQUE (workspace_id,name),
    FOREIGN KEY (workspace_id,mode) REFERENCES workspaces(id,mode)
);
CREATE TABLE brand_members (
    workspace_id uuid NOT NULL,
    brand_id uuid NOT NULL,
    user_id uuid NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,user_id),
    FOREIGN KEY (workspace_id,brand_id) REFERENCES brands(workspace_id,id),
    FOREIGN KEY (workspace_id,user_id) REFERENCES workspace_members(workspace_id,user_id)
);

-- Source/contract catalog is synchronized by a trusted service after eligibility review.
-- No operational source or model is pre-approved or seeded by this migration.
CREATE TABLE source_catalog (
    source_id nonempty_text NOT NULL,
    mode text NOT NULL CHECK (mode IN ('benchmark','operational')),
    context_key nonempty_text NOT NULL,
    eligibility text NOT NULL CHECK (eligibility IN ('approved','blocked','revoked')),
    publisher nonempty_text NOT NULL,
    source_uri nonempty_text NOT NULL,
    license_terms nonempty_text NOT NULL,
    audit_reference nonempty_text NOT NULL,
    PRIMARY KEY (source_id,mode),
    UNIQUE (source_id,mode,context_key)
);
CREATE TABLE source_files (
    source_id nonempty_text NOT NULL,
    mode text NOT NULL,
    file_id nonempty_text NOT NULL,
    content_sha256 sha256_hex NOT NULL,
    bytes bigint NOT NULL CHECK (bytes > 0),
    storage_ref nonempty_text NOT NULL,
    PRIMARY KEY (source_id,mode,file_id,content_sha256),
    FOREIGN KEY (source_id,mode) REFERENCES source_catalog(source_id,mode)
);
CREATE TABLE feature_contracts (
    source_id nonempty_text NOT NULL,
    mode text NOT NULL,
    contract_id nonempty_text NOT NULL,
    schema_sha256 sha256_hex NOT NULL,
    status text NOT NULL CHECK (status IN ('enabled','deferred','revoked')),
    features jsonb NOT NULL CHECK (jsonb_typeof(features) = 'array'),
    target_name nonempty_text NOT NULL,
    feature_window nonempty_text NOT NULL,
    outcome_window nonempty_text NOT NULL,
    split_policy nonempty_text NOT NULL,
    PRIMARY KEY (source_id,mode,contract_id,schema_sha256),
    FOREIGN KEY (source_id,mode) REFERENCES source_catalog(source_id,mode)
);
CREATE TABLE source_authorizations (
    workspace_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    brand_id uuid,
    mode text NOT NULL,
    context_key nonempty_text NOT NULL,
    source_id nonempty_text NOT NULL,
    status text NOT NULL CHECK (status IN ('active','revoked','pending')),
    purpose nonempty_text NOT NULL,
    evidence_ref nonempty_text NOT NULL,
    authorized_by uuid NOT NULL,
    valid_from timestamptz NOT NULL,
    valid_until timestamptz,
    PRIMARY KEY (workspace_id,id),
    UNIQUE (workspace_id,id,source_id,mode),
    UNIQUE (workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,mode,context_key) REFERENCES workspaces(id,mode,context_key),
    FOREIGN KEY (source_id,mode,context_key) REFERENCES source_catalog(source_id,mode,context_key),
    FOREIGN KEY (workspace_id,brand_id) REFERENCES brands(workspace_id,id),
    FOREIGN KEY (workspace_id,authorized_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK (valid_until IS NULL OR valid_until > valid_from),
    CHECK ((mode = 'benchmark' AND brand_id IS NULL) OR (mode = 'operational' AND brand_id IS NOT NULL))
);
CREATE TABLE integration_connections (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    source_authorization_id uuid NOT NULL,
    provider text NOT NULL CHECK (provider IN ('apollo','clay','lemlist','ga4','crm','custom')),
    external_account_ref nonempty_text NOT NULL,
    credential_ref nonempty_text NOT NULL,
    scopes jsonb NOT NULL CHECK (jsonb_typeof(scopes) = 'array'),
    status text NOT NULL CHECK (status IN ('pending','active','revoked','error')),
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,provider,external_account_ref),
    UNIQUE (workspace_id,brand_id,id,source_authorization_id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id)
);
CREATE TABLE import_jobs (
    workspace_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    brand_id uuid,
    source_authorization_id uuid NOT NULL,
    source_id nonempty_text NOT NULL,
    mode text NOT NULL,
    origin text NOT NULL CHECK (origin IN ('csv','manual','api','webhook')),
    file_id text,
    file_sha256 sha256_hex,
    idempotency_key nonempty_text NOT NULL,
    initiated_by uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('pending','running','completed','failed','partial')),
    started_at timestamptz NOT NULL DEFAULT now(),
    finished_at timestamptz,
    PRIMARY KEY (workspace_id,id),
    UNIQUE (workspace_id,source_authorization_id,idempotency_key),
    UNIQUE (workspace_id,id,source_authorization_id,source_id,mode),
    UNIQUE (workspace_id,brand_id,id,source_authorization_id),
    FOREIGN KEY (workspace_id,source_authorization_id,source_id,mode) REFERENCES source_authorizations(workspace_id,id,source_id,mode),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (source_id,mode,file_id,file_sha256) REFERENCES source_files(source_id,mode,file_id,content_sha256),
    FOREIGN KEY (workspace_id,initiated_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK ((file_id IS NULL) = (file_sha256 IS NULL)),
    CHECK (origin <> 'csv' OR file_id IS NOT NULL),
    CHECK ((mode = 'benchmark' AND origin = 'csv' AND brand_id IS NULL) OR
           (mode = 'operational' AND brand_id IS NOT NULL)),
    CHECK (finished_at IS NULL OR finished_at >= started_at),
    CHECK ((status IN ('completed','failed','partial')) = (finished_at IS NOT NULL))
);
CREATE TABLE import_rows (
    workspace_id uuid NOT NULL, job_id uuid NOT NULL,
    row_locator nonempty_text NOT NULL,
    status text NOT NULL CHECK (status IN ('accepted','duplicate','rejected')),
    error_code text,
    record_ref text,
    PRIMARY KEY (workspace_id,job_id,row_locator),
    FOREIGN KEY (workspace_id,job_id) REFERENCES import_jobs(workspace_id,id),
    CHECK (status <> 'rejected' OR error_code IS NOT NULL)
);
-- Source-native locator only, so large restricted data can stay in its authorized file store.
CREATE TABLE benchmark_records (
    workspace_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    source_authorization_id uuid NOT NULL,
    source_id nonempty_text NOT NULL,
    mode text NOT NULL DEFAULT 'benchmark' CHECK (mode = 'benchmark'),
    import_job_id uuid NOT NULL,
    file_id nonempty_text NOT NULL,
    file_sha256 sha256_hex NOT NULL,
    native_table nonempty_text NOT NULL,
    row_locator nonempty_text NOT NULL,
    native_key jsonb NOT NULL CHECK (jsonb_typeof(native_key) = 'object'),
    observed_at timestamptz,
    PRIMARY KEY (workspace_id,id),
    UNIQUE (workspace_id,source_authorization_id,file_id,file_sha256,row_locator),
    UNIQUE (workspace_id,id,source_authorization_id,source_id,mode),
    FOREIGN KEY (workspace_id,import_job_id,source_authorization_id,source_id,mode) REFERENCES import_jobs(workspace_id,id,source_authorization_id,source_id,mode),
    FOREIGN KEY (source_id,mode,file_id,file_sha256) REFERENCES source_files(source_id,mode,file_id,content_sha256)
);

-- Brand-scoped operational CRM.
CREATE TABLE accounts (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    source_authorization_id uuid NOT NULL,
    import_job_id uuid,
    external_key text,
    name nonempty_text NOT NULL,
    domain text,
    industry text,
    employees integer CHECK (employees >= 0),
    country_code text CHECK (country_code ~ '^[A-Z]{2}$'),
    created_at timestamptz NOT NULL DEFAULT now(),
    archived_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,import_job_id,source_authorization_id) REFERENCES import_jobs(workspace_id,brand_id,id,source_authorization_id),
    CHECK (domain IS NULL OR length(btrim(domain)) > 0)
);
CREATE UNIQUE INDEX account_domain_per_brand ON accounts(workspace_id,brand_id,lower(domain)) WHERE domain IS NOT NULL;
CREATE TABLE contacts (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    account_id uuid NOT NULL,
    source_authorization_id uuid NOT NULL,
    import_job_id uuid,
    external_key text,
    name text,
    email text,
    job_title text,
    created_at timestamptz NOT NULL DEFAULT now(),
    archived_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,account_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,import_job_id,source_authorization_id) REFERENCES import_jobs(workspace_id,brand_id,id,source_authorization_id),
    CHECK (email IS NULL OR length(btrim(email)) > 0)
);
CREATE UNIQUE INDEX contact_email_per_brand ON contacts(workspace_id,brand_id,lower(email)) WHERE email IS NOT NULL;
CREATE TABLE account_links (
    workspace_id uuid NOT NULL,
    left_brand_id uuid NOT NULL, left_account_id uuid NOT NULL,
    right_brand_id uuid NOT NULL, right_account_id uuid NOT NULL,
    reviewed_by uuid NOT NULL,
    reviewed_at timestamptz NOT NULL DEFAULT now(),
    evidence_ref nonempty_text NOT NULL,
    PRIMARY KEY (workspace_id,left_brand_id,left_account_id,right_brand_id,right_account_id),
    FOREIGN KEY (workspace_id,left_brand_id,left_account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,right_brand_id,right_account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,reviewed_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK (left_brand_id < right_brand_id)
);
CREATE TABLE partners (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    source_authorization_id uuid NOT NULL,
    name nonempty_text NOT NULL,
    external_key text,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id)
);
CREATE TABLE campaigns (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    source_authorization_id uuid NOT NULL,
    name nonempty_text NOT NULL,
    channel text NOT NULL CHECK (channel IN ('email','linkedin','whatsapp','call','web','partner','other')),
    market text,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id)
);
CREATE TABLE touchpoints (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    account_id uuid NOT NULL, contact_id uuid,
    campaign_id uuid, partner_id uuid,
    source_authorization_id uuid NOT NULL,
    external_key nonempty_text NOT NULL,
    channel nonempty_text NOT NULL,
    occurred_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,account_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,contact_id) REFERENCES contacts(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,campaign_id) REFERENCES campaigns(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,partner_id) REFERENCES partners(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    CHECK (received_at >= occurred_at)
);
CREATE TABLE pipeline_stages (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    code nonempty_text NOT NULL,
    name nonempty_text NOT NULL,
    lifecycle text NOT NULL CHECK (lifecycle IN ('lead','trial','mql','sql','opportunity','customer','lost','nurture')),
    outcome text NOT NULL CHECK (outcome IN ('open','won','lost')),
    ordinal integer NOT NULL CHECK (ordinal >= 0),
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,id,outcome),
    UNIQUE (workspace_id,brand_id,code),
    FOREIGN KEY (workspace_id,brand_id) REFERENCES brands(workspace_id,id),
    CHECK ((lifecycle='customer' AND outcome='won') OR (lifecycle='lost' AND outcome='lost') OR
           (lifecycle NOT IN ('customer','lost') AND outcome='open'))
);
CREATE TABLE opportunities (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    account_id uuid NOT NULL, contact_id uuid,
    source_authorization_id uuid NOT NULL,
    first_touch_id uuid,
    stage_id uuid NOT NULL,
    outcome text NOT NULL CHECK (outcome IN ('open','won','lost')),
    owner_id uuid,
    currency currency_code NOT NULL,
    expected_value_minor bigint CHECK (expected_value_minor >= 0),
    won_value_minor bigint CHECK (won_value_minor >= 0),
    created_at timestamptz NOT NULL DEFAULT now(),
    closed_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,contact_id) REFERENCES contacts(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,first_touch_id) REFERENCES touchpoints(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,stage_id,outcome) REFERENCES pipeline_stages(workspace_id,brand_id,id,outcome),
    FOREIGN KEY (workspace_id,owner_id) REFERENCES workspace_members(workspace_id,user_id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    CHECK ((outcome='open') = (closed_at IS NULL)),
    CHECK (closed_at IS NULL OR closed_at >= created_at),
    CHECK ((outcome='won') = (won_value_minor IS NOT NULL))
);
CREATE TABLE activity_events (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    source_authorization_id uuid NOT NULL,
    account_id uuid NOT NULL, contact_id uuid, opportunity_id uuid,
    event_type nonempty_text NOT NULL,
    external_key nonempty_text NOT NULL,
    occurred_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(),
    facts jsonb NOT NULL CHECK (jsonb_typeof(facts)='object'),
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    UNIQUE (workspace_id,brand_id,opportunity_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,contact_id) REFERENCES contacts(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,opportunity_id) REFERENCES opportunities(workspace_id,brand_id,account_id,id),
    CHECK (received_at >= occurred_at)
);
CREATE TABLE stage_history (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), opportunity_id uuid NOT NULL,
    event_id uuid NOT NULL, previous_stage_id uuid, next_stage_id uuid NOT NULL,
    actor_id uuid NOT NULL, changed_at timestamptz NOT NULL, reason nonempty_text NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,opportunity_id,event_id),
    FOREIGN KEY (workspace_id,brand_id,opportunity_id,event_id) REFERENCES activity_events(workspace_id,brand_id,opportunity_id,id),
    FOREIGN KEY (workspace_id,brand_id,previous_stage_id) REFERENCES pipeline_stages(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,next_stage_id) REFERENCES pipeline_stages(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,actor_id) REFERENCES workspace_members(workspace_id,user_id),
    CHECK (previous_stage_id IS NULL OR previous_stage_id <> next_stage_id)
);
CREATE TABLE handoffs (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), opportunity_id uuid NOT NULL,
    trigger_event_id uuid NOT NULL, assigned_to uuid NOT NULL,
    team text NOT NULL CHECK (team IN ('sales','partnerships')),
    state text NOT NULL CHECK (state IN ('open','accepted','rejected','cancelled')),
    assigned_at timestamptz NOT NULL DEFAULT now(), due_at timestamptz NOT NULL,
    decided_at timestamptz, decided_by uuid, decision_reason text,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,opportunity_id,trigger_event_id),
    FOREIGN KEY (workspace_id,brand_id,opportunity_id,trigger_event_id) REFERENCES activity_events(workspace_id,brand_id,opportunity_id,id),
    FOREIGN KEY (workspace_id,assigned_to) REFERENCES workspace_members(workspace_id,user_id),
    FOREIGN KEY (workspace_id,decided_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK (due_at >= assigned_at),
    CHECK ((state='open') = (decided_at IS NULL AND decided_by IS NULL)),
    CHECK (state='open' OR (decided_at IS NOT NULL AND decided_by IS NOT NULL AND decided_at >= assigned_at)),
    CHECK (state <> 'rejected' OR decision_reason IS NOT NULL)
);
CREATE UNIQUE INDEX one_open_handoff ON handoffs(workspace_id,brand_id,opportunity_id) WHERE state='open';
CREATE TABLE tasks (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), account_id uuid NOT NULL, opportunity_id uuid,
    assigned_to uuid, kind nonempty_text NOT NULL, state text NOT NULL CHECK (state IN ('open','done','cancelled')),
    due_at timestamptz, idempotency_key nonempty_text NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,idempotency_key),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,opportunity_id) REFERENCES opportunities(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,assigned_to) REFERENCES workspace_members(workspace_id,user_id)
);

-- Provider events, reviewed discovery/enrichment and ABM.
CREATE TABLE provider_events (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), connection_id uuid NOT NULL,
    source_authorization_id uuid NOT NULL, external_event_id nonempty_text NOT NULL,
    event_type nonempty_text NOT NULL, occurred_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL DEFAULT now(), payload_ref nonempty_text NOT NULL,
    payload_sha256 sha256_hex NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,connection_id,external_event_id),
    FOREIGN KEY (workspace_id,brand_id,connection_id,source_authorization_id) REFERENCES integration_connections(workspace_id,brand_id,id,source_authorization_id),
    CHECK (received_at >= occurred_at)
);
CREATE TABLE prospect_candidates (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), provider_event_id uuid NOT NULL,
    candidate_key nonempty_text NOT NULL, facts jsonb NOT NULL CHECK (jsonb_typeof(facts)='object'),
    status text NOT NULL CHECK (status IN ('discovered','verified','rejected','linked')),
    account_id uuid, contact_id uuid, reviewed_by uuid, reviewed_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,provider_event_id,candidate_key),
    FOREIGN KEY (workspace_id,brand_id,provider_event_id) REFERENCES provider_events(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,contact_id) REFERENCES contacts(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,reviewed_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK (contact_id IS NULL OR account_id IS NOT NULL),
    CHECK (status='discovered' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)),
    CHECK (status<>'linked' OR account_id IS NOT NULL)
);
CREATE TABLE enrichment_evidence (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), provider_event_id uuid NOT NULL,
    account_id uuid NOT NULL, contact_id uuid,
    fields jsonb NOT NULL CHECK (jsonb_typeof(fields)='object'), observed_at timestamptz NOT NULL,
    match_status text NOT NULL CHECK (match_status IN ('candidate','verified','rejected')),
    evidence_ref nonempty_text NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,provider_event_id) REFERENCES provider_events(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,contact_id) REFERENCES contacts(workspace_id,brand_id,account_id,id)
);
CREATE TABLE icp_versions (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), profile_key uuid NOT NULL,
    version integer NOT NULL CHECK (version > 0), criteria jsonb NOT NULL CHECK (jsonb_typeof(criteria)='object'),
    evidence_ref nonempty_text NOT NULL, reviewed_by uuid NOT NULL, reviewed_at timestamptz NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,profile_key,version),
    FOREIGN KEY (workspace_id,brand_id) REFERENCES brands(workspace_id,id),
    FOREIGN KEY (workspace_id,reviewed_by) REFERENCES workspace_members(workspace_id,user_id)
);
CREATE TABLE abm_targets (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), icp_version_id uuid NOT NULL, account_id uuid NOT NULL,
    status text NOT NULL CHECK (status IN ('proposed','approved','rejected','archived')),
    rationale nonempty_text NOT NULL, evidence_ref nonempty_text NOT NULL,
    reviewed_by uuid, reviewed_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,icp_version_id,account_id),
    FOREIGN KEY (workspace_id,brand_id,icp_version_id) REFERENCES icp_versions(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,reviewed_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK (status='proposed' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);

-- Customer health and factual commercial events.
CREATE TABLE subscriptions (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), account_id uuid NOT NULL,
    source_authorization_id uuid NOT NULL, external_key nonempty_text NOT NULL,
    state text NOT NULL CHECK (state IN ('trial','active','paused','cancelled','expired')),
    started_at timestamptz NOT NULL, ended_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,account_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    CHECK (ended_at IS NULL OR ended_at >= started_at),
    CHECK ((state IN ('cancelled','expired')) = (ended_at IS NOT NULL))
);
CREATE TABLE subscription_events (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), subscription_id uuid NOT NULL,
    source_authorization_id uuid NOT NULL, external_key nonempty_text NOT NULL,
    event_type text NOT NULL CHECK (event_type IN ('trial_started','activated','renewed','paused','cancelled','expired','reactivated','plan_changed')),
    occurred_at timestamptz NOT NULL, received_at timestamptz NOT NULL DEFAULT now(),
    evidence_ref nonempty_text NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    FOREIGN KEY (workspace_id,brand_id,subscription_id) REFERENCES subscriptions(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    CHECK (received_at >= occurred_at)
);
CREATE TABLE revenue_events (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), account_id uuid NOT NULL,
    opportunity_id uuid, subscription_id uuid,
    source_authorization_id uuid NOT NULL, external_key nonempty_text NOT NULL,
    kind text NOT NULL CHECK (kind IN ('invoice','payment','refund','credit')),
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0), currency currency_code NOT NULL,
    occurred_at timestamptz NOT NULL, evidence_ref nonempty_text NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,opportunity_id) REFERENCES opportunities(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,subscription_id) REFERENCES subscriptions(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    CHECK (opportunity_id IS NOT NULL OR subscription_id IS NOT NULL)
);
CREATE TABLE campaign_spend (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), campaign_id uuid NOT NULL,
    source_authorization_id uuid NOT NULL, external_key nonempty_text NOT NULL,
    period_start date NOT NULL, period_end date NOT NULL,
    amount_minor bigint NOT NULL CHECK (amount_minor >= 0), currency currency_code NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,source_authorization_id,external_key),
    FOREIGN KEY (workspace_id,brand_id,campaign_id) REFERENCES campaigns(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    CHECK (period_end >= period_start)
);
CREATE TABLE attribution_allocations (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL, opportunity_id uuid NOT NULL,
    account_id uuid NOT NULL, touchpoint_id uuid NOT NULL,
    method nonempty_text NOT NULL, version nonempty_text NOT NULL,
    credit_fraction numeric(10,9) NOT NULL CHECK (credit_fraction > 0 AND credit_fraction <= 1),
    calculated_at timestamptz NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,opportunity_id,method,version,touchpoint_id),
    FOREIGN KEY (workspace_id,brand_id,account_id,opportunity_id) REFERENCES opportunities(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,touchpoint_id) REFERENCES touchpoints(workspace_id,brand_id,account_id,id)
);

-- Model Lab: source, mode, feature schema and workspace are shared foreign-key dimensions.
CREATE TABLE feature_snapshots (
    workspace_id uuid NOT NULL, id uuid NOT NULL DEFAULT gen_random_uuid(), brand_id uuid,
    source_authorization_id uuid NOT NULL, source_id nonempty_text NOT NULL, mode text NOT NULL,
    contract_id nonempty_text NOT NULL, schema_sha256 sha256_hex NOT NULL,
    account_id uuid, opportunity_id uuid, subscription_id uuid, benchmark_record_id uuid,
    observed_through timestamptz NOT NULL, cutoff_at timestamptz NOT NULL,
    feature_values jsonb NOT NULL CHECK (jsonb_typeof(feature_values)='object'),
    lineage_ref nonempty_text NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,id), UNIQUE (workspace_id,brand_id,id),
    UNIQUE (workspace_id,id,source_authorization_id,source_id,mode,contract_id,schema_sha256),
    FOREIGN KEY (workspace_id,source_authorization_id,source_id,mode) REFERENCES source_authorizations(workspace_id,id,source_id,mode),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (source_id,mode,contract_id,schema_sha256) REFERENCES feature_contracts(source_id,mode,contract_id,schema_sha256),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,opportunity_id) REFERENCES opportunities(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,subscription_id) REFERENCES subscriptions(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,benchmark_record_id,source_authorization_id,source_id,mode) REFERENCES benchmark_records(workspace_id,id,source_authorization_id,source_id,mode),
    CHECK (observed_through <= cutoff_at),
    CHECK ((mode='benchmark' AND brand_id IS NULL AND benchmark_record_id IS NOT NULL AND account_id IS NULL AND opportunity_id IS NULL AND subscription_id IS NULL)
        OR (mode='operational' AND brand_id IS NOT NULL AND account_id IS NOT NULL AND benchmark_record_id IS NULL))
);
CREATE TABLE model_versions (
    workspace_id uuid NOT NULL, id uuid NOT NULL DEFAULT gen_random_uuid(), brand_id uuid,
    source_authorization_id uuid NOT NULL, source_id nonempty_text NOT NULL, mode text NOT NULL,
    contract_id nonempty_text NOT NULL, schema_sha256 sha256_hex NOT NULL,
    registry_model_id nonempty_text NOT NULL, model_version nonempty_text NOT NULL,
    status text NOT NULL CHECK (status IN ('registered','approved','revoked')),
    artifact_sha256 sha256_hex NOT NULL, evaluation_sha256 sha256_hex NOT NULL,
    evaluation_ref nonempty_text NOT NULL, training_manifest_ref nonempty_text NOT NULL,
    trained_at timestamptz NOT NULL,
    PRIMARY KEY (workspace_id,id), UNIQUE (workspace_id,brand_id,id),
    UNIQUE (workspace_id,registry_model_id,model_version),
    UNIQUE (workspace_id,id,source_authorization_id,source_id,mode,contract_id,schema_sha256),
    FOREIGN KEY (workspace_id,source_authorization_id,source_id,mode) REFERENCES source_authorizations(workspace_id,id,source_id,mode),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (source_id,mode,contract_id,schema_sha256) REFERENCES feature_contracts(source_id,mode,contract_id,schema_sha256),
    CHECK ((mode='benchmark' AND brand_id IS NULL) OR (mode='operational' AND brand_id IS NOT NULL))
);
CREATE TABLE predictions (
    workspace_id uuid NOT NULL, id uuid NOT NULL DEFAULT gen_random_uuid(), brand_id uuid,
    source_authorization_id uuid NOT NULL, source_id nonempty_text NOT NULL, mode text NOT NULL,
    contract_id nonempty_text NOT NULL, schema_sha256 sha256_hex NOT NULL,
    snapshot_id uuid NOT NULL, model_version_id uuid NOT NULL,
    target_name nonempty_text NOT NULL, result jsonb NOT NULL CHECK (jsonb_typeof(result)='object'),
    probability numeric(12,10) CHECK (probability BETWEEN 0 AND 1),
    explanation jsonb CHECK (explanation IS NULL OR jsonb_typeof(explanation)='object'), predicted_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,id), UNIQUE (workspace_id,brand_id,id),
    UNIQUE (workspace_id,snapshot_id,model_version_id),
    FOREIGN KEY (workspace_id,snapshot_id,source_authorization_id,source_id,mode,contract_id,schema_sha256)
        REFERENCES feature_snapshots(workspace_id,id,source_authorization_id,source_id,mode,contract_id,schema_sha256),
    FOREIGN KEY (workspace_id,model_version_id,source_authorization_id,source_id,mode,contract_id,schema_sha256)
        REFERENCES model_versions(workspace_id,id,source_authorization_id,source_id,mode,contract_id,schema_sha256),
    FOREIGN KEY (workspace_id,brand_id,snapshot_id) REFERENCES feature_snapshots(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,model_version_id) REFERENCES model_versions(workspace_id,brand_id,id),
    CHECK ((mode='benchmark' AND brand_id IS NULL) OR (mode='operational' AND brand_id IS NOT NULL))
);
CREATE TABLE intent_observations (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), account_id uuid NOT NULL, contact_id uuid,
    event_id uuid NOT NULL, prediction_id uuid, method text NOT NULL CHECK (method IN ('human','rule','model')),
    label nonempty_text NOT NULL, confidence numeric(12,10) CHECK (confidence BETWEEN 0 AND 1), observed_at timestamptz NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id) REFERENCES accounts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,account_id,contact_id) REFERENCES contacts(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,event_id) REFERENCES activity_events(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,prediction_id) REFERENCES predictions(workspace_id,brand_id,id),
    CHECK ((method='model') = (prediction_id IS NOT NULL))
);
CREATE TABLE health_alerts (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), subscription_id uuid NOT NULL, prediction_id uuid NOT NULL,
    state text NOT NULL CHECK (state IN ('open','reviewed','resolved')), created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,subscription_id,prediction_id),
    FOREIGN KEY (workspace_id,brand_id,subscription_id) REFERENCES subscriptions(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,prediction_id) REFERENCES predictions(workspace_id,brand_id,id)
);
CREATE TABLE forecast_points (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), prediction_id uuid NOT NULL,
    period_start date NOT NULL, period_end date NOT NULL, metric nonempty_text NOT NULL,
    currency currency_code, estimate numeric NOT NULL, lower_bound numeric, upper_bound numeric,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,prediction_id,period_start,period_end,metric),
    FOREIGN KEY (workspace_id,brand_id,prediction_id) REFERENCES predictions(workspace_id,brand_id,id),
    CHECK (period_end >= period_start),
    CHECK ((lower_bound IS NULL) = (upper_bound IS NULL)),
    CHECK (lower_bound IS NULL OR (lower_bound <= estimate AND estimate <= upper_bound))
);

-- Channel permissions are factual append-only evidence plus a current pointer.
CREATE TABLE permission_events (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), contact_id uuid NOT NULL,
    source_authorization_id uuid NOT NULL,
    channel text NOT NULL CHECK (channel IN ('email','linkedin','whatsapp','call')),
    state text NOT NULL CHECK (state IN ('eligible','unknown','suppressed','revoked')),
    evidence_ref nonempty_text NOT NULL, occurred_at timestamptz NOT NULL, expires_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,contact_id,channel,id,state),
    FOREIGN KEY (workspace_id,brand_id,contact_id) REFERENCES contacts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    CHECK (expires_at IS NULL OR expires_at > occurred_at)
);
CREATE TABLE channel_permissions (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL, contact_id uuid NOT NULL,
    channel text NOT NULL, current_event_id uuid NOT NULL, state text NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,contact_id,channel),
    FOREIGN KEY (workspace_id,brand_id,contact_id,channel,current_event_id,state) REFERENCES permission_events(workspace_id,brand_id,contact_id,channel,id,state)
);
CREATE TABLE outreach_drafts (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), draft_group uuid NOT NULL, revision integer NOT NULL CHECK (revision > 0),
    contact_id uuid NOT NULL, campaign_id uuid, channel text NOT NULL CHECK (channel IN ('email','linkedin','whatsapp','call')),
    body nonempty_text NOT NULL, supporting_evidence_ref nonempty_text NOT NULL,
    author_kind text NOT NULL CHECK (author_kind IN ('human','ai')), generator_ref text,
    created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,draft_group,revision),
    UNIQUE (workspace_id,brand_id,id,contact_id,channel),
    FOREIGN KEY (workspace_id,brand_id,contact_id) REFERENCES contacts(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,campaign_id) REFERENCES campaigns(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,created_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK (author_kind <> 'ai' OR generator_ref IS NOT NULL)
);
CREATE TABLE outreach_reviews (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), draft_id uuid NOT NULL, contact_id uuid NOT NULL, channel text NOT NULL,
    decision text NOT NULL CHECK (decision IN ('approved','rejected')), reviewer_id uuid NOT NULL,
    reviewed_at timestamptz NOT NULL DEFAULT now(), reason nonempty_text NOT NULL,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,draft_id),
    UNIQUE (workspace_id,brand_id,id,draft_id,contact_id,channel,decision),
    FOREIGN KEY (workspace_id,brand_id,draft_id,contact_id,channel) REFERENCES outreach_drafts(workspace_id,brand_id,id,contact_id,channel),
    FOREIGN KEY (workspace_id,reviewer_id) REFERENCES workspace_members(workspace_id,user_id)
);
CREATE TABLE outreach_dispatches (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), draft_id uuid NOT NULL, contact_id uuid NOT NULL, channel text NOT NULL,
    review_id uuid NOT NULL, approval_status text NOT NULL DEFAULT 'approved' CHECK (approval_status='approved'),
    permission_event_id uuid NOT NULL, permission_state text NOT NULL DEFAULT 'eligible' CHECK (permission_state='eligible'),
    delivery_mode text NOT NULL CHECK (delivery_mode IN ('manual','provider')),
    connection_id uuid, external_message_id text,
    state text NOT NULL DEFAULT 'queued' CHECK (state IN ('queued','sending','sent','failed','cancelled')),
    idempotency_key nonempty_text NOT NULL, requested_by uuid NOT NULL, sent_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,idempotency_key),
    UNIQUE (workspace_id,brand_id,draft_id),
    UNIQUE (workspace_id,brand_id,connection_id,external_message_id),
    FOREIGN KEY (workspace_id,brand_id,review_id,draft_id,contact_id,channel,approval_status) REFERENCES outreach_reviews(workspace_id,brand_id,id,draft_id,contact_id,channel,decision),
    FOREIGN KEY (workspace_id,brand_id,contact_id,channel,permission_event_id,permission_state) REFERENCES permission_events(workspace_id,brand_id,contact_id,channel,id,state),
    FOREIGN KEY (workspace_id,brand_id,connection_id) REFERENCES integration_connections(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,requested_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK ((delivery_mode='provider') = (connection_id IS NOT NULL)),
    CHECK ((state='sent') = (sent_at IS NOT NULL)),
    CHECK (state<>'sent' OR delivery_mode='manual' OR external_message_id IS NOT NULL)
);

-- Workflow Studio: versioned editable definitions, reviewed release and auditable execution.
CREATE TABLE workflow_versions (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), workflow_key uuid NOT NULL, version integer NOT NULL CHECK (version > 0),
    name nonempty_text NOT NULL, schema_version nonempty_text NOT NULL,
    graph jsonb NOT NULL CHECK (jsonb_typeof(graph)='object'), graph_sha256 sha256_hex NOT NULL,
    created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,workflow_key,version),
    FOREIGN KEY (workspace_id,brand_id) REFERENCES brands(workspace_id,id),
    FOREIGN KEY (workspace_id,created_by) REFERENCES workspace_members(workspace_id,user_id)
);
CREATE TABLE workflow_releases (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), version_id uuid NOT NULL,
    decision text NOT NULL CHECK (decision IN ('approved','rejected')), reviewer_id uuid NOT NULL, reviewed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,version_id),
    UNIQUE (workspace_id,brand_id,id,version_id,decision),
    FOREIGN KEY (workspace_id,brand_id,version_id) REFERENCES workflow_versions(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,reviewer_id) REFERENCES workspace_members(workspace_id,user_id)
);
CREATE TABLE workflow_runs (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), version_id uuid NOT NULL,
    release_id uuid, release_decision text NOT NULL DEFAULT 'approved' CHECK (release_decision='approved'),
    run_mode text NOT NULL CHECK (run_mode IN ('dry_run','live')),
    state text NOT NULL CHECK (state IN ('queued','running','completed','failed','cancelled')),
    trigger_event_id uuid NOT NULL, idempotency_key nonempty_text NOT NULL, requested_by uuid NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,id,run_mode),
    UNIQUE (workspace_id,brand_id,idempotency_key),
    FOREIGN KEY (workspace_id,brand_id,version_id) REFERENCES workflow_versions(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,release_id,version_id,release_decision) REFERENCES workflow_releases(workspace_id,brand_id,id,version_id,decision),
    FOREIGN KEY (workspace_id,brand_id,trigger_event_id) REFERENCES activity_events(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,requested_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK (run_mode='dry_run' OR release_id IS NOT NULL),
    CHECK (finished_at IS NULL OR finished_at >= created_at),
    CHECK ((state IN ('completed','failed','cancelled')) = (finished_at IS NOT NULL))
);
CREATE TABLE workflow_steps (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    run_id uuid NOT NULL, run_mode text NOT NULL,
    node_key nonempty_text NOT NULL, attempt integer NOT NULL CHECK (attempt > 0),
    operation nonempty_text NOT NULL, side_effect boolean NOT NULL,
    dispatch_id uuid, outcome jsonb NOT NULL CHECK (jsonb_typeof(outcome)='object'),
    recorded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,brand_id,run_id,node_key,attempt),
    FOREIGN KEY (workspace_id,brand_id,run_id,run_mode) REFERENCES workflow_runs(workspace_id,brand_id,id,run_mode),
    FOREIGN KEY (workspace_id,brand_id,dispatch_id) REFERENCES outreach_dispatches(workspace_id,brand_id,id),
    CHECK (run_mode='live' OR (NOT side_effect AND dispatch_id IS NULL)),
    CHECK (dispatch_id IS NULL OR side_effect)
);
CREATE TABLE audit_events (
    workspace_id uuid NOT NULL, id uuid NOT NULL DEFAULT gen_random_uuid(), brand_id uuid,
    actor_id uuid NOT NULL, action nonempty_text NOT NULL, entity_type nonempty_text NOT NULL,
    entity_ref nonempty_text NOT NULL, details jsonb NOT NULL CHECK (jsonb_typeof(details)='object'),
    occurred_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,id),
    FOREIGN KEY (workspace_id,actor_id) REFERENCES workspace_members(workspace_id,user_id),
    FOREIGN KEY (workspace_id,brand_id) REFERENCES brands(workspace_id,id)
);

-- Versioned routing configuration and AI output provenance.
CREATE TABLE routing_rules (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), rule_key uuid NOT NULL,
    version integer NOT NULL CHECK (version > 0), market nonempty_text NOT NULL,
    acquisition_type text NOT NULL CHECK (acquisition_type IN ('direct','partner','any')),
    team text NOT NULL CHECK (team IN ('sales','partnerships')),
    assigned_to uuid NOT NULL, priority integer NOT NULL CHECK (priority >= 0),
    sla_minutes integer NOT NULL CHECK (sla_minutes > 0), active boolean NOT NULL DEFAULT true,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,rule_key,version),
    UNIQUE (workspace_id,brand_id,id,team,assigned_to),
    FOREIGN KEY (workspace_id,brand_id) REFERENCES brands(workspace_id,id),
    FOREIGN KEY (workspace_id,assigned_to) REFERENCES workspace_members(workspace_id,user_id)
);
CREATE UNIQUE INDEX one_active_route_priority ON routing_rules(workspace_id,brand_id,market,acquisition_type,priority) WHERE active;
ALTER TABLE handoffs ADD COLUMN routing_rule_id uuid;
ALTER TABLE handoffs ADD FOREIGN KEY (workspace_id,brand_id,routing_rule_id,team,assigned_to)
    REFERENCES routing_rules(workspace_id,brand_id,id,team,assigned_to);
CREATE TABLE ai_runs (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), source_authorization_id uuid NOT NULL,
    purpose text NOT NULL CHECK (purpose IN ('assistant','icp','outreach','workflow','retention','campaign_optimization')),
    request_key nonempty_text NOT NULL, provider nonempty_text NOT NULL, model_ref nonempty_text NOT NULL,
    input_evidence_ref nonempty_text NOT NULL, output_ref text, output_sha256 sha256_hex,
    status text NOT NULL CHECK (status IN ('queued','completed','failed')),
    requested_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), finished_at timestamptz,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,request_key),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,requested_by) REFERENCES workspace_members(workspace_id,user_id),
    CHECK ((output_ref IS NULL) = (output_sha256 IS NULL)),
    CHECK (status<>'completed' OR output_ref IS NOT NULL),
    CHECK ((status IN ('completed','failed')) = (finished_at IS NOT NULL)),
    CHECK (finished_at IS NULL OR finished_at>=created_at)
);
ALTER TABLE outreach_drafts ADD COLUMN ai_run_id uuid;
ALTER TABLE outreach_drafts ADD FOREIGN KEY (workspace_id,brand_id,ai_run_id) REFERENCES ai_runs(workspace_id,brand_id,id);
ALTER TABLE outreach_drafts ADD CHECK ((author_kind='ai') = (ai_run_id IS NOT NULL));
ALTER TABLE icp_versions ADD COLUMN ai_run_id uuid;
ALTER TABLE icp_versions ADD FOREIGN KEY (workspace_id,brand_id,ai_run_id) REFERENCES ai_runs(workspace_id,brand_id,id);
ALTER TABLE workflow_versions ADD COLUMN ai_run_id uuid;
ALTER TABLE workflow_versions ADD FOREIGN KEY (workspace_id,brand_id,ai_run_id) REFERENCES ai_runs(workspace_id,brand_id,id);

-- Additional composite integrity rules for the structures declared above.
ALTER TABLE import_jobs ADD UNIQUE (workspace_id,id,source_authorization_id,source_id,mode,file_id,file_sha256);
ALTER TABLE benchmark_records ADD FOREIGN KEY (workspace_id,import_job_id,source_authorization_id,source_id,mode,file_id,file_sha256)
    REFERENCES import_jobs(workspace_id,id,source_authorization_id,source_id,mode,file_id,file_sha256);
ALTER TABLE provider_events ADD UNIQUE (workspace_id,brand_id,connection_id,id);
ALTER TABLE outreach_dispatches ADD COLUMN provider_event_id uuid;
ALTER TABLE outreach_dispatches ADD FOREIGN KEY (workspace_id,brand_id,connection_id,provider_event_id)
    REFERENCES provider_events(workspace_id,brand_id,connection_id,id);
ALTER TABLE outreach_dispatches ADD CHECK (provider_event_id IS NULL OR (state='sent' AND delivery_mode='provider'));
ALTER TABLE outreach_dispatches ADD CHECK (state<>'sent' OR delivery_mode='manual' OR provider_event_id IS NOT NULL);
ALTER TABLE activity_events ADD UNIQUE (workspace_id,brand_id,account_id,id);
ALTER TABLE intent_observations ADD FOREIGN KEY (workspace_id,brand_id,account_id,event_id) REFERENCES activity_events(workspace_id,brand_id,account_id,id);
ALTER TABLE stage_history ADD UNIQUE (workspace_id,brand_id,opportunity_id,id);
ALTER TABLE opportunities ADD COLUMN current_transition_id uuid;
ALTER TABLE opportunities ADD FOREIGN KEY (workspace_id,brand_id,id,current_transition_id)
    REFERENCES stage_history(workspace_id,brand_id,opportunity_id,id);

-- Request context. Only the trusted backend may set these transaction-local parameters.
-- Identity/access directory tables are private: runtime receives no grants on them.
CREATE FUNCTION active_workspace() RETURNS uuid LANGUAGE sql STABLE
    SET search_path = pg_catalog, stp AS $$ SELECT nullif(current_setting('stp.workspace_id', true),'')::uuid $$;
CREATE FUNCTION active_actor() RETURNS uuid LANGUAGE sql STABLE
    SET search_path = pg_catalog, stp AS $$ SELECT nullif(current_setting('stp.actor_id', true),'')::uuid $$;
CREATE FUNCTION workspace_role(w uuid) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog, stp AS $$
    SELECT m.role FROM stp.workspace_members m
    WHERE m.workspace_id=w AND w=stp.active_workspace() AND m.user_id=stp.active_actor() AND m.active
$$;
CREATE FUNCTION can_read_brand(w uuid, b uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog, stp AS $$
    SELECT coalesce(stp.workspace_role(w) IS NOT NULL AND
        (stp.workspace_role(w) IN ('owner','admin') OR EXISTS (
            SELECT 1 FROM stp.brand_members m WHERE m.workspace_id=w AND m.brand_id=b AND m.user_id=stp.active_actor()
        )),false)
$$;
CREATE FUNCTION can_write_brand(w uuid, b uuid) RETURNS boolean LANGUAGE sql STABLE
    SET search_path = pg_catalog, stp AS $$
    SELECT stp.can_read_brand(w,b) AND coalesce(stp.workspace_role(w) IN ('owner','admin','marketing','sales','partnerships','revops','service'),false)
$$;
CREATE FUNCTION can_review_brand(w uuid, b uuid) RETURNS boolean LANGUAGE sql STABLE
    SET search_path = pg_catalog, stp AS $$
    SELECT stp.can_read_brand(w,b) AND coalesce(stp.workspace_role(w) IN ('owner','admin','marketing','sales','partnerships','revops'),false)
$$;
CREATE FUNCTION can_read_scope(w uuid,b uuid) RETURNS boolean LANGUAGE sql STABLE
    SET search_path = pg_catalog, stp AS $$
    SELECT CASE WHEN b IS NULL THEN stp.workspace_role(w) IS NOT NULL ELSE stp.can_read_brand(w,b) END
$$;
CREATE FUNCTION can_write_scope(w uuid,b uuid) RETURNS boolean LANGUAGE sql STABLE
    SET search_path = pg_catalog, stp AS $$
    SELECT CASE WHEN b IS NULL THEN coalesce(stp.workspace_role(w)='service',false) ELSE stp.can_write_brand(w,b) END
$$;

-- Source/contract approval and provenance enforcement. Authorization grants are owner-managed.
CREATE FUNCTION require_approved_authorization() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, stp AS $$
BEGIN
    IF NEW.status='active' AND NOT EXISTS (SELECT 1 FROM stp.source_catalog c
            WHERE c.source_id=NEW.source_id AND c.mode=NEW.mode AND c.context_key=NEW.context_key AND c.eligibility='approved') THEN
        RAISE EXCEPTION 'Source is not approved for this authorization' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER approved_authorization BEFORE INSERT OR UPDATE OF status,source_id,mode,context_key ON source_authorizations
    FOR EACH ROW EXECUTE FUNCTION require_approved_authorization();
CREATE FUNCTION require_active_source() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, stp AS $$
BEGIN
    PERFORM 1 FROM stp.source_authorizations a JOIN stp.source_catalog c ON (c.source_id,c.mode)=(a.source_id,a.mode)
    WHERE (a.workspace_id,a.id)=(NEW.workspace_id,NEW.source_authorization_id)
      AND a.status='active' AND c.eligibility='approved'
      AND a.valid_from <= clock_timestamp() AND (a.valid_until IS NULL OR a.valid_until > clock_timestamp())
    FOR SHARE OF a,c;
    IF NOT FOUND THEN RAISE EXCEPTION 'Source authorization unavailable, expired or revoked' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
DO $$ DECLARE t text; BEGIN
    FOREACH t IN ARRAY ARRAY['integration_connections','import_jobs','benchmark_records','accounts','contacts','partners',
        'campaigns','touchpoints','activity_events','provider_events','subscriptions','subscription_events','revenue_events',
        'campaign_spend','feature_snapshots','model_versions','predictions','permission_events','ai_runs'] LOOP
        EXECUTE format('CREATE TRIGGER active_source BEFORE INSERT OR UPDATE OF source_authorization_id ON stp.%I FOR EACH ROW EXECUTE FUNCTION stp.require_active_source()',t);
    END LOOP;
END $$;
CREATE FUNCTION require_enabled_contract() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, stp AS $$
BEGIN
    IF TG_TABLE_NAME='model_versions' AND TG_OP='UPDATE' THEN
        IF NEW.status='revoked' THEN RETURN NEW; END IF;
    END IF;
    PERFORM 1 FROM stp.feature_contracts c WHERE (c.source_id,c.mode,c.contract_id,c.schema_sha256) =
        (NEW.source_id,NEW.mode,NEW.contract_id,NEW.schema_sha256) AND c.status='enabled' FOR SHARE;
    IF NOT FOUND THEN RAISE EXCEPTION 'Feature contract not enabled' USING ERRCODE='23514'; END IF;
    IF TG_TABLE_NAME='feature_snapshots' THEN
        IF NOT EXISTS (SELECT 1 FROM stp.feature_contracts c WHERE (c.source_id,c.mode,c.contract_id,c.schema_sha256) =
          (NEW.source_id,NEW.mode,NEW.contract_id,NEW.schema_sha256) AND
          (SELECT array_agg(k ORDER BY k) FROM jsonb_object_keys(NEW.feature_values) k)=
          (SELECT array_agg(v ORDER BY v) FROM jsonb_array_elements_text(c.features) v)) THEN
            RAISE EXCEPTION 'Snapshot fields differ from approved feature contract' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER eligible_feature_contract BEFORE INSERT ON feature_snapshots FOR EACH ROW EXECUTE FUNCTION require_enabled_contract();
CREATE TRIGGER eligible_model_contract BEFORE INSERT OR UPDATE OF status ON model_versions FOR EACH ROW EXECUTE FUNCTION require_enabled_contract();
CREATE TRIGGER eligible_prediction_contract BEFORE INSERT ON predictions FOR EACH ROW EXECUTE FUNCTION require_enabled_contract();
CREATE FUNCTION contract_target(s text,m text,c text,h text) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER
    SET search_path = pg_catalog, stp AS $$
    SELECT target_name FROM stp.feature_contracts WHERE (source_id,mode,contract_id,schema_sha256)=(s,m,c,h) AND status='enabled'
$$;
CREATE FUNCTION require_approved_prediction_model() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, stp AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM stp.model_versions m WHERE m.workspace_id=NEW.workspace_id AND m.id=NEW.model_version_id AND m.status='approved') THEN
        RAISE EXCEPTION 'Model version not approved' USING ERRCODE='23514';
    END IF;
    IF NEW.target_name IS DISTINCT FROM stp.contract_target(NEW.source_id,NEW.mode,NEW.contract_id,NEW.schema_sha256) THEN
        RAISE EXCEPTION 'Prediction target differs from feature contract' USING ERRCODE='23514';
    END IF;
    IF NOT EXISTS (SELECT 1 FROM stp.feature_snapshots s WHERE s.workspace_id=NEW.workspace_id AND s.id=NEW.snapshot_id AND s.cutoff_at<=NEW.predicted_at) THEN
        RAISE EXCEPTION 'Prediction predates feature cutoff' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER approved_model_prediction BEFORE INSERT ON predictions FOR EACH ROW EXECUTE FUNCTION require_approved_prediction_model();
CREATE FUNCTION validate_prediction_subject() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, stp AS $$
BEGIN
    IF TG_TABLE_NAME='health_alerts' THEN
        IF NOT EXISTS (SELECT 1 FROM stp.predictions p JOIN stp.feature_snapshots s ON (s.workspace_id,s.id)=(p.workspace_id,p.snapshot_id)
                WHERE (p.workspace_id,p.brand_id,p.id)=(NEW.workspace_id,NEW.brand_id,NEW.prediction_id) AND s.subscription_id=NEW.subscription_id) THEN
            RAISE EXCEPTION 'Health prediction does not refer to this subscription' USING ERRCODE='23514';
        END IF;
    ELSIF NEW.prediction_id IS NOT NULL THEN
        IF NOT EXISTS (SELECT 1 FROM stp.predictions p JOIN stp.feature_snapshots s ON (s.workspace_id,s.id)=(p.workspace_id,p.snapshot_id)
                WHERE (p.workspace_id,p.brand_id,p.id)=(NEW.workspace_id,NEW.brand_id,NEW.prediction_id) AND s.account_id=NEW.account_id) THEN
            RAISE EXCEPTION 'Intent prediction does not refer to this account' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER health_subject BEFORE INSERT ON health_alerts FOR EACH ROW EXECUTE FUNCTION validate_prediction_subject();
CREATE TRIGGER intent_subject BEFORE INSERT ON intent_observations FOR EACH ROW EXECUTE FUNCTION validate_prediction_subject();

-- An assigned owner must actually have access to the target brand.
CREATE FUNCTION guard_assignment() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, stp AS $$
DECLARE assignee uuid; assigned_role text;
BEGIN
    IF TG_TABLE_NAME='opportunities' THEN assignee:=NEW.owner_id; ELSE assignee:=NEW.assigned_to; END IF;
    IF assignee IS NULL THEN RETURN NEW; END IF;
    SELECT m.role INTO assigned_role FROM stp.workspace_members m
    WHERE m.workspace_id=NEW.workspace_id AND m.user_id=assignee AND m.active AND
      (m.role IN ('owner','admin') OR EXISTS (SELECT 1 FROM stp.brand_members b WHERE (b.workspace_id,b.brand_id,b.user_id)=(NEW.workspace_id,NEW.brand_id,assignee)));
    IF assigned_role IS NULL OR assigned_role IN ('viewer','analyst') THEN
        RAISE EXCEPTION 'Assigned owner lacks active write access to this brand' USING ERRCODE='23514';
    END IF;
    IF TG_TABLE_NAME IN ('routing_rules','handoffs') THEN
        IF assigned_role NOT IN ('owner','admin',NEW.team) THEN
            RAISE EXCEPTION 'Handoff assignee must belong to the assigned team or be its administrator' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER opportunity_assignment BEFORE INSERT OR UPDATE OF owner_id ON opportunities FOR EACH ROW EXECUTE FUNCTION guard_assignment();
CREATE TRIGGER task_assignment BEFORE INSERT OR UPDATE OF assigned_to ON tasks FOR EACH ROW EXECUTE FUNCTION guard_assignment();
CREATE TRIGGER route_assignment BEFORE INSERT OR UPDATE OF assigned_to,team ON routing_rules FOR EACH ROW EXECUTE FUNCTION guard_assignment();
CREATE TRIGGER handoff_assignment BEFORE INSERT OR UPDATE OF assigned_to,team ON handoffs FOR EACH ROW EXECUTE FUNCTION guard_assignment();
CREATE FUNCTION guard_handoff_decision() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,stp AS $$
BEGIN
    IF TG_OP='INSERT' THEN
        IF NEW.state<>'open' THEN RAISE EXCEPTION 'Handoff starts open' USING ERRCODE='23514'; END IF;
    ELSIF OLD.state<>'open' AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'Completed handoff evidence is immutable' USING ERRCODE='23514';
    ELSIF NEW.state<>OLD.state THEN
        IF NEW.decided_by IS DISTINCT FROM stp.active_actor() OR (NEW.decided_by<>OLD.assigned_to AND coalesce(stp.workspace_role(NEW.workspace_id),'') NOT IN ('owner','admin')) THEN
            RAISE EXCEPTION 'Handoff decision requires the assigned owner or workspace administrator' USING ERRCODE='23514';
        END IF;
        IF NEW.decided_by<>OLD.assigned_to AND NEW.decision_reason IS NULL THEN
            RAISE EXCEPTION 'Administrator handoff decision requires a reason' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER handoff_decision BEFORE INSERT OR UPDATE ON handoffs FOR EACH ROW EXECUTE FUNCTION guard_handoff_decision();

-- Immutable ownership/source dimensions, attribution and recorded lifecycle changes.
CREATE FUNCTION immutable_scope() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, stp AS $$
BEGIN
    IF to_jsonb(OLD)->'workspace_id' IS DISTINCT FROM to_jsonb(NEW)->'workspace_id' OR
       to_jsonb(OLD)->'brand_id' IS DISTINCT FROM to_jsonb(NEW)->'brand_id' OR
       to_jsonb(OLD)->'id' IS DISTINCT FROM to_jsonb(NEW)->'id' OR
       to_jsonb(OLD)->'mode' IS DISTINCT FROM to_jsonb(NEW)->'mode' OR
       to_jsonb(OLD)->'source_authorization_id' IS DISTINCT FROM to_jsonb(NEW)->'source_authorization_id' THEN
        RAISE EXCEPTION 'Entity scope and source provenance are immutable' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE FUNCTION require_lifecycle_transition() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, stp AS $$
BEGIN
    IF NEW.first_touch_id IS DISTINCT FROM OLD.first_touch_id OR NEW.account_id IS DISTINCT FROM OLD.account_id THEN
        RAISE EXCEPTION 'Original attribution and account are immutable' USING ERRCODE='23514';
    END IF;
    IF NEW.stage_id IS DISTINCT FROM OLD.stage_id THEN
        IF NEW.current_transition_id IS NULL OR NEW.current_transition_id IS NOT DISTINCT FROM OLD.current_transition_id OR NOT EXISTS (
            SELECT 1 FROM stp.stage_history h LEFT JOIN stp.stage_history previous ON (previous.workspace_id,previous.brand_id,previous.id)=(OLD.workspace_id,OLD.brand_id,OLD.current_transition_id)
            WHERE (h.workspace_id,h.brand_id,h.opportunity_id,h.id)=(OLD.workspace_id,OLD.brand_id,OLD.id,NEW.current_transition_id)
              AND h.previous_stage_id=OLD.stage_id AND h.next_stage_id=NEW.stage_id
              AND h.changed_at>=OLD.created_at AND (previous.id IS NULL OR h.changed_at>previous.changed_at)
        ) THEN RAISE EXCEPTION 'Stage transition requires matching new history event' USING ERRCODE='23514'; END IF;
    ELSIF NEW.current_transition_id IS DISTINCT FROM OLD.current_transition_id THEN
        RAISE EXCEPTION 'Cannot replace transition without stage change' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER lifecycle_history_required BEFORE UPDATE ON opportunities FOR EACH ROW EXECUTE FUNCTION require_lifecycle_transition();
CREATE FUNCTION enforce_attribution_limit() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, stp AS $$
DECLARE credit numeric;
BEGIN
    -- Serialize concurrent credit assignments on the same business outcome.
    PERFORM 1 FROM stp.opportunities WHERE (workspace_id,brand_id,id)=(NEW.workspace_id,NEW.brand_id,NEW.opportunity_id) FOR UPDATE;
    SELECT coalesce(sum(credit_fraction),0) INTO credit FROM stp.attribution_allocations
    WHERE (workspace_id,brand_id,opportunity_id,method,version)=(NEW.workspace_id,NEW.brand_id,NEW.opportunity_id,NEW.method,NEW.version);
    IF credit+NEW.credit_fraction>1 THEN RAISE EXCEPTION 'Attribution credit exceeds one' USING ERRCODE='23514'; END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER attribution_limit BEFORE INSERT ON attribution_allocations FOR EACH ROW EXECUTE FUNCTION enforce_attribution_limit();
CREATE FUNCTION permission_pointer_forward() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, stp AS $$
DECLARE prev_time timestamptz; next_time timestamptz;
BEGIN
    IF (NEW.contact_id,NEW.channel) IS DISTINCT FROM (OLD.contact_id,OLD.channel) THEN
        RAISE EXCEPTION 'Permission subject is immutable' USING ERRCODE='23514';
    END IF;
    SELECT occurred_at INTO prev_time FROM stp.permission_events WHERE (workspace_id,brand_id,id)=(OLD.workspace_id,OLD.brand_id,OLD.current_event_id);
    SELECT occurred_at INTO next_time FROM stp.permission_events WHERE (workspace_id,brand_id,id)=(NEW.workspace_id,NEW.brand_id,NEW.current_event_id);
    IF next_time IS NULL OR next_time<prev_time OR (next_time=prev_time AND NEW.current_event_id<>OLD.current_event_id) THEN
        RAISE EXCEPTION 'Permission event must advance in time' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER forward_permission BEFORE UPDATE ON channel_permissions FOR EACH ROW EXECUTE FUNCTION permission_pointer_forward();
CREATE FUNCTION permitted_provider_source(w uuid,b uuid,auth_id uuid) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER
    SET search_path = pg_catalog, stp AS $$
BEGIN
    IF NOT stp.can_write_brand(w,b) THEN RETURN false; END IF;
    PERFORM 1 FROM stp.source_authorizations a JOIN stp.source_catalog c ON (c.source_id,c.mode)=(a.source_id,a.mode)
    WHERE (a.workspace_id,a.brand_id,a.id)=(w,b,auth_id) AND a.status='active' AND c.eligibility='approved' AND a.valid_from<=clock_timestamp()
      AND (a.valid_until IS NULL OR a.valid_until>clock_timestamp()) FOR SHARE OF a,c;
    RETURN FOUND;
END $$;
CREATE FUNCTION guard_dispatch() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, stp AS $$
BEGIN
    IF TG_OP='INSERT' AND NEW.state<>'queued' THEN
        RAISE EXCEPTION 'Dispatch starts queued' USING ERRCODE='23514';
    ELSIF TG_OP='UPDATE' THEN
        IF (NEW.draft_id,NEW.contact_id,NEW.channel,NEW.review_id,NEW.permission_event_id,NEW.delivery_mode,NEW.connection_id,NEW.idempotency_key,NEW.requested_by)
            IS DISTINCT FROM (OLD.draft_id,OLD.contact_id,OLD.channel,OLD.review_id,OLD.permission_event_id,OLD.delivery_mode,OLD.connection_id,OLD.idempotency_key,OLD.requested_by) THEN
            RAISE EXCEPTION 'Dispatch approval and identity are immutable' USING ERRCODE='23514';
        END IF;
        IF OLD.state IN ('sent','failed','cancelled') AND NEW IS DISTINCT FROM OLD THEN
            RAISE EXCEPTION 'Terminal dispatch evidence is immutable' USING ERRCODE='23514';
        END IF;
        IF NEW.state<>OLD.state AND NOT ((OLD.state='queued' AND NEW.state IN ('sending','cancelled')) OR
          (OLD.state='sending' AND NEW.state IN ('sent','failed','cancelled'))) THEN
            RAISE EXCEPTION 'Invalid dispatch state transition' USING ERRCODE='23514';
        END IF;
    END IF;
    IF NEW.state IN ('queued','sending') THEN
        PERFORM 1 FROM stp.channel_permissions p JOIN stp.permission_events e ON (e.workspace_id,e.brand_id,e.id)=(p.workspace_id,p.brand_id,p.current_event_id)
        WHERE (p.workspace_id,p.brand_id,p.contact_id,p.channel)=(NEW.workspace_id,NEW.brand_id,NEW.contact_id,NEW.channel)
         AND p.state='eligible' AND p.current_event_id=NEW.permission_event_id AND e.occurred_at<=clock_timestamp()
         AND (e.expires_at IS NULL OR e.expires_at>clock_timestamp()) FOR SHARE OF p;
        IF NOT FOUND THEN RAISE EXCEPTION 'Current channel permission is missing, changed or expired' USING ERRCODE='23514'; END IF;
        IF NEW.delivery_mode='provider' AND NOT EXISTS (SELECT 1 FROM stp.integration_connections c
              WHERE (c.workspace_id,c.brand_id,c.id)=(NEW.workspace_id,NEW.brand_id,NEW.connection_id) AND c.status='active' AND c.provider='lemlist' AND NEW.channel='email'
              AND stp.permitted_provider_source(c.workspace_id,c.brand_id,c.source_authorization_id)) THEN
            RAISE EXCEPTION 'No approved automated channel connection' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER dispatch_gate BEFORE INSERT OR UPDATE ON outreach_dispatches FOR EACH ROW EXECUTE FUNCTION guard_dispatch();

CREATE FUNCTION verify_ai_output() RETURNS trigger LANGUAGE plpgsql
    SET search_path = pg_catalog, stp AS $$
DECLARE required_purpose text;
BEGIN
    IF NEW.ai_run_id IS NULL THEN RETURN NEW; END IF;
    required_purpose := CASE TG_TABLE_NAME WHEN 'outreach_drafts' THEN 'outreach' WHEN 'icp_versions' THEN 'icp' ELSE 'workflow' END;
    IF NOT EXISTS (SELECT 1 FROM stp.ai_runs r WHERE (r.workspace_id,r.brand_id,r.id)=(NEW.workspace_id,NEW.brand_id,NEW.ai_run_id)
                   AND r.status='completed' AND r.purpose=required_purpose) THEN
        RAISE EXCEPTION 'Generated artifact requires a completed AI run of the matching purpose' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER ai_outreach_evidence BEFORE INSERT ON outreach_drafts FOR EACH ROW EXECUTE FUNCTION verify_ai_output();
CREATE TRIGGER ai_icp_evidence BEFORE INSERT ON icp_versions FOR EACH ROW EXECUTE FUNCTION verify_ai_output();
CREATE TRIGGER ai_workflow_evidence BEFORE INSERT ON workflow_versions FOR EACH ROW EXECUTE FUNCTION verify_ai_output();
CREATE FUNCTION immutable_ai_request() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,stp AS $$
BEGIN
    IF (NEW.purpose,NEW.request_key,NEW.provider,NEW.model_ref,NEW.input_evidence_ref,NEW.requested_by)
        IS DISTINCT FROM (OLD.purpose,OLD.request_key,OLD.provider,OLD.model_ref,OLD.input_evidence_ref,OLD.requested_by)
        OR (OLD.status IN ('completed','failed') AND NEW IS DISTINCT FROM OLD) THEN
        RAISE EXCEPTION 'AI request and terminal evidence are immutable' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER immutable_ai_evidence BEFORE UPDATE ON ai_runs FOR EACH ROW EXECUTE FUNCTION immutable_ai_request();

CREATE FUNCTION immutable_import_request() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,stp AS $$
BEGIN
    IF (NEW.source_id,NEW.origin,NEW.file_id,NEW.file_sha256,NEW.idempotency_key,NEW.initiated_by)
        IS DISTINCT FROM (OLD.source_id,OLD.origin,OLD.file_id,OLD.file_sha256,OLD.idempotency_key,OLD.initiated_by) THEN
        RAISE EXCEPTION 'Import origin, file and identity are immutable' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER immutable_import BEFORE UPDATE ON import_jobs FOR EACH ROW EXECUTE FUNCTION immutable_import_request();
CREATE FUNCTION immutable_workflow_run() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,stp AS $$
BEGIN
    IF (NEW.version_id,NEW.release_id,NEW.run_mode,NEW.trigger_event_id,NEW.idempotency_key,NEW.requested_by)
        IS DISTINCT FROM (OLD.version_id,OLD.release_id,OLD.run_mode,OLD.trigger_event_id,OLD.idempotency_key,OLD.requested_by) THEN
        RAISE EXCEPTION 'Workflow version, mode and execution identity are immutable' USING ERRCODE='23514';
    END IF;
    IF OLD.state IN ('completed','failed','cancelled') AND NEW IS DISTINCT FROM OLD THEN
        RAISE EXCEPTION 'Terminal workflow evidence is immutable' USING ERRCODE='23514';
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER immutable_run BEFORE UPDATE ON workflow_runs FOR EACH ROW EXECUTE FUNCTION immutable_workflow_run();

-- Privileges: all exposed business tables receive row-level policies. The private directory,
-- catalog, roles and contract approvals are maintained outside the runtime role.
REVOKE ALL ON ALL TABLES IN SCHEMA stp FROM PUBLIC;
REVOKE EXECUTE ON ALL FUNCTIONS IN SCHEMA stp FROM PUBLIC;
GRANT EXECUTE ON FUNCTION active_workspace(),active_actor(),workspace_role(uuid),can_read_brand(uuid,uuid),can_write_brand(uuid,uuid),can_review_brand(uuid,uuid),can_read_scope(uuid,uuid),can_write_scope(uuid,uuid),contract_target(text,text,text,text),permitted_provider_source(uuid,uuid,uuid) TO stp_runtime;
ALTER TABLE workspaces ENABLE ROW LEVEL SECURITY;
ALTER TABLE workspaces FORCE ROW LEVEL SECURITY;
CREATE POLICY workspace_read ON workspaces FOR SELECT TO stp_runtime USING (stp.workspace_role(id) IS NOT NULL);
GRANT SELECT ON workspaces TO stp_runtime;
ALTER TABLE brands ENABLE ROW LEVEL SECURITY;
ALTER TABLE brands FORCE ROW LEVEL SECURITY;
CREATE POLICY brands_read ON brands FOR SELECT TO stp_runtime USING (stp.can_read_brand(workspace_id,id));
GRANT SELECT ON brands TO stp_runtime;
-- Authorization is owner-managed. Owner bypass is intentionally retained for the trusted
-- security-definer authorization lookup, while runtime remains subject to SELECT-only RLS.
ALTER TABLE source_authorizations ENABLE ROW LEVEL SECURITY;
CREATE POLICY authorization_read ON source_authorizations FOR SELECT TO stp_runtime USING (stp.can_read_scope(workspace_id,brand_id));
GRANT SELECT ON source_authorizations TO stp_runtime;
DO $$ DECLARE t text; BEGIN
    FOREACH t IN ARRAY ARRAY['integration_connections','accounts','contacts','partners','campaigns','touchpoints','pipeline_stages',
        'opportunities','activity_events','stage_history','handoffs','tasks','provider_events','prospect_candidates','enrichment_evidence',
        'icp_versions','abm_targets','subscriptions','subscription_events','revenue_events','campaign_spend','attribution_allocations',
        'intent_observations','health_alerts','forecast_points','permission_events','channel_permissions','outreach_drafts','outreach_reviews',
        'outreach_dispatches','workflow_versions','workflow_releases','workflow_runs','workflow_steps','routing_rules','ai_runs'] LOOP
        EXECUTE format('ALTER TABLE stp.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('ALTER TABLE stp.%I FORCE ROW LEVEL SECURITY',t);
        EXECUTE format('CREATE POLICY brand_read ON stp.%I FOR SELECT TO stp_runtime USING (stp.can_read_brand(workspace_id,brand_id))',t);
        EXECUTE format('GRANT SELECT ON stp.%I TO stp_runtime',t);
    END LOOP;
    -- Operational editable state. Historical fact and audit tables stay append-only.
    FOREACH t IN ARRAY ARRAY['accounts','contacts','partners','campaigns','opportunities','handoffs','tasks','prospect_candidates','abm_targets',
        'subscriptions','health_alerts','channel_permissions','outreach_dispatches','workflow_runs','ai_runs'] LOOP
        EXECUTE format('CREATE POLICY brand_insert ON stp.%I FOR INSERT TO stp_runtime WITH CHECK (stp.can_write_brand(workspace_id,brand_id))',t);
        EXECUTE format('CREATE POLICY brand_update ON stp.%I FOR UPDATE TO stp_runtime USING (stp.can_write_brand(workspace_id,brand_id)) WITH CHECK (stp.can_write_brand(workspace_id,brand_id))',t);
        EXECUTE format('GRANT INSERT,UPDATE ON stp.%I TO stp_runtime',t);
        EXECUTE format('CREATE TRIGGER scope_immutable BEFORE UPDATE ON stp.%I FOR EACH ROW EXECUTE FUNCTION stp.immutable_scope()',t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['touchpoints','activity_events','stage_history','provider_events','enrichment_evidence','subscription_events','revenue_events',
        'campaign_spend','attribution_allocations','intent_observations','forecast_points','permission_events','outreach_drafts','workflow_versions','workflow_steps'] LOOP
        EXECUTE format('CREATE POLICY brand_append ON stp.%I FOR INSERT TO stp_runtime WITH CHECK (stp.can_write_brand(workspace_id,brand_id))',t);
        EXECUTE format('GRANT INSERT ON stp.%I TO stp_runtime',t);
    END LOOP;
    -- Integrations and pipeline setup remain owner/admin-managed and read-only to runtime.
    FOREACH t IN ARRAY ARRAY['import_jobs','feature_snapshots','model_versions','predictions'] LOOP
        EXECUTE format('ALTER TABLE stp.%I ENABLE ROW LEVEL SECURITY',t);
        EXECUTE format('ALTER TABLE stp.%I FORCE ROW LEVEL SECURITY',t);
        EXECUTE format('CREATE POLICY scope_read ON stp.%I FOR SELECT TO stp_runtime USING (stp.can_read_scope(workspace_id,brand_id))',t);
        EXECUTE format('GRANT SELECT ON stp.%I TO stp_runtime',t);
    END LOOP;
    FOREACH t IN ARRAY ARRAY['import_jobs','feature_snapshots','predictions'] LOOP
        EXECUTE format('CREATE POLICY scope_insert ON stp.%I FOR INSERT TO stp_runtime WITH CHECK (stp.can_write_scope(workspace_id,brand_id))',t);
        EXECUTE format('GRANT INSERT ON stp.%I TO stp_runtime',t);
    END LOOP;
END $$;
CREATE POLICY import_job_update ON import_jobs FOR UPDATE TO stp_runtime USING (stp.can_write_scope(workspace_id,brand_id)) WITH CHECK (stp.can_write_scope(workspace_id,brand_id));
GRANT UPDATE ON import_jobs TO stp_runtime;
CREATE TRIGGER import_scope_immutable BEFORE UPDATE ON import_jobs FOR EACH ROW EXECUTE FUNCTION immutable_scope();
ALTER TABLE import_rows ENABLE ROW LEVEL SECURITY;
ALTER TABLE import_rows FORCE ROW LEVEL SECURITY;
CREATE POLICY import_row_read ON import_rows FOR SELECT TO stp_runtime USING (EXISTS (SELECT 1 FROM stp.import_jobs j WHERE (j.workspace_id,j.id)=(import_rows.workspace_id,import_rows.job_id)));
CREATE POLICY import_row_insert ON import_rows FOR INSERT TO stp_runtime WITH CHECK (EXISTS (SELECT 1 FROM stp.import_jobs j WHERE (j.workspace_id,j.id)=(import_rows.workspace_id,import_rows.job_id) AND stp.can_write_scope(j.workspace_id,j.brand_id)));
GRANT SELECT,INSERT ON import_rows TO stp_runtime;
ALTER TABLE benchmark_records ENABLE ROW LEVEL SECURITY;
ALTER TABLE benchmark_records FORCE ROW LEVEL SECURITY;
CREATE POLICY benchmark_read ON benchmark_records FOR SELECT TO stp_runtime USING (stp.workspace_role(workspace_id) IS NOT NULL);
CREATE POLICY benchmark_ingest ON benchmark_records FOR INSERT TO stp_runtime WITH CHECK (stp.workspace_role(workspace_id)='service');
GRANT SELECT,INSERT ON benchmark_records TO stp_runtime;
ALTER TABLE account_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE account_links FORCE ROW LEVEL SECURITY;
CREATE POLICY link_read ON account_links FOR SELECT TO stp_runtime USING (stp.can_read_brand(workspace_id,left_brand_id) AND stp.can_read_brand(workspace_id,right_brand_id));
CREATE POLICY link_append ON account_links FOR INSERT TO stp_runtime WITH CHECK (stp.can_review_brand(workspace_id,left_brand_id) AND stp.can_review_brand(workspace_id,right_brand_id) AND reviewed_by=stp.active_actor());
GRANT SELECT,INSERT ON account_links TO stp_runtime;
CREATE POLICY icp_review ON icp_versions FOR INSERT TO stp_runtime WITH CHECK (stp.can_review_brand(workspace_id,brand_id) AND reviewed_by=stp.active_actor());
CREATE POLICY draft_review ON outreach_reviews FOR INSERT TO stp_runtime WITH CHECK (stp.can_review_brand(workspace_id,brand_id) AND reviewer_id=stp.active_actor());
CREATE POLICY workflow_review ON workflow_releases FOR INSERT TO stp_runtime WITH CHECK (stp.can_review_brand(workspace_id,brand_id) AND reviewer_id=stp.active_actor());
GRANT INSERT ON icp_versions,outreach_reviews,workflow_releases TO stp_runtime;
ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_events FORCE ROW LEVEL SECURITY;
CREATE POLICY audit_read ON audit_events FOR SELECT TO stp_runtime USING ((brand_id IS NOT NULL AND stp.can_read_brand(workspace_id,brand_id)) OR
    (brand_id IS NULL AND stp.workspace_role(workspace_id) IN ('owner','admin','service')));
CREATE POLICY audit_append ON audit_events FOR INSERT TO stp_runtime WITH CHECK (actor_id=stp.active_actor() AND stp.can_write_scope(workspace_id,brand_id));
GRANT SELECT,INSERT ON audit_events TO stp_runtime;

-- Where a row names the initiating or reviewing actor, it must be the authenticated actor.
CREATE POLICY import_actor ON import_jobs AS RESTRICTIVE FOR INSERT TO stp_runtime WITH CHECK (initiated_by=stp.active_actor());
CREATE POLICY stage_actor ON stage_history AS RESTRICTIVE FOR INSERT TO stp_runtime WITH CHECK (actor_id=stp.active_actor());
CREATE POLICY draft_actor ON outreach_drafts AS RESTRICTIVE FOR INSERT TO stp_runtime WITH CHECK (created_by=stp.active_actor());
CREATE POLICY dispatch_actor ON outreach_dispatches AS RESTRICTIVE FOR INSERT TO stp_runtime WITH CHECK (requested_by=stp.active_actor());
CREATE POLICY workflow_author ON workflow_versions AS RESTRICTIVE FOR INSERT TO stp_runtime WITH CHECK (created_by=stp.active_actor());
CREATE POLICY workflow_actor ON workflow_runs AS RESTRICTIVE FOR INSERT TO stp_runtime WITH CHECK (requested_by=stp.active_actor());
CREATE POLICY ai_actor ON ai_runs AS RESTRICTIVE FOR INSERT TO stp_runtime WITH CHECK (requested_by=stp.active_actor());

-- Operational reporting: independent fact-grain views, always execute under caller RLS.
CREATE VIEW pipeline_summary WITH (security_invoker=true) AS
SELECT workspace_id,brand_id,stage_id,outcome,currency,count(*) AS opportunity_count,
       sum(expected_value_minor) AS expected_value_minor,sum(won_value_minor) AS won_value_minor
FROM opportunities GROUP BY workspace_id,brand_id,stage_id,outcome,currency;
CREATE VIEW booked_cash_summary WITH (security_invoker=true) AS
SELECT workspace_id,brand_id,date_trunc('month',occurred_at AT TIME ZONE 'UTC')::date AS month,currency,
       sum(CASE WHEN kind='payment' THEN amount_minor WHEN kind='refund' THEN -amount_minor END) AS net_cash_minor
FROM revenue_events WHERE kind IN ('payment','refund') GROUP BY workspace_id,brand_id,month,currency;
CREATE VIEW campaign_cost_summary WITH (security_invoker=true) AS
SELECT workspace_id,brand_id,campaign_id,period_start,period_end,currency,sum(amount_minor) AS cost_minor
FROM campaign_spend GROUP BY workspace_id,brand_id,campaign_id,period_start,period_end,currency;
GRANT SELECT ON pipeline_summary,booked_cash_summary,campaign_cost_summary TO stp_runtime;
CREATE INDEX activity_account_time ON activity_events(workspace_id,brand_id,account_id,occurred_at DESC);
CREATE INDEX opportunity_owner_stage ON opportunities(workspace_id,brand_id,owner_id,stage_id);
CREATE INDEX subscription_activity ON subscription_events(workspace_id,brand_id,subscription_id,occurred_at);
CREATE INDEX tasks_due ON tasks(workspace_id,brand_id,state,due_at);
CREATE INDEX snapshots_cutoff ON feature_snapshots(workspace_id,source_id,contract_id,cutoff_at);
CREATE INDEX provider_received ON provider_events(workspace_id,brand_id,received_at DESC);
CREATE INDEX outreach_queue ON outreach_dispatches(workspace_id,brand_id,state);
CREATE INDEX workflow_run_queue ON workflow_runs(workspace_id,brand_id,state,created_at);
CREATE INDEX revenue_period ON revenue_events(workspace_id,brand_id,occurred_at,currency);
CREATE INDEX audit_time ON audit_events(workspace_id,brand_id,occurred_at DESC);
COMMIT;
