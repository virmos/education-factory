-- Additive proposal custody. No existing rubric, grade or worker is rewritten.
CREATE TABLE ai_scoring_packets (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 submission_id uuid NOT NULL,
 created_by uuid NOT NULL,
 packet_sha256 text NOT NULL CHECK(packet_sha256 ~ '^[a-f0-9]{64}$'),
 packet jsonb NOT NULL CHECK(jsonb_typeof(packet)='object'),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 UNIQUE(tenant_id,submission_id,packet_sha256),
 FOREIGN KEY(tenant_id,submission_id) REFERENCES student_submissions(tenant_id,id) ON DELETE CASCADE,
 FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id)
);

-- An attempt row is committed before transport. Missing result means unknown
-- remote execution, never zero cost or evidence that the provider did not run.
CREATE TABLE ai_scoring_attempts (
 tenant_id uuid NOT NULL,
 id uuid NOT NULL,
 packet_id uuid NOT NULL,
 created_by uuid NOT NULL,
 request_sha256 text NOT NULL CHECK(request_sha256 ~ '^[a-f0-9]{64}$'),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,packet_id) REFERENCES ai_scoring_packets(tenant_id,id) ON DELETE CASCADE
);
CREATE INDEX ai_scoring_attempt_packet ON ai_scoring_attempts(tenant_id,packet_id,created_at,id);

CREATE TABLE ai_scoring_attempt_results (
 tenant_id uuid NOT NULL,
 attempt_id uuid NOT NULL,
 outcome text NOT NULL CHECK(outcome IN ('SUCCESS','REFUSED','TIMEOUT','INVALID_OUTPUT',
   'UNAVAILABLE','SOURCE_UNAVAILABLE','CANCELLED','UNKNOWN_EXECUTION')),
 provider_request_id text CHECK(length(provider_request_id)<=300),
 response_sha256 text NOT NULL CHECK(response_sha256 ~ '^[a-f0-9]{64}$'),
 response jsonb NOT NULL,
 input_tokens bigint CHECK(input_tokens>=0),
 output_tokens bigint CHECK(output_tokens>=0),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,attempt_id),
 FOREIGN KEY(tenant_id,attempt_id) REFERENCES ai_scoring_attempts(tenant_id,id) ON DELETE CASCADE
);

CREATE FUNCTION ai_scoring_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 RAISE EXCEPTION 'AI_SCORING_RECORD_IMMUTABLE' USING ERRCODE='23514';
END $$;

DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['ai_scoring_packets','ai_scoring_attempts','ai_scoring_attempt_results'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
  EXECUTE format('CREATE TRIGGER immutable_record BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION ai_scoring_immutable()',t);
  EXECUTE format('GRANT SELECT,INSERT,DELETE ON %I TO khtn_runtime',t);
 END LOOP;
END $$;
