-- Optional feature001 assessment linkage; requires023 and024.
CREATE TABLE lesson_assessment_links (
 tenant_id uuid NOT NULL,plan_id uuid NOT NULL,revision integer NOT NULL,activity_id uuid NOT NULL,
 question_id uuid NOT NULL,rubric_id uuid NOT NULL,rubric_version integer NOT NULL,
 snapshot jsonb NOT NULL, snapshot_sha256 text NOT NULL CHECK(snapshot_sha256 ~ '^[a-f0-9]{64}$'),
 PRIMARY KEY(tenant_id,plan_id,revision,activity_id,question_id),
 FOREIGN KEY(tenant_id,plan_id,revision,activity_id) REFERENCES learning_activities(tenant_id,plan_id,revision,id),
 FOREIGN KEY(tenant_id,question_id,rubric_id) REFERENCES question_rubrics(tenant_id,question_id,id)
);
ALTER TABLE lesson_assessment_links ENABLE ROW LEVEL SECURITY;
ALTER TABLE lesson_assessment_links FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON lesson_assessment_links
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON lesson_assessment_links TO khtn_runtime;
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON lesson_assessment_links
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
