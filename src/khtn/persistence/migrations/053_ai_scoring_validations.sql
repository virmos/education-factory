CREATE TABLE ai_scoring_validations (
 tenant_id uuid NOT NULL,
 attempt_id uuid NOT NULL,
 validator_version text NOT NULL,
 packet_sha256 text NOT NULL CHECK(packet_sha256 ~ '^[a-f0-9]{64}$'),
 response_sha256 text NOT NULL CHECK(response_sha256 ~ '^[a-f0-9]{64}$'),
 composition_sha256 text NOT NULL CHECK(composition_sha256 ~ '^[a-f0-9]{64}$'),
 composition jsonb NOT NULL CHECK(jsonb_typeof(composition)='object'),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,attempt_id,validator_version),
 FOREIGN KEY(tenant_id,attempt_id) REFERENCES ai_scoring_attempt_results(tenant_id,attempt_id) ON DELETE CASCADE
);
ALTER TABLE ai_scoring_validations ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_scoring_validations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON ai_scoring_validations
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
CREATE TRIGGER immutable_record BEFORE UPDATE ON ai_scoring_validations
 FOR EACH ROW EXECUTE FUNCTION ai_scoring_immutable();
GRANT SELECT,INSERT,DELETE ON ai_scoring_validations TO khtn_runtime;
