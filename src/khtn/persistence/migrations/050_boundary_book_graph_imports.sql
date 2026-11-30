-- Staged book graph proposals.  Extraction may suggest relations, but active
-- prerequisite storage is changed only by an explicit owner review.
ALTER TABLE durable_jobs DROP CONSTRAINT durable_jobs_kind_check;
ALTER TABLE durable_jobs ADD CONSTRAINT durable_jobs_kind_check CHECK(kind IN (
 'EXPORT','LIBRARY_EXTRACT','LIBRARY_GENERATE','LIBRARY_MAP','LIBRARY_GRAPH',
 'LESSON_GENERATE','LESSON_EXPORT','PAPER_EXTRACT','FEEDBACK_EXPORT'));

CREATE TABLE curriculum_graph_imports (
 tenant_id uuid NOT NULL REFERENCES tenants(id),
 id uuid NOT NULL,
 schema_version text NOT NULL CHECK(schema_version='book-graph-v1'),
 source_document_id uuid,
 source_version_id uuid,
 source_revision integer CHECK(source_revision IS NULL OR source_revision>0),
 input_sha256 text NOT NULL CHECK(input_sha256 ~ '^[a-f0-9]{64}$'),
 state text NOT NULL DEFAULT 'PENDING' CHECK(state IN ('PENDING','REVIEW','ACTIVE','REJECTED','FAILED_VALIDATION')),
 graph_revision bigint,
 created_by uuid NOT NULL,
 reviewed_by uuid,
 review_reason text NOT NULL DEFAULT '',
 created_at timestamptz NOT NULL DEFAULT now(),
 reviewed_at timestamptz,
 PRIMARY KEY(tenant_id,id),
 FOREIGN KEY(tenant_id,created_by) REFERENCES users(tenant_id,id),
 FOREIGN KEY(tenant_id,reviewed_by) REFERENCES users(tenant_id,id),
 CHECK(state NOT IN ('ACTIVE','REJECTED') OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL)),
 CHECK(state<>'ACTIVE' OR graph_revision IS NOT NULL)
);

CREATE TABLE curriculum_graph_import_edges (
 tenant_id uuid NOT NULL,
 import_id uuid NOT NULL,
 ordinal integer NOT NULL CHECK(ordinal>0),
 prerequisite_id text NOT NULL,
 dependent_id text NOT NULL,
 relation_type text NOT NULL CHECK(relation_type IN ('LEARNING_PREREQUISITE','EQUATION_ASSOCIATION','UNKNOWN')),
 direction_confidence text NOT NULL CHECK(direction_confidence IN ('HIGH','MEDIUM','LOW','UNCERTAIN')),
 review_state text NOT NULL DEFAULT 'PENDING' CHECK(review_state IN ('PENDING','ACCEPTED','REJECTED')),
 source_ref jsonb NOT NULL CHECK(jsonb_typeof(source_ref)='object'),
 created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,import_id,ordinal),
 FOREIGN KEY(tenant_id,import_id) REFERENCES curriculum_graph_imports(tenant_id,id),
 FOREIGN KEY(tenant_id,prerequisite_id) REFERENCES curriculum_concepts(tenant_id,concept_id),
 FOREIGN KEY(tenant_id,dependent_id) REFERENCES curriculum_concepts(tenant_id,concept_id),
 CHECK(prerequisite_id<>dependent_id),
 CHECK(source_ref ? 'page' OR source_ref ? 'paragraph' OR source_ref ? 'region' OR source_ref ? 'locator')
);

CREATE INDEX curriculum_graph_import_state ON curriculum_graph_imports(tenant_id,state,created_at);
CREATE INDEX curriculum_graph_import_edge_review ON curriculum_graph_import_edges(tenant_id,import_id,review_state);

DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['curriculum_graph_imports','curriculum_graph_import_edges'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
 END LOOP;
END $$;
GRANT SELECT,INSERT,UPDATE ON curriculum_graph_imports,curriculum_graph_import_edges TO khtn_runtime;
