ALTER TABLE student_evaluations ADD COLUMN semantic_state text NOT NULL DEFAULT 'REVIEWABLE';
ALTER TABLE student_evaluations ADD CONSTRAINT student_evaluations_semantic_state_check
 CHECK(semantic_state IN ('REVIEWABLE','CONTRADICTED'));
