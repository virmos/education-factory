CREATE TABLE vendor_id_mappings (
  tenant_id uuid NOT NULL, id uuid NOT NULL, connection_id uuid NOT NULL,
  entity_type text NOT NULL CHECK(entity_type IN ('CLASS','STUDENT','ATTEMPT')),
  internal_id uuid NOT NULL, external_id text NOT NULL CHECK(char_length(external_id) BETWEEN 1 AND 160),
  valid_from timestamptz NOT NULL DEFAULT now(), valid_to timestamptz,
  metadata jsonb NOT NULL DEFAULT '{}', created_by uuid NOT NULL,
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id),
  FOREIGN KEY(tenant_id,connection_id) REFERENCES vendor_connections(tenant_id,id),
  FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id),
  CHECK(valid_to IS NULL OR valid_to>valid_from),
  UNIQUE(tenant_id,connection_id,entity_type,external_id,valid_from)
);
CREATE INDEX vendor_mapping_lookup ON vendor_id_mappings(tenant_id,connection_id,entity_type,internal_id,valid_from);
ALTER TABLE vendor_id_mappings ENABLE ROW LEVEL SECURITY;
ALTER TABLE vendor_id_mappings FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON vendor_id_mappings
  USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
  WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT,UPDATE ON vendor_id_mappings TO khtn_runtime;
