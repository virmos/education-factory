-- Library is independent of learner/class access and of training admission.
ALTER TABLE durable_jobs ALTER COLUMN class_id DROP NOT NULL;
ALTER TABLE durable_jobs DROP CONSTRAINT durable_jobs_kind_check;
ALTER TABLE durable_jobs ADD CHECK(kind IN ('EXPORT','LIBRARY_EXTRACT','LIBRARY_GENERATE','LIBRARY_MAP'));
CREATE TABLE library_documents (
 tenant_id uuid NOT NULL, id uuid NOT NULL, owner_id uuid NOT NULL, title text NOT NULL,
 metadata jsonb NOT NULL DEFAULT '{}', visibility text NOT NULL DEFAULT 'PRIVATE' CHECK(visibility IN ('PRIVATE','SCHOOL','TEACHERS')),
 shared_with uuid[] NOT NULL DEFAULT '{}', state text NOT NULL DEFAULT 'ACTIVE' CHECK(state IN ('ACTIVE','ARCHIVED','DELETED')),
 revision integer NOT NULL DEFAULT 1, current_version uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,owner_id) REFERENCES users(tenant_id,id)
);
CREATE INDEX library_owner ON library_documents(tenant_id,owner_id,state);
CREATE TABLE library_versions (
 tenant_id uuid NOT NULL, id uuid NOT NULL, document_id uuid NOT NULL, number integer NOT NULL,
 filename text NOT NULL, media_type text NOT NULL, sha256 text NOT NULL CHECK(length(sha256)=64),
 byte_size integer NOT NULL, object_key text NOT NULL, state text NOT NULL DEFAULT 'QUEUED',
 error_code text, extraction_version text, page_count integer, passage_count integer,
 created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,document_id,number), UNIQUE(tenant_id,document_id,id),
 FOREIGN KEY(tenant_id,document_id) REFERENCES library_documents(tenant_id,id)
);
ALTER TABLE library_documents ADD FOREIGN KEY(tenant_id,id,current_version)
 REFERENCES library_versions(tenant_id,document_id,id) DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE library_passages (
 tenant_id uuid NOT NULL, id uuid NOT NULL, version_id uuid NOT NULL, ordinal integer NOT NULL,
 location jsonb NOT NULL, text text NOT NULL, sha256 text NOT NULL,
 search_vector tsvector GENERATED ALWAYS AS (to_tsvector('simple',text)) STORED,
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,version_id,ordinal),
 FOREIGN KEY(tenant_id,version_id) REFERENCES library_versions(tenant_id,id)
);
CREATE INDEX library_passages_search ON library_passages USING gin(search_vector);
CREATE INDEX library_passages_version ON library_passages(tenant_id,version_id,ordinal);
-- Transactional local object adapter. Hosted installations can use S3 instead;
-- metadata never stores an untrusted file path. Local bytes share DB durability.
CREATE TABLE library_objects (
 tenant_id uuid NOT NULL, key text NOT NULL, content bytea NOT NULL,
 PRIMARY KEY(tenant_id,key)
);
CREATE TABLE library_policy (
 tenant_id uuid PRIMARY KEY REFERENCES tenants(id), external_ai boolean NOT NULL DEFAULT false,
 version integer NOT NULL DEFAULT 1, max_bytes bigint NOT NULL DEFAULT 10737418240,
 daily_generation_limit integer NOT NULL DEFAULT 100, max_pending integer NOT NULL DEFAULT 20
);
CREATE TABLE library_questions (
 tenant_id uuid NOT NULL, id uuid NOT NULL, owner_id uuid NOT NULL, job_id uuid,
 revision integer NOT NULL DEFAULT 1, state text NOT NULL DEFAULT 'DRAFT' CHECK(state IN ('DRAFT','APPROVED','STALE')),
 content jsonb NOT NULL, citations jsonb NOT NULL DEFAULT '[]', settings jsonb NOT NULL,
 validation jsonb NOT NULL, mapping_decision text NOT NULL DEFAULT 'PENDING',
 approved_by uuid, approved_at timestamptz, created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,owner_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,job_id) REFERENCES durable_jobs(tenant_id,id)
);
CREATE TABLE library_question_revisions (
 tenant_id uuid NOT NULL, question_id uuid NOT NULL, revision integer NOT NULL,
 content jsonb NOT NULL, citations jsonb NOT NULL, validation jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant_id,question_id,revision),
 FOREIGN KEY(tenant_id,question_id) REFERENCES library_questions(tenant_id,id)
);
CREATE TABLE library_presets (
 tenant_id uuid NOT NULL, id uuid NOT NULL, owner_id uuid NOT NULL, name text NOT NULL, settings jsonb NOT NULL,
 PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,owner_id) REFERENCES users(tenant_id,id)
);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['library_documents','library_versions','library_passages','library_objects','library_policy','library_questions','library_question_revisions','library_presets'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
  EXECUTE format('GRANT SELECT,INSERT,UPDATE,DELETE ON %I TO khtn_runtime',t);
 END LOOP;
END $$;
-- School processing policy is operator-managed; ordinary runtime cannot relax it.
REVOKE INSERT,UPDATE,DELETE ON library_policy FROM khtn_runtime;
