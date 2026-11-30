ALTER TABLE result_revisions ADD COLUMN replaces uuid;
ALTER TABLE result_revisions ADD COLUMN reason text NOT NULL DEFAULT '';
ALTER TABLE result_revisions ADD COLUMN author_id uuid;
ALTER TABLE result_revisions ADD COLUMN evidence_revision_id uuid;
-- Populate newly introduced provenance from the immutable original import and
-- first evidence revision; do not alter any preexisting result payload.
ALTER TABLE result_revisions DISABLE TRIGGER result_immutable;
UPDATE result_revisions r SET author_id=p.author_id,evidence_revision_id=e.id
FROM import_previews p,evidence_revisions e
WHERE p.tenant_id=r.tenant_id AND p.id=r.import_id AND e.tenant_id=r.tenant_id
AND e.event_id=r.evidence_id AND e.revision=1;
ALTER TABLE result_revisions ENABLE TRIGGER result_immutable;
ALTER TABLE result_revisions ALTER COLUMN author_id SET NOT NULL;
ALTER TABLE result_revisions ALTER COLUMN evidence_revision_id SET NOT NULL;
ALTER TABLE result_revisions ADD FOREIGN KEY(tenant_id,replaces) REFERENCES result_revisions(tenant_id,id);
ALTER TABLE result_revisions ADD FOREIGN KEY(tenant_id,author_id) REFERENCES users(tenant_id,id);
ALTER TABLE result_revisions ADD FOREIGN KEY(tenant_id,evidence_revision_id) REFERENCES evidence_revisions(tenant_id,id);
