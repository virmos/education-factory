CREATE TABLE library_provider_calls (
 tenant_id uuid NOT NULL, id uuid NOT NULL, job_id uuid NOT NULL, actor_id uuid NOT NULL,
 attempt integer NOT NULL, operation text NOT NULL, protocol text NOT NULL, model text NOT NULL,
 request_bytes integer NOT NULL, request_sha256 text NOT NULL, rates jsonb,
 state text NOT NULL DEFAULT 'DISPATCHED' CHECK(state IN ('DISPATCHED','REPORTED','UNKNOWN')),
 started_at timestamptz NOT NULL DEFAULT clock_timestamp(), finished_at timestamptz,
 http_status integer, error_code text, response_bytes integer, elapsed_ms numeric,
 reported_model text, input_tokens bigint, output_tokens bigint, estimated_cost numeric,
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,job_id) REFERENCES durable_jobs(tenant_id,id),
 CHECK((state='REPORTED' AND input_tokens IS NOT NULL AND output_tokens IS NOT NULL AND input_tokens>=0 AND output_tokens>=0) OR (state!='REPORTED' AND input_tokens IS NULL AND output_tokens IS NULL))
);
ALTER TABLE library_provider_calls ENABLE ROW LEVEL SECURITY;
ALTER TABLE library_provider_calls FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON library_provider_calls
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT,UPDATE ON library_provider_calls TO khtn_runtime;
CREATE INDEX library_provider_calls_day ON library_provider_calls(tenant_id,started_at,actor_id);
CREATE INDEX library_provider_calls_job ON library_provider_calls(tenant_id,job_id);
CREATE FUNCTION immutable_provider_call() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.state!='DISPATCHED' OR NEW.state='DISPATCHED' OR
 (to_jsonb(NEW)-ARRAY['state','finished_at','http_status','error_code','response_bytes','elapsed_ms','reported_model','input_tokens','output_tokens','estimated_cost'])
 IS DISTINCT FROM
 (to_jsonb(OLD)-ARRAY['state','finished_at','http_status','error_code','response_bytes','elapsed_ms','reported_model','input_tokens','output_tokens','estimated_cost']) THEN
 RAISE EXCEPTION 'Provider call identity and terminal usage are immutable';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER library_provider_call_identity BEFORE UPDATE ON library_provider_calls
 FOR EACH ROW EXECUTE FUNCTION immutable_provider_call();
