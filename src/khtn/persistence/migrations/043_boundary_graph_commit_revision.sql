-- A graph revision names a committed graph, not an intermediate DELETE/INSERT
-- statement. Only the definer trigger may amend the current uncommitted snapshot.
ALTER TABLE curriculum_graph_guards ADD COLUMN last_transaction bigint;
CREATE OR REPLACE FUNCTION boundary_graph_revision() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
 SET search_path=pg_catalog,public AS $$
DECLARE tid uuid; rev bigint; affected uuid[]; transaction_id bigint := txid_current();
BEGIN
 IF TG_OP='INSERT' THEN SELECT array_agg(DISTINCT tenant_id) INTO affected FROM new_edges;
 ELSIF TG_OP='DELETE' THEN SELECT array_agg(DISTINCT tenant_id) INTO affected FROM old_edges;
 ELSE SELECT array_agg(DISTINCT tenant_id) INTO affected FROM new_edges; END IF;
 FOREACH tid IN ARRAY COALESCE(affected,ARRAY[]::uuid[]) LOOP
  IF NOT EXISTS(SELECT 1 FROM pg_roles WHERE rolname=session_user AND rolsuper)
    AND tid IS DISTINCT FROM NULLIF(current_setting('app.tenant_id',true),'')::uuid THEN
   RAISE EXCEPTION 'GRAPH_TENANT_SCOPE' USING ERRCODE='42501';
  END IF;
  INSERT INTO public.curriculum_graph_guards(tenant_id,state,revision,last_transaction)
   VALUES(tid,'VALID',1,transaction_id)
   ON CONFLICT(tenant_id) DO UPDATE SET
    revision=curriculum_graph_guards.revision + CASE
      WHEN curriculum_graph_guards.last_transaction=transaction_id THEN 0 ELSE 1 END,
    last_transaction=transaction_id,updated_at=now()
   RETURNING revision INTO rev;
  INSERT INTO public.curriculum_graph_revisions(tenant_id,revision,edges)
   SELECT tid,rev,COALESCE(jsonb_agg(jsonb_build_array(concept_id,prerequisite_id)
     ORDER BY concept_id,prerequisite_id),'[]') FROM public.curriculum_prerequisites WHERE tenant_id=tid
   ON CONFLICT(tenant_id,revision) DO UPDATE SET edges=EXCLUDED.edges;
 END LOOP;
 RETURN NULL;
END $$;
REVOKE ALL ON FUNCTION boundary_graph_revision() FROM PUBLIC;
