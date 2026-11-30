CREATE TABLE curriculum_equations (
 tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid NOT NULL, version integer NOT NULL CHECK(version>0),
 expression text NOT NULL CHECK(length(expression) BETWEEN 1 AND 2000),
 source_ref jsonb NOT NULL, reviewed_by uuid NOT NULL,
 created_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY(tenant_id,id,version),
 FOREIGN KEY(tenant_id,reviewed_by) REFERENCES users(tenant_id,id)
);
CREATE TABLE curriculum_equation_participants (
 tenant_id uuid NOT NULL, equation_id uuid NOT NULL, version integer NOT NULL,
 variable_symbol text NOT NULL, concept_id text NOT NULL, quantity_kind text NOT NULL, unit text NOT NULL,
 PRIMARY KEY(tenant_id,equation_id,version,variable_symbol),
 FOREIGN KEY(tenant_id,equation_id,version) REFERENCES curriculum_equations(tenant_id,id,version),
 FOREIGN KEY(tenant_id,concept_id) REFERENCES curriculum_concepts(tenant_id,concept_id)
);
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['curriculum_equations','curriculum_equation_participants'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
  EXECUTE format('GRANT SELECT,INSERT ON %I TO khtn_runtime',t);
 END LOOP;
END $$;
