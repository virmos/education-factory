CREATE TABLE library_recovery_identity (
 singleton boolean PRIMARY KEY DEFAULT true CHECK(singleton),
 instance_id uuid NOT NULL DEFAULT gen_random_uuid()
);
INSERT INTO library_recovery_identity(singleton) VALUES(true);
GRANT SELECT ON library_recovery_identity TO khtn_runtime;
CREATE TABLE library_deletions (
 tenant_id uuid NOT NULL, document_id uuid NOT NULL,
 deleted_at timestamptz NOT NULL DEFAULT clock_timestamp(),
 PRIMARY KEY(tenant_id,document_id)
);
ALTER TABLE library_deletions ENABLE ROW LEVEL SECURITY;
ALTER TABLE library_deletions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON library_deletions
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON library_deletions TO khtn_runtime;
CREATE TRIGGER library_deletions_immutable BEFORE UPDATE OR DELETE ON library_deletions
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
