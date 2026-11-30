CREATE TABLE product_events (
  tenant_id uuid NOT NULL, id uuid NOT NULL, actor_id uuid NOT NULL, session_id uuid NOT NULL,
  event_type text NOT NULL CHECK(event_type IN (
    'TASK_STARTED','TASK_SAVED','TASK_REVIEWED','TASK_APPROVED','TASK_ABANDONED',
    'SOURCE_PREPARED','SOURCE_OPENED','CORRECTION_RECORDED','HANDOFF_ACCEPTED',
    'MISSING_FOLLOWUP','EXPORT_RECONCILED','VENDOR_RECONCILED'
  )),
  scenario text NOT NULL CHECK(char_length(scenario) BETWEEN 1 AND 80),
  class_id uuid,
  entity_key_hash text CHECK(entity_key_hash IS NULL OR entity_key_hash ~ '^[0-9a-f]{64}$'),
  active_ms integer CHECK(active_ms IS NULL OR active_ms BETWEEN 0 AND 28800000),
  elapsed_ms integer CHECK(elapsed_ms IS NULL OR elapsed_ms BETWEEN 0 AND 86400000),
  outcome text NOT NULL CHECK(outcome IN ('SUCCESS','FAILURE','ABANDONED','UNAVAILABLE','PENDING')),
  metadata jsonb NOT NULL DEFAULT '{}',
  created_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY(tenant_id,id), FOREIGN KEY(tenant_id,actor_id) REFERENCES users(tenant_id,id),
  FOREIGN KEY(tenant_id,class_id) REFERENCES classes(tenant_id,id)
);
CREATE INDEX product_events_metrics ON product_events(tenant_id,class_id,scenario,event_type,created_at);
ALTER TABLE product_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE product_events FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON product_events
  USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
  WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON product_events TO khtn_runtime;
