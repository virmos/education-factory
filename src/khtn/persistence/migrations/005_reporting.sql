CREATE TABLE comments (
  tenant_id uuid NOT NULL,id uuid NOT NULL,student_id uuid NOT NULL,class_id uuid NOT NULL,
  period_start date NOT NULL,period_end date NOT NULL,current_revision_id uuid,version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(tenant_id,id),
  CHECK(period_end>=period_start),FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id)
);
CREATE TABLE comment_revisions (
  tenant_id uuid NOT NULL,id uuid NOT NULL,comment_id uuid NOT NULL,version integer NOT NULL,
  clauses jsonb NOT NULL,rendered_text text NOT NULL,rendered_hash text NOT NULL,evidence_hash text NOT NULL,
  status text NOT NULL CHECK(status IN ('DRAFT','APPROVED','INSUFFICIENT')),author_id uuid NOT NULL,
  reviewer_id uuid,approved_at timestamptz,created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id),UNIQUE(tenant_id,comment_id,id),UNIQUE(tenant_id,comment_id,version),
  FOREIGN KEY(tenant_id,comment_id) REFERENCES comments(tenant_id,id),
  FOREIGN KEY(tenant_id,author_id) REFERENCES users(tenant_id,id),
  FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id),
  CHECK((status='APPROVED')=(reviewer_id IS NOT NULL AND approved_at IS NOT NULL))
);
ALTER TABLE comments ADD CONSTRAINT comment_current_ownership FOREIGN KEY(tenant_id,id,current_revision_id)
REFERENCES comment_revisions(tenant_id,comment_id,id) DEFERRABLE INITIALLY DEFERRED;
CREATE TRIGGER comment_immutable BEFORE UPDATE OR DELETE ON comment_revisions
FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
CREATE TABLE export_manifests (
  tenant_id uuid NOT NULL,id uuid NOT NULL,class_id uuid NOT NULL,period_start date NOT NULL,period_end date NOT NULL,
  profile_version text NOT NULL,actor_id uuid NOT NULL,rows jsonb NOT NULL,exclusions jsonb NOT NULL,
  validation jsonb NOT NULL,csv_bytes bytea NOT NULL,xlsx_bytes bytea NOT NULL,csv_sha256 text NOT NULL,xlsx_sha256 text NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),PRIMARY KEY(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
  FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id)
);
DO $$ DECLARE tbl text; BEGIN
  FOREACH tbl IN ARRAY ARRAY['comments','comment_revisions','export_manifests'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tbl);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',tbl);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',tbl);
    EXECUTE format('GRANT SELECT,INSERT ON %I TO khtn_runtime',tbl);
  END LOOP;
END $$;
GRANT UPDATE ON comments TO khtn_runtime;
