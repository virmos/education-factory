-- Runtime can lock content used by its own attempt without acquiring UPDATE
-- privileges on the immutable shared content catalog.
CREATE FUNCTION lock_attempt_content(p_attempt uuid) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, public AS $$
DECLARE content_key text; content_status text;
BEGIN
 SELECT content_id INTO content_key FROM public.assessment_attempts
 WHERE tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
   AND id = p_attempt;
 IF content_key IS NULL THEN RETURN NULL; END IF;
 SELECT status INTO content_status FROM public.content_snapshots
 WHERE id = content_key FOR SHARE;
 RETURN content_status;
END $$;
REVOKE ALL ON FUNCTION lock_attempt_content(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION lock_attempt_content(uuid) TO khtn_runtime;
