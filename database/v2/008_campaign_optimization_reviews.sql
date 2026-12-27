-- Phase 5 Step 3: reviewed campaign optimization actions, distinct from account-level tasks.
BEGIN;
CREATE TABLE stp.campaign_optimization_reviews (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), campaign_id uuid NOT NULL,
    ai_run_id uuid NOT NULL, source_authorization_id uuid NOT NULL,
    decision text NOT NULL CHECK (decision IN ('approved','rejected')),
    reviewer_id uuid NOT NULL, reviewed_at timestamptz NOT NULL DEFAULT now(),
    reason stp.nonempty_text NOT NULL, output_sha256 stp.sha256_hex NOT NULL,
    task_state text CHECK (task_state IN ('open','completed','cancelled')),
    task_due_at timestamptz, task_finished_at timestamptz,
    task_finished_by uuid,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,ai_run_id),
    FOREIGN KEY (workspace_id,brand_id,campaign_id) REFERENCES stp.campaigns(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,ai_run_id) REFERENCES stp.ai_runs(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES stp.source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,reviewer_id) REFERENCES stp.workspace_members(workspace_id,user_id),
    FOREIGN KEY (workspace_id,task_finished_by) REFERENCES stp.workspace_members(workspace_id,user_id),
    CHECK ((decision='approved')=(task_state IS NOT NULL AND task_due_at IS NOT NULL)),
    CHECK (decision='approved' OR (task_state IS NULL AND task_due_at IS NULL AND task_finished_at IS NULL AND task_finished_by IS NULL)),
    CHECK (task_due_at IS NULL OR task_due_at>=reviewed_at),
    CHECK ((task_finished_at IS NULL)=(task_finished_by IS NULL)),
    CHECK (task_state IS NULL OR ((task_state='open')=(task_finished_at IS NULL))),
    CHECK (task_finished_at IS NULL OR task_finished_at>=reviewed_at)
);
ALTER TABLE stp.campaign_optimization_reviews ENABLE ROW LEVEL SECURITY;
ALTER TABLE stp.campaign_optimization_reviews FORCE ROW LEVEL SECURITY;
CREATE POLICY campaign_opt_read ON stp.campaign_optimization_reviews FOR SELECT TO stp_runtime USING (stp.can_read_brand(workspace_id,brand_id));
CREATE POLICY campaign_opt_review ON stp.campaign_optimization_reviews FOR INSERT TO stp_runtime WITH CHECK (stp.can_review_brand(workspace_id,brand_id) AND reviewer_id=stp.active_actor() AND (task_state IS NULL OR task_state='open'));
CREATE POLICY campaign_opt_task ON stp.campaign_optimization_reviews FOR UPDATE TO stp_runtime USING (stp.can_review_brand(workspace_id,brand_id)) WITH CHECK (stp.can_review_brand(workspace_id,brand_id) AND task_finished_by=stp.active_actor());
CREATE TRIGGER campaign_opt_active_source BEFORE INSERT ON stp.campaign_optimization_reviews FOR EACH ROW EXECUTE FUNCTION stp.require_active_source();
CREATE FUNCTION stp.guard_campaign_optimization_review() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,stp AS $$
BEGIN
    IF TG_OP='INSERT' THEN
        IF NOT EXISTS (SELECT 1 FROM stp.ai_runs a JOIN stp.campaigns c ON (c.workspace_id,c.brand_id,c.id)=(NEW.workspace_id,NEW.brand_id,NEW.campaign_id)
            WHERE (a.workspace_id,a.brand_id,a.id)=(NEW.workspace_id,NEW.brand_id,NEW.ai_run_id)
              AND a.purpose='campaign_optimization' AND a.status='completed' AND a.output_sha256=NEW.output_sha256
              AND a.source_authorization_id=NEW.source_authorization_id AND c.source_authorization_id=NEW.source_authorization_id
              AND (substring(a.output_ref from length('inline:campaign-opt-v1:')+1)::jsonb->'evidence'->>'campaign_id')=NEW.campaign_id::text) THEN
            RAISE EXCEPTION 'Campaign recommendation evidence mismatch' USING ERRCODE='23514';
        END IF;
    ELSE
        IF (NEW.workspace_id,NEW.brand_id,NEW.id,NEW.campaign_id,NEW.ai_run_id,NEW.source_authorization_id,NEW.decision,NEW.reviewer_id,NEW.reviewed_at,NEW.reason,NEW.output_sha256,NEW.task_due_at)
            IS DISTINCT FROM (OLD.workspace_id,OLD.brand_id,OLD.id,OLD.campaign_id,OLD.ai_run_id,OLD.source_authorization_id,OLD.decision,OLD.reviewer_id,OLD.reviewed_at,OLD.reason,OLD.output_sha256,OLD.task_due_at) THEN
            RAISE EXCEPTION 'Campaign review evidence is immutable' USING ERRCODE='23514';
        END IF;
        IF OLD.task_state IS DISTINCT FROM 'open' OR NEW.task_state NOT IN ('completed','cancelled') THEN
            RAISE EXCEPTION 'Task must advance from open to completed or cancelled' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER campaign_opt_guard BEFORE INSERT OR UPDATE ON stp.campaign_optimization_reviews FOR EACH ROW EXECUTE FUNCTION stp.guard_campaign_optimization_review();
CREATE INDEX campaign_opt_queue ON stp.campaign_optimization_reviews(workspace_id,brand_id,task_state,task_due_at);
REVOKE ALL ON stp.campaign_optimization_reviews FROM PUBLIC;
GRANT SELECT,INSERT,UPDATE ON stp.campaign_optimization_reviews TO stp_runtime;
COMMIT;
