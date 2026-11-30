-- Harden the two library-provider definers created by migration 021.
--
-- Migration 021 sets search_path = pg_catalog, public, pg_temp. A SECURITY
-- DEFINER function that keeps pg_temp on its search path can be shadowed by a
-- temporary relation or operator created earlier in the same session, which
-- turns a function running with the owner's privileges into an escalation
-- primitive. The other five live definers already pin pg_catalog, public.
--
-- 021 is checksummed by scripts/migrate.py and must never be edited, so the
-- correction ships as a forward migration.

ALTER FUNCTION admit_library_provider(text, uuid, uuid, uuid)
  SET search_path = pg_catalog, public;

ALTER FUNCTION release_library_provider(uuid)
  SET search_path = pg_catalog, public;
