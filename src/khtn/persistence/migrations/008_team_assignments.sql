CREATE TABLE team_assignments (
 tenant_id uuid NOT NULL,id uuid NOT NULL,class_id uuid NOT NULL,attempt_id uuid NOT NULL,
 concept_id text NOT NULL,query_hash text NOT NULL,member_snapshot jsonb NOT NULL,
 requester_id uuid NOT NULL,assignee_id uuid NOT NULL,purpose text NOT NULL,due_at timestamptz NOT NULL,
 state text NOT NULL CHECK(state IN ('OPEN','ACCEPTED','DECLINED','COMPLETED','CANCELLED')),
 version integer NOT NULL DEFAULT 1,response_reason text NOT NULL DEFAULT '',contributions jsonb NOT NULL DEFAULT '[]',
 created_at timestamptz NOT NULL DEFAULT now(),updated_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,id),FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id),
 FOREIGN KEY(tenant_id,attempt_id,class_id) REFERENCES assessment_attempts(tenant_id,id,class_id),
 FOREIGN KEY(tenant_id,requester_id) REFERENCES users(tenant_id,id),FOREIGN KEY(tenant_id,assignee_id) REFERENCES users(tenant_id,id)
);
ALTER TABLE team_assignments ENABLE ROW LEVEL SECURITY;
ALTER TABLE team_assignments FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON team_assignments USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT,UPDATE ON team_assignments TO khtn_runtime;
