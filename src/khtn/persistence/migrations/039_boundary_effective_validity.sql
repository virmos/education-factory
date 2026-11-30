ALTER TABLE student_evaluations ADD COLUMN human_regraded boolean NOT NULL DEFAULT false;
ALTER TABLE evaluation_evidence_events ADD COLUMN human_regraded boolean NOT NULL DEFAULT false;
ALTER TABLE evaluation_projection_outbox ADD COLUMN error_code text;
