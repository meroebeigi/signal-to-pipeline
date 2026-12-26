-- Phase 3 Step 2: local authentication and trusted directory access.
BEGIN;
CREATE TABLE stp.auth_credentials (
    user_id uuid PRIMARY KEY REFERENCES stp.app_users(id) ON DELETE CASCADE,
    email text NOT NULL UNIQUE CHECK (email = lower(btrim(email))),
    password_hash text NOT NULL,
    active boolean NOT NULL DEFAULT true,
    failed_attempts integer NOT NULL DEFAULT 0 CHECK (failed_attempts BETWEEN 0 AND 5),
    locked_until timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE stp.auth_sessions (
    token_hash stp.sha256_hex PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES stp.auth_credentials(user_id) ON DELETE CASCADE,
    created_at timestamptz NOT NULL DEFAULT now(),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz,
    CHECK (expires_at > created_at)
);
CREATE INDEX auth_sessions_user ON stp.auth_sessions(user_id,expires_at);
REVOKE ALL ON stp.auth_credentials,stp.auth_sessions FROM PUBLIC,stp_runtime;

-- Only the trusted backend can execute these narrow functions. No direct directory grants.
CREATE FUNCTION stp.auth_begin_login(p_email text)
RETURNS TABLE(user_id uuid,password_hash text)
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,stp AS $$
    SELECT c.user_id,c.password_hash FROM stp.auth_credentials c
    WHERE c.email=p_email AND c.active AND (c.locked_until IS NULL OR c.locked_until<=now())
    FOR UPDATE
$$;
CREATE FUNCTION stp.auth_finish_login(p_user uuid,p_success boolean,p_token text)
RETURNS timestamptz LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,stp AS $$
DECLARE expiry timestamptz; attempts integer;
BEGIN
    SELECT CASE WHEN locked_until IS NOT NULL AND locked_until<=now() THEN 0 ELSE failed_attempts END
      INTO attempts FROM stp.auth_credentials WHERE user_id=p_user AND active
       AND (locked_until IS NULL OR locked_until<=now()) FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF NOT p_success THEN
        attempts := least(attempts+1,5);
        UPDATE stp.auth_credentials SET failed_attempts=attempts,
          locked_until=CASE WHEN attempts>=5 THEN now()+interval '15 minutes' ELSE NULL END WHERE user_id=p_user;
        RETURN NULL;
    END IF;
    IF p_token IS NULL OR p_token !~ '^[0-9a-f]{64}$' THEN RAISE EXCEPTION 'Invalid session digest'; END IF;
    UPDATE stp.auth_credentials SET failed_attempts=0,locked_until=NULL WHERE user_id=p_user;
    expiry := now()+interval '8 hours';
    INSERT INTO stp.auth_sessions(token_hash,user_id,expires_at) VALUES(p_token,p_user,expiry);
    RETURN expiry;
END
$$;
CREATE FUNCTION stp.auth_identity(p_token text)
RETURNS TABLE(user_id uuid,email text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,stp AS $$
    SELECT c.user_id,c.email FROM stp.auth_sessions s
    JOIN stp.auth_credentials c ON c.user_id=s.user_id AND c.active
    WHERE s.token_hash=p_token AND s.revoked_at IS NULL AND s.expires_at>now()
$$;
CREATE FUNCTION stp.auth_revoke(p_token text) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,stp AS $$
    UPDATE stp.auth_sessions SET revoked_at=now() WHERE token_hash=p_token AND revoked_at IS NULL
$$;
CREATE FUNCTION stp.auth_memberships()
RETURNS TABLE(workspace_id uuid,role text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,stp AS $$
    SELECT m.workspace_id,m.role FROM stp.workspace_members m
    WHERE m.user_id=stp.active_actor() AND m.active ORDER BY m.workspace_id
$$;
CREATE FUNCTION stp.auth_organization_name(p_workspace uuid) RETURNS text
LANGUAGE sql STABLE SECURITY DEFINER SET search_path=pg_catalog,stp AS $$
    SELECT o.name FROM stp.workspaces w JOIN stp.organizations o ON o.id=w.organization_id
    WHERE w.id=p_workspace AND stp.workspace_role(w.id) IS NOT NULL
$$;
REVOKE ALL ON FUNCTION stp.auth_begin_login(text),stp.auth_finish_login(uuid,boolean,text),
    stp.auth_identity(text),stp.auth_revoke(text),stp.auth_memberships(),stp.auth_organization_name(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION stp.auth_begin_login(text),stp.auth_finish_login(uuid,boolean,text),
    stp.auth_identity(text),stp.auth_revoke(text),stp.auth_memberships(),stp.auth_organization_name(uuid) TO stp_runtime;
COMMIT;
