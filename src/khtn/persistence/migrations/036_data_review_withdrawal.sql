ALTER TABLE data_review_rounds DROP CONSTRAINT data_review_rounds_status_check;
ALTER TABLE data_review_rounds ADD CONSTRAINT data_review_rounds_status_check
 CHECK(status IN ('OPEN','BLIND_COMMITTED','REVEALED','ADJUDICATED','WITHDRAWN'));

ALTER TABLE data_review_label_revisions DROP CONSTRAINT data_review_label_revisions_source_check;
ALTER TABLE data_review_label_revisions ADD CONSTRAINT data_review_label_revisions_source_check
 CHECK(source IN ('ADJUDICATION','CORRECTION'));

ALTER TABLE data_review_label_revisions ADD COLUMN supersedes_revision integer;

CREATE TABLE data_review_invalidations (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 round_id uuid NOT NULL,
 item_id uuid,
 actor_id uuid NOT NULL,
 kind text NOT NULL CHECK(kind IN ('WITHDRAWAL','CORRECTION')),
 reason text NOT NULL,
 record jsonb NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,round_id) REFERENCES data_review_rounds(tenant_id,id),
 FOREIGN KEY(tenant_id,item_id) REFERENCES data_review_items(tenant_id,id),
 FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id)
);

ALTER TABLE data_review_invalidations ENABLE ROW LEVEL SECURITY;
ALTER TABLE data_review_invalidations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON data_review_invalidations
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);

GRANT SELECT,INSERT ON data_review_invalidations TO khtn_runtime;

CREATE TRIGGER immutable BEFORE UPDATE OR DELETE ON data_review_invalidations
 FOR EACH ROW EXECUTE FUNCTION forbid_evidence_rewrite();
