-- Signal to Pipeline: operational demo schema (SQLite).
-- Use on every connection and keep all timestamps in UTC ISO 8601.
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS brands (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    currency TEXT NOT NULL CHECK (length(currency) = 3)
);
CREATE TABLE IF NOT EXISTS companies (
    id TEXT PRIMARY KEY,
    domain TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    sector TEXT,
    employees INTEGER CHECK (employees >= 0),
    country TEXT
);
CREATE TABLE IF NOT EXISTS contacts (
    id TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES companies(id),
    email TEXT NOT NULL UNIQUE COLLATE NOCASE,
    name TEXT NOT NULL,
    role TEXT
);
CREATE TABLE IF NOT EXISTS partners (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS campaigns (
    id TEXT PRIMARY KEY,
    brand_id TEXT NOT NULL REFERENCES brands(id),
    name TEXT NOT NULL,
    source TEXT NOT NULL,
    UNIQUE (id, brand_id)
);
CREATE TABLE IF NOT EXISTS campaign_spend (
    campaign_id TEXT NOT NULL REFERENCES campaigns(id),
    period_start TEXT NOT NULL,
    period_end TEXT NOT NULL,
    currency TEXT NOT NULL CHECK (length(currency) = 3),
    amount_minor INTEGER NOT NULL CHECK (amount_minor >= 0),
    PRIMARY KEY (campaign_id, period_start, period_end, currency),
    CHECK (period_end >= period_start)
);
CREATE TABLE IF NOT EXISTS owners (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    team TEXT NOT NULL CHECK (team IN ('sales','partnerships','marketing')),
    UNIQUE (id, team)
);
CREATE TABLE IF NOT EXISTS routing_rules (
    brand_id TEXT NOT NULL REFERENCES brands(id),
    market TEXT NOT NULL,
    team TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    PRIMARY KEY (brand_id, market, team),
    FOREIGN KEY (owner_id, team) REFERENCES owners(id, team)
);

CREATE TABLE IF NOT EXISTS opportunities (
    id TEXT PRIMARY KEY,
    contact_id TEXT NOT NULL REFERENCES contacts(id),
    brand_id TEXT NOT NULL REFERENCES brands(id),
    market TEXT NOT NULL,
    original_source TEXT NOT NULL,
    original_partner_id TEXT REFERENCES partners(id),
    campaign_id TEXT,
    owner_id TEXT REFERENCES owners(id),
    stage TEXT NOT NULL CHECK (stage IN ('lead','trial','mql','sql','opportunity','won','lost')),
    currency TEXT NOT NULL CHECK (length(currency) = 3),
    expected_value_minor INTEGER CHECK (expected_value_minor >= 0),
    actual_value_minor INTEGER CHECK (actual_value_minor >= 0),
    created_at TEXT NOT NULL,
    closed_at TEXT,
    UNIQUE (contact_id, brand_id),
    UNIQUE (id, contact_id, brand_id),
    FOREIGN KEY (campaign_id, brand_id) REFERENCES campaigns(id, brand_id),
    CHECK ((stage IN ('won','lost') AND closed_at IS NOT NULL) OR
           (stage NOT IN ('won','lost') AND closed_at IS NULL)),
    CHECK ((stage = 'won' AND actual_value_minor IS NOT NULL) OR
           (stage <> 'won' AND actual_value_minor IS NULL))
);
-- Historical first-touch data should survive retries and subsequent attribution updates.
CREATE TRIGGER IF NOT EXISTS immutable_opportunity_attribution
BEFORE UPDATE OF original_source, original_partner_id, campaign_id ON opportunities
WHEN NEW.original_source IS NOT OLD.original_source
  OR NEW.original_partner_id IS NOT OLD.original_partner_id
  OR NEW.campaign_id IS NOT OLD.campaign_id
BEGIN
    SELECT RAISE(ABORT, 'Opportunity original attribution is immutable');
END;

CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
    source TEXT NOT NULL,
    external_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    occurred_at TEXT NOT NULL,
    received_at TEXT NOT NULL,
    payload_json TEXT NOT NULL DEFAULT '{}',
    UNIQUE (source, external_id),
    UNIQUE (id, opportunity_id),
    CHECK (json_valid(payload_json))
);
CREATE TABLE IF NOT EXISTS lifecycle_history (
    id TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
    from_stage TEXT CHECK (from_stage IN ('lead','trial','mql','sql','opportunity','won','lost')),
    to_stage TEXT NOT NULL CHECK (to_stage IN ('lead','trial','mql','sql','opportunity','won','lost')),
    event_id TEXT NOT NULL,
    actor TEXT NOT NULL,
    reason TEXT NOT NULL,
    changed_at TEXT NOT NULL,
    UNIQUE (opportunity_id, event_id),
    FOREIGN KEY (event_id, opportunity_id) REFERENCES events(id, opportunity_id),
    CHECK (from_stage IS NULL OR from_stage <> to_stage)
);

CREATE TABLE IF NOT EXISTS channel_permissions (
    contact_id TEXT NOT NULL REFERENCES contacts(id),
    brand_id TEXT NOT NULL REFERENCES brands(id),
    channel TEXT NOT NULL CHECK (channel IN ('email','linkedin','whatsapp','call')),
    state TEXT NOT NULL CHECK (state IN ('eligible','unknown','suppressed','revoked')),
    updated_at TEXT NOT NULL,
    evidence TEXT NOT NULL,
    PRIMARY KEY (contact_id, brand_id, channel)
);
CREATE TABLE IF NOT EXISTS permission_history (
    id TEXT PRIMARY KEY,
    contact_id TEXT NOT NULL REFERENCES contacts(id),
    brand_id TEXT NOT NULL REFERENCES brands(id),
    channel TEXT NOT NULL CHECK (channel IN ('email','linkedin','whatsapp','call')),
    state TEXT NOT NULL CHECK (state IN ('eligible','unknown','suppressed','revoked')),
    changed_at TEXT NOT NULL,
    evidence TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS score_snapshots (
    id TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
    method TEXT NOT NULL CHECK (method IN ('demo_rules','experimental_model')),
    version TEXT NOT NULL,
    score REAL NOT NULL CHECK (score >= 0 AND score <= 100),
    factors_json TEXT NOT NULL CHECK (json_valid(factors_json)),
    scored_at TEXT NOT NULL,
    event_id TEXT NOT NULL,
    UNIQUE (opportunity_id, method, version, event_id),
    FOREIGN KEY (event_id, opportunity_id) REFERENCES events(id, opportunity_id)
);
CREATE TABLE IF NOT EXISTS segment_assignments (
    id TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
    segment TEXT NOT NULL,
    method TEXT NOT NULL,
    version TEXT NOT NULL,
    assigned_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY,
    opportunity_id TEXT NOT NULL REFERENCES opportunities(id),
    owner_id TEXT REFERENCES owners(id),
    workflow TEXT NOT NULL CHECK (workflow IN ('onboarding','handoff','nurture','customer_onboarding')),
    episode_key TEXT NOT NULL,
    channel TEXT CHECK (channel IN ('email','linkedin','whatsapp','call')),
    status TEXT NOT NULL CHECK (status IN ('pending','completed','cancelled','rejected')),
    created_at TEXT NOT NULL,
    due_at TEXT,
    resolved_at TEXT,
    resolution_reason TEXT,
    UNIQUE (opportunity_id, workflow, episode_key),
    UNIQUE (id, opportunity_id),
    CHECK (workflow <> 'handoff' OR (due_at IS NOT NULL AND channel IS NULL)),
    CHECK ((status = 'pending' AND resolved_at IS NULL) OR
           (status <> 'pending' AND resolved_at IS NOT NULL))
);
CREATE UNIQUE INDEX IF NOT EXISTS one_pending_handoff
ON tasks(opportunity_id) WHERE workflow = 'handoff' AND status = 'pending';

CREATE TABLE IF NOT EXISTS product_facts (
    id TEXT PRIMARY KEY,
    brand_id TEXT NOT NULL REFERENCES brands(id),
    fact TEXT NOT NULL,
    version TEXT NOT NULL,
    active INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0,1))
);
CREATE TABLE IF NOT EXISTS outreach_drafts (
    id TEXT PRIMARY KEY,
    task_id TEXT NOT NULL,
    opportunity_id TEXT NOT NULL,
    channel TEXT NOT NULL CHECK (channel IN ('email','linkedin','whatsapp','call')),
    status TEXT NOT NULL CHECK (status IN ('draft','approved','rejected','cancelled')),
    content TEXT NOT NULL,
    supporting_facts_json TEXT NOT NULL CHECK (json_valid(supporting_facts_json)),
    model_version TEXT NOT NULL,
    created_at TEXT NOT NULL,
    reviewed_at TEXT,
    reviewer TEXT,
    FOREIGN KEY (task_id, opportunity_id) REFERENCES tasks(id, opportunity_id),
    UNIQUE (task_id, channel)
);

CREATE INDEX IF NOT EXISTS opportunities_stage_brand ON opportunities(stage, brand_id);
CREATE INDEX IF NOT EXISTS events_opportunity_time ON events(opportunity_id, occurred_at);
CREATE INDEX IF NOT EXISTS lifecycle_opportunity_time ON lifecycle_history(opportunity_id, changed_at);
CREATE INDEX IF NOT EXISTS scores_opportunity_time ON score_snapshots(opportunity_id, scored_at);
CREATE INDEX IF NOT EXISTS tasks_due ON tasks(status, due_at);
