CREATE FUNCTION protect_content_snapshot() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
 IF TG_OP='DELETE' THEN RAISE EXCEPTION 'Content history cannot be deleted; revoke instead'; END IF;
 IF NEW.id<>OLD.id OR NEW.checksum<>OLD.checksum OR NEW.payload<>OLD.payload
    OR NEW.reviewer_records<>OLD.reviewer_records OR NEW.created_at<>OLD.created_at THEN
   RAISE EXCEPTION 'Content snapshots are immutable; submit a new version';
 END IF;
 IF NEW.status<>OLD.status AND NOT (OLD.status IN ('PUBLISHED','INTERNAL_DRAFT') AND NEW.status='REVOKED') THEN
   RAISE EXCEPTION 'Existing content can only be revoked; publish under a new ID';
 END IF;
 RETURN NEW;
END $$;
CREATE TRIGGER content_immutable BEFORE UPDATE OR DELETE ON content_snapshots
 FOR EACH ROW EXECUTE FUNCTION protect_content_snapshot();
