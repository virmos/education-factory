-- Do not let a runtime caller probe an arbitrary tenant through the scope
-- helper.  The API supplies the actor tenant, and the transaction setting is
-- the only tenant for which the boolean distinction is meaningful.
CREATE OR REPLACE FUNCTION boundary_concept_exists_other_tenant(p_tenant uuid, p_concept text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
  SELECT p_tenant::text = NULLIF(current_setting('app.tenant_id', true), '')
     AND EXISTS (
       SELECT 1
       FROM public.curriculum_concepts c
       WHERE c.concept_id = p_concept
         AND c.tenant_id <> p_tenant
     )
$$;

REVOKE ALL ON FUNCTION boundary_concept_exists_other_tenant(uuid, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION boundary_concept_exists_other_tenant(uuid, text) TO khtn_runtime;
