-- Reviewed taxonomy versions make criterion mappings explicit and retireable.
CREATE TABLE curriculum_concept_versions (
 tenant_id uuid NOT NULL,
 concept_id text NOT NULL,
 version integer NOT NULL CHECK(version>0),
 name text NOT NULL,
 subject text NOT NULL,
 grade integer NOT NULL CHECK(grade BETWEEN 1 AND 12),
 status text NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('ACTIVE','RETIRED')),
 reviewed_by uuid,
 created_at timestamptz NOT NULL DEFAULT now(),
 retired_at timestamptz,
 PRIMARY KEY(tenant_id,concept_id,version),
 FOREIGN KEY(tenant_id,concept_id) REFERENCES curriculum_concepts(tenant_id,concept_id),
 FOREIGN KEY(tenant_id,reviewed_by) REFERENCES users(tenant_id,id),
 CHECK((status='ACTIVE' AND retired_at IS NULL) OR (status='RETIRED' AND retired_at IS NOT NULL))
);

INSERT INTO curriculum_concept_versions(tenant_id,concept_id,version,name,subject,grade)
 SELECT tenant_id,concept_id,1,name,subject,grade FROM curriculum_concepts
 ON CONFLICT(tenant_id,concept_id,version) DO NOTHING;

CREATE OR REPLACE FUNCTION boundary_seed_concept_version() RETURNS trigger
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
BEGIN
 INSERT INTO public.curriculum_concept_versions(tenant_id,concept_id,version,name,subject,grade)
 VALUES(NEW.tenant_id,NEW.concept_id,1,NEW.name,NEW.subject,NEW.grade)
 ON CONFLICT(tenant_id,concept_id,version) DO NOTHING;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION boundary_seed_concept_version() FROM PUBLIC;
CREATE TRIGGER boundary_seed_concept_version AFTER INSERT ON curriculum_concepts
 FOR EACH ROW EXECUTE FUNCTION boundary_seed_concept_version();

ALTER TABLE curriculum_concept_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE curriculum_concept_versions FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON curriculum_concept_versions
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT ON curriculum_concept_versions TO khtn_runtime;
