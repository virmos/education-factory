CREATE TABLE evaluation_evidence_events (
 tenant_id uuid NOT NULL, id uuid NOT NULL, sequence bigint GENERATED ALWAYS AS IDENTITY,
 evaluation_id uuid NOT NULL, submission_id uuid NOT NULL, student_id uuid NOT NULL, class_id uuid NOT NULL,
 question_id uuid NOT NULL, concept_id text NOT NULL, rubric_id uuid NOT NULL,
 answer_revision text NOT NULL, answer_sha256 text NOT NULL CHECK(answer_sha256 ~ '^[0-9a-f]{64}$'),
 rubric_revision integer NOT NULL CHECK(rubric_revision>=1),
 rubric_sha256 text NOT NULL CHECK(rubric_sha256 ~ '^[0-9a-f]{64}$'),
 actor_id uuid NOT NULL, actor_authority_receipt text NOT NULL,
 kind text NOT NULL CHECK(kind IN ('PENDING','CONFIRMED','REJECTED','CORRECTED','RETRACTED')),
 evidence_revision integer NOT NULL CHECK(evidence_revision>=1),
 observed_at timestamptz NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now(),
 supersedes_event_id uuid, reason_code text, reason text NOT NULL DEFAULT '',
 criterion_decisions jsonb NOT NULL DEFAULT '[]',
 scoring_source text NOT NULL DEFAULT 'MODEL', misconceptions jsonb NOT NULL DEFAULT '[]',
 idempotency_key text, body_hash text, projection_outbox_id uuid, target_watermark bigint,
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,evaluation_id,evidence_revision),
 FOREIGN KEY(tenant_id,evaluation_id) REFERENCES student_evaluations(tenant_id,id),
 FOREIGN KEY(tenant_id,submission_id) REFERENCES student_submissions(tenant_id,id),
 FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 FOREIGN KEY(tenant_id,question_id) REFERENCES questions(tenant_id,id),
 FOREIGN KEY(tenant_id,rubric_id) REFERENCES question_rubrics(tenant_id,id),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,supersedes_event_id) REFERENCES evaluation_evidence_events(tenant_id,id)
);
CREATE UNIQUE INDEX evaluation_evidence_events_committed ON evaluation_evidence_events(sequence);
CREATE INDEX evaluation_evidence_events_lineage ON evaluation_evidence_events(tenant_id,evaluation_id,sequence);
CREATE INDEX evaluation_evidence_events_scope ON evaluation_evidence_events(tenant_id,student_id,concept_id,sequence);
CREATE FUNCTION reject_evaluation_evidence_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'evaluation evidence events are append-only' USING ERRCODE='55000'; END $$;
CREATE TRIGGER evaluation_evidence_events_immutable BEFORE UPDATE OR DELETE ON evaluation_evidence_events
 FOR EACH ROW EXECUTE FUNCTION reject_evaluation_evidence_mutation();

CREATE TABLE evaluation_evidence_heads (
 tenant_id uuid NOT NULL, evaluation_id uuid NOT NULL, head_event_id uuid NOT NULL,
 evidence_revision integer NOT NULL CHECK(evidence_revision>=1),
 answer_revision text NOT NULL, answer_sha256 text NOT NULL, rubric_revision integer NOT NULL,
 rubric_sha256 text NOT NULL, head_watermark bigint NOT NULL,
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,evaluation_id),
 FOREIGN KEY(tenant_id,evaluation_id) REFERENCES student_evaluations(tenant_id,id),
 FOREIGN KEY(tenant_id,head_event_id) REFERENCES evaluation_evidence_events(tenant_id,id)
);

CREATE TABLE evaluation_projection_outbox (
 tenant_id uuid NOT NULL, id uuid NOT NULL, evaluation_id uuid NOT NULL, submission_id uuid NOT NULL,
 student_id uuid NOT NULL, concept_id text NOT NULL, target_watermark bigint NOT NULL,
 input_watermark bigint NOT NULL,
 status text NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','PROCESSING','COMPLETED','SUPERSEDED','FAILED')),
 attempts integer NOT NULL DEFAULT 0 CHECK(attempts>=0), lease_until timestamptz,
 next_retry_at timestamptz NOT NULL DEFAULT now(),
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,evaluation_id) REFERENCES student_evaluations(tenant_id,id),
 FOREIGN KEY(tenant_id,submission_id) REFERENCES student_submissions(tenant_id,id)
);
CREATE INDEX evaluation_projection_outbox_ready ON evaluation_projection_outbox(tenant_id,status,next_retry_at);

CREATE TABLE trusted_mastery_projections (
 tenant_id uuid NOT NULL, student_id uuid NOT NULL, concept_id text NOT NULL,
 applied_watermark bigint NOT NULL DEFAULT 0, target_watermark bigint NOT NULL DEFAULT 0,
 state text NOT NULL DEFAULT 'PENDING' CHECK(state IN ('CURRENT','PENDING')),
 projection_version text NOT NULL, projection_sha256 text,
 mastery_score numeric(4,3), evidence_band text NOT NULL,
 observed_attempts integer NOT NULL DEFAULT 0 CHECK(observed_attempts>=0),
 successful_attempts integer NOT NULL DEFAULT 0 CHECK(successful_attempts>=0),
 eligible_event_ids jsonb NOT NULL DEFAULT '[]', as_of timestamptz,
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,student_id,concept_id),
 FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id)
);
CREATE INDEX trusted_mastery_projections_pending ON trusted_mastery_projections(tenant_id,state);

DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['evaluation_evidence_events','evaluation_evidence_heads','evaluation_projection_outbox',
   'trusted_mastery_projections'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
 END LOOP;
END $$;
GRANT SELECT,INSERT ON evaluation_evidence_events TO khtn_runtime;
GRANT SELECT,INSERT,UPDATE ON evaluation_evidence_heads,evaluation_projection_outbox,trusted_mastery_projections TO khtn_runtime;
