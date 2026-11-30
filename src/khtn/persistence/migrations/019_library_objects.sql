-- Committed staging intent precedes any remote write. Remote names carry no title.
ALTER TABLE library_objects ALTER COLUMN content DROP NOT NULL;
ALTER TABLE library_objects ADD COLUMN remote jsonb;
ALTER TABLE library_objects ADD CONSTRAINT original_location CHECK(content IS NOT NULL OR remote IS NOT NULL);
CREATE TABLE library_object_cleanup (
 tenant_id uuid NOT NULL, key text NOT NULL, remote jsonb NOT NULL,
 state text NOT NULL DEFAULT 'PENDING' CHECK(state IN ('PENDING','DONE','FAILED')),
 attempts integer NOT NULL DEFAULT 0, error_code text,
 created_at timestamptz NOT NULL DEFAULT now(), checked_at timestamptz,
 next_check timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,key)
);
ALTER TABLE library_object_cleanup ENABLE ROW LEVEL SECURITY;
ALTER TABLE library_object_cleanup FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON library_object_cleanup
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT,UPDATE ON library_object_cleanup TO khtn_runtime;
CREATE INDEX library_cleanup_due ON library_object_cleanup(tenant_id,next_check) WHERE state!='FAILED';
