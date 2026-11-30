ALTER TABLE durable_jobs DROP CONSTRAINT durable_jobs_kind_check;
ALTER TABLE durable_jobs ADD CONSTRAINT durable_jobs_kind_check CHECK(kind IN (
 'EXPORT','LIBRARY_EXTRACT','LIBRARY_GENERATE','LIBRARY_MAP','LIBRARY_GRAPH',
 'LESSON_GENERATE','LESSON_EXPORT','PAPER_EXTRACT','FEEDBACK_EXPORT','SCORING_PROPOSAL'));

CREATE TABLE ai_scoring_job_inputs (
 tenant_id uuid NOT NULL,
 job_id uuid NOT NULL,
 packet_id uuid NOT NULL,
 actor_id uuid NOT NULL,
 PRIMARY KEY(tenant_id,job_id),
 UNIQUE(tenant_id,packet_id,actor_id),
 FOREIGN KEY(tenant_id,job_id) REFERENCES durable_jobs(tenant_id,id),
 FOREIGN KEY(tenant_id,packet_id) REFERENCES ai_scoring_packets(tenant_id,id) ON DELETE CASCADE,
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id)
);
ALTER TABLE ai_scoring_job_inputs ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_scoring_job_inputs FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON ai_scoring_job_inputs
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
CREATE TRIGGER immutable_record BEFORE UPDATE ON ai_scoring_job_inputs
 FOR EACH ROW EXECUTE FUNCTION ai_scoring_immutable();
GRANT SELECT,INSERT,DELETE ON ai_scoring_job_inputs TO khtn_runtime;
