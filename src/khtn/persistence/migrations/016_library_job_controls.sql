ALTER TABLE durable_jobs ADD COLUMN metrics jsonb NOT NULL DEFAULT '{}';
ALTER TABLE library_policy ADD COLUMN daily_token_limit bigint NOT NULL DEFAULT 1000000;
CREATE FUNCTION immutable_library_version() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF (to_jsonb(NEW) - ARRAY['state','error_code','extraction_version','page_count','passage_count'])
    IS DISTINCT FROM (to_jsonb(OLD) - ARRAY['state','error_code','extraction_version','page_count','passage_count']) THEN
  RAISE EXCEPTION 'Source version identity and content are immutable';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER library_version_identity BEFORE UPDATE ON library_versions
 FOR EACH ROW EXECUTE FUNCTION immutable_library_version();
