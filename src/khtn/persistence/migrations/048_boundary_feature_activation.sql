-- Tenant-scoped release switch. Existing tenants start disabled until a
-- recorded release gate activates them; rollback changes only these switches
-- and never removes audit history, snapshots, or graph guards.
CREATE TABLE boundary_feature_activation (
 tenant_id uuid PRIMARY KEY REFERENCES tenants(id),
 diagnostics_enabled boolean NOT NULL DEFAULT false,
 recommendation_enabled boolean NOT NULL DEFAULT false,
 graph_imports_enabled boolean NOT NULL DEFAULT false,
 release_manifest_sha256 text,
 activated_at timestamptz,
 deactivated_at timestamptz,
 updated_at timestamptz NOT NULL DEFAULT now(),
 CHECK (diagnostics_enabled OR recommendation_enabled OR graph_imports_enabled
        OR deactivated_at IS NOT NULL OR activated_at IS NULL)
);

INSERT INTO boundary_feature_activation(tenant_id)
 SELECT id FROM tenants
 ON CONFLICT(tenant_id) DO NOTHING;

CREATE FUNCTION boundary_seed_feature_activation() RETURNS trigger
 LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,public AS $$
BEGIN
 INSERT INTO public.boundary_feature_activation(tenant_id)
 VALUES(NEW.id) ON CONFLICT(tenant_id) DO NOTHING;
 RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION boundary_seed_feature_activation() FROM PUBLIC;
CREATE TRIGGER boundary_seed_feature_activation AFTER INSERT ON tenants
 FOR EACH ROW EXECUTE FUNCTION boundary_seed_feature_activation();

ALTER TABLE boundary_feature_activation ENABLE ROW LEVEL SECURITY;
ALTER TABLE boundary_feature_activation FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON boundary_feature_activation
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT ON boundary_feature_activation TO khtn_runtime;
