CREATE TABLE criterion_concept_observations (
 tenant_id uuid NOT NULL, event_id uuid NOT NULL, concept_id text NOT NULL,
 submission_id uuid NOT NULL, student_id uuid NOT NULL, class_id uuid NOT NULL,
 mapping_version integer NOT NULL CHECK(mapping_version>0), comparison_key text NOT NULL,
 authority_revision integer NOT NULL, earned numeric NOT NULL, maximum numeric NOT NULL CHECK(maximum>0),
 grounded boolean NOT NULL, observed_at timestamptz NOT NULL, criteria jsonb NOT NULL,
 PRIMARY KEY(tenant_id,event_id,concept_id),
 FOREIGN KEY(tenant_id,event_id) REFERENCES evaluation_evidence_events(tenant_id,id),
 FOREIGN KEY(tenant_id,concept_id) REFERENCES curriculum_concepts(tenant_id,concept_id)
);
ALTER TABLE criterion_concept_observations ENABLE ROW LEVEL SECURITY;
ALTER TABLE criterion_concept_observations FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_scope ON criterion_concept_observations
 USING(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid)
 WITH CHECK(tenant_id=NULLIF(current_setting('app.tenant_id',true),'')::uuid);
GRANT SELECT,INSERT ON criterion_concept_observations TO khtn_runtime;
CREATE INDEX criterion_observations_student ON criterion_concept_observations(tenant_id,student_id,concept_id,observed_at);
