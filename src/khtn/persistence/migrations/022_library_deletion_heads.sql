-- Monotonic operator-visible watermark for complete deletion-ledger exports.
CREATE SEQUENCE library_deletions_event_id_seq AS bigint;
ALTER TABLE library_deletions ADD COLUMN event_id bigint;
UPDATE library_deletions SET event_id=nextval('library_deletions_event_id_seq') WHERE event_id IS NULL;
ALTER TABLE library_deletions ALTER COLUMN event_id SET DEFAULT nextval('library_deletions_event_id_seq');
ALTER TABLE library_deletions ALTER COLUMN event_id SET NOT NULL;
ALTER SEQUENCE library_deletions_event_id_seq OWNED BY library_deletions.event_id;
CREATE UNIQUE INDEX library_deletions_event_id ON library_deletions(event_id);
GRANT USAGE,SELECT ON SEQUENCE library_deletions_event_id_seq TO khtn_runtime;
