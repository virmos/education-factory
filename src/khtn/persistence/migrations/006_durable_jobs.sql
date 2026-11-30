CREATE TABLE durable_jobs (
 tenant_id uuid NOT NULL,id uuid NOT NULL,actor_id uuid NOT NULL,class_id uuid NOT NULL,
 kind text NOT NULL CHECK(kind IN ('EXPORT')),payload jsonb NOT NULL,
 state text NOT NULL DEFAULT 'QUEUED' CHECK(state IN ('QUEUED','RUNNING','RETRY','READY','BLOCKED','FAILED','CANCELLED')),
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 5),
 lease_token uuid,lease_until timestamptz,available_at timestamptz NOT NULL DEFAULT now(),
 error_code text,result_id uuid,created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 CHECK((state='RUNNING')=(lease_token IS NOT NULL AND lease_until IS NOT NULL))
);
CREATE INDEX durable_jobs_poll ON durable_jobs(tenant_id,available_at,created_at) WHERE state IN ('QUEUED','RUNNING','RETRY');
ALTER TABLE durable_jobs ENABLE ROW LEVEL SECURITY;
ALTER TABLE durable_jobs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON durable_jobs USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT,UPDATE ON durable_jobs TO khtn_runtime;
CREATE TRIGGER export_immutable BEFORE UPDATE OR DELETE ON export_manifests
FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
