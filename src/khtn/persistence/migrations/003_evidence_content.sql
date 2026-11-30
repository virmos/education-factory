CREATE TABLE content_snapshots (
  id text PRIMARY KEY, checksum text NOT NULL, payload jsonb NOT NULL,
  status text NOT NULL CHECK(status IN ('INTERNAL_DRAFT','PUBLISHED','REVOKED')),
  reviewer_records jsonb NOT NULL DEFAULT '[]', created_at timestamptz NOT NULL DEFAULT now()
);
GRANT SELECT ON content_snapshots TO khtn_runtime;
CREATE TABLE assessment_attempts (
  tenant_id uuid NOT NULL, id uuid NOT NULL, class_id uuid NOT NULL, content_id text NOT NULL REFERENCES content_snapshots(id),
  assessment_version text NOT NULL, administered_at timestamptz NOT NULL, created_by uuid NOT NULL,
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,id,class_id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
  FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id)
);
CREATE TABLE evidence_events (
  tenant_id uuid NOT NULL, id uuid NOT NULL, student_id uuid NOT NULL, class_id uuid NOT NULL,
  source_event_id text NOT NULL, source_kind text NOT NULL,
  current_revision_id uuid, version integer NOT NULL DEFAULT 1,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,student_id,source_event_id),
  UNIQUE(tenant_id,id,student_id,class_id),
  FOREIGN KEY(tenant_id,student_id) REFERENCES students(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id)
);
CREATE TABLE evidence_revisions (
  tenant_id uuid NOT NULL, id uuid NOT NULL, event_id uuid NOT NULL, revision integer NOT NULL,
  text text NOT NULL CHECK(length(text)<=500), observed_at timestamptz NOT NULL,
  author_id uuid NOT NULL, reviewer_id uuid, approved_at timestamptz,
  status text NOT NULL CHECK(status IN ('NEEDS_REVIEW','QUARANTINED','APPROVED','DISCARDED','REVOKED')),
  assertions jsonb NOT NULL DEFAULT '[]', content_id text NOT NULL REFERENCES content_snapshots(id),
  reason text NOT NULL DEFAULT '', replaces uuid, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), UNIQUE(tenant_id,event_id,id), UNIQUE(tenant_id,event_id,revision),
  FOREIGN KEY(tenant_id,event_id) REFERENCES evidence_events(tenant_id,id),
  FOREIGN KEY(tenant_id,author_id) REFERENCES users(tenant_id,id),
  FOREIGN KEY(tenant_id,reviewer_id) REFERENCES users(tenant_id,id),
  FOREIGN KEY(tenant_id,event_id,replaces) REFERENCES evidence_revisions(tenant_id,event_id,id),
  CHECK((status='APPROVED')=(reviewer_id IS NOT NULL AND approved_at IS NOT NULL))
);
ALTER TABLE evidence_events ADD CONSTRAINT current_revision_ownership
FOREIGN KEY(tenant_id,id,current_revision_id) REFERENCES evidence_revisions(tenant_id,event_id,id) DEFERRABLE INITIALLY DEFERRED;
CREATE TABLE evidence_dependencies (
  tenant_id uuid NOT NULL, revision_id uuid NOT NULL, dependent_kind text NOT NULL,
  dependent_id uuid NOT NULL, stale boolean NOT NULL DEFAULT false,
  PRIMARY KEY(tenant_id,revision_id,dependent_kind,dependent_id),
  FOREIGN KEY(tenant_id,revision_id) REFERENCES evidence_revisions(tenant_id,id)
);
CREATE FUNCTION forbid_evidence_rewrite() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN RAISE EXCEPTION 'Evidence revisions are immutable; append a replacement'; END $$;
CREATE TRIGGER evidence_immutable BEFORE UPDATE OR DELETE ON evidence_revisions
FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
DO $$ DECLARE tbl text; BEGIN
  FOREACH tbl IN ARRAY ARRAY['assessment_attempts','evidence_events','evidence_revisions','evidence_dependencies'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tbl);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',tbl);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',tbl);
    EXECUTE format('GRANT SELECT,INSERT ON %I TO khtn_runtime',tbl);
  END LOOP;
END $$;
GRANT UPDATE ON evidence_events,evidence_dependencies TO khtn_runtime;
