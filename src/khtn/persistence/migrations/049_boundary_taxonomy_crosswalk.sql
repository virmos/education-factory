-- Explicit, tenant-scoped crosswalk from legacy/content namespaces to the
-- reviewed adaptive taxonomy.  A source identifier is never treated as
-- equivalent to a canonical concept by name alone.
CREATE TABLE curriculum_taxonomy_crosswalks (
 tenant_id uuid NOT NULL REFERENCES tenants(id),
 source_namespace text NOT NULL CHECK(length(btrim(source_namespace)) BETWEEN 1 AND 120),
 source_concept_id text NOT NULL CHECK(length(btrim(source_concept_id)) BETWEEN 1 AND 240),
 crosswalk_version integer NOT NULL CHECK(crosswalk_version>0),
 concept_id text NOT NULL,
 mapping_version integer NOT NULL CHECK(mapping_version>0),
 status text NOT NULL DEFAULT 'PENDING' CHECK(status IN ('PENDING','ACTIVE','RETIRED')),
 reviewed_by uuid,
 review_reason text NOT NULL DEFAULT '',
 created_at timestamptz NOT NULL DEFAULT now(),
 reviewed_at timestamptz,
 retired_at timestamptz,
 PRIMARY KEY(tenant_id,source_namespace,source_concept_id,crosswalk_version),
 FOREIGN KEY(tenant_id,concept_id,mapping_version)
   REFERENCES curriculum_concept_versions(tenant_id,concept_id,version),
 FOREIGN KEY(tenant_id,reviewed_by) REFERENCES users(tenant_id,id),
 CHECK(status<>'ACTIVE' OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL
                            AND retired_at IS NULL)),
 CHECK(status<>'RETIRED' OR retired_at IS NOT NULL),
 CHECK(status='PENDING' OR length(btrim(review_reason))>=5)
);

CREATE UNIQUE INDEX curriculum_taxonomy_crosswalk_active
 ON curriculum_taxonomy_crosswalks(tenant_id,source_namespace,source_concept_id)
 WHERE status='ACTIVE';
CREATE INDEX curriculum_taxonomy_crosswalk_target
 ON curriculum_taxonomy_crosswalks(tenant_id,concept_id,mapping_version,status);

ALTER TABLE curriculum_taxonomy_crosswalks ENABLE ROW LEVEL SECURITY;
ALTER TABLE curriculum_taxonomy_crosswalks FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON curriculum_taxonomy_crosswalks
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT,UPDATE ON curriculum_taxonomy_crosswalks TO khtn_runtime;
