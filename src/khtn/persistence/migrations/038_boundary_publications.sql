-- Legacy publications remain unbound: never backfill from today's mutable rubric.
ALTER TABLE assignments ADD COLUMN published_snapshot jsonb;
ALTER TABLE assignments ADD COLUMN selected_learner_ids jsonb;
CREATE TABLE assignment_attempts (
 tenant_id uuid NOT NULL, assignment_id uuid NOT NULL, student_id uuid NOT NULL,
 started_at timestamptz NOT NULL DEFAULT clock_timestamp(), allowed_seconds integer CHECK(allowed_seconds>0),
 deadline timestamptz, PRIMARY KEY(tenant_id,assignment_id,student_id),
 FOREIGN KEY(tenant_id,assignment_id) REFERENCES assignments(tenant_id,id),
 FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id)
);
ALTER TABLE assignment_attempts ENABLE ROW LEVEL SECURITY;
ALTER TABLE assignment_attempts FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON assignment_attempts
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON assignment_attempts TO khtn_runtime;
CREATE FUNCTION boundary_publication_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF OLD.published_snapshot IS NOT NULL AND (NEW.published_snapshot IS DISTINCT FROM OLD.published_snapshot
  OR NEW.question_ids IS DISTINCT FROM OLD.question_ids OR NEW.selected_learner_ids IS DISTINCT FROM OLD.selected_learner_ids) THEN
  RAISE EXCEPTION 'ASSIGNMENT_PUBLICATION_IMMUTABLE' USING ERRCODE='23514';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER boundary_publication_immutable BEFORE UPDATE ON assignments
 FOR EACH ROW EXECUTE FUNCTION boundary_publication_immutable();
ALTER TABLE student_submissions DROP CONSTRAINT student_submissions_answer_text_check;
ALTER TABLE student_submissions ADD CONSTRAINT student_submissions_answer_text_check CHECK(
 (question_snapshot->>'question_type' IN ('MCQ','TRUE_FALSE') AND length(btrim(answer_text))>=1)
 OR (COALESCE(question_snapshot->>'question_type','SHORT_ANSWER') NOT IN ('MCQ','TRUE_FALSE')
     AND length(btrim(answer_text))>=2));
