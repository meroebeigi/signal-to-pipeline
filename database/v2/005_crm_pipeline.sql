-- Phase 3 Step 3: scoped pipeline configuration and source protection.
BEGIN;
GRANT INSERT ON stp.pipeline_stages TO stp_runtime;
CREATE POLICY stage_config_insert ON stp.pipeline_stages FOR INSERT TO stp_runtime
WITH CHECK (stp.workspace_role(workspace_id) IN ('owner','admin')
            AND stp.can_read_brand(workspace_id,brand_id)
            AND EXISTS (SELECT 1 FROM stp.brands b WHERE b.workspace_id=pipeline_stages.workspace_id
                        AND b.id=pipeline_stages.brand_id AND b.active));
CREATE TRIGGER opportunity_active_source BEFORE INSERT OR UPDATE OF source_authorization_id
ON stp.opportunities FOR EACH ROW EXECUTE FUNCTION stp.require_active_source();
CREATE FUNCTION stp.crm_assignees(w uuid,b uuid)
RETURNS TABLE(user_id uuid,role text,email text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,stp AS $$
  SELECT m.user_id,m.role,c.email FROM stp.workspace_members m
  JOIN stp.auth_credentials c ON c.user_id=m.user_id AND c.active
  WHERE m.workspace_id=w AND m.active AND stp.can_read_brand(w,b)
    AND m.role IN ('owner','admin','marketing','sales','partnerships','revops','service')
    AND (m.role IN ('owner','admin') OR EXISTS (
      SELECT 1 FROM stp.brand_members bm WHERE (bm.workspace_id,bm.brand_id,bm.user_id)=(w,b,m.user_id)))
  ORDER BY c.email
$$;
REVOKE ALL ON FUNCTION stp.crm_assignees(uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION stp.crm_assignees(uuid,uuid) TO stp_runtime;
COMMIT;
