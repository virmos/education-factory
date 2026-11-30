CREATE TABLE vendor_connections (
  tenant_id uuid NOT NULL, id uuid NOT NULL, vendor_name text NOT NULL, interface_version text NOT NULL,
  environment text NOT NULL CHECK(environment IN ('SYNTHETIC','SANDBOX','PRODUCTION')),
  status text NOT NULL CHECK(status IN ('ACTIVE','REVOKED')), capabilities jsonb NOT NULL DEFAULT '{}',
  config_hash text NOT NULL, created_by uuid NOT NULL, created_at timestamptz NOT NULL DEFAULT now(), revoked_at timestamptz,
  PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id) REFERENCES tenants(id), FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id)
);
CREATE TABLE vendor_deliveries (
  tenant_id uuid NOT NULL, id uuid NOT NULL, connection_id uuid NOT NULL, export_id uuid NOT NULL,
  class_id uuid NOT NULL, actor_id uuid NOT NULL, purpose text NOT NULL CHECK(purpose='APPROVED_COMMENT_DELIVERY'),
  payload jsonb NOT NULL, request_hash text NOT NULL, state text NOT NULL DEFAULT 'QUEUED'
    CHECK(state IN ('QUEUED','SENDING','RETRY','RECEIVED','RECONCILE','FAILED','AMBIGUOUS','BLOCKED','CANCELLED')),
  attempts integer NOT NULL DEFAULT 0 CHECK(attempts BETWEEN 0 AND 5), lease_token uuid, lease_until timestamptz,
  receipt_id text, destination_hash text, received_count integer, rejected_count integer,
  error_code text, available_at timestamptz NOT NULL DEFAULT now(), created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,connection_id) REFERENCES vendor_connections(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id), FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
  CHECK((state='SENDING')=(lease_token IS NOT NULL AND lease_until IS NOT NULL))
);
CREATE TABLE vendor_delivery_events (
  tenant_id uuid NOT NULL, id uuid NOT NULL, delivery_id uuid NOT NULL, phase text NOT NULL,
  request_hash text NOT NULL, response_hash text, receipt_id text, outcome text NOT NULL,
  detail jsonb NOT NULL DEFAULT '{}', created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,delivery_id) REFERENCES vendor_deliveries(tenant_id,id)
);
CREATE INDEX vendor_delivery_poll ON vendor_deliveries(tenant_id,available_at,created_at) WHERE state IN ('QUEUED','SENDING','RETRY');
DO $$ DECLARE tbl text; BEGIN
  FOREACH tbl IN ARRAY ARRAY['vendor_connections','vendor_deliveries','vendor_delivery_events'] LOOP
    EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',tbl);
    EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',tbl);
    EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',tbl);
    EXECUTE format('GRANT SELECT,INSERT,UPDATE ON %I TO khtn_runtime',tbl);
  END LOOP;
END $$;
