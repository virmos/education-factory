CREATE TABLE import_previews (
  tenant_id uuid NOT NULL,id uuid NOT NULL,attempt_id uuid NOT NULL,class_id uuid NOT NULL,
  author_id uuid NOT NULL,filename text NOT NULL,source_sha256 text NOT NULL,canonical_hash text NOT NULL,
  parser_version text NOT NULL,profile_version text NOT NULL,version integer NOT NULL,
  state text NOT NULL CHECK(state IN ('INVALID','VALID','COMMITTED','SUPERSEDED','CANCELLED')),
  payload jsonb NOT NULL,corrections jsonb NOT NULL DEFAULT '[]',replaces uuid,
  expires_at timestamptz NOT NULL,created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id),
  FOREIGN KEY(tenant_id,attempt_id,class_id) REFERENCES assessment_attempts(tenant_id,id,class_id),
  FOREIGN KEY(tenant_id,author_id) REFERENCES users(tenant_id,id),
  FOREIGN KEY(tenant_id,replaces) REFERENCES import_previews(tenant_id,id)
);
CREATE TABLE result_keys (
  tenant_id uuid NOT NULL,id uuid NOT NULL,attempt_id uuid NOT NULL,class_id uuid NOT NULL,
  student_id uuid NOT NULL,question_id text NOT NULL,criterion_id text NOT NULL,current_revision_id uuid,
  PRIMARY KEY(tenant_id,id),UNIQUE(tenant_id,attempt_id,student_id,question_id,criterion_id),
  FOREIGN KEY(tenant_id,attempt_id,class_id) REFERENCES assessment_attempts(tenant_id,id,class_id),
  FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id)
);
CREATE TABLE result_revisions (
  tenant_id uuid NOT NULL,id uuid NOT NULL,key_id uuid NOT NULL,import_id uuid NOT NULL,
  source_line integer NOT NULL,payload jsonb NOT NULL,payload_hash text NOT NULL,evidence_id uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(tenant_id,id),UNIQUE(tenant_id,key_id,id),
  FOREIGN KEY(tenant_id,key_id) REFERENCES result_keys(tenant_id,id),
  FOREIGN KEY(tenant_id,import_id) REFERENCES import_previews(tenant_id,id),
  FOREIGN KEY(tenant_id,evidence_id) REFERENCES evidence_events(tenant_id,id)
);
ALTER TABLE result_keys ADD CONSTRAINT result_current_ownership FOREIGN KEY(tenant_id,id,current_revision_id)
REFERENCES result_revisions(tenant_id,key_id,id) DEFERRABLE INITIALLY DEFERRED;
CREATE TRIGGER result_immutable BEFORE UPDATE OR DELETE ON result_revisions
FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
DO $$ DECLARE tbl text; BEGIN
  FOREACH tbl IN ARRAY ARRAY['import_previews','result_keys','result_revisions'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tbl);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',tbl);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',tbl);
    EXECUTE format('GRANT SELECT,INSERT ON %I TO khtn_runtime',tbl);
  END LOOP;
END $$;
GRANT UPDATE(state) ON import_previews TO khtn_runtime;
GRANT UPDATE(current_revision_id) ON result_keys TO khtn_runtime;
