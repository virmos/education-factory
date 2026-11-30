CREATE TABLE library_assessment_bridges (
 tenant_id uuid NOT NULL, id uuid NOT NULL, actor_id uuid NOT NULL,
 library_question_id uuid NOT NULL, library_question_revision integer NOT NULL,
 assessment_question_id uuid NOT NULL, rubric_id uuid NOT NULL, rubric_version integer NOT NULL,
 concept_id text NOT NULL, purpose text NOT NULL, evaluation_policy text NOT NULL,
 document_id uuid NOT NULL, version_id uuid NOT NULL, document_revision integer NOT NULL,
 source_sha256 text NOT NULL CHECK(length(source_sha256)=64),
 content_sha256 text NOT NULL CHECK(length(content_sha256)=64),
 binding jsonb NOT NULL, payload_hash text NOT NULL,
 idempotency_key text NOT NULL CHECK(length(idempotency_key)<=128),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,actor_id,idempotency_key),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,library_question_id) REFERENCES library_questions(tenant_id,id),
 FOREIGN KEY(tenant_id,assessment_question_id) REFERENCES questions(tenant_id,id),
 FOREIGN KEY(tenant_id,rubric_id) REFERENCES question_rubrics(tenant_id,id),
 FOREIGN KEY(tenant_id,document_id) REFERENCES library_documents(tenant_id,id)
);
ALTER TABLE library_assessment_bridges ENABLE ROW LEVEL SECURITY;
ALTER TABLE library_assessment_bridges FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON library_assessment_bridges
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON library_assessment_bridges TO khtn_runtime;
CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON library_assessment_bridges
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
