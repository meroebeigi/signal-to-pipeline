-- Phase 5 Step 2: evidence-based observed customer alerts, distinct from model predictions.
BEGIN;
CREATE TABLE stp.observed_health_alerts (
    workspace_id uuid NOT NULL, brand_id uuid NOT NULL,
    id uuid NOT NULL DEFAULT gen_random_uuid(), subscription_id uuid NOT NULL, account_id uuid NOT NULL,
    source_authorization_id uuid NOT NULL,
    signal_sha256 stp.sha256_hex NOT NULL,
    priority text NOT NULL CHECK (priority IN ('high','medium')),
    evidence jsonb NOT NULL CHECK (jsonb_typeof(evidence)='object'),
    state text NOT NULL DEFAULT 'open' CHECK (state IN ('open','reviewed','resolved')),
    created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
    reviewed_by uuid, reviewed_at timestamptz, reason text,
    PRIMARY KEY (workspace_id,brand_id,id),
    UNIQUE (workspace_id,brand_id,subscription_id,signal_sha256),
    FOREIGN KEY (workspace_id,brand_id,account_id,subscription_id) REFERENCES stp.subscriptions(workspace_id,brand_id,account_id,id),
    FOREIGN KEY (workspace_id,brand_id,source_authorization_id) REFERENCES stp.source_authorizations(workspace_id,brand_id,id),
    FOREIGN KEY (workspace_id,created_by) REFERENCES stp.workspace_members(workspace_id,user_id),
    FOREIGN KEY (workspace_id,reviewed_by) REFERENCES stp.workspace_members(workspace_id,user_id),
    CHECK ((state='open')=(reviewed_by IS NULL AND reviewed_at IS NULL AND reason IS NULL)),
    CHECK (state='open' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL AND reviewed_at>=created_at AND reason IS NOT NULL AND length(btrim(reason))>0))
);
ALTER TABLE stp.observed_health_alerts ENABLE ROW LEVEL SECURITY;
ALTER TABLE stp.observed_health_alerts FORCE ROW LEVEL SECURITY;
CREATE POLICY observed_alert_read ON stp.observed_health_alerts FOR SELECT TO stp_runtime USING (stp.can_read_brand(workspace_id,brand_id));
CREATE POLICY observed_alert_create ON stp.observed_health_alerts FOR INSERT TO stp_runtime WITH CHECK (stp.can_write_brand(workspace_id,brand_id) AND created_by=stp.active_actor() AND state='open');
CREATE POLICY observed_alert_review ON stp.observed_health_alerts FOR UPDATE TO stp_runtime USING (stp.can_review_brand(workspace_id,brand_id)) WITH CHECK (stp.can_review_brand(workspace_id,brand_id) AND reviewed_by=stp.active_actor());
CREATE TRIGGER observed_alert_source BEFORE INSERT ON stp.observed_health_alerts FOR EACH ROW EXECUTE FUNCTION stp.require_active_source();
CREATE FUNCTION stp.guard_observed_alert() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,stp AS $$
BEGIN
    IF TG_OP='INSERT' THEN
        IF NOT EXISTS (SELECT 1 FROM stp.subscriptions s WHERE (s.workspace_id,s.brand_id,s.id,s.source_authorization_id)=(NEW.workspace_id,NEW.brand_id,NEW.subscription_id,NEW.source_authorization_id)) THEN
            RAISE EXCEPTION 'Alert source must match subscription' USING ERRCODE='23514';
        END IF;
    ELSE
        IF (NEW.workspace_id,NEW.brand_id,NEW.id,NEW.subscription_id,NEW.account_id,NEW.source_authorization_id,NEW.signal_sha256,NEW.priority,NEW.evidence,NEW.created_by,NEW.created_at)
            IS DISTINCT FROM (OLD.workspace_id,OLD.brand_id,OLD.id,OLD.subscription_id,OLD.account_id,OLD.source_authorization_id,OLD.signal_sha256,OLD.priority,OLD.evidence,OLD.created_by,OLD.created_at) THEN
            RAISE EXCEPTION 'Observed alert evidence is immutable' USING ERRCODE='23514';
        END IF;
        IF OLD.state='resolved' OR NEW.state='open' OR NEW.state=OLD.state THEN
            RAISE EXCEPTION 'Alert review must advance state' USING ERRCODE='23514';
        END IF;
    END IF;
    RETURN NEW;
END $$;
CREATE TRIGGER observed_alert_guard BEFORE INSERT OR UPDATE ON stp.observed_health_alerts FOR EACH ROW EXECUTE FUNCTION stp.guard_observed_alert();
CREATE INDEX observed_alert_queue ON stp.observed_health_alerts(workspace_id,brand_id,state,priority);
REVOKE ALL ON stp.observed_health_alerts FROM PUBLIC;
GRANT SELECT,INSERT,UPDATE ON stp.observed_health_alerts TO stp_runtime;
COMMIT;
