CREATE TABLE authorization_gates (
  tenant_id uuid NOT NULL REFERENCES tenants(id), id uuid NOT NULL,
  status text NOT NULL CHECK(status IN ('DRAFT','AUTHORIZED','REVOKED')),
  deployment text NOT NULL, build_version text NOT NULL, config_version text NOT NULL,
  model_version text NOT NULL, content_version text NOT NULL, region text NOT NULL,
  purposes text[] NOT NULL, recipients text[] NOT NULL, cohort_class_ids uuid[] NOT NULL,
  effective_at timestamptz NOT NULL, expires_at timestamptz NOT NULL,
  evidence_refs jsonb NOT NULL, reviewer_decisions jsonb NOT NULL,
  supersedes uuid, created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), CHECK(expires_at>effective_at),
  FOREIGN KEY(tenant_id,supersedes) REFERENCES authorization_gates(tenant_id,id)
);
ALTER TABLE authorization_gates ENABLE ROW LEVEL SECURITY;
ALTER TABLE authorization_gates FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON authorization_gates
USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT ON authorization_gates TO khtn_runtime;
