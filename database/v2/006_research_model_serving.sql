-- Phase 3 Step 4: research-only inference provenance, distinct from operational predictions.
BEGIN;
CREATE TABLE stp.research_prediction_runs (
    workspace_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(),
    source_authorization_id uuid NOT NULL,
    source_id text NOT NULL,
    mode text NOT NULL DEFAULT 'benchmark' CHECK (mode='benchmark'),
    experiment_id text NOT NULL,
    model_name text NOT NULL,
    model_version text NOT NULL,
    contract_id text NOT NULL,
    contract_sha256 stp.sha256_hex NOT NULL,
    artifact_sha256 stp.sha256_hex NOT NULL,
    catalog_sha256 stp.sha256_hex NOT NULL,
    evaluation_sha256 stp.sha256_hex NOT NULL,
    sample_index integer NOT NULL CHECK (sample_index>=0),
    input_scope text NOT NULL,
    requested_by uuid NOT NULL,
    result jsonb NOT NULL CHECK (jsonb_typeof(result)='object'),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (workspace_id,id),
    FOREIGN KEY (workspace_id,mode) REFERENCES stp.workspaces(id,mode),
    FOREIGN KEY (workspace_id,source_authorization_id,source_id,mode)
      REFERENCES stp.source_authorizations(workspace_id,id,source_id,mode),
    FOREIGN KEY (workspace_id,requested_by) REFERENCES stp.workspace_members(workspace_id,user_id)
);
ALTER TABLE stp.research_prediction_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE stp.research_prediction_runs FORCE ROW LEVEL SECURITY;
CREATE POLICY research_run_read ON stp.research_prediction_runs FOR SELECT TO stp_runtime
USING (stp.workspace_role(workspace_id) IS NOT NULL AND EXISTS (
    SELECT 1 FROM stp.source_authorizations a WHERE a.workspace_id=research_prediction_runs.workspace_id
    AND a.id=research_prediction_runs.source_authorization_id AND a.status='active'
    AND a.valid_from<=clock_timestamp() AND (a.valid_until IS NULL OR a.valid_until>clock_timestamp())));
CREATE POLICY research_run_insert ON stp.research_prediction_runs FOR INSERT TO stp_runtime
WITH CHECK (stp.workspace_role(workspace_id) IN ('owner','admin','analyst','service')
    AND requested_by=stp.active_actor());
CREATE TRIGGER research_run_source BEFORE INSERT ON stp.research_prediction_runs
FOR EACH ROW EXECUTE FUNCTION stp.require_active_source();
CREATE INDEX research_run_time ON stp.research_prediction_runs(workspace_id,created_at DESC);
REVOKE ALL ON stp.research_prediction_runs FROM PUBLIC;
GRANT SELECT,INSERT ON stp.research_prediction_runs TO stp_runtime;
COMMIT;
