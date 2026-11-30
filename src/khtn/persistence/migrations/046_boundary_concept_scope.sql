-- Scope-only lookup for graph inputs.  Normal tenant RLS continues to hide
-- foreign rows; this boolean is sufficient to distinguish 403 scope denial
-- from a 422 unknown concept without returning any foreign metadata.
CREATE FUNCTION boundary_concept_exists_other_tenant(p_tenant uuid, p_concept text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$
  SELECT EXISTS (
    SELECT 1
    FROM public.curriculum_concepts c
    WHERE c.concept_id = p_concept
      AND c.tenant_id <> p_tenant
  )
$$;

REVOKE ALL ON FUNCTION boundary_concept_exists_other_tenant(uuid, text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION boundary_concept_exists_other_tenant(uuid, text) TO khtn_runtime;
