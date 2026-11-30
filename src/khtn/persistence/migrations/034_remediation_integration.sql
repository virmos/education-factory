CREATE TABLE paper_import_objects (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 actor_id uuid NOT NULL,
 sha256 text NOT NULL CHECK(length(sha256)=64),
 content bytea NOT NULL,
 byte_size integer NOT NULL CHECK(byte_size>0),
 media_type text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id)
);
CREATE UNIQUE INDEX paper_import_objects_digest ON paper_import_objects(tenant_id,sha256);

CREATE TABLE paper_imports (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 actor_id uuid NOT NULL,
 class_id uuid NOT NULL,
 assignment_id uuid NOT NULL,
 template_id text NOT NULL,
 template_version integer NOT NULL,
 object_id uuid NOT NULL,
 object_sha256 text NOT NULL CHECK(length(object_sha256)=64),
 page_count integer NOT NULL CHECK(page_count>0),
 expected_items jsonb NOT NULL,
 status text NOT NULL DEFAULT 'QUEUED'
   CHECK(status IN ('QUEUED','EXTRACTING','NEEDS_REVIEW','REVIEWABLE','FAILED')),
 extraction_revision integer NOT NULL DEFAULT 0 CHECK(extraction_revision>=0),
 review_revision integer NOT NULL DEFAULT 0 CHECK(review_revision>=0),
 learner_id uuid,
 failure_reason text,
 idempotency_key text NOT NULL CHECK(length(idempotency_key)<=128),
 payload_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,actor_id,idempotency_key),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 FOREIGN KEY(tenant_id,assignment_id) REFERENCES assignments(tenant_id,id),
 FOREIGN KEY(tenant_id,object_id) REFERENCES paper_import_objects(tenant_id,id),
 FOREIGN KEY(tenant_id,learner_id) REFERENCES students(tenant_id,id)
);

CREATE TABLE paper_import_pages (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 import_id uuid NOT NULL,
 page_index integer NOT NULL CHECK(page_index>0),
 width integer NOT NULL CHECK(width>0),
 height integer NOT NULL CHECK(height>0),
 regions jsonb NOT NULL,
 extraction_revision integer NOT NULL CHECK(extraction_revision>=1),
 engine text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,import_id,page_index,extraction_revision),
 FOREIGN KEY(tenant_id,import_id) REFERENCES paper_imports(tenant_id,id)
);

CREATE TABLE paper_transcription_revisions (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 import_id uuid NOT NULL,
 revision integer NOT NULL CHECK(revision>=1),
 learner_id uuid NOT NULL,
 items jsonb NOT NULL,
 corrected boolean NOT NULL DEFAULT false,
 reviewer_id uuid NOT NULL,
 source_sha256 text NOT NULL CHECK(length(source_sha256)=64),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,import_id,revision),
 FOREIGN KEY(tenant_id,import_id) REFERENCES paper_imports(tenant_id,id),
 FOREIGN KEY(tenant_id,learner_id) REFERENCES students(tenant_id,id),
 FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id)
);

CREATE TABLE paper_submission_bindings (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 import_id uuid NOT NULL,
 revision integer NOT NULL,
 learner_id uuid NOT NULL,
 submission_id uuid NOT NULL,
 outbox_id uuid NOT NULL,
 idempotency_key text NOT NULL CHECK(length(idempotency_key)<=128),
 payload_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,submission_id),
 UNIQUE(tenant_id,learner_id,idempotency_key),
 FOREIGN KEY(tenant_id,import_id) REFERENCES paper_imports(tenant_id,id),
 FOREIGN KEY(tenant_id,learner_id) REFERENCES students(tenant_id,id),
 FOREIGN KEY(tenant_id,submission_id) REFERENCES student_submissions(tenant_id,id)
);

CREATE TABLE assessment_blueprints (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 actor_id uuid NOT NULL,
 class_id uuid NOT NULL,
 title text NOT NULL,
 revision integer NOT NULL DEFAULT 1 CHECK(revision>=1),
 cells jsonb NOT NULL,
 query jsonb NOT NULL,
 status text NOT NULL DEFAULT 'DRAFT'
   CHECK(status IN ('DRAFT','INCOMPLETE','REVIEWABLE','PUBLISHED')),
 content_digest text,
 assignment_id uuid,
 idempotency_key text NOT NULL CHECK(length(idempotency_key)<=128),
 payload_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,actor_id,idempotency_key),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 FOREIGN KEY(tenant_id,assignment_id) REFERENCES assignments(tenant_id,id)
);

CREATE TABLE assessment_blueprint_items (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 blueprint_id uuid NOT NULL,
 blueprint_revision integer NOT NULL,
 cell_index integer NOT NULL,
 position integer NOT NULL,
 question_id uuid NOT NULL,
 question_revision integer NOT NULL,
 rubric_id uuid NOT NULL,
 rubric_version integer NOT NULL,
 content_sha256 text NOT NULL CHECK(length(content_sha256)=64),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,blueprint_id,blueprint_revision,cell_index,position),
 FOREIGN KEY(tenant_id,blueprint_id) REFERENCES assessment_blueprints(tenant_id,id),
 FOREIGN KEY(tenant_id,question_id) REFERENCES questions(tenant_id,id),
 FOREIGN KEY(tenant_id,rubric_id) REFERENCES question_rubrics(tenant_id,id)
);

CREATE TABLE assessment_variants (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 actor_id uuid NOT NULL,
 class_id uuid NOT NULL,
 objective_id text NOT NULL,
 objective_text text NOT NULL,
 base_revision integer NOT NULL CHECK(base_revision>=1),
 level text NOT NULL CHECK(level IN ('EASY','STANDARD','STRETCH')),
 content jsonb NOT NULL,
 maximum_ticks integer NOT NULL CHECK(maximum_ticks>0),
 source_sha256 text NOT NULL CHECK(length(source_sha256)=64),
 evidence_watermark text NOT NULL,
 revision integer NOT NULL DEFAULT 1 CHECK(revision>=1),
 status text NOT NULL DEFAULT 'DRAFT' CHECK(status IN ('DRAFT','PUBLISHED')),
 approved_by uuid,
 idempotency_key text NOT NULL CHECK(length(idempotency_key)<=128),
 payload_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,actor_id,idempotency_key),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 FOREIGN KEY(tenant_id,approved_by) REFERENCES users(tenant_id,id)
);

CREATE TABLE assessment_variant_assignments (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 variant_id uuid NOT NULL,
 variant_revision integer NOT NULL,
 assignment_id uuid NOT NULL,
 learner_id uuid NOT NULL,
 accommodation jsonb NOT NULL DEFAULT '{}',
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,variant_id,learner_id),
 FOREIGN KEY(tenant_id,variant_id) REFERENCES assessment_variants(tenant_id,id),
 FOREIGN KEY(tenant_id,assignment_id) REFERENCES assignments(tenant_id,id),
 FOREIGN KEY(tenant_id,learner_id) REFERENCES students(tenant_id,id)
);

CREATE TABLE feedback_bundles (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 actor_id uuid NOT NULL,
 class_id uuid NOT NULL,
 assignment_id uuid NOT NULL,
 selection jsonb NOT NULL,
 format text NOT NULL CHECK(format IN ('csv','xlsx','pdf','docx')),
 status text NOT NULL DEFAULT 'QUEUED'
   CHECK(status IN ('QUEUED','RENDERING','READY','FAILED','STALE')),
 revision_watermark text NOT NULL,
 manifest jsonb,
 content bytea,
 content_sha256 text,
 idempotency_key text NOT NULL CHECK(length(idempotency_key)<=128),
 payload_hash text NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,actor_id,idempotency_key),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 FOREIGN KEY(tenant_id,assignment_id) REFERENCES assignments(tenant_id,id)
);

ALTER TABLE durable_jobs DROP CONSTRAINT durable_jobs_kind_check;
ALTER TABLE durable_jobs ADD CONSTRAINT durable_jobs_kind_check
 CHECK(kind IN ('EXPORT','LIBRARY_EXTRACT','LIBRARY_GENERATE','LIBRARY_MAP','LESSON_GENERATE','LESSON_EXPORT','PAPER_EXTRACT','FEEDBACK_EXPORT'));

DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['paper_import_objects','paper_imports','paper_import_pages',
   'paper_transcription_revisions','paper_submission_bindings','assessment_blueprints',
   'assessment_blueprint_items','assessment_variants','assessment_variant_assignments',
   'feedback_bundles'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
 END LOOP;
END $$;

GRANT SELECT,INSERT ON paper_import_objects,paper_import_pages,paper_transcription_revisions,
  paper_submission_bindings,assessment_blueprint_items,assessment_variant_assignments TO khtn_runtime;
GRANT SELECT,INSERT,UPDATE ON paper_imports,assessment_blueprints,assessment_variants,
  feedback_bundles TO khtn_runtime;

CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON paper_import_objects
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON paper_import_pages
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON paper_transcription_revisions
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON paper_submission_bindings
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON assessment_blueprint_items
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON assessment_variant_assignments
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
