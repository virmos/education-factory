-- Preserve invalid legacy rows for review; fence writes during audit/cutover.
LOCK TABLE curriculum_prerequisites IN ACCESS EXCLUSIVE MODE;
CREATE TABLE curriculum_graph_guards (
 tenant_id uuid PRIMARY KEY REFERENCES tenants(id),
 revision bigint NOT NULL DEFAULT 0,
 state text NOT NULL CHECK(state IN ('VALID','QUARANTINED')),
 audit_report jsonb NOT NULL DEFAULT '[]', updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE curriculum_graph_revisions (
 tenant_id uuid NOT NULL REFERENCES tenants(id), revision bigint NOT NULL,
 edges jsonb NOT NULL, created_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY(tenant_id,revision)
);
WITH RECURSIVE reach(tenant_id,origin,node) AS (
 SELECT tenant_id,concept_id,prerequisite_id FROM curriculum_prerequisites
 UNION
 SELECT r.tenant_id,r.origin,p.prerequisite_id FROM reach r
 JOIN curriculum_prerequisites p ON p.tenant_id=r.tenant_id AND p.concept_id=r.node
)
INSERT INTO curriculum_graph_guards(tenant_id,state,audit_report)
SELECT t.id, CASE WHEN EXISTS(SELECT 1 FROM reach r WHERE r.tenant_id=t.id AND r.origin=r.node)
 THEN 'QUARANTINED' ELSE 'VALID' END,
 COALESCE((SELECT jsonb_agg(r.origin ORDER BY r.origin) FROM reach r
 WHERE r.tenant_id=t.id AND r.origin=r.node),'[]') FROM tenants t;
INSERT INTO curriculum_graph_revisions(tenant_id,revision,edges)
SELECT g.tenant_id,0,COALESCE((SELECT jsonb_agg(jsonb_build_array(p.concept_id,p.prerequisite_id)
 ORDER BY p.concept_id,p.prerequisite_id) FROM curriculum_prerequisites p WHERE p.tenant_id=g.tenant_id),'[]')
FROM curriculum_graph_guards g;
DO $$ DECLARE t text; BEGIN
 FOREACH t IN ARRAY ARRAY['curriculum_graph_guards','curriculum_graph_revisions'] LOOP
  EXECUTE format('ALTER TABLE %I ENABLE ROW LEVEL SECURITY',t);
  EXECUTE format('ALTER TABLE %I FORCE ROW LEVEL SECURITY',t);
  EXECUTE format('CREATE POLICY tenant_scope ON %I USING(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid) WITH CHECK(tenant_id=NULLIF(current_setting(''app.tenant_id'',true),'''')::uuid)',t);
  EXECUTE format('GRANT SELECT ON %I TO khtn_runtime',t);
 END LOOP;
END $$;

CREATE FUNCTION boundary_graph_isolation() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
BEGIN
 IF current_setting('transaction_isolation') <> 'serializable' THEN
  RAISE EXCEPTION 'GRAPH_SERIALIZABLE_REQUIRED' USING ERRCODE='25001';
 END IF;
 RETURN NULL;
END $$;
CREATE TRIGGER boundary_graph_isolation BEFORE INSERT OR UPDATE OR DELETE ON curriculum_prerequisites
 FOR EACH STATEMENT EXECUTE FUNCTION boundary_graph_isolation();

CREATE FUNCTION boundary_graph_cycle() RETURNS trigger LANGUAGE plpgsql SET search_path=pg_catalog,public AS $$
DECLARE cyclic boolean;
BEGIN
 IF TG_OP='UPDATE' AND NEW.tenant_id<>OLD.tenant_id THEN
  RAISE EXCEPTION 'GRAPH_TENANT_IMMUTABLE' USING ERRCODE='23514';
 END IF;
 IF EXISTS(SELECT 1 FROM public.curriculum_graph_guards WHERE tenant_id=NEW.tenant_id AND state='QUARANTINED') THEN
  RAISE EXCEPTION 'GRAPH_QUARANTINED' USING ERRCODE='23514';
 END IF;
 IF TG_OP='UPDATE' THEN
  WITH RECURSIVE reach(node) AS (
   SELECT NEW.prerequisite_id UNION
   SELECT p.prerequisite_id FROM public.curriculum_prerequisites p JOIN reach r ON p.concept_id=r.node
   WHERE p.tenant_id=NEW.tenant_id AND (p.concept_id,p.prerequisite_id)<>(OLD.concept_id,OLD.prerequisite_id)
  ) SELECT EXISTS(SELECT 1 FROM reach WHERE node=NEW.concept_id) INTO cyclic;
 ELSE
  WITH RECURSIVE reach(node) AS (
   SELECT NEW.prerequisite_id UNION
   SELECT p.prerequisite_id FROM public.curriculum_prerequisites p JOIN reach r ON p.concept_id=r.node
   WHERE p.tenant_id=NEW.tenant_id
  ) SELECT EXISTS(SELECT 1 FROM reach WHERE node=NEW.concept_id) INTO cyclic;
 END IF;
 IF cyclic THEN RAISE EXCEPTION 'CURRICULUM_CYCLE_DETECTED' USING ERRCODE='23514'; END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER boundary_graph_cycle BEFORE INSERT OR UPDATE ON curriculum_prerequisites
 FOR EACH ROW EXECUTE FUNCTION boundary_graph_cycle();

-- Definer only writes metadata for the tenant already authorized by edge RLS.
-- Fixed search path and explicit scope check prevent cross-tenant metadata writes.
CREATE FUNCTION boundary_graph_revision() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
DECLARE tid uuid; rev bigint; affected uuid[];
BEGIN
 IF TG_OP='INSERT' THEN SELECT array_agg(DISTINCT tenant_id) INTO affected FROM new_edges;
 ELSIF TG_OP='DELETE' THEN SELECT array_agg(DISTINCT tenant_id) INTO affected FROM old_edges;
 ELSE SELECT array_agg(DISTINCT tenant_id) INTO affected FROM new_edges; END IF;
 FOREACH tid IN ARRAY COALESCE(affected,ARRAY[]::uuid[]) LOOP
  IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user AND rolsuper)
    AND tid IS DISTINCT FROM NULLIF(current_setting('app.tenant_id',true),'')::uuid THEN
   RAISE EXCEPTION 'GRAPH_TENANT_SCOPE' USING ERRCODE='42501';
  END IF;
  INSERT INTO public.curriculum_graph_guards(tenant_id,state,revision) VALUES(tid,'VALID',1)
   ON CONFLICT(tenant_id) DO UPDATE SET revision=curriculum_graph_guards.revision+1,updated_at=now()
   RETURNING revision INTO rev;
  INSERT INTO public.curriculum_graph_revisions(tenant_id,revision,edges)
   SELECT tid,rev,COALESCE(jsonb_agg(jsonb_build_array(concept_id,prerequisite_id)
     ORDER BY concept_id,prerequisite_id),'[]') FROM public.curriculum_prerequisites WHERE tenant_id=tid;
 END LOOP;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION boundary_graph_revision() FROM PUBLIC;
CREATE TRIGGER boundary_graph_revision_insert AFTER INSERT ON curriculum_prerequisites
 REFERENCING NEW TABLE AS new_edges FOR EACH STATEMENT EXECUTE FUNCTION boundary_graph_revision();
CREATE TRIGGER boundary_graph_revision_update AFTER UPDATE ON curriculum_prerequisites
 REFERENCING NEW TABLE AS new_edges FOR EACH STATEMENT EXECUTE FUNCTION boundary_graph_revision();
CREATE TRIGGER boundary_graph_revision_delete AFTER DELETE ON curriculum_prerequisites
 REFERENCING OLD TABLE AS old_edges FOR EACH STATEMENT EXECUTE FUNCTION boundary_graph_revision();
