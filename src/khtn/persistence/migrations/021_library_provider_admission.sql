CREATE TABLE library_provider_pools (
 id text PRIMARY KEY, max_inflight integer NOT NULL CHECK(max_inflight>0),
 tenant_inflight integer NOT NULL CHECK(tenant_inflight>0 AND tenant_inflight<=max_inflight),
 calls_per_minute integer NOT NULL CHECK(calls_per_minute>0),
 tokens_per_minute bigint NOT NULL CHECK(tokens_per_minute>=76000)
);
INSERT INTO library_provider_pools VALUES('default',8,2,60,4560000);
GRANT SELECT ON library_provider_pools TO khtn_runtime;
CREATE TABLE library_provider_permits (
 tenant_id uuid NOT NULL, id uuid NOT NULL, pool_id text NOT NULL REFERENCES library_provider_pools(id),
 job_id uuid NOT NULL, granted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 expires_at timestamptz NOT NULL DEFAULT clock_timestamp()+interval '120 seconds',
 released_at timestamptz, reserved_tokens integer NOT NULL DEFAULT 76000 CHECK(reserved_tokens=76000),
 PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,job_id) REFERENCES durable_jobs(tenant_id,id)
);
CREATE INDEX library_permits_window ON library_provider_permits(pool_id,granted_at);
CREATE INDEX library_permits_school ON library_provider_permits(tenant_id,granted_at);
CREATE TABLE library_provider_waiters (
 pool_id text NOT NULL REFERENCES library_provider_pools(id),tenant_id uuid NOT NULL,
 pending boolean NOT NULL DEFAULT true,first_seen timestamptz NOT NULL DEFAULT clock_timestamp(),
 last_seen timestamptz NOT NULL DEFAULT clock_timestamp(),last_grant timestamptz NOT NULL DEFAULT '-infinity',
 PRIMARY KEY(pool_id,tenant_id)
);
ALTER TABLE library_provider_permits ENABLE ROW LEVEL SECURITY;
ALTER TABLE library_provider_permits FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON library_provider_permits
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT ON library_provider_permits TO khtn_runtime;
-- Only these checked functions mutate global coordination. No public execution,
-- no unqualified relation names, no caller-selected tenant or actor identifiers.
CREATE FUNCTION admit_library_provider(p_pool text,p_job uuid,p_lease uuid,p_call uuid) RETURNS jsonb
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE
 tenant uuid:=NULLIF(current_setting('app.tenant_id',true),'')::uuid;
 actor uuid:=NULLIF(current_setting('app.actor_id',true),'')::uuid;
 cfg public.library_provider_pools%ROWTYPE;
 t timestamptz:=clock_timestamp(); day_start timestamptz;
 calls bigint; tokens bigint; live bigint; own_live bigint; daily_limit bigint; turn_tenant uuid;
 wait_s integer;
BEGIN
 IF NOT EXISTS(SELECT 1 FROM pg_catalog.pg_roles WHERE rolname=current_user AND (rolsuper OR rolbypassrls)) THEN
  RAISE EXCEPTION 'Global provider coordinator requires an explicitly qualified definer role';
 END IF;
 IF NOT EXISTS(SELECT 1 FROM public.durable_jobs WHERE tenant_id=tenant AND id=p_job AND actor_id=actor
   AND state='RUNNING' AND lease_token=p_lease AND lease_until>t AND kind IN ('LIBRARY_GENERATE','LIBRARY_MAP')) THEN
  RETURN jsonb_build_object('allowed',false,'code','LEASE_LOST','retry_after',0);
 END IF;
 PERFORM pg_advisory_xact_lock(hashtextextended('library-provider-day:'||tenant::text,0));
 SELECT * INTO cfg FROM public.library_provider_pools WHERE id=p_pool FOR UPDATE;
 IF NOT FOUND THEN RETURN jsonb_build_object('allowed',false,'code','PROVIDER_POOL_UNCONFIGURED','retry_after',0); END IF;
 -- Sample again after the coordinating lock; all comparisons share this instant.
 t:=clock_timestamp();day_start:=date_trunc('day',t AT TIME ZONE 'UTC') AT TIME ZONE 'UTC';
 INSERT INTO public.library_provider_waiters(pool_id,tenant_id) VALUES(p_pool,tenant)
 ON CONFLICT(pool_id,tenant_id) DO UPDATE SET pending=true,last_seen=t;
 IF (SELECT count(*) FROM public.library_provider_permits WHERE tenant_id=tenant AND job_id=p_job)>=10 THEN
  RETURN jsonb_build_object('allowed',false,'code','PROVIDER_JOB_CALL_LIMIT','retry_after',0);
 END IF;
 SELECT COALESCE((SELECT daily_token_limit FROM public.library_policy WHERE tenant_id=tenant),1000000) INTO daily_limit;
 SELECT COALESCE(sum(reserved_tokens),0) INTO tokens FROM public.library_provider_permits WHERE tenant_id=tenant AND granted_at>=day_start;
 IF daily_limit<76000 THEN RETURN jsonb_build_object('allowed',false,'code','PROVIDER_DAILY_LIMIT_TOO_SMALL','retry_after',0); END IF;
 IF tokens+76000>daily_limit THEN
  wait_s:=greatest(1,ceil(extract(epoch FROM (day_start+interval '1 day'-t)))::integer);
  RETURN jsonb_build_object('allowed',false,'code','PROVIDER_DAILY_BUDGET','retry_after',wait_s);
 END IF;
 SELECT count(*),COALESCE(sum(reserved_tokens),0) INTO calls,tokens FROM public.library_provider_permits WHERE pool_id=p_pool AND granted_at>t-interval '60 seconds';
 IF calls>=cfg.calls_per_minute OR tokens+76000>cfg.tokens_per_minute THEN
  SELECT greatest(1,ceil(extract(epoch FROM (min(granted_at)+interval '60 seconds'-t)))::integer) INTO wait_s FROM public.library_provider_permits WHERE pool_id=p_pool AND granted_at>t-interval '60 seconds';
  RETURN jsonb_build_object('allowed',false,'code','PROVIDER_WINDOW_LIMIT','retry_after',wait_s);
 END IF;
 SELECT count(*),count(*) FILTER(WHERE tenant_id=tenant) INTO live,own_live FROM public.library_provider_permits WHERE pool_id=p_pool AND released_at IS NULL AND expires_at>t;
 IF own_live>=cfg.tenant_inflight THEN RETURN jsonb_build_object('allowed',false,'code','PROVIDER_SCHOOL_BUSY','retry_after',1); END IF;
 IF live>=cfg.max_inflight THEN RETURN jsonb_build_object('allowed',false,'code','PROVIDER_BUSY','retry_after',1); END IF;
 -- Least recently served among schools that actually requested capacity and still
 -- have runnable work. Completed/stale schools never reserve idle capacity.
 SELECT w.tenant_id INTO turn_tenant FROM public.library_provider_waiters w
 WHERE w.pool_id=p_pool AND w.pending AND w.last_seen>t-interval '60 seconds'
 AND (SELECT count(*) FROM public.library_provider_permits p WHERE p.pool_id=p_pool AND p.tenant_id=w.tenant_id AND p.released_at IS NULL AND p.expires_at>t)<cfg.tenant_inflight
 AND EXISTS(SELECT 1 FROM public.durable_jobs j WHERE j.tenant_id=w.tenant_id AND j.kind IN ('LIBRARY_GENERATE','LIBRARY_MAP') AND j.state IN ('QUEUED','RETRY','RUNNING') AND j.available_at<=t AND j.payload->'settings'->>'provider'='external')
 ORDER BY w.last_grant,w.first_seen,w.tenant_id LIMIT 1;
 IF turn_tenant IS NOT NULL AND turn_tenant!=tenant THEN
  RETURN jsonb_build_object('allowed',false,'code','PROVIDER_FAIR_WAIT','retry_after',1);
 END IF;
 INSERT INTO public.library_provider_permits(tenant_id,id,pool_id,job_id,granted_at,expires_at) VALUES(tenant,p_call,p_pool,p_job,t,t+interval '120 seconds');
 UPDATE public.library_provider_waiters SET pending=false,last_grant=t WHERE pool_id=p_pool AND tenant_id=tenant;
 RETURN jsonb_build_object('allowed',true);
END $$;
REVOKE ALL ON FUNCTION admit_library_provider(text,uuid,uuid,uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION admit_library_provider(text,uuid,uuid,uuid) TO khtn_runtime;
CREATE FUNCTION release_library_provider(p_call uuid) RETURNS void LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,public,pg_temp AS $$
DECLARE tenant uuid:=NULLIF(current_setting('app.tenant_id',true),'')::uuid;
BEGIN
 -- Unknown remote completion keeps its slot until the conservative lease expiry.
 IF EXISTS(SELECT 1 FROM public.library_provider_calls WHERE tenant_id=tenant AND id=p_call
   AND actor_id=NULLIF(current_setting('app.actor_id',true),'')::uuid AND state='REPORTED') THEN
  UPDATE public.library_provider_permits SET released_at=clock_timestamp() WHERE tenant_id=tenant AND id=p_call AND released_at IS NULL;
 END IF;
END $$;
REVOKE ALL ON FUNCTION release_library_provider(uuid) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION release_library_provider(uuid) TO khtn_runtime;
