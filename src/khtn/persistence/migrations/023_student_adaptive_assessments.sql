-- Student management & adaptive non-MCQ assessment. Additive after 022.
ALTER TABLE users DROP CONSTRAINT users_role_check;
ALTER TABLE users ADD CONSTRAINT users_role_check CHECK(role IN ('teacher','lead','administrator','student'));
ALTER TABLE students ADD COLUMN user_id uuid;
ALTER TABLE students ADD CONSTRAINT students_user_fk FOREIGN KEY(tenant_id,user_id) REFERENCES users(tenant_id,id);
CREATE UNIQUE INDEX students_user_unique ON students(tenant_id,user_id) WHERE user_id IS NOT NULL;

CREATE TABLE curriculum_concepts (
 tenant_id uuid NOT NULL, concept_id text NOT NULL, name text NOT NULL, subject text NOT NULL,
 grade integer NOT NULL CHECK(grade BETWEEN 1 AND 12),
 PRIMARY KEY(tenant_id,concept_id)
);
CREATE TABLE curriculum_prerequisites (
 tenant_id uuid NOT NULL, concept_id text NOT NULL, prerequisite_id text NOT NULL,
 PRIMARY KEY(tenant_id,concept_id,prerequisite_id),
 FOREIGN KEY(tenant_id,concept_id) REFERENCES curriculum_concepts(tenant_id,concept_id),
 FOREIGN KEY(tenant_id,prerequisite_id) REFERENCES curriculum_concepts(tenant_id,concept_id),
 CHECK(concept_id<>prerequisite_id)
);
CREATE INDEX curriculum_prerequisites_edge ON curriculum_prerequisites(tenant_id,prerequisite_id);

CREATE TABLE questions (
 tenant_id uuid NOT NULL, id uuid NOT NULL, concept_id text NOT NULL,
 title text NOT NULL, prompt text NOT NULL, expected_outcome text NOT NULL,
 difficulty_level text NOT NULL CHECK(difficulty_level IN ('FOUNDATIONAL','STANDARD','ADVANCED')),
 current_rubric_version integer NOT NULL DEFAULT 1 CHECK(current_rubric_version>=1),
 status text NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('DRAFT','ACTIVE','ARCHIVED')),
 created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,concept_id) REFERENCES curriculum_concepts(tenant_id,concept_id)
);
CREATE INDEX questions_concept ON questions(tenant_id,concept_id,status);
CREATE INDEX questions_owner ON questions(tenant_id,created_by,status);

CREATE TABLE question_rubrics (
 tenant_id uuid NOT NULL, id uuid NOT NULL, question_id uuid NOT NULL, version integer NOT NULL CHECK(version>=1),
 total_max_score numeric(6,2) NOT NULL CHECK(total_max_score>0),
 criteria jsonb NOT NULL, misconceptions jsonb NOT NULL DEFAULT '[]',
 is_active boolean NOT NULL DEFAULT true, created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,question_id,version), UNIQUE(tenant_id,question_id,id),
 FOREIGN KEY(tenant_id,question_id) REFERENCES questions(tenant_id,id),
 FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id)
);
CREATE OR REPLACE FUNCTION reject_rubric_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'question_rubrics revisions are immutable' USING ERRCODE='55000'; END $$;
CREATE TRIGGER question_rubrics_immutable BEFORE UPDATE OR DELETE ON question_rubrics
 FOR EACH ROW EXECUTE FUNCTION reject_rubric_mutation();

CREATE TABLE assignments (
 tenant_id uuid NOT NULL, id uuid NOT NULL, class_id uuid NOT NULL, title text NOT NULL,
 question_ids jsonb NOT NULL, start_at timestamptz, due_date timestamptz,
 time_limit_minutes integer CHECK(time_limit_minutes>0),
 allow_late_submissions boolean NOT NULL DEFAULT false, allow_auto_approval boolean NOT NULL DEFAULT false,
 status text NOT NULL DEFAULT 'PUBLISHED' CHECK(status IN ('DRAFT','PUBLISHED','CLOSED')),
 created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id)
);
CREATE INDEX assignments_class ON assignments(tenant_id,class_id,status);

CREATE TABLE student_drafts (
 tenant_id uuid NOT NULL, assignment_id uuid NOT NULL, student_id uuid NOT NULL, question_id uuid NOT NULL,
 draft_text text NOT NULL DEFAULT '', last_saved_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,assignment_id,student_id,question_id),
 FOREIGN KEY(tenant_id,assignment_id) REFERENCES assignments(tenant_id,id),
 FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
 FOREIGN KEY(tenant_id,question_id) REFERENCES questions(tenant_id,id)
);

CREATE TABLE student_submissions (
 tenant_id uuid NOT NULL, id uuid NOT NULL, assignment_id uuid NOT NULL, student_id uuid NOT NULL,
 question_id uuid NOT NULL, rubric_id uuid NOT NULL,
 answer_text text NOT NULL CHECK(length(btrim(answer_text))>=2),
 question_snapshot jsonb NOT NULL, rubric_snapshot jsonb NOT NULL,
 idempotency_key text NOT NULL CHECK(length(idempotency_key)<=128),
 is_late boolean NOT NULL DEFAULT false, anomaly_flags jsonb NOT NULL DEFAULT '[]',
 response_duration_seconds integer CHECK(response_duration_seconds>=0),
 submitted_at timestamptz NOT NULL DEFAULT now(),
 status text NOT NULL DEFAULT 'QUEUED' CHECK(status IN ('QUEUED','SCORING','SCORED','SCORING_FAILED','SCORING_DELAYED')),
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,assignment_id,student_id,question_id),
 UNIQUE(tenant_id,idempotency_key),
 FOREIGN KEY(tenant_id,assignment_id) REFERENCES assignments(tenant_id,id),
 FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
 FOREIGN KEY(tenant_id,question_id) REFERENCES questions(tenant_id,id),
 FOREIGN KEY(tenant_id,rubric_id) REFERENCES question_rubrics(tenant_id,id)
);
CREATE INDEX student_submissions_status ON student_submissions(tenant_id,status);
CREATE INDEX student_submissions_student ON student_submissions(tenant_id,student_id,submitted_at);

CREATE TABLE student_evaluations (
 tenant_id uuid NOT NULL, id uuid NOT NULL, submission_id uuid NOT NULL,
 total_score numeric(6,2) NOT NULL CHECK(total_score>=0),
 max_score numeric(6,2) NOT NULL CHECK(max_score>=total_score),
 criteria_scores jsonb NOT NULL, detected_misconceptions jsonb NOT NULL DEFAULT '[]',
 feedback_text text NOT NULL, confidence_score numeric(3,2) NOT NULL CHECK(confidence_score BETWEEN 0 AND 1),
 scoring_source text NOT NULL DEFAULT 'MODEL',
 state text NOT NULL DEFAULT 'PENDING_REVIEW' CHECK(state IN ('PENDING_REVIEW','AUTO_VERIFIED','TEACHER_APPROVED','FLAGGED')),
 reviewed_by uuid, reviewed_at timestamptz, teacher_notes text NOT NULL DEFAULT '',
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,submission_id),
 FOREIGN KEY(tenant_id,submission_id) REFERENCES student_submissions(tenant_id,id),
 FOREIGN KEY(tenant_id,reviewed_by) REFERENCES users(tenant_id,id)
);
CREATE OR REPLACE FUNCTION reject_evaluation_delete() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'student_evaluations are append-only' USING ERRCODE='55000'; END $$;
CREATE TRIGGER student_evaluations_no_delete BEFORE DELETE ON student_evaluations
 FOR EACH ROW EXECUTE FUNCTION reject_evaluation_delete();

CREATE TABLE student_mastery_states (
 tenant_id uuid NOT NULL, student_id uuid NOT NULL, concept_id text NOT NULL,
 mastery_score numeric(4,3) NOT NULL CHECK(mastery_score BETWEEN 0 AND 1),
 evidence_band text NOT NULL CHECK(evidence_band IN ('INSUFFICIENT','PRELIMINARY','CORROBORATED','CONFLICTED')),
 observed_attempts integer NOT NULL DEFAULT 0 CHECK(observed_attempts>=0),
 successful_attempts integer NOT NULL DEFAULT 0 CHECK(successful_attempts>=0),
 last_evaluated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,student_id,concept_id),
 FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
 FOREIGN KEY(tenant_id,concept_id) REFERENCES curriculum_concepts(tenant_id,concept_id)
);
CREATE INDEX student_mastery_concept ON student_mastery_states(tenant_id,concept_id,evidence_band);

CREATE TABLE outbox_scoring_intents (
 tenant_id uuid NOT NULL, id uuid NOT NULL, submission_id uuid NOT NULL,
 status text NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','PROCESSING','COMPLETED','FAILED')),
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts>=0),
 next_retry_at timestamptz NOT NULL DEFAULT now(), lease_until timestamptz, error_message text,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,submission_id),
 FOREIGN KEY(tenant_id,submission_id) REFERENCES student_submissions(tenant_id,id)
);
CREATE INDEX outbox_scoring_ready ON outbox_scoring_intents(tenant_id,status,next_retry_at);

CREATE TABLE scoring_audit_logs (
 tenant_id uuid NOT NULL, id uuid NOT NULL, submission_id uuid NOT NULL,
 category text NOT NULL, detail jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,submission_id) REFERENCES student_submissions(tenant_id,id)
);

CREATE TABLE instructional_interventions (
 tenant_id uuid NOT NULL, id uuid NOT NULL, class_id uuid NOT NULL, concept_id text NOT NULL,
 affected_student_count integer NOT NULL CHECK(affected_student_count>=0),
 gap_description text NOT NULL, suggested_action text NOT NULL, suggested_duration_minutes integer NOT NULL CHECK(suggested_duration_minutes>0),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id)
);

DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['curriculum_concepts','curriculum_prerequisites','questions','question_rubrics','assignments',
   'student_drafts','student_submissions','student_evaluations','student_mastery_states','outbox_scoring_intents',
   'scoring_audit_logs','instructional_interventions'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
  EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON %I TO khtn_runtime',t);
 END LOOP;
END $$;
